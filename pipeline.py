"""Run YOLO table detection, crop, OCR, and conservative nutrition matching."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from deteksi import detect_nutrition_tables
from ekstraksi_gizi import FIELDS, extract_nutrition
from ocr import NutritionOCR, read_with_default_ocr


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _rotate_bound(image: np.ndarray, angle: float) -> np.ndarray:
    """Rotate without clipping crop corners."""
    height, width = image.shape[:2]
    center = (width / 2.0, height / 2.0)
    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    cos_a, sin_a = abs(matrix[0, 0]), abs(matrix[0, 1])
    out_w = int(height * sin_a + width * cos_a)
    out_h = int(height * cos_a + width * sin_a)
    matrix[0, 2] += out_w / 2.0 - center[0]
    matrix[1, 2] += out_h / 2.0 - center[1]
    return cv2.warpAffine(image, matrix, (out_w, out_h),
                          flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _orientation_score(image: np.ndarray) -> float:
    """Score horizontal Latin text from the aspect ratio of character components."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY_INV, 31, 11)
    horizontal = cv2.morphologyEx(
        binary, cv2.MORPH_OPEN,
        cv2.getStructuringElement(cv2.MORPH_RECT, (max(12, binary.shape[1] // 12), 1)),
    )
    vertical = cv2.morphologyEx(
        binary, cv2.MORPH_OPEN,
        cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(12, binary.shape[0] // 12))),
    )
    text_pixels = cv2.subtract(cv2.subtract(binary, horizontal), vertical)
    _, _, stats, _ = cv2.connectedComponentsWithStats(text_pixels, 8)
    ratios = []
    for _, _, width, height, area in stats[1:]:
        if 3 <= area <= 200 and 3 <= width <= 40 and 3 <= height <= 40:
            ratios.append(width / max(1.0, float(height)))
    if len(ratios) < 12:
        return 0.0
    # Use the median to reduce noise from isolated digits, borders and logos.
    return float(np.median(ratios))


def _normalize_orientation(crop: np.ndarray) -> tuple[np.ndarray, int]:
    """Choose among right-angle rotations; keep the original on a close tie."""
    # A near-square ROI does not provide enough geometric evidence to infer
    # that its text is sideways. This matters for tilted package labels: the
    # detector crop can be almost square even when its text is already upright.
    # Let PaddleOCR's text-line orientation classifier handle those cases.
    height, width = crop.shape[:2]
    aspect = width / max(1.0, float(height))
    if 0.82 <= aspect <= 1.22:
        return crop, 0
    # In an exact 90° tie, prefer counter-clockwise. Character geometry alone
    # cannot distinguish upright text from the same text upside down (180°).
    candidates = [(angle, crop if angle == 0 else cv2.rotate(
        crop, {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180,
               270: cv2.ROTATE_90_COUNTERCLOCKWISE}[angle]))
        for angle in (0, 270, 180, 90)]
    scored = [(angle, image, _orientation_score(image)) for angle, image in candidates]
    best = max(scored, key=lambda item: item[2])
    baseline = next(item[2] for item in scored if item[0] == 0)
    if best[0] != 0 and best[2] < baseline * 1.12:
        return crop, 0
    return best[1], best[0]


def _estimate_skew(image: np.ndarray) -> float:
    """Estimate small residual skew from long near-horizontal table/text lines."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    min_length = max(30, int(min(image.shape[:2]) * 0.18))
    lines = cv2.HoughLinesP(edges, 1, np.pi / 1800, threshold=35,
                            minLineLength=min_length, maxLineGap=12)
    if lines is None:
        return 0.0
    angles, weights = [], []
    for x1, y1, x2, y2 in lines[:, 0]:
        angle = float(np.degrees(np.arctan2(y2 - y1, x2 - x1)))
        if abs(angle) <= 12:
            angles.append(angle)
            weights.append(float(np.hypot(x2 - x1, y2 - y1)))
    if not angles:
        return 0.0
    return float(np.average(angles, weights=weights))


def preprocess_crop(crop: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    """Normalize right-angle orientation, deskew, enlarge and gently enhance contrast."""
    processed, rotation = _normalize_orientation(crop)
    skew = _estimate_skew(processed)
    if 0.6 <= abs(skew) <= 12.0:
        # Hough angle uses image coordinates (positive slopes descend right),
        # so the same positive angle rotates those lines back toward horizontal.
        processed = _rotate_bound(processed, skew)
    else:
        skew = 0.0

    # Upscale only. Small crops get enough pixels for text detection; large crops
    # remain at native resolution so preprocessing never discards detail.
    target_height = 700
    scale = min(3.0, max(1.0, target_height / max(1, processed.shape[0])))
    if scale > 1.0:
        processed = cv2.resize(processed, None, fx=scale, fy=scale,
                               interpolation=cv2.INTER_CUBIC)

    # Mild local contrast enhancement on luminance; preserve color and avoid
    # aggressive thresholding that could erase thin printed strokes.
    lab = cv2.cvtColor(processed, cv2.COLOR_BGR2LAB)
    luminance, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=1.6, tileGridSize=(8, 8))
    luminance = clahe.apply(luminance)
    processed = cv2.cvtColor(cv2.merge((luminance, a_channel, b_channel)),
                             cv2.COLOR_LAB2BGR)
    return processed, {
        "rotation_degrees_clockwise": rotation,
        "deskew_degrees_applied": round(skew, 3),
        "upscale_factor": round(scale, 3),
        "original_size": [int(crop.shape[1]), int(crop.shape[0])],
        "preprocessed_size": [int(processed.shape[1]), int(processed.shape[0])],
        "perspective_correction": "not_applied_no_confident_table_quad",
    }


def _ocr_reference_crop(crop: np.ndarray, metadata: dict[str, Any]) -> np.ndarray:
    """Upscale in the chosen orientation without resampling through deskew."""
    orientation, _ = _normalize_orientation(crop)
    scale = min(3.0, max(1.0, 700 / max(1, orientation.shape[0])))
    if scale > 1.0:
        orientation = cv2.resize(orientation, None, fx=scale, fy=scale,
                                 interpolation=cv2.INTER_CUBIC)
    return orientation


def _deskew_record_geometry(records: list[dict[str, Any]], angle: float,
                            source_shape: tuple[int, ...]) -> None:
    """Map OCR boxes from the sharper unrotated image into deskew coordinates."""
    if abs(angle) < 0.01:
        return
    height, width = source_shape[:2]
    center = (width / 2.0, height / 2.0)
    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    cos_a, sin_a = abs(matrix[0, 0]), abs(matrix[0, 1])
    out_w = int(height * sin_a + width * cos_a)
    out_h = int(height * cos_a + width * sin_a)
    matrix[0, 2] += out_w / 2.0 - center[0]
    matrix[1, 2] += out_h / 2.0 - center[1]
    for record in records:
        box = record.get("bbox", [])
        if box and isinstance(box[0], (list, tuple)):
            points = np.asarray(box, dtype=np.float32)
            record["bbox"] = cv2.transform(points[None, :, :], matrix)[0].tolist()
        elif len(box) == 4:
            x1, y1, x2, y2 = map(float, box)
            points = np.asarray([[[x1, y1], [x2, y1], [x2, y2], [x1, y2]]], dtype=np.float32)
            record["bbox"] = cv2.transform(points, matrix)[0].tolist()


def run_pipeline(image_path: str | Path, model_path: str | Path = "models/best.pt",
                 output_dir: str | Path = "output", confidence: float = 0.25,
                 ocr_engine: NutritionOCR | None = None) -> dict[str, Any]:
    image_path, output_dir = Path(image_path), Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"Gambar tidak dapat dibaca: {image_path}")

    detections = detect_nutrition_tables(image_path, model_path, confidence)
    if not detections:
        payload = {"image": str(image_path), "detections": [], "results": [],
                   "evaluation": {"fields_found": 0, "fields_total": len(FIELDS),
                                  "status": "belum_terbaca"}}
        (output_dir / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        _write_csv(output_dir / "nutrition.csv", [], ["image", "detection_index", "field", "value", "unit", "confidence", "status"])
        return payload

    engine = ocr_engine
    results = []
    ocr_rows, nutrition_rows = [], []
    for detection in detections:
        x1, y1, x2, y2 = detection["bbox_xyxy"]
        crop = image[max(0, y1):min(image.shape[0], y2), max(0, x1):min(image.shape[1], x2)]
        if crop.size == 0:
            continue
        crop_path = output_dir / f"crop_{detection['index']:02d}.jpg"
        if not cv2.imwrite(str(crop_path), crop):
            raise IOError(f"Gagal menyimpan crop: {crop_path}")
        preprocessed, preprocessing = preprocess_crop(crop)
        preprocessed_path = output_dir / f"crop_{detection['index']:02d}_preprocessed.jpg"
        if not cv2.imwrite(str(preprocessed_path), preprocessed):
            raise IOError(f"Gagal menyimpan crop preprocessing: {preprocessed_path}")
        # Deskew improves the visual comparison image but can blur small print.
        # Recognize text on the sharp, correctly oriented upscale and transform
        # only its OCR coordinates into the deskewed frame used by the parser.
        ocr_reference = _ocr_reference_crop(crop, preprocessing)
        ocr_reference_path = output_dir / f"crop_{detection['index']:02d}_ocr_input.jpg"
        if not cv2.imwrite(str(ocr_reference_path), ocr_reference):
            raise IOError(f"Gagal menyimpan crop OCR: {ocr_reference_path}")
        if engine is None:
            records = read_with_default_ocr(ocr_reference_path)
        else:
            records = engine.read(ocr_reference_path)
        _deskew_record_geometry(records, preprocessing["deskew_degrees_applied"],
                                ocr_reference.shape)
        extraction = extract_nutrition(records)
        for index, record in enumerate(records):
            ocr_rows.append({"image": image_path.name, "detection_index": detection["index"],
                             "text_index": index, "text": record["text"],
                             "confidence": record["confidence"],
                             "bbox": json.dumps(record["bbox"], ensure_ascii=False)})
        for field, value in extraction["fields"].items():
            nutrition_rows.append({"image": image_path.name, "detection_index": detection["index"],
                                   "field": field, "value": value["value"], "unit": value["unit"],
                                   "confidence": value["confidence"], "status": extraction["status"]})
        results.append({"detection": detection, "crop_path": str(crop_path),
                        "preprocessed_crop_path": str(preprocessed_path),
                        "ocr_input_path": str(ocr_reference_path),
                        "ocr_coordinates_transformed_to_deskewed_frame": True,
                        "preprocessing": preprocessing,
                        "ocr": records, "nutrition": extraction})

    total_found = sum(r["nutrition"]["fields_found"] for r in results)
    total_slots = len(results) * len(FIELDS)
    evaluation_status = ("lengkap" if total_slots and total_found == total_slots else
                         "sebagian" if total_found else "belum_terbaca")
    payload = {"image": str(image_path), "detections": detections, "results": results,
               "evaluation": {"fields_found": total_found, "fields_total": total_slots,
                              "per_detection": [r["nutrition"]["fields_found"] for r in results],
                              "status": evaluation_status}}
    (output_dir / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_csv(output_dir / "ocr.csv", ocr_rows,
               ["image", "detection_index", "text_index", "text", "confidence", "bbox"])
    _write_csv(output_dir / "nutrition.csv", nutrition_rows,
               ["image", "detection_index", "field", "value", "unit", "confidence", "status"])
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="test_input/gambar 1.jpeg")
    parser.add_argument("--model", default="models/best.pt")
    parser.add_argument("--output", default="output")
    parser.add_argument("--confidence", type=float, default=0.25)
    args = parser.parse_args()
    result = run_pipeline(args.image, args.model, args.output, args.confidence)
    print(f"Deteksi tabel: {len(result['detections'])}")
    print(f"Field terbaca: {result['evaluation']['fields_found']}/{result['evaluation']['fields_total']}")
    print(f"Status: {result['evaluation']['status']}")
    print(f"Output: {Path(args.output).resolve()}")


if __name__ == "__main__":
    main()
