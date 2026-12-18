"""Focused tests for nutrition normalization; no OCR or API is invoked."""
import unittest
from normalisasi_nutrisi import normalize_nutrition


def record(value, unit):
    return {"value": value, "unit": unit, "reason": None}


def parsed(**fields):
    return {"fields": fields}


class NutritionNormalizationTests(unittest.TestCase):
    def test_energy_kcal_to_kj(self):
        r = normalize_nutrition(parsed(energi_total=record(100, "kcal")), basis="per_100g")
        self.assertAlmostEqual(r["features"]["energy_100g"], 418.4)

    def test_energy_kj_unchanged(self):
        r = normalize_nutrition(parsed(energi_total=record(100, "kJ")), basis="per_100g")
        self.assertEqual(r["features"]["energy_100g"], 100.0)

    def test_mg_to_g(self):
        r = normalize_nutrition(parsed(lemak_total=record(500, "mg")), basis="per_100g")
        self.assertEqual(r["features"]["fat_100g"], 0.5)

    def test_serving_to_100g(self):
        r = normalize_nutrition(parsed(protein=record(2, "g")), basis="per_serving", serving_size_g=50)
        self.assertEqual(r["features"]["proteins_100g"], 4.0)

    def test_per_100ml_stays_unavailable_as_per_100g(self):
        r = normalize_nutrition(parsed(protein=record(2, "g")), basis="per_100ml")
        self.assertIsNone(r["features"]["proteins_100g"])
        self.assertIn("per_100ml", r["validation"]["proteins_100g"]["reason"])

    def test_null_is_not_zero(self):
        r = normalize_nutrition(parsed(energi_total={"value": None, "unit": None, "reason": "unread"}), basis="per_100g")
        self.assertIsNone(r["features"]["energy_100g"])
        self.assertFalse(r["validation"]["energy_100g"]["valid"])

    def test_unknown_unit(self):
        r = normalize_nutrition(parsed(protein=record(2, "stone")), basis="per_100g")
        self.assertIsNone(r["features"]["proteins_100g"])
        self.assertEqual(r["validation"]["proteins_100g"]["reason"], "unsupported_nutrient_unit")

    def test_negative_rejected(self):
        r = normalize_nutrition(parsed(protein=record(-2, "g")), basis="per_100g")
        self.assertIsNone(r["features"]["proteins_100g"])
        self.assertEqual(r["validation"]["proteins_100g"]["reason"], "negative_value_not_allowed")

    def test_parser_sodium_not_misrepresented_as_salt(self):
        r = normalize_nutrition(parsed(natrium=record(500, "mg")), basis="per_100g")
        self.assertIsNone(r["features"]["salt_100g"])
        self.assertEqual(r["validation"]["salt_100g"]["reason"], "salt_not_available_parser_provides_sodium_only")


if __name__ == "__main__":
    unittest.main(verbosity=2)
