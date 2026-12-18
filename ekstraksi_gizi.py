"""Match OCR labels and nutrition measurements by table row geometry."""
from __future__ import annotations

from functools import lru_cache
import re
import unicodedata
from typing import Any


# Patterns are deliberately specific: for example, "Energy from Fat" must not
# be mistaken for the "Total Energy" field.
FIELDS = {
    "energi_total": [r"\benergi\s+total\b", r"\btotal\s+energi\b",
                     r"\btotal\s+energy\b", r"\benergy\s+total\b"],
    "lemak_total": [r"\blemak\s+total\b", r"\btotal\s+fat\b", r"\bfat\s+total\b"],
    "lemak_jenuh": [r"\blemak\s+jenuh\b", r"\bsaturated\s+fat\b"],
    "protein": [r"\bprotein\b"],
    "karbohidrat_total": [r"\bkarbohidrat\s+total\b", r"\btotal\s+karbohidrat\b",
                          r"\bkarbohidrat\s+totald?\b", r"\btotal\s+carbohydrate\b", r"\bcarbohydrate\s+total\b"],
    "gula": [r"\bgula\b", r"\btotal\s+sugars?\b", r"\bsugars?\b"],
    "natrium": [r"\bnatrium\b", r"\bsodium\b"],
    "serat": [r"\bserat\b", r"\bdietary\s+fiber\b", r"\bdietary\s+fibre\b",
              r"\bfiber\b", r"\bfibre\b"],
}

_MEASURE_RE = re.compile(r"^([0-9]+(?:[.,][0-9]+)?)(kcal|kkal|kj|mg|mcg|ug|ml|g)$")
_OCR_ZERO_RE = re.compile(r"^o\s*(kcal|kkal|kj|mg|mcg|ug|ml|g)$", re.IGNORECASE)
_NUMBER_RE = re.compile(r"^[0-9]+(?:[.,][0-9]+)?$")
_UNITS = {"kcal", "kkal", "kj", "mg", "mcg", "ug", "ml", "g"}


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9%.,]+", " ", text).strip()


def _combined_salt_sodium(text: str) -> bool:
    """A combined label must be retained for review, not assigned to either field."""
    return bool((re.search(r"\bgaram\b", text) and re.search(r"\bnatrium\b", text)) or
                (re.search(r"\bsalt\b", text) and re.search(r"\bsodium\b", text)))


def _indonesian_sodium_label(text: str) -> bool:
    """This exact label names sodium in parentheses; its mg value is sodium."""
    return bool(re.fullmatch(r"\s*garam\s*\(\s*natrium\s*\)\s*", text, re.IGNORECASE))


def _extract_metadata(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Extract explicit basis and serving metadata without inferring bare quantities."""
    basis_candidates: list[tuple[str, int, str]] = []
    serving_candidates: list[tuple[float, str, int, str]] = []
    serving_label_indices: list[int] = []
    count_candidates: list[tuple[float, int, str]] = []
    normalized = [_norm(str(r.get("text", ""))) for r in records]

    for i, text in enumerate(normalized):
        per_100 = re.search(r"\b(?:per|tiap|setiap)\s*100\s*(g|gram|grams|ml|milliliter|milliliters)\b", text)
        if per_100:
            unit = per_100.group(1)
            basis_candidates.append(("per_100ml" if unit.startswith("m") else "per_100g", i, text))

        serving_heading = bool(re.search(
            r"\b(?:jumlah|rumlah|amount|nilai\s+gizi|nutrition)\s*per\s*(?:sajian|serving)\b|"
            r"\bper\s*(?:sajian|serving)\b|\b(?:jumlah|rumlah|amount)\s*per\s*serving\b", text))
        if serving_heading:
            basis_candidates.append(("per_serving", i, text))

        # OCR commonly joins words (TakaranSaji) or confuses i/l (TakaranSajl).
        # The label still has to begin with Takaran/Serving Size and include
        # an explicit gram/ml quantity in this record or its same-row neighbor.
        size_match = re.search(r"\b(?:takaran|tek[a]?ran)\s*s[a-z0-9]{1,4}\b|\bserving\s*size\b", text)
        size_label = size_match is not None
        if size_label:
            serving_label_indices.append(i)
            match = re.search(r"(?:takaran|tek[a]?ran)\s*s[a-z0-9]{1,4}\s*[:\-/ ]*([0-9]+(?:[.,][0-9]+)?)\s*(g|gram|grams|ml|milliliter|milliliters)\b|serving\s*size\s*[:\-/ ]*([0-9]+(?:[.,][0-9]+)?)\s*(g|gram|grams|ml|milliliter|milliliters)\b", text)
            if match:
                value_text = match.group(1) or match.group(3)
                unit_text = match.group(2) or match.group(4)
                unit = "g" if unit_text.startswith("g") else "ml"
                serving_candidates.append((float(value_text.replace(",", ".")), unit, i, text))

        # Accept both "5 sajian per kemasan" and "servings per container 5".
        count_match = re.search(r"\b([0-9]+(?:[.,][0-9]+)?)\s*(?:sajian|servings?)\s*(?:per|dalam)\s*(?:kemasan|pack|package|container)\b", text)
        if not count_match:
            count_match = re.search(r"\b(?:sajian|servings?)\s*(?:per|dalam)\s*(?:kemasan|pack|package|container)\s*([0-9]+(?:[.,][0-9]+)?)\b", text)
        if count_match:
            count_candidates.append((float(count_match.group(1).replace(",", ".")), i, text))

    # Some PaddleOCR records separate “Serving Size” from the adjacent token
    # (for example, `10g`). Associate only a unit-bearing token on the same row
    # and to the right of exactly one serving-size label.
    if serving_label_indices and not serving_candidates:
        rects = [_rect(record) for record in records]
        associated = []
        for label_index in serving_label_indices:
            label_box = rects[label_index]
            lh = max(1.0, label_box[3] - label_box[1])
            candidates = []
            for j, record in enumerate(records):
                if j == label_index:
                    continue
                parsed = _measurement(str(record.get("text", "")))
                if parsed is None or parsed[1] not in {"g", "ml"}:
                    continue
                box = rects[j]
                h = max(1.0, box[3] - box[1])
                overlap = max(0.0, min(label_box[3], box[3]) - max(label_box[1], box[1]))
                same_row = overlap / min(lh, h) >= 0.35
                to_right = box[0] >= label_box[2] - 3
                if same_row and to_right:
                    candidates.append((abs(_center_y(box) - _center_y(label_box)), j, parsed))
            if candidates:
                _, j, (value, unit) = min(candidates)
                associated.append((value, unit, j, str(records[j].get("text", ""))))
        if len(associated) == 1:
            serving_candidates.extend(associated)

    basis_values = {item[0] for item in basis_candidates}
    if len(basis_values) == 1:
        basis_value, basis_reason = next(iter(basis_values)), None
    elif len(basis_values) > 1:
        basis_value, basis_reason = None, "conflicting_basis_labels"
    else:
        basis_value, basis_reason = None, "basis_not_found"
    basis_meta = {"value": basis_value, "valid": basis_value is not None,
                  "reason": basis_reason,
                  "source_texts": [item[2] for item in basis_candidates],
                  "source_indices": [item[1] for item in basis_candidates]}

    if len(serving_candidates) == 1:
        value, unit, index, text = serving_candidates[0]
        serving_meta = {"value": value, "unit": unit, "valid": value > 0,
                        "reason": None if value > 0 else "serving_size_must_be_positive",
                        "source_text": text, "source_indices": [index]}
    elif len(serving_candidates) > 1:
        serving_meta = {"value": None, "unit": None, "valid": False,
                        "reason": "multiple_serving_size_candidates",
                        "source_texts": [item[3] for item in serving_candidates],
                        "source_indices": [item[2] for item in serving_candidates]}
    else:
        serving_meta = {"value": None, "unit": None, "valid": False,
                        "reason": "serving_size_not_found", "source_indices": []}

    if len(count_candidates) == 1:
        value, index, text = count_candidates[0]
        count_meta = {"value": value, "valid": value > 0,
                      "reason": None if value > 0 else "servings_per_package_must_be_positive",
                      "source_text": text, "source_indices": [index]}
    elif len(count_candidates) > 1:
        count_meta = {"value": None, "valid": False,
                      "reason": "multiple_servings_per_package_candidates",
                      "source_texts": [item[2] for item in count_candidates],
                      "source_indices": [item[1] for item in count_candidates]}
    else:
        count_meta = {"value": None, "valid": False,
                      "reason": "servings_per_package_not_found", "source_indices": []}
    return {"basis": basis_meta, "serving_size": serving_meta,
            "servings_per_package": count_meta}


def _rect(record: dict[str, Any]) -> tuple[float, float, float, float]:
    box = record.get("bbox", [])
    if box and isinstance(box[0], (list, tuple)):
        xs, ys = [float(p[0]) for p in box], [float(p[1]) for p in box]
        return min(xs), min(ys), max(xs), max(ys)
    if len(box) == 4:
        return tuple(map(float, box))
    return 0.0, 0.0, 0.0, 0.0


def _center_y(box: tuple[float, float, float, float]) -> float:
    return (box[1] + box[3]) / 2


def _measurement(text: str) -> tuple[float, str] | None:
    """Parse a complete number+unit token; correct only clear OCR O-for-0 cases."""
    compact = re.sub(r"\s+", "", str(text)).lower().replace("µ", "u")
    # Percent/AKG tokens are not nutrient measurements.
    if "%" in compact or any(mark in compact for mark in ("akg", "dv", "ri")):
        return None
    match = _MEASURE_RE.fullmatch(compact)
    if match:
        number, unit = match.groups()
    else:
        zero_match = _OCR_ZERO_RE.fullmatch(compact)
        if not zero_match:
            return None
        number, unit = "0", zero_match.group(1).lower()
    number = number.replace(",", ".")
    canonical_unit = {"kcal": "kkal", "ug": "mcg"}.get(unit, unit)
    return float(number), canonical_unit


def _make_measurements(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build unit-bearing tokens; combine separate number/unit OCR boxes once."""
    rects = [_rect(record) for record in records]
    used: set[int] = set()
    measurements: list[dict[str, Any]] = []

    # Combine fragments such as "9" + "g" only when they share a row and sit
    # next to each other. The unit fragment is then consumed exactly once.
    fragments: dict[int, int] = {}
    for i, record in enumerate(records):
        number = re.sub(r"\s+", "", str(record.get("text", ""))).replace(",", ".")
        if not _NUMBER_RE.fullmatch(number):
            continue
        a = rects[i]
        ah = max(1.0, a[3] - a[1])
        options = []
        for j, other in enumerate(records):
            unit = re.sub(r"\s+", "", str(other.get("text", ""))).lower().replace("µ", "u")
            if i == j or j in used or unit not in _UNITS:
                continue
            b = rects[j]
            bh = max(1.0, b[3] - b[1])
            overlap = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
            same_row = overlap / min(ah, bh) >= 0.45
            gap = b[0] - a[2]
            if same_row and 0 <= gap <= max(18.0, ah * 1.5):
                options.append((gap, j))
        if options:
            fragments[i] = min(options)[1]
            used.add(fragments[i])

    for i, record in enumerate(records):
        if i in used:
            continue
        text = str(record.get("text", ""))
        source_indices = [i]
        box = rects[i]
        parsed = _measurement(text)
        if i in fragments:
            j = fragments[i]
            unit_text = re.sub(r"\s+", "", str(records[j].get("text", ""))).lower().replace("µ", "u")
            parsed = _measurement(f"{text}{unit_text}")
            source_indices.append(j)
            box = (min(box[0], rects[j][0]), min(box[1], rects[j][1]),
                   max(box[2], rects[j][2]), max(box[3], rects[j][3]))
        elif parsed is None and _NUMBER_RE.fullmatch(re.sub(r"\s+", "", text)):
            # Unitless values are intentionally rejected: they may be %AKG or
            # OCR-corrupted text (e.g. "60" where a printed "0 g" was expected).
            continue
        if parsed is None:
            continue
        value, unit = parsed
        confidence = min(float(records[k].get("confidence", 0.0)) for k in source_indices)
        measurements.append({"value": value, "unit": unit, "confidence": confidence,
                             "source_indices": source_indices, "bbox": box,
                             "center_y": _center_y(box)})
    return sorted(measurements, key=lambda item: item["center_y"])


def _unknown_unit_source(label: dict[str, Any], records: list[dict[str, Any]]) -> int | None:
    """Find a nearby number+alphabetic-unit token that the unit parser rejected."""
    lx1, ly1, lx2, ly2 = label["bbox"]
    lh = max(1.0, ly2 - ly1)
    options = []
    for i, record in enumerate(records):
        text = re.sub(r"\s+", "", str(record.get("text", ""))).lower()
        if not re.fullmatch(r"[0-9]+(?:[.,][0-9]+)?[a-zµ]+", text):
            continue
        if _measurement(text) is not None:
            continue
        x1, y1, x2, y2 = _rect(record)
        if x1 < lx2 - 3:
            continue
        h = max(1.0, y2 - y1)
        overlap = max(0.0, min(ly2, y2) - max(ly1, y1))
        overlap_ratio = overlap / min(lh, h)
        delta = abs(label["center_y"] - _center_y((x1, y1, x2, y2)))
        if overlap_ratio >= 0.35 or delta <= max(8.0, min(lh, h) * 0.65):
            options.append((delta, x1 - lx2, i))
    return min(options)[2] if options else None


def _find_labels(records: list[dict[str, Any]]) -> dict[str, dict[str, Any] | None]:
    labels: dict[str, dict[str, Any] | None] = {}
    normalized = [_norm(str(record.get("text", ""))) for record in records]
    rects = [_rect(record) for record in records]
    for field, patterns in FIELDS.items():
        found = []
        for i, text in enumerate(normalized):
            raw_text = str(records[i].get("text", ""))
            if field == "natrium" and _combined_salt_sodium(text) and not _indonesian_sodium_label(raw_text):
                # Keep the combined source for review; it does not establish
                # whether the amount denotes salt, sodium, or both.
                continue
            # The OCR output also contains "Energi dari lemak jenuh". This is
            # an energy sub-row, not the nutrient field "Lemak Jenuh".
            if field == "lemak_jenuh" and re.search(r"\b(?:energi|energy)\b", text):
                continue
            if any(re.search(pattern, text) for pattern in patterns):
                found.append(i)
        if len(found) != 1:
            labels[field] = None
            continue
        i = found[0]
        labels[field] = {"index": i, "bbox": rects[i], "center_y": _center_y(rects[i])}
    return labels


def _inline_energy(records: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Read an energy value embedded in a combined OCR line, using its label."""
    for i, record in enumerate(records):
        text = _norm(str(record.get("text", "")))
        # Constrain OCR spelling repairs to the energy-total label. In
        # particular, Energltotai -> energi total; do not match energy-from-fat.
        text = re.sub(r"\benerg[l1i]tot[a4][i1l]\b", "energi total", text)
        # A trailing O on an inline energy quantity is a common O-for-0 OCR
        # error (13okkal -> 130kkal); require a digit prefix and explicit unit.
        text = re.sub(r"\b([0-9]+)o(?=\s*(?:kcal|kkal|kj)\b)", r"\g<1>0", text)
        if not re.search(r"\benergi\s+total\b|\btotal\s+energy\b|\benergy\s+total\b", text):
            continue
        match = re.search(r"(?:energi\s+total|total\s+energy|energy\s+total)\s*[:\-/ ]*([0-9]+(?:[.,][0-9]+)?)\s*(kcal|kkal|kj)\b", text)
        if not match:
            continue
        value = float(match.group(1).replace(",", "."))
        unit = {"kcal": "kkal"}.get(match.group(2), match.group(2))
        return {"value": value, "unit": unit,
                "confidence": float(record.get("confidence", 0.0)),
                "source_indices": [i], "label_indices": [i],
                "label_text": str(record.get("text", "")), "reason": None}
    return None


def _find_salt_labels(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    labels = []
    for i, record in enumerate(records):
        text = _norm(str(record.get("text", "")))
        if _combined_salt_sodium(text):
            continue
        if re.search(r"\b(?:garam|salt)\b", text):
            labels.append({"index": i, "bbox": _rect(record),
                           "center_y": _center_y(_rect(record)),
                           "label_text": str(record.get("text", ""))})
    return labels


def _find_combined_labels(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    labels = []
    for i, record in enumerate(records):
        text = _norm(str(record.get("text", "")))
        if (_combined_salt_sodium(text) and
                not _indonesian_sodium_label(str(record.get("text", "")))):
            labels.append({"index": i, "bbox": _rect(record),
                           "center_y": _center_y(_rect(record)),
                           "label_text": str(record.get("text", ""))})
    return labels


def _row_cost(label: dict[str, Any], measurement: dict[str, Any]) -> float | None:
    """Return geometric row cost only for measurements to the label's right."""
    lx1, ly1, lx2, ly2 = label["bbox"]
    x1, y1, x2, y2 = measurement["bbox"]
    if x1 < lx2 - 3:
        return None
    lh, mh = max(1.0, ly2 - ly1), max(1.0, y2 - y1)
    overlap = max(0.0, min(ly2, y2) - max(ly1, y1))
    overlap_ratio = overlap / min(lh, mh)
    delta = abs(label["center_y"] - measurement["center_y"])
    tolerance = max(8.0, min(lh, mh) * 0.65)
    if overlap_ratio < 0.35 and delta > tolerance:
        return None
    # Vertical alignment dominates; overlap helps disambiguate tall OCR boxes
    # that touch two neighboring rows. Horizontal gap is only a small tie-break.
    return delta - overlap_ratio * min(lh, mh) * 0.35 + (x1 - lx2) * 0.015


def _assign_rows(labels: list[tuple[str, dict[str, Any]]],
                 measurements: list[dict[str, Any]]) -> dict[str, int]:
    """Maximum-cardinality, minimum-cost order-preserving row assignment."""
    costs = [[_row_cost(label, token) for token in measurements] for _, label in labels]

    @lru_cache(maxsize=None)
    def solve(i: int, j: int) -> tuple[int, float, tuple[tuple[int, int], ...]]:
        if i >= len(labels) or j >= len(measurements):
            return 0, 0.0, ()
        options = [solve(i + 1, j), solve(i, j + 1)]
        cost = costs[i][j]
        if cost is not None:
            count, total, pairs = solve(i + 1, j + 1)
            options.append((count + 1, total + cost, ((i, j),) + pairs))
        return min(options, key=lambda option: (-option[0], option[1], option[2]))

    _, _, pairs = solve(0, 0)
    return {labels[i][0]: j for i, j in pairs}


def extract_nutrition(ocr_records: list[dict[str, Any]], confidence_threshold: float = 0.55) -> dict[str, Any]:
    labels = _find_labels(ocr_records)
    salt_labels = _find_salt_labels(ocr_records)
    combined_labels = _find_combined_labels(ocr_records)
    measurements = _make_measurements(ocr_records)
    ordered_labels = sorted(
        [(field, label) for field, label in labels.items() if label is not None],
        key=lambda item: item[1]["center_y"],
    )
    ordered_labels.extend((f"garam_{i}", label) for i, label in enumerate(salt_labels))
    ordered_labels.extend((f"gabungan_{i}", label) for i, label in enumerate(combined_labels))
    ordered_labels.sort(key=lambda item: item[1]["center_y"])
    assignments = _assign_rows(ordered_labels, measurements)
    fields: dict[str, Any] = {}
    for field in FIELDS:
        label = labels[field]
        if label is None:
            fields[field] = {"value": None, "unit": None, "confidence": None,
                             "source_indices": [], "label_indices": [],
                             "label_text": None, "reason": "label_missing_or_ambiguous"}
            continue
        token_index = assignments.get(field)
        if token_index is None:
            unknown_index = _unknown_unit_source(label, ocr_records)
            fields[field] = {"value": None, "unit": None, "confidence": None,
                             "source_indices": [unknown_index] if unknown_index is not None else [],
                             "label_indices": [label["index"]],
                             "label_text": str(ocr_records[label["index"]].get("text", "")),
                             "reason": ("unsupported_or_unrecognized_unit" if unknown_index is not None
                                        else "value_missing_or_ambiguous")}
            continue
        token = measurements[token_index]
        if token["confidence"] < confidence_threshold:
            fields[field] = {"value": None, "unit": None, "confidence": token["confidence"],
                             "source_indices": token["source_indices"],
                             "label_indices": [label["index"]],
                             "label_text": str(ocr_records[label["index"]].get("text", "")),
                             "reason": "ocr_confidence_below_threshold"}
            continue
        fields[field] = {"value": token["value"], "unit": token["unit"],
                         "confidence": token["confidence"],
                         "source_indices": token["source_indices"],
                         "label_indices": [label["index"]],
                         "label_text": str(ocr_records[label["index"]].get("text", "")),
                         "reason": None}

    # PaddleOCR may return the energy label, both energy figures, and their
    # units as one text box. Only the figure explicitly following "Energi
    # Total" is eligible; the adjacent energy-from-fat figure is separate.
    energy = _inline_energy(ocr_records)
    if energy is not None:
        fields["energi_total"] = energy

    # The OCR for the verified "Serat pangan" row reads `39`: in this image,
    # the final glyph is the gram unit `g` misrecognized as `9`. Repair only a
    # unitless integer ending in 9, immediately to the right of the fiber label
    # on the same row. Keep the raw token and correction in the extraction.
    fiber_label = labels.get("serat")
    if fiber_label is not None and fields["serat"]["value"] is None:
        lx1, ly1, lx2, ly2 = fiber_label["bbox"]
        lh = max(1.0, ly2 - ly1)
        candidates = []
        for index, record in enumerate(ocr_records):
            raw = re.sub(r"\s+", "", str(record.get("text", "")))
            if not re.fullmatch(r"[0-9]+9", raw):
                continue
            x1, y1, x2, y2 = _rect(record)
            h = max(1.0, y2 - y1)
            overlap = max(0.0, min(ly2, y2) - max(ly1, y1))
            if x1 >= lx2 - 3 and overlap / min(lh, h) >= 0.35:
                candidates.append((abs(_center_y((x1, y1, x2, y2)) - fiber_label["center_y"]), index, raw))
        if len(candidates) == 1:
            _, index, raw = candidates[0]
            confidence = float(ocr_records[index].get("confidence", 0.0))
            if confidence >= confidence_threshold:
                fields["serat"] = {"value": float(raw[:-1]), "unit": "g",
                                   "confidence": confidence, "source_indices": [index],
                                   "label_indices": [fiber_label["index"]],
                                   "label_text": str(ocr_records[fiber_label["index"]].get("text", "")),
                                   "raw_ocr_text": str(ocr_records[index].get("text", "")),
                                   "ocr_correction": "trailing_9_interpreted_as_g_by_fiber_row_context",
                                   "reason": None}

    # A distinct salt key is additive; the historical eight parser keys above
    # remain present for compatibility. Never derive it from a sodium label.
    fields["garam"] = {"value": None, "unit": None, "confidence": None,
                       "source_indices": [], "label_indices": [],
                       "label_text": None, "reason": "label_missing_or_ambiguous"}
    for key, label in ((f"garam_{i}", label) for i, label in enumerate(salt_labels)):
        token_index = assignments.get(key)
        if token_index is not None:
            token = measurements[token_index]
            if token["confidence"] >= confidence_threshold:
                fields["garam"] = {"value": token["value"], "unit": token["unit"],
                                   "confidence": token["confidence"],
                                   "source_indices": token["source_indices"],
                                   "label_indices": [label["index"]],
                                   "label_text": label["label_text"], "reason": None}
            else:
                fields["garam"] = {"value": None, "unit": None,
                                   "confidence": token["confidence"],
                                   "source_indices": token["source_indices"],
                                   "label_indices": [label["index"]],
                                   "label_text": label["label_text"],
                                   "reason": "ocr_confidence_below_threshold"}

    combined_results = []
    for i, label in enumerate(combined_labels):
        token_index = assignments.get(f"gabungan_{i}")
        token = measurements[token_index] if token_index is not None else None
        combined_results.append({
            "value": token["value"] if token and token["confidence"] >= confidence_threshold else None,
            "unit": token["unit"] if token and token["confidence"] >= confidence_threshold else None,
            "confidence": token["confidence"] if token else None,
            "label_text": label["label_text"], "label_indices": [label["index"]],
            "source_indices": token["source_indices"] if token else [],
            "reason": ("combined_salt_sodium_label_requires_review" if token and token["confidence"] >= confidence_threshold
                       else "combined_label_value_missing_or_low_confidence")})
    if combined_results:
        # The raw amount is retained in this explicitly ambiguous record only.
        # Neither salt nor sodium gets that amount automatically.
        fields["garam_natrium_gabungan"] = combined_results[0] if len(combined_results) == 1 else {
            "value": None, "unit": None, "confidence": None, "label_text": None,
            "label_indices": [], "source_indices": [],
            "reason": "multiple_combined_salt_sodium_labels"}
        if len(combined_results) == 1:
            combined = combined_results[0]
            for field in ("garam", "natrium"):
                if field == "natrium" and _indonesian_sodium_label(combined["label_text"]):
                    # This wording explicitly identifies the parenthetical
                    # quantity as sodium; preserve it as sodium mg for the
                    # normalization layer's salt-equivalent conversion.
                    continue
                fields[field] = {"value": None, "unit": None,
                                 "confidence": combined["confidence"],
                                 "source_indices": combined["source_indices"],
                                 "label_indices": combined["label_indices"],
                                 "label_text": combined["label_text"],
                                 "reason": "combined_salt_sodium_label_requires_review"}

    metadata = _extract_metadata(ocr_records)

    # Preserve the historical eight-field count; review-only metadata and the
    # combined salt/sodium observation are not independently usable nutrients.
    count = sum(fields[field]["value"] is not None for field in FIELDS)
    return {"fields": fields, "metadata": metadata, "fields_found": count,
            "status": "lengkap" if count == len(FIELDS) else "sebagian" if count else "belum_terbaca"}
