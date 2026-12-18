import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from integrasi_api_ia import NutriScanIAClient
FEATURES=['energy_100g','fat_100g','saturated-fat_100g','carbohydrates_100g','sugars_100g','proteins_100g','salt_100g','fiber_100g']
VALUES=dict(zip(FEATURES,[1250.,8.5,2.2,65.,12.,7.,.45,5.]))
def ready_bridge(values=None,basis='per_100g',unit_ok=True):
 values=values or VALUES
 units={k:('kJ/100g' if k=='energy_100g' else 'g/100g') for k in FEATURES}
 return {'ready_for_api':True,'ia_payload':values,'validation':{k:{'valid':True,'unit':units[k] if unit_ok else 'mg','basis':basis,'reason':None} for k in FEATURES},'missing_requirements':[]}
class Resp:
 status_code=200
 def json(self):return {'nutrition_score':12.5,'category':'Tinggi'}
class Fake:
 def __init__(self,response=None,error=None):self.response=response or Resp();self.error=error;self.calls=[]
 def post(self,*a,**kw):
  self.calls.append((a,kw))
  if self.error:raise self.error
  return self.response
class BadJson(Resp):
 def json(self):raise ValueError('bad json')
class MissingCategory(Resp):
 def json(self):return {'nutrition_score':12.5}
class InvalidCategory(Resp):
 def json(self):return {'nutrition_score':12.5,'category':'Sangat Tinggi'}
class Tests(unittest.TestCase):
 def test_valid_payload_prediction(self):
  f=Fake();r=NutriScanIAClient(session=f).predict_from_bridge(ready_bridge());self.assertEqual(r['status'],'predicted');self.assertEqual(r['prediction']['nutrition_score'],12.5);self.assertEqual(r['prediction']['category'],'Tinggi');self.assertEqual(len(f.calls),1)
 def test_incomplete_no_request(self):
  f=Fake();b=ready_bridge();b['ready_for_api']=False;b['ia_payload']=None;r=NutriScanIAClient(session=f).predict_from_bridge(b);self.assertEqual(r['status'],'data_incomplete');self.assertEqual(f.calls,[])
 def test_negative_no_request(self):
  f=Fake();v=dict(VALUES);v['fat_100g']=-1;r=NutriScanIAClient(session=f).predict_from_bridge(ready_bridge(v));self.assertEqual(r['status'],'data_incomplete');self.assertEqual(f.calls,[])
 def test_bad_unit_or_basis_no_request(self):
  for b in [ready_bridge(basis='per_serving'),ready_bridge(unit_ok=False)]:
   f=Fake();r=NutriScanIAClient(session=f).predict_from_bridge(b);self.assertEqual(r['status'],'data_incomplete');self.assertEqual(f.calls,[])
 def test_api_unavailable(self):
  import requests
  f=Fake(error=requests.ConnectionError());r=NutriScanIAClient(session=f).predict_from_bridge(ready_bridge());self.assertEqual(r['status'],'api_error');self.assertEqual(r['api']['error']['code'],'connection_failed')
 def test_timeout(self):
  import requests
  f=Fake(error=requests.Timeout());r=NutriScanIAClient(session=f).predict_from_bridge(ready_bridge());self.assertEqual(r['api']['error']['code'],'timeout')
 def test_http_error(self):
  class E(Resp):
   status_code=503
  f=Fake(E());r=NutriScanIAClient(session=f).predict_from_bridge(ready_bridge());self.assertEqual(r['api']['error']['code'],'http_error')
 def test_invalid_response(self):
  f=Fake(BadJson());r=NutriScanIAClient(session=f).predict_from_bridge(ready_bridge());self.assertEqual(r['api']['error']['code'],'invalid_response')
 def test_missing_or_invalid_ai_category_is_rejected_without_prediction(self):
  for response in (MissingCategory(),InvalidCategory()):
   with self.subTest(response=response.__class__.__name__):
    r=NutriScanIAClient(session=Fake(response)).predict_from_bridge(ready_bridge())
    self.assertEqual(r['status'],'api_error');self.assertEqual(r['api']['error']['code'],'invalid_response');self.assertIsNone(r['prediction'])
if __name__=='__main__':unittest.main(verbosity=2)
