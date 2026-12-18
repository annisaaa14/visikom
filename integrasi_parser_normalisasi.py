"""Bridge VisiKom parser output to NutriScan normalization output."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from normalisasi_nutrisi import FEATURE_SOURCE, normalize_nutrition

IA_FEATURES = tuple(FEATURE_SOURCE)


def _extract_nutrition(parser_output: Mapping[str, Any]) -> tuple[Mapping[str, Any] | None, str | None]:
    """Accept parser extraction output or one unambiguous pipeline result."""
    # Direct extract_nutrition() shape: {fields, fields_found, status}.
    if isinstance(parser_output.get("fields"), Mapping):
        return parser_output, None
    # A complete pipeline payload wraps extraction under results[].nutrition.
    results = parser_output.get("results")
    if isinstance(results, list):
        if len(results) != 1:
            return None, "pipeline_result_must_contain_exactly_one_nutrition_detection"
        entry = results[0]
        nutrition = entry.get("nutrition") if isinstance(entry, Mapping) else None
        if isinstance(nutrition, Mapping) and isinstance(nutrition.get("fields"), Mapping):
            return nutrition, None
        return None, "pipeline_nutrition_object_missing_or_invalid"
    # Allow explicitly passed {nutrition: extraction} wrapper.
    nutrition = parser_output.get("nutrition")
    if isinstance(nutrition, Mapping) and isinstance(nutrition.get("fields"), Mapping):
        return nutrition, None
    return None, "parser_output_structure_not_recognized"


def bridge_parser_output(parser_output: Mapping[str, Any], *, basis: str | None = None,
                         serving_size_g: float | None = None,
                         field_bases: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Normalize OCR parser output and gate API readiness without making a request.

    The IA payload is created only when all eight normalized fields validate.
    Missing or ambiguous parser structures are represented as null-valued fields.
    """
    extraction, structure_error = _extract_nutrition(parser_output)
    if extraction is None:
        extraction = {"fields": {}}
    metadata = extraction.get("metadata", {})
    metadata = metadata if isinstance(metadata, Mapping) else {}
    basis_meta = metadata.get("basis", {})
    basis_meta = basis_meta if isinstance(basis_meta, Mapping) else {}
    effective_basis = basis if basis is not None else basis_meta.get("value")

    serving_meta = metadata.get("serving_size", {})
    serving_meta = serving_meta if isinstance(serving_meta, Mapping) else {}
    effective_serving_g = serving_size_g
    serving_in_ml = False
    if effective_serving_g is None and serving_meta.get("valid"):
        if serving_meta.get("unit") == "g":
            effective_serving_g = serving_meta.get("value")
        elif serving_meta.get("unit") == "ml":
            serving_in_ml = True

    result = normalize_nutrition(extraction, basis=effective_basis,
                                 serving_size_g=effective_serving_g,
                                 field_bases=field_bases)
    if effective_basis == "per_serving" and serving_in_ml:
        for feature in IA_FEATURES:
            row = result["validation"][feature]
            # A milliliter serving blocks conversion only when OCR actually
            # supplied a value for that feature. Preserve missing/ambiguous
            # source reasons for fields such as fiber and salt.
            if not row["valid"] and row.get("source_value") is not None:
                row["reason"] = "serving_size_in_ml_cannot_convert_to_per_100g"
    if structure_error:
        for feature in IA_FEATURES:
            result["features"][feature] = None
            result["validation"][feature] = {
                "value": None,
                "unit": "kJ/100g" if feature == "energy_100g" else "g/100g",
                "valid": False,
                "reason": structure_error,
                "source_value": None,
                "source_unit": None,
                "basis": effective_basis,
            }
        result["valid"] = False
        result["valid_fields"] = 0
    ready = bool(result["valid"] and result["valid_fields"] == len(IA_FEATURES))
    missing_requirements = [
        {"feature": feature, "reason": result["validation"][feature]["reason"]}
        for feature in IA_FEATURES if not result["validation"][feature]["valid"]
    ]
    if effective_basis is None and not all(row["valid"] for row in result["validation"].values()):
        missing_requirements.append({"feature": None, "reason": basis_meta.get("reason", "basis_unknown")})
    resolved_basis_meta = dict(basis_meta)
    if effective_basis is not None:
        resolved_basis_meta.update({"value": effective_basis, "valid": True,
                                    "reason": None,
                                    "source": "caller" if basis is not None else "ocr_metadata"})
    return {
        "features": result["features"],
        "validation": result["validation"],
        "valid": result["valid"],
        "valid_fields": result["valid_fields"],
        "fields_total": len(IA_FEATURES),
        "ready_for_api": ready,
        "missing_requirements": missing_requirements,
        "metadata": {"basis": resolved_basis_meta,
                     "serving_size": serving_meta,
                     "servings_per_package": metadata.get("servings_per_package")},
        # The key names match IA's eight-feature contract. Never expose partial
        # feature data as a callable payload.
        "ia_payload": dict(result["features"]) if ready else None,
    }


def bridge_to_json(parser_output: Mapping[str, Any], **kwargs: Any) -> str:
    return json.dumps(bridge_parser_output(parser_output, **kwargs),
                      ensure_ascii=False, indent=2, allow_nan=False)


def bridge_result_file(path: str | Path, **kwargs: Any) -> dict[str, Any]:
    """Load a previously saved pipeline JSON result and bridge it."""
    with Path(path).open("r", encoding="utf-8-sig") as handle:
        payload = json.load(handle)
    if not isinstance(payload, Mapping):
        raise ValueError("Pipeline JSON root must be an object")
    return bridge_parser_output(payload, **kwargs)
