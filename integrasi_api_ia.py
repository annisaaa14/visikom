"""Safe HTTP client integration for NutriScan's Flask IA API."""
from __future__ import annotations
import math, os
from typing import Any, Mapping
import requests
from integrasi_parser_normalisasi import IA_FEATURES, bridge_parser_output

class IAIntegrationError(Exception): pass
VALID_CATEGORIES = {'Rendah', 'Sedang', 'Tinggi'}

class NutriScanIAClient:
    def __init__(self, base_url: str | None = None, timeout: float = 5.0, session: Any = None):
        self.base_url=(base_url or os.getenv('NUTRISCAN_IA_API_URL','http://10.0.171.89:5000')).rstrip('/')
        self.timeout=timeout
        self.session=session or requests.Session()

    def predict_from_parser(self, parser_output: Mapping[str, Any], **normalization_args: Any) -> dict[str, Any]:
        bridge=bridge_parser_output(parser_output,**normalization_args)
        return self.predict_from_bridge(bridge)

    def predict_from_bridge(self, bridge: Mapping[str, Any]) -> dict[str, Any]:
        validation=bridge.get('validation',{})
        reasons=[{'feature':f,'reason':validation.get(f,{}).get('reason','validation_missing')}
                 for f in IA_FEATURES if not validation.get(f,{}).get('valid')]
        payload=bridge.get('ia_payload')
        if not bridge.get('ready_for_api') or not isinstance(payload,Mapping):
            return {'status':'data_incomplete','ocr_result':None,'normalization':dict(bridge),
                    'prediction_eligibility':{'ready_for_api':False,'reasons':reasons or bridge.get('missing_requirements',[])},
                    'prediction':None,'recommendations':None,'api':{'request_sent':False}}
        if set(payload)!=set(IA_FEATURES):
            return self._invalid_local(bridge,'payload_feature_set_mismatch')
        checked={}
        for key in IA_FEATURES:
            value=payload[key]
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(float(value)) or value<0:
                return self._invalid_local(bridge,f'invalid_value:{key}')
            checked[key]=float(value)
        # Defense in depth: verify units and basis metadata even if upstream says ready.
        for key,row in validation.items():
            if key in IA_FEATURES and (not row.get('valid') or row.get('unit') != ('kJ/100g' if key=='energy_100g' else 'g/100g') or row.get('basis')!='per_100g'):
                return self._invalid_local(bridge,f'invalid_unit_or_basis:{key}')
        try:
            response=self.session.post(self.base_url+'/predict',json=checked,timeout=self.timeout)
        except requests.Timeout:
            return self._api_error(bridge,'timeout','API IA tidak merespons sebelum timeout.')
        except requests.ConnectionError:
            return self._api_error(bridge,'connection_failed','API IA tidak dapat dihubungi.')
        except requests.RequestException as exc:
            return self._api_error(bridge,'request_failed',str(exc))
        if not 200 <= response.status_code < 300:
            return self._api_error(bridge,'http_error',f'HTTP {response.status_code}',response.status_code)
        try: body=response.json()
        except (ValueError,AttributeError): return self._api_error(bridge,'invalid_response','Response bukan JSON valid.',response.status_code)
        score=body.get('nutrition_score') if isinstance(body,dict) else None
        if isinstance(score,bool) or not isinstance(score,(int,float)) or not math.isfinite(float(score)):
            return self._api_error(bridge,'invalid_response','Field nutrition_score tidak valid.',response.status_code)
        category=body.get('category')
        if not isinstance(category,str) or category not in VALID_CATEGORIES:
            return self._api_error(bridge,'invalid_response','Field category tidak valid atau tidak tersedia.',response.status_code)
        return {'status':'predicted','ocr_result':None,'normalization':dict(bridge),
                'prediction_eligibility':{'ready_for_api':True,'reasons':[]},
                'prediction':{'nutrition_score':float(score),'category':category},'recommendations':None,
                'api':{'request_sent':True,'http_status':response.status_code}}

    @staticmethod
    def _invalid_local(bridge: Mapping[str,Any], reason: str) -> dict[str,Any]:
        return {'status':'data_incomplete','ocr_result':None,'normalization':dict(bridge),
                'prediction_eligibility':{'ready_for_api':False,'reasons':[{'reason':reason}]},
                'prediction':None,'recommendations':None,'api':{'request_sent':False}}
    @staticmethod
    def _api_error(bridge: Mapping[str,Any], code: str, message: str, http_status: int|None=None) -> dict[str,Any]:
        return {'status':'api_error','ocr_result':None,'normalization':dict(bridge),
                'prediction_eligibility':{'ready_for_api':True,'reasons':[]},'prediction':None,
                'recommendations':None,'api':{'request_sent':True,'error':{'code':code,'message':message},'http_status':http_status}}
