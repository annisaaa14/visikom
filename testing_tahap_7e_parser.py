"""Automatic regression tests for Stage 7E parser and IA bridge changes."""
import json
import unittest
from pathlib import Path

from ekstraksi_gizi import extract_nutrition
from integrasi_parser_normalisasi import IA_FEATURES, bridge_parser_output

ROOT = Path(__file__).resolve().parent
SAVED = ROOT / "output" / "result.json"
SAVED_SERVING = ROOT / "output" / "evaluasi_pipeline_preprocessed" / "per_gambar" / (
    "17_IMG_20250507_200717_jpg.rf.8b77b8362d977ba7549bb752f4971503") / "result.json"


def rec(text, y, x=0, width=None, confidence=0.99):
    width = width if width is not None else max(22, len(text) * 8)
    return {"text": text, "confidence": confidence,
            "bbox": [[x, y], [x + width, y], [x + width, y + 12], [x, y + 12]]}


def full_ocr(basis, serving="Takaran Saji 50g", salt_label="Garam", salt_value="500mg",
             energy_value="100kcal"):
    records = [rec(basis, 0), rec(serving, 20), rec("5 Sajian per Kemasan", 40)]
    if "100" not in basis.lower():
        records.append(rec("Jumlah per Sajian", 60))
    rows = [
        ("Energi Total", energy_value), ("Lemak Total", "10g"),
        ("Lemak Jenuh", "2g"), ("Protein", "4g"),
        ("Karbohidrat Total", "20g"), ("Gula", "5g"),
        (salt_label, salt_value), ("Serat", "3g"),
    ]
    for i, (label, value) in enumerate(rows):
        y = 100 + i * 30
        records.extend([rec(label, y), rec(value, y, x=220)])
    return records


def load_ocr(path):
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    return payload, payload["results"][0]["ocr"], payload["results"][0]["nutrition"]


class Stage7EParserTests(unittest.TestCase):
    def test_real_saved_output_extracts_basis_serving_and_count(self):
        _, ocr, old = load_ocr(SAVED)
        parsed = extract_nutrition(ocr)
        self.assertEqual(parsed["metadata"]["basis"]["value"], "per_serving")
        self.assertEqual(parsed["metadata"]["serving_size"]["value"], 10.0)
        self.assertEqual(parsed["metadata"]["serving_size"]["unit"], "g")
        self.assertEqual(parsed["metadata"]["servings_per_package"]["value"], 4.0)
        self.assertNotIn("metadata", old)

    def test_real_saved_combined_salt_sodium_value_retained_for_review(self):
        _, ocr, old = load_ocr(SAVED)
        parsed = extract_nutrition(ocr)
        combined = parsed["fields"]["garam_natrium_gabungan"]
        self.assertEqual(combined["label_text"], "Garam (Natrium)/Salt (Sodium)")
        self.assertEqual(combined["value"], 0.0)
        self.assertEqual(combined["unit"], "mg")
        self.assertIsNone(parsed["fields"]["natrium"]["value"])
        self.assertIsNone(parsed["fields"]["garam"]["value"])
        self.assertIsNotNone(old["fields"]["natrium"]["value"])
        bridged = bridge_parser_output(parsed)
        self.assertFalse(bridged["ready_for_api"])
        self.assertIsNone(bridged["features"]["salt_100g"])
        self.assertTrue(bridged["missing_requirements"])

    def test_real_saved_test_sample_serving_ocr(self):
        _, ocr, _ = load_ocr(SAVED_SERVING)
        parsed = extract_nutrition(ocr)
        self.assertEqual(parsed["metadata"]["basis"]["value"], "per_serving")
        self.assertEqual(parsed["metadata"]["serving_size"]["value"], 30.0)
        self.assertEqual(parsed["metadata"]["servings_per_package"]["value"], 5.0)
        self.assertEqual(parsed["fields"]["natrium"]["value"], 70.0)
        self.assertEqual(parsed["fields"]["natrium"]["label_text"], "Garam (Natrium)")

    def test_serving_size_ocr_spacing_and_confusable_glyph_variants(self):
        for text in ("TakaranSajl 30g", "Takaran Saji 30g", "Takaran  Saji: 30 g",
                     "Serving Size 30g", "Tekaran Saji 30g"):
            with self.subTest(text=text):
                parsed = extract_nutrition([rec(text, 0)])
                serving = parsed["metadata"]["serving_size"]
                self.assertTrue(serving["valid"], serving)
                self.assertEqual(serving["value"], 30.0)
                self.assertEqual(serving["unit"], "g")

    def test_serving_size_does_not_take_unrelated_mass(self):
        parsed = extract_nutrition([rec("Takaran Saji", 0), rec("30g", 40)])
        self.assertFalse(parsed["metadata"]["serving_size"]["valid"])
        self.assertIsNone(parsed["metadata"]["serving_size"]["value"])

    def test_final_scan_ocr_recovers_energy_fiber_and_sodium_safely(self):
        response_path = ROOT / "output" / "final_integration_test" / "response.json"
        response = json.loads(response_path.read_text(encoding="utf-8"))
        ocr = response["body"]["ocr_result"][0]["ocr"]
        parsed = extract_nutrition(ocr)
        self.assertEqual(parsed["metadata"]["serving_size"]["value"], 30.0)
        self.assertEqual(parsed["fields"]["energi_total"]["value"], 130.0)
        self.assertEqual(parsed["fields"]["energi_total"]["unit"], "kkal")
        self.assertEqual(parsed["fields"]["serat"]["value"], 3.0)
        self.assertEqual(parsed["fields"]["serat"]["ocr_correction"],
                         "trailing_9_interpreted_as_g_by_fiber_row_context")
        self.assertEqual(parsed["fields"]["natrium"]["value"], 70.0)
        self.assertEqual(parsed["fields"]["natrium"]["unit"], "mg")
        bridged = bridge_parser_output(parsed)
        self.assertAlmostEqual(bridged["features"]["energy_100g"], 1813.0666666666666)
        self.assertAlmostEqual(bridged["features"]["fiber_100g"], 10.0)
        self.assertAlmostEqual(bridged["features"]["salt_100g"], 0.5833333333333334)

    def test_real_saved_blurry_sample_metadata_if_recognizable(self):
        _, ocr, _ = load_ocr(SAVED_SERVING.parent.parent / "18_IMG_20250507_200909_jpg.rf.c731c168f0d78f75d416741916c76be3" / "result.json")
        parsed = extract_nutrition(ocr)
        self.assertEqual(parsed["metadata"]["basis"]["value"], "per_serving")
        self.assertEqual(parsed["metadata"]["serving_size"]["value"], 30.0)
        self.assertIsNone(parsed["metadata"]["servings_per_package"]["value"])

    def test_explicit_per_100g_and_bridge_ready_when_all_features_valid(self):
        parsed = extract_nutrition(full_ocr("Informasi Nilai Gizi per 100 g"))
        result = bridge_parser_output(parsed)
        self.assertEqual(parsed["metadata"]["basis"]["value"], "per_100g")
        self.assertTrue(result["ready_for_api"])
        self.assertEqual(tuple(result["ia_payload"].keys()), IA_FEATURES)
        self.assertAlmostEqual(result["ia_payload"]["energy_100g"], 418.4)
        self.assertEqual(result["ia_payload"]["salt_100g"], 0.5)
        self.assertEqual(result["missing_requirements"], [])

    def test_parser_accepts_kj_energy_without_changing_unit(self):
        parsed = extract_nutrition(full_ocr("Per 100 g", energy_value="418kJ"))
        self.assertEqual(parsed["fields"]["energi_total"]["value"], 418.0)
        self.assertEqual(parsed["fields"]["energi_total"]["unit"], "kj")
        bridged = bridge_parser_output(parsed)
        self.assertEqual(bridged["features"]["energy_100g"], 418.0)

    def test_per_100ml_not_converted_to_per_100g(self):
        parsed = extract_nutrition(full_ocr("Informasi Nilai Gizi per 100 ml", serving="Takaran Saji 200ml"))
        result = bridge_parser_output(parsed)
        self.assertEqual(parsed["metadata"]["basis"]["value"], "per_100ml")
        self.assertFalse(result["ready_for_api"])
        self.assertIsNone(result["features"]["proteins_100g"])
        self.assertEqual(result["validation"]["proteins_100g"]["reason"],
                         "per_100ml_cannot_be_reported_per_100g_without_valid_density")

    def test_per_serving_grams_normalizes_and_can_be_ready(self):
        parsed = extract_nutrition(full_ocr("Jumlah per Sajian", serving="Takaran Saji 50g"))
        result = bridge_parser_output(parsed)
        self.assertEqual(parsed["metadata"]["basis"]["value"], "per_serving")
        self.assertEqual(parsed["metadata"]["serving_size"]["unit"], "g")
        self.assertTrue(result["ready_for_api"])
        self.assertEqual(result["features"]["proteins_100g"], 8.0)

    def test_per_serving_ml_not_normalized(self):
        parsed = extract_nutrition(full_ocr("Amount per Serving", serving="Serving Size 50ml"))
        result = bridge_parser_output(parsed)
        self.assertEqual(parsed["metadata"]["serving_size"]["unit"], "ml")
        self.assertFalse(result["ready_for_api"])
        self.assertIsNone(result["features"]["proteins_100g"])
        self.assertEqual(result["validation"]["proteins_100g"]["reason"],
                         "serving_size_in_ml_cannot_convert_to_per_100g")

    def test_missing_or_ambiguous_basis_and_missing_serving_weight(self):
        missing = extract_nutrition([rec("100g", 0)])
        self.assertIsNone(missing["metadata"]["basis"]["value"])
        self.assertEqual(missing["metadata"]["basis"]["reason"], "basis_not_found")
        no_mass = extract_nutrition(full_ocr("Jumlah per Sajian", serving="Takaran Saji"))
        result = bridge_parser_output(no_mass)
        self.assertFalse(result["ready_for_api"])
        self.assertIsNone(result["features"]["proteins_100g"])
        conflict = extract_nutrition([rec("Per 100 g", 0), rec("Jumlah per sajian", 20)])
        self.assertIsNone(conflict["metadata"]["basis"]["value"])
        self.assertEqual(conflict["metadata"]["basis"]["reason"], "conflicting_basis_labels")

    def test_unreadable_value_and_unknown_unit_remain_null(self):
        unreadable = extract_nutrition([rec("Per 100 g", 0), rec("Protein", 50)])
        self.assertIsNone(unreadable["fields"]["protein"]["value"])
        unknown = extract_nutrition([rec("Per 100 g", 0), rec("Protein", 50), rec("4portion", 50, x=220)])
        self.assertIsNone(unknown["fields"]["protein"]["value"])
        self.assertEqual(unknown["fields"]["protein"]["reason"], "unsupported_or_unrecognized_unit")

    def test_pure_sodium_and_salt_are_kept_separate(self):
        parsed = extract_nutrition([
            rec("Per 100 g", 0), rec("Sodium", 50), rec("100mg", 50, x=220),
            rec("Salt", 80), rec("0.2g", 80, x=220),
        ])
        self.assertEqual(parsed["fields"]["natrium"]["value"], 100.0)
        self.assertEqual(parsed["fields"]["natrium"]["unit"], "mg")
        self.assertEqual(parsed["fields"]["garam"]["value"], 0.2)
        self.assertEqual(parsed["fields"]["garam"]["unit"], "g")

    def test_json_output_shape_and_missing_requirements(self):
        parsed = extract_nutrition(full_ocr("Per 100 g", salt_label="Garam (Natrium)"))
        bridged = bridge_parser_output(parsed)
        roundtrip = json.loads(json.dumps(bridged, ensure_ascii=False, allow_nan=False))
        self.assertEqual(len(roundtrip["features"]), 8)
        self.assertTrue(roundtrip["ready_for_api"])
        self.assertEqual(roundtrip["ia_payload"]["salt_100g"], 1.25)
        self.assertEqual(roundtrip["missing_requirements"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
