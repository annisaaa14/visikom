"""Single FastAPI entry point for NutriScan (run with Uvicorn)."""
from __future__ import annotations

import tempfile
import uuid
from pathlib import Path
import os

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from integrasi_parser_normalisasi import IA_FEATURES, bridge_parser_output

ROOT = Path(__file__).resolve().parent
ALLOWED = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
MAX_UPLOAD = 10 * 1024 * 1024
IA_MODEL_PATH = Path(os.getenv("NUTRISCAN_IA_MODEL", str(ROOT.parent / "dataset_ia" / "models" / "decision_tree_model.pkl")))
app = FastAPI(title="NutriScan API", version="1.0.0")


def load_ia_model():
    """Load the already-trained IA artifact and verify its eight-feature contract."""
    if not IA_MODEL_PATH.is_file():
        return None
    import joblib
    model = joblib.load(IA_MODEL_PATH)
    features = list(getattr(model, "feature_names_in_", IA_FEATURES))
    if features != list(IA_FEATURES):
        raise RuntimeError(f"Urutan fitur model IA tidak cocok: {features}")
    return model


@app.get("/health")
def health():
    try:
        load_ia_model()
        ia_ready = True
        ia_error = None
    except Exception as exc:
        ia_ready = False
        ia_error = str(exc)
    return {"status": "ok", "service": "nutriscan-api", "yolo_model_available": (ROOT / "models/best.pt").is_file(),
            "ia_model_available": ia_ready, "ia_model_path": str(IA_MODEL_PATH) if IA_MODEL_PATH.is_file() else None,
            "ia_model_error": ia_error}


@app.post("/scan")
async def scan(image: UploadFile = File(...)):
    suffix = Path(image.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(415, detail={"code": "unsupported_format", "message": "Format gambar tidak didukung."})
    data = await image.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, detail={"code": "file_too_large", "message": "Ukuran maksimum 10 MB."})
    decoded = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if decoded is None:
        raise HTTPException(400, detail={"code": "invalid_image", "message": "File bukan gambar yang dapat dibaca."})

    work = Path(tempfile.gettempdir()) / "nutriscan_api"
    work.mkdir(parents=True, exist_ok=True)
    image_path = work / f"{uuid.uuid4().hex}{suffix}"
    output_dir = work / f"{image_path.stem}_pipeline"
    try:
        image_path.write_bytes(data)
        from pipeline import run_pipeline
        pipeline = run_pipeline(image_path=image_path, model_path=ROOT / "models/best.pt", output_dir=output_dir)
        bridge = bridge_parser_output(pipeline)
        prediction = None
        model = load_ia_model()
        if bridge["ready_for_api"] and model is not None:
            import pandas as pd
            model_input = pd.DataFrame([[bridge["ia_payload"][f] for f in IA_FEATURES]], columns=IA_FEATURES)
            prediction = {"nutrition_score": float(model.predict(model_input)[0])}
        status = "predicted" if prediction is not None else ("data_incomplete" if not bridge["ready_for_api"] else "model_unavailable")
        return {"status": status, "detections": pipeline.get("detections", []), "ocr_result": pipeline.get("results", []),
                "nutrition": bridge["features"], "feature_order": list(IA_FEATURES), "validation": bridge["validation"],
                "ready_for_api": bridge["ready_for_api"], "missing_requirements": bridge["missing_requirements"], "prediction": prediction}
    except Exception as exc:
        app.logger.exception("Scan pipeline failed")
        return JSONResponse(status_code=500, content={"status": "processing_error", "error": {"code": "scan_failed", "message": str(exc)}})
    finally:
        image_path.unlink(missing_ok=True)

