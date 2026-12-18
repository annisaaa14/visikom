"""Normalize parsed nutrition values to the NutriScan IA feature contract.

The OCR parser currently emits per-field value/unit/confidence/reason only. Callers
must supply serving-basis metadata explicitly; this module never guesses it.
"""
from __future__ import annotations

import json
import math
from typing import Any, Mapping

FEATURE_SOURCE = {
    "energy_100g": "energi_total",
    "fat_100g": "lemak_total",
    "saturated-fat_100g": "lemak_jenuh",
    "carbohydrates_100g": "karbohidrat_total",
    "sugars_100g": "gula",
    "proteins_100g": "protein",
    # The parser exposes natrium (sodium), not salt. They are not interchangeable.
    "salt_100g": "garam",
    "fiber_100g": "serat",
}
ENERGY_FEATURE = "energy_100g"
SODIUM_TO_SALT_EQUIVALENT = 2.5


def _field_value(fields: Mapping[str, Any], source: str) -> Mapping[str, Any] | None:
    item = fields.get(source)
    return item if isinstance(item, Mapping) else None


def _normalize_one(feature: str, item: Mapping[str, Any] | None, basis: str | None,
                   serving_size_g: float | None) -> dict[str, Any]:
    def invalid(reason: str, source_value: Any = None, source_unit: Any = None) -> dict[str, Any]:
        return {"value": None, "unit": "kJ/100g" if feature == ENERGY_FEATURE else "g/100g",
                "valid": False, "reason": reason, "source_value": source_value,
                "source_unit": source_unit, "basis": basis}

    if item is None:
        return invalid("source_field_missing")
    value, unit = item.get("value"), item.get("unit")
    if value is None:
        return invalid(item.get("reason") or "value_missing_or_null", value, unit)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        return invalid("value_must_be_finite_number", value, unit)
    value = float(value)
    if value < 0:
        return invalid("negative_value_not_allowed", value, unit)
    if not isinstance(unit, str) or not unit.strip():
        return invalid("unit_missing", value, unit)
    normalized_unit = unit.strip().lower()
    if feature == ENERGY_FEATURE:
        if normalized_unit in {"kcal", "kkal"}:
            value *= 4.184
        elif normalized_unit != "kj":
            return invalid("unsupported_energy_unit", value, unit)
    else:
        if normalized_unit == "mg":
            value /= 1000.0
        elif normalized_unit != "g":
            return invalid("unsupported_nutrient_unit", value, unit)

    if basis == "per_100g":
        pass
    elif basis == "per_serving":
        if (isinstance(serving_size_g, bool) or not isinstance(serving_size_g, (int, float))
                or not math.isfinite(float(serving_size_g)) or serving_size_g <= 0):
            return invalid("valid_serving_size_g_required", item.get("value"), unit)
        value = value * (100.0 / float(serving_size_g))
    elif basis == "per_100ml":
        return invalid("per_100ml_cannot_be_reported_per_100g_without_valid_density",
                       item.get("value"), unit)
    else:
        return invalid("basis_unknown_or_unsupported", item.get("value"), unit)

    if not math.isfinite(value) or value < 0:
        return invalid("normalized_value_invalid", item.get("value"), unit)
    return {"value": value, "unit": "kJ/100g" if feature == ENERGY_FEATURE else "g/100g",
            "valid": True, "reason": None, "source_value": item.get("value"),
            "source_unit": unit, "basis": basis}


def normalize_nutrition(parsed: Mapping[str, Any], *, basis: str | None = None,
                        serving_size_g: float | None = None,
                        field_bases: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Return IA feature values plus per-feature validation metadata.

    `basis` accepts per_100g, per_serving, per_100ml, or None. `field_bases`
    may override it using IA feature keys. A serving mass is grams per serving.
    `density_g_per_ml` is intentionally not accepted: a conversion must use a
    separately validated density/basis policy, not an implicit assumption.
    """
    fields = parsed.get("fields", parsed)
    if not isinstance(fields, Mapping):
        fields = {}
    normalized: dict[str, Any] = {}
    validation: dict[str, Any] = {}
    field_bases = field_bases or {}
    for feature, source in FEATURE_SOURCE.items():
        effective_basis = field_bases.get(feature, basis)
        item = _field_value(fields, source)
        # Preserve parser output reason when available; absent `garam` explicitly
        # prevents sodium from being silently interpreted as salt.
        if (feature == "salt_100g" and (item is None or item.get("value") is None)
                and "natrium" in fields):
            sodium = fields["natrium"]
            label = sodium.get("label_text", "") if isinstance(sodium, Mapping) else ""
            exact_indonesian_sodium_label = (
                isinstance(label, str) and label.strip().lower() == "garam (natrium)"
            )
            if (exact_indonesian_sodium_label and isinstance(sodium, Mapping)
                    and sodium.get("value") is not None and sodium.get("unit") == "mg"):
                sodium_mg = sodium["value"]
                if (isinstance(sodium_mg, (int, float)) and not isinstance(sodium_mg, bool)
                        and math.isfinite(float(sodium_mg)) and sodium_mg >= 0):
                    # Salt equivalent (g) = sodium (mg) * 2.5 / 1000.
                    # Serving-basis scaling is then applied by the common
                    # validator below, only with validated serving metadata.
                    equivalent = {"value": float(sodium_mg) * SODIUM_TO_SALT_EQUIVALENT / 1000.0,
                                  "unit": "g", "reason": None}
                    salt_result = _normalize_one(feature, equivalent, effective_basis, serving_size_g)
                    salt_result.update({"source_value": sodium_mg, "source_unit": "mg",
                                        "source_field": "natrium",
                                        "conversion": "sodium_mg_to_salt_equivalent_g_factor_2_5"})
                else:
                    salt_result = {"value": None, "unit": "g/100g", "valid": False,
                                   "reason": "invalid_sodium_value_for_salt_equivalent",
                                   "source_value": sodium_mg, "source_unit": "mg",
                                   "basis": effective_basis}
            elif item is not None:
                # Preserve a parser's explicit ambiguity/error unless the
                # exact Indonesian sodium label supports a safe conversion.
                salt_result = _normalize_one(feature, item, effective_basis, serving_size_g)
            else:
                salt_result = {"value": None, "unit": "g/100g", "valid": False,
                               "reason": "salt_not_available_parser_provides_sodium_only",
                               "source_value": sodium.get("value") if isinstance(sodium, Mapping) else None,
                               "source_unit": sodium.get("unit") if isinstance(sodium, Mapping) else None,
                               "basis": effective_basis}
        else:
            salt_result = _normalize_one(feature, item, effective_basis, serving_size_g)
        validation[feature] = salt_result
        normalized[feature] = salt_result["value"]
    return {"features": normalized, "validation": validation,
            "valid": all(row["valid"] for row in validation.values()),
            "valid_fields": sum(row["valid"] for row in validation.values()),
            "fields_total": len(FEATURE_SOURCE)}


def to_json(parsed: Mapping[str, Any], **kwargs: Any) -> str:
    """Serialize normalization output as JSON, preserving nulls."""
    return json.dumps(normalize_nutrition(parsed, **kwargs), ensure_ascii=False, indent=2, allow_nan=False)
