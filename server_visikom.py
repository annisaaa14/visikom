"""HTTP server for Flutter image scans; pipeline remains implemented in pipeline.py."""
from __future__ import annotations
import os, tempfile, uuid, time
from pathlib import Path
from typing import Any, Callable
from flask import Flask, jsonify, request
from werkzeug.utils import secure_filename
from integrasi_parser_normalisasi import bridge_parser_output
from integrasi_api_ia import NutriScanIAClient

ALLOWED_EXTENSIONS={'.jpg','.jpeg','.png','.bmp','.tif','.tiff','.webp'}
MAX_UPLOAD_BYTES=10*1024*1024
ROOT=Path(__file__).resolve().parent

def create_app(*, pipeline_fn: Callable[...,dict[str,Any]]|None=None, ia_client: Any=None, temp_root: str|Path|None=None) -> Flask:
    app=Flask(__name__)
    app.config['MAX_CONTENT_LENGTH']=MAX_UPLOAD_BYTES
    app.config['UPLOAD_TEMP_ROOT']=Path(temp_root) if temp_root else None
    if pipeline_fn is None:
        def runner(**kwargs):
            from pipeline import run_pipeline
            return run_pipeline(**kwargs)
    else:
        runner=pipeline_fn
    client=ia_client or NutriScanIAClient()

    @app.errorhandler(413)
    def too_large(_): return jsonify({'status':'upload_error','error':{'code':'file_too_large','message':'Ukuran file maksimum 10 MB.'}}),413

    @app.get('/health')
    def health(): return jsonify({'status':'ok','service':'visikom-backend'}),200

    @app.post('/scan')
    def scan():
        scan_started=time.perf_counter()
        if 'image' not in request.files:
            return jsonify({'status':'upload_error','error':{'code':'image_required','message':'Field multipart bernama image wajib diisi.'}}),400
        uploaded=request.files['image']; filename=secure_filename(uploaded.filename or '')
        if not filename:
            return jsonify({'status':'upload_error','error':{'code':'filename_required','message':'Nama file gambar wajib tersedia.'}}),400
        if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
            return jsonify({'status':'upload_error','error':{'code':'unsupported_format','message':'Format gambar tidak didukung.'}}),415
        data=uploaded.read()
        if not data:
            return jsonify({'status':'upload_error','error':{'code':'empty_file','message':'File gambar kosong.'}}),400
        # Ensure actual image bytes decode; extension alone is not trusted.
        import cv2, numpy as np
        if cv2.imdecode(np.frombuffer(data,dtype=np.uint8),cv2.IMREAD_COLOR) is None:
            return jsonify({'status':'upload_error','error':{'code':'invalid_image','message':'Isi file bukan gambar yang dapat dibaca.'}}),400
        base=app.config['UPLOAD_TEMP_ROOT'] or Path(tempfile.gettempdir())/'nutriscan_visikom_uploads'
        base.mkdir(parents=True,exist_ok=True)
        scan_id=uuid.uuid4().hex
        suffix=Path(filename).suffix.lower()
        image_path=base/f'{scan_id}{suffix}'; output_dir=base/f'{scan_id}_pipeline'
        try:
            image_path.write_bytes(data)
            pipeline_started=time.perf_counter()
            try:
                pipeline=runner(image_path=image_path,output_dir=output_dir)
            except Exception as exc:
                app.logger.exception('Pipeline gambar gagal')
                return jsonify({'status':'processing_error','error':{'code':'pipeline_failed','message':str(exc)},'scan_id':scan_id}),500
            pipeline_ms=round((time.perf_counter()-pipeline_started)*1000,2)
            results=pipeline.get('results',[]) if isinstance(pipeline,dict) else []
            detections=pipeline.get('detections',[]) if isinstance(pipeline,dict) else []
            ocr=[record for result in results if isinstance(result,dict) for record in result.get('ocr',[]) if isinstance(record,dict)]
            nutrition=[result.get('nutrition',{}) for result in results if isinstance(result,dict)]
            # Normalize each detection independently so a second table never
            # erases the partial values found in the first (or vice versa).
            normalization_candidates=[bridge_parser_output(item) for item in nutrition]
            bridge=normalization_candidates[0] if normalization_candidates else bridge_parser_output({})
            ambiguous_tables=len(normalization_candidates)>1
            normalization_started=time.perf_counter()
            try:
                if ambiguous_tables:
                    bridge=dict(bridge)
                    bridge['ready_for_api']=False
                    bridge['ia_payload']=None
                    bridge['missing_requirements']=list(bridge.get('missing_requirements',[]))+[
                        {'feature':None,'reason':'multiple_nutrition_tables_require_selection'}]
                    ia={'status':'data_incomplete','prediction_eligibility':{
                        'ready_for_api':False,'reasons':[{'reason':'multiple_nutrition_tables_require_selection'}]},
                        'prediction':None,'api':{'request_sent':False}}
                elif normalization_candidates:
                    ia=client.predict_from_bridge(bridge)
                else:
                    ia=client.predict_from_bridge(bridge)
            except Exception as exc:
                app.logger.exception('Normalisasi/integrasi IA gagal')
                return jsonify({'status':'processing_error','scan_id':scan_id,
                  'image_processing':{'status':'completed'},'detections':detections,'ocr':ocr,'nutrition_extraction':nutrition,
                  'normalization':None,'prediction_eligibility':{'ready_for_api':False,'reasons':[{'reason':'normalization_or_integration_error'}]},
                  'ready_for_api':False,'missing_requirements':[{'reason':'normalization_or_integration_error'}],
                  'prediction':None,'api':{'status':'error','message':str(exc)}}),500
            integration_ms=round((time.perf_counter()-normalization_started)*1000,2)
            return jsonify({'status':'completed','scan_id':scan_id,
                'image_processing':{'status':'completed','filename':filename},
                'detection':{'count':len(detections),'items':detections},'ocr':{'text_count':len(ocr),'records':ocr},
                'nutrition_extraction':nutrition,'normalization':bridge,
                'normalization_candidates':normalization_candidates,
                'ready_for_api':bool(bridge.get('ready_for_api')),
                'missing_requirements':bridge.get('missing_requirements',[]),
                'prediction_eligibility':ia.get('prediction_eligibility'),
                'prediction':ia.get('prediction'),
                'api':{'status':ia.get('status'),'request_sent':ia.get('api',{}).get('request_sent',False),
                       'http_status':ia.get('api',{}).get('http_status'),'error':ia.get('api',{}).get('error')},
                'recommendations':None,
                'timing_ms':{'pipeline':pipeline_ms,'normalization_and_ai':integration_ms,
                             'total':round((time.perf_counter()-scan_started)*1000,2)}}),200
        finally:
            try:
                if image_path.exists(): image_path.unlink()
                if output_dir.exists():
                    import shutil; shutil.rmtree(output_dir)
                if base.exists() and base.name=='nutriscan_visikom_uploads' and not any(base.iterdir()): base.rmdir()
            except OSError: app.logger.exception('Gagal menghapus file sementara scan %s',scan_id)

    return app

app=create_app()
if __name__=='__main__':
    host=os.getenv('VISIKOM_HOST','172.20.10.3'); port=int(os.getenv('VISIKOM_PORT','5001'))
    app.run(host=host,port=port,debug=False)
