import io, tempfile, unittest
from pathlib import Path
import sys,types
import numpy as np
cv2stub=types.ModuleType('cv2');cv2stub.IMREAD_COLOR=1
cv2stub.imdecode=lambda a,flag: object() if bytes(a).startswith(b'\x89PNG\r\n\x1a\n') else None
sys.modules.setdefault('cv2',cv2stub)
reqstub=types.ModuleType('requests'); reqstub.Timeout=type('Timeout',(Exception,),{}); reqstub.ConnectionError=type('ConnectionError',(Exception,),{}); reqstub.RequestException=type('RequestException',(Exception,),{}); reqstub.Session=lambda:None
sys.modules.setdefault('requests',reqstub)
from server_visikom import create_app

class IAStub:
 def __init__(self,ready=True):self.ready=ready;self.calls=0
 def predict_from_bridge(self,b):
  self.calls+=1
  if not self.ready:return {'status':'data_incomplete','prediction_eligibility':{'ready_for_api':False,'reasons':b['missing_requirements']},'prediction':None,'api':{'request_sent':False}}
  return {'status':'predicted','prediction_eligibility':{'ready_for_api':True,'reasons':[]},'prediction':{'nutrition_score':2.0,'category':'Rendah'},'api':{'request_sent':True,'http_status':200}}
def image_bytes(): return b'\x89PNG\r\n\x1a\nmock-image-payload'
def nutrition(value=8.5):
 fields={'energi_total':(1250,'kcal'),'lemak_total':(value,'g'),'lemak_jenuh':(2.2,'g'),'karbohidrat_total':(65,'g'),'gula':(12,'g'),'protein':(7,'g'),'garam':(.45,'g'),'serat':(5,'g')}
 parsed={'fields':{k:{'value':v,'unit':u,'confidence':.99,'reason':None} for k,(v,u) in fields.items()},'fields_found':8,'status':'lengkap','metadata':{'basis':{'value':'per_100g','valid':True,'reason':None},'serving_size':{'valid':False,'reason':'serving_size_not_found'},'servings_per_package':{'valid':False}}}
 return parsed
def pipeline_ok(**kwargs):
 return {'image':str(kwargs['image_path']),'detections':[{'label':'tabel_nutrisi','bbox_xyxy':[1,2,30,35]}], 'results':[{'ocr':[{'text':'Energi 1250 kcal','confidence':.99,'bbox':[]}], 'nutrition':nutrition()}]}
class ServerTests(unittest.TestCase):
 def setUp(self):
  self.temp=Path(__file__).resolve().parent/'output'/'_tmp_server_test';self.temp.mkdir(parents=True,exist_ok=True);self.ia=IAStub();self.app=create_app(pipeline_fn=pipeline_ok,ia_client=self.ia,temp_root=self.temp);self.client=self.app.test_client()
 def tearDown(self):
  import shutil;shutil.rmtree(self.temp,ignore_errors=True)
 def test_health(self):self.assertEqual(self.client.get('/health').status_code,200)
 def test_valid_upload(self):
  r=self.client.post('/scan',data={'image':(io.BytesIO(image_bytes()),'food.png')},content_type='multipart/form-data');self.assertEqual(r.status_code,200);d=r.get_json();self.assertEqual(d['prediction']['nutrition_score'],2.0);self.assertEqual(d['prediction']['category'],'Rendah');self.assertTrue(d['ready_for_api']);self.assertEqual(self.ia.calls,1);self.assertEqual(list(self.temp.iterdir()),[])
 def test_missing_file(self):self.assertEqual(self.client.post('/scan',data={}).status_code,400)
 def test_empty_file(self):self.assertEqual(self.client.post('/scan',data={'image':(io.BytesIO(b''),'empty.png')}).status_code,400)
 def test_unsupported_format(self):self.assertEqual(self.client.post('/scan',data={'image':(io.BytesIO(b'abc'),'food.txt')}).status_code,415)
 def test_invalid_image_bytes(self):self.assertEqual(self.client.post('/scan',data={'image':(io.BytesIO(b'abc'),'food.png')}).status_code,400)
 def test_pipeline_failure_cleanup(self):
  app=create_app(pipeline_fn=lambda **kw:(_ for _ in ()).throw(RuntimeError('mock pipeline error')),ia_client=self.ia,temp_root=self.temp);r=app.test_client().post('/scan',data={'image':(io.BytesIO(image_bytes()),'food.png')});self.assertEqual(r.status_code,500);self.assertEqual(list(self.temp.iterdir()),[])
 def test_not_ready_does_not_predict(self):
  ia=IAStub(False)
  def partial_pipeline(**kwargs):
   result=pipeline_ok(**kwargs)
   result['results'][0]['nutrition']['fields']['serat'].update({'value':None,'unit':None,'reason':'value_missing_or_ambiguous'})
   return result
  app=create_app(pipeline_fn=partial_pipeline,ia_client=ia,temp_root=self.temp)
  r=app.test_client().post('/scan',data={'image':(io.BytesIO(image_bytes()),'food.png')} )
  self.assertEqual(r.status_code,200);d=r.get_json();self.assertFalse(d['ready_for_api']);self.assertFalse(d['api']['request_sent']);self.assertIsNone(d['prediction']);self.assertEqual(d['ocr']['records'][0]['text'],'Energi 1250 kcal');self.assertEqual(d['nutrition_extraction'][0]['fields']['lemak_total']['value'],8.5)
 def test_ready_prediction_mock(self):
  r=self.client.post('/scan',data={'image':(io.BytesIO(image_bytes()),'food.png')});self.assertEqual(r.status_code,200);self.assertEqual(r.get_json()['api']['status'],'predicted')
 def test_multiple_tables_keep_each_extraction_without_ambiguous_ai_call(self):
  ia=IAStub()
  def two_tables(**kwargs):
   parsed=nutrition()
   return {'detections':[{'index':0},{'index':1}], 'results':[{'ocr':[],'nutrition':parsed},{'ocr':[],'nutrition':parsed}]}
  app=create_app(pipeline_fn=two_tables,ia_client=ia,temp_root=self.temp)
  r=app.test_client().post('/scan',data={'image':(io.BytesIO(image_bytes()),'food.png')})
  self.assertEqual(r.status_code,200);d=r.get_json()
  self.assertEqual(len(d['nutrition_extraction']),2);self.assertEqual(len(d['normalization_candidates']),2)
  self.assertFalse(d['ready_for_api']);self.assertFalse(d['api']['request_sent']);self.assertEqual(ia.calls,0)
  self.assertEqual(d['normalization']['features']['fat_100g'],8.5)
  self.assertEqual(d['missing_requirements'][-1]['reason'],'multiple_nutrition_tables_require_selection')

if __name__=='__main__':unittest.main(verbosity=2)

