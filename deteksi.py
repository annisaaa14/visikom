"""YOLO11 inference helpers for locating nutrition tables."""
from pathlib import Path
from functools import lru_cache
from threading import Lock
from typing import Any

from ultralytics import YOLO


@lru_cache(maxsize=2)
def _load_model(model_path: str) -> YOLO:
    """Load each configured model once for the lifetime of the server process."""
    return YOLO(model_path)


_PREDICT_LOCK = Lock()


def detect_nutrition_tables(
    image_path: str | Path,
    model_path: str | Path = "models/best.pt",
    confidence: float = 0.25,
) -> list[dict[str, Any]]:
    """Return pixel xyxy boxes and metadata for nutrition-table detections."""
    image_path, model_path = Path(image_path), Path(model_path)
    if not image_path.is_file():
        raise FileNotFoundError(f"Gambar tidak ditemukan: {image_path}")
    if not model_path.is_file():
        raise FileNotFoundError(f"Model tidak ditemukan: {model_path}")

    model = _load_model(str(model_path.resolve()))
    # Ultralytics keeps predictor state on the model instance. Serialize access
    # so simultaneous Flask requests cannot mutate that shared state at once.
    with _PREDICT_LOCK:
        result = model.predict(source=str(image_path), conf=confidence, verbose=False)[0]
    detections = []
    for index, box in enumerate(result.boxes):
        x1, y1, x2, y2 = (int(round(v)) for v in box.xyxy[0].tolist())
        detections.append({
            "index": index,
            "label": model.names[int(box.cls[0])],
            "confidence": float(box.conf[0]),
            "bbox_xyxy": [x1, y1, x2, y2],
        })
    return detections
