"""Bridge tests using saved OCR parser output plus controlled parser-shaped cases."""
import json
import unittest
from pathlib import Path

from integrasi_parser_normalisasi import IA_FEATURES, bridge_parser_output, bridge_result_file

ROOT = Path(__file__).resolve().parent
SAVED_RESULT = ROOT / "output" / "result.json"


def record(value, unit):
    return {"value": value, "unit": unit, "confidence": 0.99, "reason": None}


def complete_parser_fields():
    return {"fields": {
        "energi_total": record(100, "kJ"), "lemak_total": record(10, "g"),
        "lemak_jenuh": record(2, "g"), "karbohidrat_total": record(20, "g"),
        "gula": record(5, "g"), "protein": record(4, "g"),
        "garam": record(0.5, "g"), "serat": record(3, "g"),
    }}


class ParserNormalizationBridgeTests(unittest.TestCase):
    def test_saved_pipeline_output_loads_and_keeps_eight_features(self):
        result = bridge_result_file(SAVED_RESULT)
        self.assertEqual(set(result["features"]), set(IA_FEATURES))
        self.assertEqual(set(result["validation"]), set(IA_FEATURES))
        # The saved actual OCR contains absent/partial features: no invented values.
        self.assertFalse(result["ready_for_api"])
        self.assertIsNone(result["ia_payload"])
        self.assertTrue(any(value is None for value in result["features"].values()))
        json.loads(json.dumps(result, allow_nan=False))

    def test_complete_parser_fields_are_ready_with_exact_ia_keys(self):
        result = bridge_parser_output(complete_parser_fields(), basis="per_100g")
        self.assertTrue(result["ready_for_api"])
        self.assertEqual(set(result["ia_payload"]), set(IA_FEATURES))
        self.assertEqual(result["ia_payload"]["salt_100g"], 0.5)

    def test_partial_null_is_not_zero_and_not_ready(self):
        fields = complete_parser_fields()["fields"]
        fields["gula"] = {"value": None, "unit": None, "reason": "value_missing_or_ambiguous"}
        result = bridge_parser_output({"fields": fields}, basis="per_100g")
        self.assertIsNone(result["features"]["sugars_100g"])
        self.assertFalse(result["ready_for_api"])
        self.assertIsNone(result["ia_payload"])

    def test_unknown_unit_blocks_payload(self):
        fields = complete_parser_fields()["fields"]
        fields["protein"] = record(4, "portion")
        result = bridge_parser_output({"fields": fields}, basis="per_100g")
        self.assertIsNone(result["features"]["proteins_100g"])
        self.assertEqual(result["validation"]["proteins_100g"]["reason"], "unsupported_nutrient_unit")
        self.assertFalse(result["ready_for_api"])

    def test_parser_sodium_does_not_fill_salt(self):
        fields = complete_parser_fields()["fields"]
        fields["natrium"] = record(500, "mg")
        del fields["garam"]
        result = bridge_parser_output({"fields": fields}, basis="per_100g")
        self.assertIsNone(result["features"]["salt_100g"])
        self.assertEqual(result["validation"]["salt_100g"]["reason"],
                         "salt_not_available_parser_provides_sodium_only")
        self.assertFalse(result["ready_for_api"])

    def test_per_100ml_never_ready_as_per_100g(self):
        result = bridge_parser_output(complete_parser_fields(), basis="per_100ml")
        self.assertFalse(result["ready_for_api"])
        self.assertIsNone(result["features"]["fat_100g"])

    def test_json_serialization(self):
        text = json.loads(json.dumps(bridge_parser_output(complete_parser_fields(), basis="per_100g"),
                                     allow_nan=False))
        self.assertEqual(len(text["features"]), 8)

    def test_ambiguous_multiple_detections_not_combined(self):
        result = bridge_parser_output({"results": [{"nutrition": complete_parser_fields()},
                                                      {"nutrition": complete_parser_fields()}]},
                                      basis="per_100g")
        self.assertFalse(result["ready_for_api"])
        self.assertEqual(result["valid_fields"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)

