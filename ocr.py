"""PaddleOCR adapter returning a stable, version-independent record format."""
from pathlib import Path
from functools import lru_cache
from threading import Lock
from typing import Any


class NutritionOCR:
    def __init__(self, lang: str = "en", enable_mkldnn: bool = False):
        try:
            import paddle
            import paddleocr
        except ImportError as exc:
            raise RuntimeError(
                "PaddleOCR belum terpasang. Ikuti versi Python dan instalasi di README."
            ) from exc

        self._legacy = int(paddle.__version__.split(".")[0]) < 3
        if self._legacy:
            self.engine = paddleocr.PaddleOCR(
                use_angle_cls=True, lang=lang, enable_mkldnn=enable_mkldnn,
                show_log=False,
            )
        else:
            # PaddleOCR 3.x migrated inference configuration to PaddleX.
            self.engine = paddleocr.PaddleOCR(
                lang=lang, use_doc_orientation_classify=False,
                use_doc_unwarping=False, use_textline_orientation=True,
            )

    def read(self, image_path: str | Path) -> list[dict[str, Any]]:
        image_path = Path(image_path)
        if not image_path.is_file():
            raise FileNotFoundError(f"Crop tidak ditemukan: {image_path}")
        records = []
        if self._legacy:
            result = self.engine.ocr(str(image_path), cls=True) or []
            # 2.x result: [ [ [polygon, (text, score)], ... ] ]
            lines = result[0] if result and isinstance(result[0], list) else []
            for line in lines:
                polygon, (text, score) = line
                records.append({"text": str(text), "confidence": float(score),
                                "bbox": [[float(x), float(y)] for x, y in polygon]})
        else:
            for page in self.engine.predict(str(image_path)):
                data = page.json
                if callable(data):
                    data = data()
                if isinstance(data, dict):
                    data = data.get("res", data)
                texts = data.get("rec_texts", [])
                scores = data.get("rec_scores", [])
                boxes = data.get("rec_polys", data.get("dt_polys", []))
                for text, score, polygon in zip(texts, scores, boxes):
                    records.append({"text": str(text), "confidence": float(score),
                                    "bbox": [[float(x), float(y)] for x, y in polygon]})
        return records


@lru_cache(maxsize=1)
def get_default_ocr() -> NutritionOCR:
    """Reuse PaddleOCR's costly model initialization across scan requests."""
    return NutritionOCR()


_OCR_LOCK = Lock()


def read_with_default_ocr(image_path: str | Path) -> list[dict[str, Any]]:
    """Read a crop using the process-wide OCR engine safely."""
    with _OCR_LOCK:
        return get_default_ocr().read(image_path)
