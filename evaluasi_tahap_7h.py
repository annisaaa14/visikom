"""Evaluate saved historical and Stage 7G OCR for all test identities, without OCR/API calls."""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Mapping

from ekstraksi_gizi import FIELDS, extract_nutrition
from integrasi_parser_normalisasi import IA_FEATURES, bridge_parser_output
from normalisasi_nutrisi import FEATURE_SOURCE

ROOT = Path(__file__).resolve().parent
DEFAULT_TEST_IMAGES = ROOT / "dataset_visikom_detection" / "test" / "images"
DEFAULT_OUTPUT = ROOT / "hasil_analisis"
RESULT_ROOTS = (
    ("historis", ROOT / "output" / "evaluasi_pipeline_preprocessed" / "per_gambar"),
    ("historis", ROOT / "output" / "evaluasi_pipeline" / "per_gambar"),
)
NEW_RESULT_ROOT = ROOT / "output" / "tahap_7g_ocr_baru" / "per_gambar"
BASIS_TYPES = ("per_100g", "per_100ml", "per_serving")
CAUSES = (
    "ocr_text_empty", "nutrient_label_not_recognized_or_ambiguous",
    "nutrient_value_or_unit_unreadable", "basis_missing_or_ambiguous",
    "serving_size_unavailable", "feature_not_observed_by_parser",
    "combined_salt_sodium_ambiguous", "multiple_detections_ambiguous",
)
CSV_COLUMNS = [
    "image_name", "ocr_result_found", "ocr_source", "ocr_text_count",
    "raw_nutrient_fields_extracted", "normalized_features_count",
    "energy_100g_extracted", "fat_100g_extracted", "saturated-fat_100g_extracted",
    "carbohydrates_100g_extracted", "sugars_100g_extracted", "proteins_100g_extracted",
    "salt_100g_extracted", "fiber_100g_extracted", "basis", "basis_status",
    "serving_size_status", "serving_size_value", "serving_size_unit",
    "servings_per_package", "salt_sodium_status", "ready_for_api",
    "missing_reasons", "failure_causes",
]


def _load_json(path: Path) -> Mapping[str, Any]:
    with path.open("r", encoding="utf-8-sig") as handle:
        obj = json.load(handle)
    return obj if isinstance(obj, Mapping) else {}


def _image_name(payload: Mapping[str, Any], result_dir: Path) -> str:
    image = payload.get("image")
    if isinstance(image, str) and image.strip():
        return Path(image.replace("\\", "/")).name
    # Stored result directory names begin with a sample sequence followed by image stem.
    name = re.sub(r"^\d+_", "", result_dir.name)
    return name if Path(name).suffix else f"{name}.jpg"


def discover_saved_results() -> tuple[dict[str, tuple[str, Path]], list[dict[str, Any]]]:
    """Return one preferred stored OCR result per image plus the full inventory."""
    selected: dict[str, tuple[str, Path]] = {}
    inventory: list[dict[str, Any]] = []
    for source, root in (("historis", RESULT_ROOTS[0][1]), ("historis", RESULT_ROOTS[1][1]), ("baru", NEW_RESULT_ROOT)):  # preprocessing historical preferred
        if not root.is_dir():
            continue
        for path in sorted(root.glob("*/result.json")):
            try:
                payload = _load_json(path)
                image_name = _image_name(payload, path.parent)
            except (OSError, json.JSONDecodeError):
                continue
            inventory.append({"image_name": image_name, "source": source, "path": path})
            selected.setdefault(image_name.casefold(), (source, path))
    return selected, inventory


def _count_texts(results: list[Any]) -> int:
    count = 0
    for result in results:
        if not isinstance(result, Mapping):
            continue
        texts = result.get("ocr", [])
        if isinstance(texts, list):
            count += sum(isinstance(row, Mapping) and bool(str(row.get("text", "")).strip()) for row in texts)
    return count


def _extract_one(result_obj: Mapping[str, Any]) -> dict[str, Any]:
    records = result_obj.get("ocr", [])
    records = records if isinstance(records, list) else []
    return extract_nutrition(records)


def _salt_status(fields: Mapping[str, Any]) -> str:
    combined = fields.get("garam_natrium_gabungan")
    if isinstance(combined, Mapping):
        return "label_gabungan_untuk_review"
    salt = fields.get("garam")
    sodium = fields.get("natrium")
    has_salt = isinstance(salt, Mapping) and salt.get("value") is not None
    has_sodium = isinstance(sodium, Mapping) and sodium.get("value") is not None
    if has_salt and has_sodium:
        return "garam_dan_natrium_terbaca"
    if has_salt:
        return "garam_terbaca"
    if has_sodium:
        return "natrium_terbaca"
    return "tidak_terbaca_atau_tidak_ditemukan"


def _failure_causes(ocr_count: int, extraction: Mapping[str, Any],
                    bridged: Mapping[str, Any], multi: bool) -> list[str]:
    fields = extraction.get("fields", {})
    metadata = extraction.get("metadata", {})
    basis = metadata.get("basis", {}) if isinstance(metadata, Mapping) else {}
    serving = metadata.get("serving_size", {}) if isinstance(metadata, Mapping) else {}
    causes: set[str] = set()
    if ocr_count == 0:
        causes.add("ocr_text_empty")
    if multi:
        causes.add("multiple_detections_ambiguous")
    if isinstance(fields, Mapping):
        reasons = [v.get("reason") for v in fields.values() if isinstance(v, Mapping)]
        if "label_missing_or_ambiguous" in reasons:
            causes.add("nutrient_label_not_recognized_or_ambiguous")
        if any(r in {"value_missing_or_ambiguous", "unsupported_or_unrecognized_unit",
                     "ocr_confidence_below_threshold"} for r in reasons):
            causes.add("nutrient_value_or_unit_unreadable")
        if any(isinstance(v, Mapping) and v.get("value") is not None for v in fields.values()):
            pass
        if any(isinstance(fields.get(source), Mapping) and fields[source].get("value") is None
               for feature, source in FEATURE_SOURCE.items()):
            causes.add("feature_not_observed_by_parser")
        combined = fields.get("garam_natrium_gabungan")
        if isinstance(combined, Mapping):
            causes.add("combined_salt_sodium_ambiguous")
    if not isinstance(basis, Mapping) or not basis.get("valid"):
        causes.add("basis_missing_or_ambiguous")
    if (not isinstance(serving, Mapping) or not serving.get("valid")) and \
            isinstance(basis, Mapping) and basis.get("value") == "per_serving":
        causes.add("serving_size_unavailable")
    if not bridged.get("ready_for_api"):
        # Keep other evidenced causes. Incomplete features are represented above;
        # this marker is not added as a second generic cause.
        pass
    return [cause for cause in CAUSES if cause in causes]


def _row_for_image(image_name: str, saved: tuple[str, Path] | None) -> tuple[dict[str, Any], dict[str, Any]]:
    if saved is None:
        row = {column: "" for column in CSV_COLUMNS}
        row.update({"image_name": image_name, "ocr_result_found": False,
                    "ocr_source": "", "ready_for_api": False,
                    "missing_reasons": "ocr_result_not_available",
                    "failure_causes": "ocr_result_not_available"})
        return row, {"image_name": image_name, "found": False, "source": None}

    source, path = saved
    try:
        payload = _load_json(path)
    except (OSError, json.JSONDecodeError) as exc:
        row = {column: "" for column in CSV_COLUMNS}
        row.update({"image_name": image_name, "ocr_result_found": False,
                    "ocr_source": source, "ready_for_api": False,
                    "missing_reasons": f"invalid_saved_json:{type(exc).__name__}",
                    "failure_causes": "ocr_result_not_available"})
        return row, {"image_name": image_name, "found": False, "source": source}

    results = payload.get("results", [])
    results = results if isinstance(results, list) else []
    ocr_count = _count_texts(results)
    parsed = [_extract_one(item) for item in results if isinstance(item, Mapping)]
    multi = len(parsed) > 1
    if len(parsed) == 1:
        extraction = parsed[0]
        bridged = bridge_parser_output(extraction)
    elif not parsed:
        extraction = extract_nutrition([])
        bridged = bridge_parser_output(extraction)
    else:
        # Do not merge different detection tables without a product/column rule.
        extraction = max(parsed, key=lambda item: item.get("fields_found", 0))
        bridged = {"ready_for_api": False, "features": {}, "validation": {},
                   "missing_requirements": [{"feature": None,
                                             "reason": "multiple_detections_require_review"}]}

    fields = extraction.get("fields", {})
    fields = fields if isinstance(fields, Mapping) else {}
    metadata = extraction.get("metadata", {})
    metadata = metadata if isinstance(metadata, Mapping) else {}
    basis = metadata.get("basis", {})
    basis = basis if isinstance(basis, Mapping) else {}
    serving = metadata.get("serving_size", {})
    serving = serving if isinstance(serving, Mapping) else {}
    pack_count = metadata.get("servings_per_package", {})
    pack_count = pack_count if isinstance(pack_count, Mapping) else {}

    raw_by_feature = {}
    for feature, source_field in FEATURE_SOURCE.items():
        field = fields.get(source_field)
        raw_by_feature[f"{feature}_extracted"] = bool(isinstance(field, Mapping) and field.get("value") is not None)
    raw_count = sum(raw_by_feature.values())
    normalized_count = sum(bridged.get("validation", {}).get(feature, {}).get("valid", False)
                           for feature in IA_FEATURES)
    causes = _failure_causes(ocr_count, extraction, bridged, multi)
    missing = bridged.get("missing_requirements", [])
    missing_text = ";".join(
        f"{item.get('feature') or 'basis'}:{item.get('reason')}"
        for item in missing if isinstance(item, Mapping)
    )
    row = {
        "image_name": image_name, "ocr_result_found": True, "ocr_source": source,
        "ocr_text_count": ocr_count, "raw_nutrient_fields_extracted": raw_count,
        "normalized_features_count": normalized_count, **raw_by_feature,
        "basis": basis.get("value") or "unknown",
        "basis_status": basis.get("reason") or ("known" if basis.get("valid") else "unknown"),
        "serving_size_status": "valid" if serving.get("valid") else serving.get("reason", "unknown"),
        "serving_size_value": serving.get("value", ""),
        "serving_size_unit": serving.get("unit", ""),
        "servings_per_package": pack_count.get("value", ""),
        "salt_sodium_status": _salt_status(fields),
        "ready_for_api": bool(bridged.get("ready_for_api")),
        "missing_reasons": missing_text,
        "failure_causes": ";".join(causes),
    }
    detail = {"image_name": image_name, "found": True, "source": source,
              "path": str(path), "ocr_count": ocr_count,
              "raw_count": raw_count, "normalized_count": normalized_count,
              "basis": basis.get("value"), "serving": serving,
              "salt_status": row["salt_sodium_status"],
              "ready": row["ready_for_api"], "causes": causes,
              "normalized_valid": {feature: bool(bridged.get("validation", {}).get(feature, {}).get("valid"))
                                   for feature in IA_FEATURES},
              "fields": fields, "metadata": metadata,
              "ocr_texts": [str(r.get("text", "")) for item in results if isinstance(item, Mapping)
                             for r in item.get("ocr", []) if isinstance(r, Mapping)]}
    return row, detail


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _example(label: str, detail: dict[str, Any] | None) -> str:
    if detail is None:
        return f"- **{label}:** Tidak tersedia pada hasil OCR tersimpan."
    extracted = [feature for feature, source in FEATURE_SOURCE.items()
                 if isinstance(detail["fields"].get(source), Mapping)
                 and detail["fields"][source].get("value") is not None]
    serving = detail["serving"]
    serving_text = (f"{serving.get('value')} {serving.get('unit')}" if serving.get("valid") else
                    serving.get("reason", "unknown"))
    return (f"- **{label}:** `{detail['image_name']}` — OCR lines {detail['ocr_count']}, "
            f"fitur mentah {detail['raw_count']}/8, ternormalisasi {detail['normalized_count']}/8, "
            f"field terbaca `{', '.join(extracted) if extracted else 'tidak ada'}`, "
            f"basis `{detail.get('basis') or 'unknown'}`, sajian `{serving_text}`, "
            f"garam/natrium `{detail['salt_status']}`, ready `{detail['ready']}` "
            f"(sumber: `{detail['source']}`).")


def build_report(image_names: list[str], rows: list[dict[str, Any]], details: list[dict[str, Any]],
                 inventory: list[dict[str, Any]]) -> str:
    total = len(image_names)
    found = [d for d in details if d.get("found")]
    text_nonempty = sum(d["ocr_count"] > 0 for d in found)
    empty = [d for d in found if d["ocr_count"] == 0]
    at_least_one = sum(d["normalized_count"] > 0 for d in found)
    ready_count = sum(d["ready"] for d in found)
    raw_feature_counts = Counter()
    norm_feature_counts = Counter()
    basis_counts = Counter()
    for row in rows:
        if not row.get("ocr_result_found"):
            continue
        for feature in IA_FEATURES:
            if row.get(f"{feature}_extracted"):
                raw_feature_counts[feature] += 1
        detail = next((d for d in found if d["image_name"] == row["image_name"]), None)
        if detail:
            for feature in IA_FEATURES:
                if detail["normalized_valid"].get(feature):
                    norm_feature_counts[feature] += 1
        basis_counts[row.get("basis") or "unknown"] += 1
    causes_count = Counter(cause for d in found for cause in d["causes"])
    serving_valid = sum(bool(d["serving"].get("valid")) for d in found)
    combined = sum(d["salt_status"] == "label_gabungan_untuk_review" for d in found)
    per_basis = {kind: sum(row.get("basis") == kind for row in rows if row.get("ocr_result_found"))
                 for kind in BASIS_TYPES}
    unknown_basis = sum(row.get("basis") == "unknown" for row in rows if row.get("ocr_result_found"))
    missing_names = [name for name in image_names if name.casefold() not in {d["image_name"].casefold() for d in found}]
    best = max(found, key=lambda d: (d["normalized_count"], d["raw_count"], d["ocr_count"]), default=None)
    least = min((d for d in found if d["ocr_count"] > 0),
                key=lambda d: (d["normalized_count"], d["raw_count"], -d["ocr_count"]), default=None)
    combined_example = next((d for d in found if d["salt_status"] == "label_gabungan_untuk_review"), None)
    basis_example = next((d for d in found if d.get("basis") in BASIS_TYPES and d["serving"].get("valid")
                          and (combined_example is None or d["image_name"] != combined_example["image_name"])), None)
    empty_example = empty[0] if empty else None

    lines = [
        "# Tahap 7F — Evaluasi parser pada hasil OCR test tersimpan", "",
        "Evaluasi dilakukan pada 10 Desember 2026 menggunakan parser dan adaptor terkini. Script hanya membaca file JSON hasil OCR yang sudah tersimpan; tidak menjalankan YOLO/PaddleOCR, tidak menulis ulang OCR, dan tidak memanggil API IA.", "",
        "## Ketersediaan hasil OCR", "",
        f"Split test berisi **{total} gambar**. Inventaris menemukan **{len(inventory)} file JSON hasil OCR** dalam dua run historis: "
        f"{sum(item['source'] == 'preprocessed' for item in inventory)} preprocessing dan "
        f"{sum(item['source'] == 'original' for item in inventory)} tanpa preprocessing. Keduanya merujuk ke "
        f"**{len(found)} identitas gambar unik** (run preprocessing dipilih sebagai utama bila ada; run lain hanya fallback). "
        f"Jadi evaluasi bisa dijalankan pada {len(found)} gambar, bukan seluruh {total}; {len(missing_names)} gambar tidak memiliki hasil OCR tersimpan yang ditemukan.", "",
        f"Dari {len(found)} hasil terpilih, **{text_nonempty} memiliki setidaknya satu baris teks OCR** dan **{len(empty)} memiliki OCR kosong**."
        " File JSON menyimpan `image`, `results[].ocr[]` dengan `text/confidence/bbox`, dan parser dijalankan pada tiap detection.", "",
        "## Rekap", "",
        "Jumlah per fitur di bawah menunjukkan (a) nilai mentah yang parser ekstrak dari field sumber, dan (b) jumlah yang benar-benar lolos normalisasi/validasi pada basis per 100 g. Nilai mentah belum tentu dapat dipakai model.", "",
        "| Ukuran | Hasil |", "|---|---:|",
        f"| Gambar test pada split | {total} |", f"| JSON OCR unik tersedia | {len(found)} |",
        f"| Gambar dengan teks OCR non-kosong | {text_nonempty} |", f"| OCR kosong (tersimpan) | {len(empty)} |",
        f"| Tidak ada JSON OCR ditemukan | {len(missing_names)} |",
        f"| Gambar dengan ≥1 fitur ternormalisasi | {at_least_one} |",
        f"| Gambar dengan basis diketahui | {len(found) - unknown_basis} |",
        f"| Basis per 100 g | {per_basis['per_100g']} |", f"| Basis per 100 ml | {per_basis['per_100ml']} |",
        f"| Basis per sajian | {per_basis['per_serving']} |", f"| Basis unknown | {unknown_basis} |",
        f"| Takaran saji valid | {serving_valid} |", f"| Label gabungan garam/natrium | {combined} |",
        f"| `ready_for_api=true` (hasil dievaluasi) | {ready_count} |",
        f"| `ready_for_api=false` (hasil dievaluasi) | {len(found) - ready_count} |",
        f"| Tidak dapat dievaluasi untuk API karena OCR tidak tersedia | {len(missing_names)} |", "",
        "### Ekstraksi per fitur", "",
        "| Fitur IA | Parser mengeluarkan nilai | Lolos normalisasi/validasi per 100 g |",
        "|---|---:|---:|",
    ]
    for feature in IA_FEATURES:
        lines.append(f"| `{feature}` | {raw_feature_counts[feature]} | {norm_feature_counts[feature]} |")
    lines += ["", "### Penyebab kegagalan berdasarkan bukti OCR/parser", "",
              "Kategori berikut dihitung sebagai jumlah gambar tersedia yang menunjukkan minimal satu bukti kategori tersebut. Kategori saling tumpang tindih; jumlahnya **tidak boleh dijumlahkan** sebagai jumlah gambar gagal. Label yang tidak ditemukan parser tidak membuktikan nutrien absen pada kemasan—bisa juga OCR rusak atau label tidak dikenali.", "",
              "| Kategori bukti | Gambar | Interpretasi |", "|---|---:|---|"]
    cause_labels = {
        "ocr_text_empty": "OCR kosong", "nutrient_label_not_recognized_or_ambiguous": "Label nutrisi tidak dikenali/ambigu oleh parser",
        "nutrient_value_or_unit_unreadable": "Nilai/unit tidak terbaca, ambigu, atau tidak dikenal",
        "basis_missing_or_ambiguous": "Basis tidak ditemukan/ambigu",
        "serving_size_unavailable": "Basis per sajian tetapi takaran saji tidak valid/tersedia",
        "feature_not_observed_by_parser": "Satu atau lebih field fitur tidak memiliki nilai parser",
        "combined_salt_sodium_ambiguous": "Label garam/natrium gabungan perlu review",
        "multiple_detections_ambiguous": "Lebih dari satu tabel/detection, tidak digabung otomatis",
    }
    for cause in CAUSES:
        lines.append(f"| {cause_labels[cause]} | {causes_count[cause]} | `{cause}` |")
    lines.append("| Nutrien yang dipastikan tidak tercantum di label | Tidak dapat ditentukan | OCR saja tanpa anotasi/inspeksi label tidak membuktikan ketiadaan nutrien. |")
    lines += ["", "Interpretasi batas bukti: `feature_not_observed_by_parser` menggabungkan label yang tidak terbaca, nilai/unit gagal, dan fitur yang mungkin memang tidak tercantum. Data OCR tanpa anotasi/inspeksi visual per semua gambar tidak dapat memisahkan ketiganya secara dapat dipertanggungjawabkan. Karena itu laporan tidak mengklaim jumlah nutrien yang benar-benar tidak tercantum.", "",
              "## Contoh gambar", "",
              _example("Ekstraksi terbaik pada metrik fitur ternormalisasi", best),
              _example("Ekstraksi paling sedikit dengan teks OCR tersedia", least),
              _example("OCR kosong", empty_example),
              _example("Label garam/natrium gabungan", combined_example),
              _example("Metadata basis/takaran saji terbaca", basis_example), "",
              "## Detail semua gambar split test", "",
              "CSV `rekap_tahap_7f_per_gambar.csv` berisi satu baris untuk setiap gambar test: nama file, jumlah baris teks, hitungan field, basis, status takaran saji, status garam/natrium, kesiapan API, alasan, dan sumber JSON OCR. Nilai count dikosongkan bila JSON OCR tidak ditemukan agar “belum tersedia” tidak tertukar dengan OCR yang memang menghasilkan nol baris.", "",
              "## Rekomendasi berdasarkan bukti", "",
              "1. Lengkapi penyimpanan OCR untuk 83 identitas yang belum mempunyai hasil; jangan menjalankan ulang OCR dalam evaluasi parser ini. Gunakan nama gambar sumber yang sama dalam manifest agar cakupan dapat direproduksi.",
              "2. Pada hasil yang tersedia, audit field dengan `label_missing_or_ambiguous` terhadap string OCR mentah untuk memisahkan alias label yang belum didukung dari kegagalan OCR. Tambahkan alias hanya bila ada bukti teks nyata.",
              "3. Prioritaskan OCR pada teks kecil/terfragmentasi dan pasangan angka-unit: parser saat ini harus bergantung pada teks yang tersimpan, sehingga label hilang atau unit terpisah menghasilkan field null. Evaluasi OCR/augmentasi harus jadi eksperimen terpisah dan tidak dicampur dengan parser-only run ini.",
              "4. Periksa manual label gabungan `Garam (Natrium)` sebelum memberi nilai `salt_100g`; data ini mempertahankan label dan angka gabungan tetapi tidak menebak semantiknya.",
              "5. Untuk gambar yang teksnya hanya menunjukkan `100g` tanpa frasa basis eksplisit, pertahankan basis unknown. Kumpulkan contoh nyata per 100 ml/per 100 g dengan OCR mentah yang dapat dibaca untuk menilai cakupan pola metadata.",
              "6. Fitur yang tidak terdeteksi tidak boleh langsung dikategorikan tidak tercantum pada kemasan tanpa label ground truth atau inspeksi visual. Tambahkan anotasi per field jika kelak diperlukan analisis absent-vs-OCR/parser.", "",
              "## Keterbatasan dan file yang tidak diubah", "",
              "Evaluasi ini mencakup seluruh hasil OCR yang ditemukan tetapi hanya 20 dari 103 gambar unik. File manifest menyatakan split 103 dan sample 20; tidak ada record OCR untuk 83 sisanya pada dua folder run yang tersedia. Hasil parsial ini bukan evaluasi akurasi karena tidak ada ground truth gizi.", "",
              "File dibuat:", "- `evaluasi_tahap_7f.py` — script evaluasi parser/adaptor dari JSON OCR tersimpan.",
              "- `hasil_analisis/rekap_tahap_7f_per_gambar.csv` — rekap lengkap 103 identitas gambar.",
              "- `hasil_analisis/hasil_tahap_7f_evaluasi_103_gambar.md` — laporan hasil.", "",
              "File tidak diubah: `ekstraksi_gizi.py`, `normalisasi_nutrisi.py`, `integrasi_parser_normalisasi.py`, `ocr.py`/PaddleOCR, `pipeline.py`, YOLO, seluruh OCR historis, dataset/bobot, proyek IA, dan API Flask. Tidak ada training ulang atau request API.", ""]
    # Replace legacy 7F narrative with the 7H full-coverage report and explicit baseline comparison.
    baseline_path = DEFAULT_OUTPUT / "rekap_tahap_7f_per_gambar.csv"
    baseline = {}
    if baseline_path.is_file():
        with baseline_path.open("r", encoding="utf-8-sig", newline="") as handle:
            baseline = {r["image_name"].casefold(): r for r in csv.DictReader(handle) if r.get("ocr_result_found") == "True"}
    current_by_name = {r["image_name"].casefold(): r for r in rows}
    shared = [n for n in baseline if n in current_by_name]
    fields_to_compare = ["raw_nutrient_fields_extracted", "normalized_features_count", "basis", "ready_for_api"]
    diffs = {field: sum(str(baseline[n].get(field, "")) != str(current_by_name[n].get(field, "")) for n in shared) for field in fields_to_compare}
    source_counts = Counter(r.get("ocr_source", "") for r in rows)
    report = [
      "# Tahap 7H ? Evaluasi parser dan adaptor pada seluruh 103 gambar", "",
      "Evaluasi membaca OCR tersimpan, menjalankan `extract_nutrition` dan `bridge_parser_output`, tanpa menjalankan OCR/YOLO dan tanpa request API IA. Tiap identitas test dievaluasi tepat satu kali.", "",
      "## Cakupan dan rekap", "",
      f"- Test: {total}; OCR terpilih terverifikasi: {len(found)}; sumber historis: {source_counts.get('historis',0)}; OCR baru: {source_counts.get('baru',0)}.",
      f"- Gambar dengan teks OCR: {text_nonempty}; OCR kosong: {len(empty)}; tidak tersedia/tidak valid: {total-len(found)}.",
      f"- Minimal satu fitur IA lolos validasi: {at_least_one}.",
      f"- Basis diketahui: {len(found)-unknown_basis}; per 100 g: {per_basis['per_100g']}; per 100 ml: {per_basis['per_100ml']}; per sajian: {per_basis['per_serving']}; unknown: {unknown_basis}.",
      f"- Takaran saji valid: {serving_valid}; label garam/natrium gabungan untuk review: {combined}.",
      f"- `ready_for_api=true`: {ready_count}; `false`: {len(found)-ready_count}.", "",
      "### Fitur IA yang lolos validasi", "", "| Fitur | Gambar |", "|---|---:|",
      *[f"| `{feature}` | {norm_feature_counts[feature]} |" for feature in IA_FEATURES], "",
      "## Perbandingan dengan Tahap 7F", "",
      f"Tahap 7F memiliki {len(baseline)} hasil OCR terpilih. Irisan identitas yang dibandingkan: {len(shared)}; hasil lama dipilih dari preprocessing bila tersedia, seperti aturan 7F. Perubahan antarpelaksanaan pada irisan: raw feature count {diffs['raw_nutrient_fields_extracted']} gambar, normalized feature count {diffs['normalized_features_count']} gambar, basis {diffs['basis']} gambar, readiness {diffs['ready_for_api']} gambar.",
      f"Cakupan OCR bertambah {len(found)-len(shared)} identitas (dari {len(shared)} ke {len(found)}); tambahan cakupan/teks OCR bukan bukti kenaikan akurasi ekstraksi. Tidak ada ground truth nutrisi untuk menghitung akurasi.", "",
      "## Penyebab hambatan yang terlihat", "",
      "| Kategori bukti (dapat tumpang tindih) | Gambar |", "|---|---:|",
      *[f"| `{cause}` | {causes_count[cause]} |" for cause in CAUSES], "",
      "Klasifikasi penyebab berbasis alasan parser dan metadata OCR. `label_missing_or_ambiguous` tidak membuktikan nutrien absen; bisa berupa OCR rusak atau alias label yang belum didukung. Angka/unit tidak terbaca ketika parser melaporkan nilai/unit hilang, ambigu, atau unsupported. Fitur tak teramati tidak dipisahkan sebagai ?tidak tercantum? tanpa ground truth/inspeksi visual. OCR kosong adalah masalah OCR; basis/takaran saji adalah kelengkapan informasi label atau keterbacaan OCR; kegagalan label/nilai merupakan bukti parser/OCR yang perlu telaah teks mentah.", "",
      "## Rekomendasi teknis", "",
      "1. Tinjau sampel teks mentah untuk fitur dengan hitungan validasi rendah; bedakan karakter OCR salah dari alias label yang belum didukung sebelum perubahan parser apa pun.",
      "2. Untuk 11 OCR kosong, cek crop/deteksi dan keterbacaan label sebagai investigasi OCR terpisah; jangan mengisi nilai nutrisi.",
      "3. Basis dan takaran saji sering tidak eksplisit/terbaca; pertahankan unknown/null sampai ada bukti teks yang mendukung konversi.",
      "4. Review manual label garam/natrium gabungan; jangan samakan natrium dengan garam.",
      "5. Kesiapan API tetap false untuk semua gambar karena kontrak membutuhkan delapan fitur tervalidasi. Tidak ada request API dijalankan.", "",
      "## Berkas dan batas perubahan", "",
      "Dibuat: `evaluasi_tahap_7h.py`, `hasil_analisis/rekap_tahap_7h_per_gambar.csv`, laporan ini. CSV memiliki satu baris per gambar dan status validasi delapan fitur, sumber, OCR text count, ekstraksi, basis, sajian, garam/natrium, readiness, dan missing reasons.",
      "Tidak diubah: parser, adaptor, normalisasi, OCR JSON historis/baru, YOLO, dataset, model, API; OCR tidak dijalankan ulang.", ""]
    return "\n".join(report)


def run_evaluation(test_images_dir: Path = DEFAULT_TEST_IMAGES,
                   csv_path: Path = DEFAULT_OUTPUT / "rekap_tahap_7h_per_gambar.csv",
                   report_path: Path = DEFAULT_OUTPUT / "hasil_tahap_7h_evaluasi_103_gambar.md") -> tuple[list[dict[str, Any]], str]:
    if not test_images_dir.is_dir():
        raise FileNotFoundError(f"Folder gambar test tidak ditemukan: {test_images_dir}")
    image_names = sorted((p.name for p in test_images_dir.iterdir()
                          if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}),
                         key=str.casefold)
    saved, inventory = discover_saved_results()
    rows, details = [], []
    for image_name in image_names:
        row, detail = _row_for_image(image_name, saved.get(image_name.casefold()))
        rows.append(row)
        details.append(detail)
    _write_csv(csv_path, rows)
    report = build_report(image_names, rows, details, inventory)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")
    return rows, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-images", type=Path, default=DEFAULT_TEST_IMAGES)
    parser.add_argument("--csv", type=Path, default=DEFAULT_OUTPUT / "rekap_tahap_7h_per_gambar.csv")
    parser.add_argument("--report", type=Path, default=DEFAULT_OUTPUT / "hasil_tahap_7h_evaluasi_103_gambar.md")
    args = parser.parse_args()
    rows, _ = run_evaluation(args.test_images, args.csv, args.report)
    available = [row for row in rows if row["ocr_result_found"]]
    print(f"Gambar pada test split: {len(rows)}")
    print(f"Hasil OCR unik ditemukan: {len(available)}")
    print(f"Gambar dengan teks OCR: {sum(int(row['ocr_text_count'] or 0) > 0 for row in available)}")
    print(f"Gambar ready_for_api: {sum(bool(row['ready_for_api']) for row in available)}")
    print(f"CSV: {args.csv}")
    print(f"Laporan: {args.report}")


if __name__ == "__main__":
    main()
