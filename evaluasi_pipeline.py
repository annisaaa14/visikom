"""Run the complete NutriScan pipeline on a deterministic sample from test only.

Example (Windows):
    .venv\Scripts\python.exe evaluasi_pipeline.py --limit 20
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import yaml

from ocr import NutritionOCR
from pipeline import run_pipeline


ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "dataset_visikom_detection" / "data.yaml"
DEFAULT_MODEL = ROOT / "models" / "best.pt"
DEFAULT_OUTPUT = ROOT / "output" / "evaluasi_pipeline"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
SUMMARY_COLUMNS = [
    "image_name", "detected_tables", "nutrition_fields_filled",
    "extraction_status", "result_directory",
]
OCR_COLUMNS = [
    "image_name", "detection_index", "text_index", "text", "confidence", "bbox",
]


def _dataset_paths(data_yaml: Path) -> list[Path]:
    """Resolve only the configured test image path(s), never train/val paths."""
    if not data_yaml.is_file():
        raise FileNotFoundError(f"Konfigurasi dataset tidak ditemukan: {data_yaml}")
    config = yaml.safe_load(data_yaml.read_text(encoding="utf-8")) or {}
    if not config.get("test"):
        raise ValueError(f"Konfigurasi tidak memiliki split 'test': {data_yaml}")

    dataset_root = Path(config.get("path") or data_yaml.parent)
    if not dataset_root.is_absolute():
        dataset_root = (data_yaml.parent / dataset_root).resolve()
    test_entries = config["test"] if isinstance(config["test"], list) else [config["test"]]

    image_paths: set[Path] = set()
    for entry in test_entries:
        path = Path(entry)
        if not path.is_absolute():
            path = dataset_root / path
        path = path.resolve()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
            image_paths.add(path)
        elif path.is_dir():
            image_paths.update(
                item.resolve() for item in path.iterdir()
                if item.is_file() and item.suffix.lower() in IMAGE_SUFFIXES
            )
        else:
            raise FileNotFoundError(f"Path split test tidak ditemukan: {path}")
    return sorted(image_paths, key=lambda path: (path.name.casefold(), str(path).casefold()))


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def evaluate_test_sample(
    data_yaml: str | Path = DEFAULT_DATA,
    model_path: str | Path = DEFAULT_MODEL,
    output_dir: str | Path = DEFAULT_OUTPUT,
    limit: int = 20,
    confidence: float = 0.25,
) -> dict[str, Any]:
    """Evaluate up to 20 sorted test images and save per-image and aggregate files."""
    if not 1 <= limit <= 20:
        raise ValueError("--limit harus berada pada rentang 1 sampai 20.")
    data_yaml, model_path = Path(data_yaml).resolve(), Path(model_path).resolve()
    output_dir = Path(output_dir).resolve()
    if not model_path.is_file():
        raise FileNotFoundError(f"Bobot YOLO tidak ditemukan: {model_path}")

    test_images = _dataset_paths(data_yaml)
    if not test_images:
        raise ValueError(f"Tidak ada gambar pada split test: {data_yaml}")
    sample = test_images[:limit]
    per_image_root = output_dir / "per_gambar"
    per_image_root.mkdir(parents=True, exist_ok=True)

    # Load PaddleOCR once and reuse it for every crop in the sample.
    ocr_engine = NutritionOCR()
    summary_rows: list[dict[str, Any]] = []
    raw_ocr_rows: list[dict[str, Any]] = []

    for sample_index, image_path in enumerate(sample, start=1):
        result_name = f"{sample_index:02d}_{image_path.stem}"
        image_output = per_image_root / result_name
        result = run_pipeline(
            image_path=image_path,
            model_path=model_path,
            output_dir=image_output,
            confidence=confidence,
            ocr_engine=ocr_engine,
        )
        evaluation = result.get("evaluation", {})
        summary_rows.append({
            "image_name": image_path.name,
            "detected_tables": len(result.get("detections", [])),
            "nutrition_fields_filled": int(evaluation.get("fields_found", 0)),
            "extraction_status": evaluation.get("status", "belum_terbaca"),
            "result_directory": str(image_output.relative_to(output_dir)),
        })

        # Keep the pipeline's per-image OCR CSV and also create a combined raw
        # OCR file to make inspection across the sample easier.
        image_ocr_path = image_output / "ocr.csv"
        if image_ocr_path.is_file():
            with image_ocr_path.open("r", newline="", encoding="utf-8-sig") as handle:
                for row in csv.DictReader(handle):
                    raw_ocr_rows.append({
                        "image_name": image_path.name,
                        "detection_index": row.get("detection_index", ""),
                        "text_index": row.get("text_index", ""),
                        "text": row.get("text", ""),
                        "confidence": row.get("confidence", ""),
                        "bbox": row.get("bbox", ""),
                    })
        print(
            f"[{sample_index}/{len(sample)}] {image_path.name}: "
            f"tabel={len(result.get('detections', []))}, "
            f"field={evaluation.get('fields_found', 0)}, "
            f"status={evaluation.get('status', 'belum_terbaca')}"
        )

    _write_csv(output_dir / "rekap_pipeline.csv", summary_rows, SUMMARY_COLUMNS)
    _write_csv(output_dir / "ocr_mentah.csv", raw_ocr_rows, OCR_COLUMNS)
    manifest = {
        "dataset_yaml": str(data_yaml),
        "test_split_images": len(test_images),
        "sampled_images": len(sample),
        "sample_limit": limit,
        "model": str(model_path),
        "confidence_threshold": confidence,
        "note": "Jumlah field terisi bukan ukuran akurasi; evaluasi akurasi memerlukan ground truth gizi.",
        "summary_csv": str(output_dir / "rekap_pipeline.csv"),
        "raw_ocr_csv": str(output_dir / "ocr_mentah.csv"),
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Rekap: {output_dir / 'rekap_pipeline.csv'}")
    print(f"OCR mentah: {output_dir / 'ocr_mentah.csv'}")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA,
                        help="Path data.yaml (default: dataset_visikom_detection/data.yaml)")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL,
                        help="Path bobot YOLO (default: models/best.pt)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help="Folder keluaran (default: output/evaluasi_pipeline)")
    parser.add_argument("--limit", type=int, default=20,
                        help="Jumlah gambar awal dari test, maksimal 20 (default: 20)")
    parser.add_argument("--confidence", type=float, default=0.25,
                        help="Ambang confidence YOLO (default: 0.25)")
    args = parser.parse_args()
    evaluate_test_sample(args.data, args.model, args.output, args.limit, args.confidence)


if __name__ == "__main__":
    main()
