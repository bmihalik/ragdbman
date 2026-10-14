# SPDX-FileCopyrightText: 2026 Bela Istvan MIHALIK
# SPDX-License-Identifier: Apache-2.0

"""Deterministic, explicitly labeled facts and keyword vocabulary."""

import re
from typing import Optional

# Import constants from shared utility module
from .utils import (CURRENCIES, _get_stopwords,
                   validate_date_format, extract_standalone_dates, identify_brand, identify_material)
from .utils_temporal_compliance import (
    extract_installation_date,
    extract_warranty_info,
    extract_compliance_marks,
)

# System fields for internal use - must be exported
# Each field maps to (field_kind, aliases)
SYSTEM_FIELDS = {
    "count": ("number", ["count", "number", "qty", "num"]),
    "date": ("datetime", ["date"]),
    "sku": ("string", ["sku", "product_id", "item_no", "part_no"]),
    "reference_id": ("string", ["ref", "catalog", "model", "mpn"]),
    "price": ("currency", ["price", "cost", "amount"]),
    "total": ("currency", ["total"]),
    "weight": ("number", ["weight", "mass"]),
    "dimension": ("number", ["dimension", "length", "width", "height"]),
    "volume": ("number", ["volume"]),
    "discount_percent": ("percentage", ["discount"]),
    "tax_percent": ("percentage", ["tax"]),
    # Additional extraction field types
    "rating": ("number", ["rating"]),
    "score": ("number", ["score", "rank", "version"]),
    "rank": ("number", ["rank"]),
    "published_date": ("date", []),
    "event_date": ("date", []),
    "created_date": ("date", []),
    "updated_date": ("date", []),
    # Temporal fields (NEW)
    "installation_date": ("datetime", ["installation", "install_date", "commissioned_date"]),
    "warranty_expiry": ("datetime", ["warranty_expiry", "warranty_end", "expires"]),
    "warranty_period_months": ("number", ["warranty_period", "warranty_duration"]),
    # Compliance marks (NEW)
    "compliance_mark": ("string", ["compliance_marks", "certifications"]),  # Complex field for certification marks
}


def candidate_terms(text: str, language: Optional[str] = None) -> list[str]:
    """Extract candidate terms from text, filtering out stopwords."""
    stopwords = _get_stopwords(language if language else None)
    return list(
        dict.fromkeys(
            m.lower() for m in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", text) if m.lower() not in stopwords
        )
    )


def parse_number(text: str, de_style: bool = False) -> float:
    return float(text.replace(".", "").replace(",", ".") if de_style else text.replace(",", ""))


def extract_facts(text: str, locale: str = "en") -> list[dict]:
    facts = []
    de = locale.lower().startswith(("de", "hu"))

    def add(match, name, kind, number=None, date=None, currency=None, unit=None, confidence=0.9):
        # match can be a regex Match object OR a string value (from extracted info dict)
        if isinstance(match, dict):
            raw_value = match.get("raw", "")
            char_start = match.get("matched_at", 0)
            char_end = match.get("matched_to", len(match.get("raw", ""))) + 1
        elif hasattr(match, "start"):
            # It's a Match object
            raw_value = match[0].strip()
            char_start = match.start()
            char_end = match.end()
        else:
            # It's already a string value
            raw_value = str(match).strip()
            char_start = 0
            char_end = len(raw_value) + 1
    
        if name in ("sku", "reference_id") and ":" in raw_value:
            import re as regex_module
            raw_value = regex_module.sub(r"^(?:SKU|sku|product[_\s]*id|item[_\s]*no|part[-_]?no)\s*[:=]\s*", ", ", raw_value, flags=regex_module.IGNORECASE).strip(", ")
    
        facts.append(
            dict(
                field=name,
                kind=kind,
                raw_value=raw_value,
                normalized_number=number,
                normalized_date_utc=date,
                currency_code=currency,
                unit=unit,
                confidence=confidence,
                char_start=char_start,
                char_end=char_end,
            )
        )

    # --- Check for date label keywords BEFORE extracting standalone dates ---
    # This allows us to use specific field names like "published_date" instead of generic "date"
    date_label_keywords = ["published", "event", "created", "updated"]
    
    # Standalone date extraction with format validation (from utils)
    standalone_dates = extract_standalone_dates(text)
    for date_info in standalone_dates:
        if date_info is not None and "matched_at" in date_info:
            raw_value = date_info.get("raw", "")
            validated_date = date_info.get("normalized")
            
            # Check for label keywords before the date to use specific field names
            if validated_date:
                # Look for label keyword anywhere before the date value (case-insensitive)
                matched_at = int(date_info.get("matched_at", 0))
                search_before = max(0, matched_at - 50)  # Search up to 50 chars before
                window_text = text[search_before:matched_at]
                
                # Check if any label keyword is present in the window before the date
                field_name = "date"  # default
                for keyword in date_label_keywords:
                    # Allow for flexible matching like "Published", "Event date", etc.
                    pattern = rf"\b{keyword}(?:\s+.*)?"
                    if re.search(pattern, window_text, re.I):
                        field_name = keyword + "_date"
                        break
                
                add(raw_value, field_name, "datetime", date=validated_date, confidence=date_info.get("confidence", 0.8))

    # --- NEW: Brand name recognition using stopwords infrastructure (from utils) ---
    brands_found = identify_brand(text, locale if locale else None)
    for brand_info in brands_found:
        if brand_info is not None and "matched_at" in brand_info:
            raw_val = text[max(0, brand_info.get("matched_at", 0)) : min(len(text), brand_info.get("matched_at", 0) + 30)].strip()
            add(raw_val, "brand", "string", confidence=brand_info.get("confidence", 0.75))

    # --- NEW: Material/composition field patterns (from utils) ---
    materials_found = identify_material(text)
    for mat_info in materials_found:
        if mat_info is not None and "matched_at" in mat_info:
            raw_val = text[max(0, mat_info.get("matched_at", 0)) - 20 : min(len(text), mat_info.get("matched_at", 0) + 50)]
            add(raw_val, "material", "text", confidence=mat_info.get("confidence", 0.70))

    # Generic numeric field extraction (catch-all "count" with label tolerance)
    count_labels = r"(?:count|number|qty|num|amount|pieces|units?|items)"
    for m in re.finditer(
        rf"\b{count_labels}\s*[:=]?\s*(?:\#|#)?(\d+(?:[.,]\d+)*)",
        text, re.I
    ):
        try:
            add(m, "count", "number", parse_number(m[1], de))
        except ValueError:
            pass

    # Also handle standalone "#NUM" patterns (e.g., "There are #42 items")
    for m in re.finditer(r"\b(?:there|are)\s+\#(\d+(?:[.,]\d+)*)\s*(items?)?", text, re.I):
        try:
            add(m, "count", "number", parse_number(m[1], de))
        except ValueError:
            pass

    # Product ID/SKU extraction patterns - simplified
    sku_patterns = [
        (r"\b(?:SKU|sku)\s*[:=]\s*(?:PART-)?([A-Z0-9_-]{3,15})", "sku", "string"),
        (r"\b(?:product[_\s]*id)\s*[:=]\s*(?:PART-)?([A-Z0-9_-]{3,15})", "sku", "string"),
        (r"\b(?:item[_\s]*no)\s*[:=]\s*([A-Z0-9_-]{3,15})", "sku", "string"),
        # Handle PART-no values without preceding label (e.g., "PART-M5L9: $24.99")
        (r"^PART-([A-Z][A-Z0-9_-]{2,15})(?=\s*[:=]|\s*$|\s*[\W])", "sku", "string"),
    ]

    # Reference ID patterns  
    ref_patterns = [
        (r"\b(?:ref|catalog|model|mpn)\s*[:=]\s*([A-Z][A-Z0-9/_-]{3,20})\b", "reference_id", "string"),
    ]

    for pattern, field_name, kind in sku_patterns:
        for m in re.finditer(pattern, text, re.I):
            add(m, field_name, kind, confidence=0.75)

    for pattern, field_name, kind in ref_patterns:
        for m in re.finditer(pattern, text, re.I):
            add(m, field_name, kind, confidence=0.75)

    # Weight/dimension value extraction (handles both labeled style and unit suffixes)
    
    # Primary: labeled patterns
    for _, pattern, label in [
        ("kg", r"\b(?:weight|mass)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(kg)", "weight"),
        ("g", r"\b(?:weight|mass)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(g)", "weight"),
        ("lb", r"\b(?:weight|mass)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(lb)", "weight"),
        ("oz", r"\b(?:weight|mass)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(oz)", "weight"),
        ("tonne", r"\b(?:weight|mass)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(tonne)", "weight"),
        ("mm", r"\b(?:dimension|_dimension|length|width|height)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(mm)", "dimension"),
        ("cm", r"\b(?:dimension|_dimension|length|width|height)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(cm)", "dimension"),
        ("m", r"\b(?:dimension|_dimension|length|width|height)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(m)", "dimension"),
        ("km", r"\b(?:dimension|_dimension|length)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(km)", "dimension"),
        ("in", r"\b(?:dimension|_dimension|length|width|height)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(in)", "dimension"),
        ("ft", r"\b(?:dimension|_dimension|length|width|height)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(ft)", "dimension"),
        ("yd", r"\b(?:dimension|_dimension|length)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(yd)", "dimension"),
        ("mi", r"\b(?:dimension|_dimension|length)?\s*[:=]\s*(\d+(?:[.,]\d+)*)\s*(mi)", "dimension"),
        ("ml", r"\bvolume[:=]\s*(\d+(?:[.,]\d+)*)\s*(ml)", "volume"),
        ("l|liter", r"\bvolume[:=]\s*(\d+(?:[.,]\d+)*)\s*(l?liter)", "volume"),
        ("gal", r"\b(?:volume)?[:=]\s*(\d+(?:[.,]\d+)*)\s*(gal)", "volume"),
        ("qt", r"\b(?:volume|quart)?[:=]\s*(\d+(?:[.,]\d+)*)\s*(qt)", "volume"),
        ("pt", r"\b(?:volume|pint)?[:=]\s*(\d+(?:[.,]\d+)*)\s*(pt)", "volume"),
    ]:
        for m in re.finditer(pattern, text, re.I):
            try:
                add(m, label, "number", parse_number(m[1], de), unit=m.group(2).lower(), confidence=0.8)
            except (ValueError, AttributeError):
                pass

    # Secondary: raw text with unit suffixes (no label required) - handles both labeled and space-separated formats
    for label_map, pattern in [
        ("dimension", r"\b(?:dimension|_dimension|length|width|height)?\s*[:]?\s*(\d+(?:[.,]\d+)*)\s*(cm|mm|m|in|ft|yd|km|mi)"),
        ("weight", r"\b(?:weight|mass)?\s*[:]?\s*(\d+(?:[.,]\d+)*)\s*(kg|g|lb|oz|tonne)"),
    ]:
        for m in re.finditer(pattern, text, re.I):
            try:
                add(m, label_map, "number", parse_number(m[1], de), unit=m.group(2).lower(), confidence=0.8)
            except (ValueError, AttributeError):
                pass
    
    # Volume: also handle space-separated format without colon (only if 'volume' keyword is present)
    for m in re.finditer(r"\bvolume\s*[:]?\s*(\d+(?:[.,]\d+)*)\s*(ml|l?liter|gal|qt|pt)\b", text, re.I):
        try:
            add(m, "volume", "number", parse_number(m[1], de), unit=m.group(2).lower(), confidence=0.8)
        except (ValueError, AttributeError):
            pass

    # Fallback for generic volume units without labels (e.g., "Capacity: 2.5 liter")
    # Note: Use word boundary before the number to avoid partial matches
    for m in re.finditer(r"(?:\b|volume)[:=]?\s*(\d+(?:[.,]\d+)*)\s*(liter|liters)\b", text, re.I):
        try:
            add(m, "volume", "number", parse_number(m[1], de), unit="liter")
        except (ValueError, AttributeError):
            pass
    for m in re.finditer(r"(?:\b|volume)[:=]?\s*(\d+(?:[.,]\d+)*)\s*(milliliters?|ml)\b", text, re.I):
        try:
            add(m, "volume", "number", parse_number(m[1], de), unit="ml")
        except (ValueError, AttributeError):
            pass

    # --- NEW: Temporal Fields Extraction (Installation Dates and Warranty Info) ---
    # Extract installation/commissioning date
    installation_date = extract_installation_date(text)
    if installation_date:
        add(installation_date, "installation_date", "datetime", confidence=installation_date.get("confidence", 0.85))
        # If we have installation date, also try to compute expiry from warranty period
        if installation_date.get("normalized"):
            expiry_result = extract_warranty_info(text, installation_date.get("normalized"))
            if expiry_result["expiry_date"]:
                add(expiry_result, "warranty_expiry", "datetime", confidence=expiry_result.get("confidence", 0.80))
            if expiry_result["period_months"]:
                add(expiry_result, "warranty_period_months", "number", number=expiry_result["period_months"], 
                     confidence=expiry_result.get("confidence", 0.85))

    # --- NEW: Compliance Marks Extraction ---
    compliance_marks = extract_compliance_marks(text)
    for mark in compliance_marks:
        add(mark.get("matched_text", ""), "compliance_mark", "string", 
             confidence=mark.get("confidence", 0.80))

    # --- Currency and Price extraction patterns ---
    # Handles Euro, Dollar, Pound, Yen symbols with various text formats
    for name, label in [("price", "price|cost"), ("amount", "amount"), ("total", "total")]:
        pattern = (
            rf"\b(?:{label})\s*[:=]?\s*([€$£¥])?\s*([0-9][0-9.,]*[0-9]|[0-9])\s*(EUR|USD|GBP|JPY|€|\$|£|¥)?"
        )
        for m in re.finditer(pattern, text, re.I):
            code = CURRENCIES.get(m[1]) or CURRENCIES.get(m[3]) or (m[3].upper() if m[3] else None)
            try:
                add(m, name, "currency", parse_number(m[2], de), currency=code)
            except ValueError:
                pass

    # Discount and tax percentage extraction
    for label in ["discount", "tax"]:
        for m in re.finditer(rf"\b{label}\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*%", text, re.I):
            value = parse_number(m[1], de)
            add(m, label + "_percent", "percentage", value, unit=str(value / 100))

    # Rating, score, rank, version extraction patterns
    for label in ["rating", "score", "rank", "count", "quantity", "version", "weight", "length"]:
        units = (
            r"(kg|g|lb|oz)\b"
            if label == "weight"
            else r"(mm|cm|km|m|in|ft)\b"
            if label == "length"
            else r"(?!x)"
        )
        for m in re.finditer(rf"\b{label}\s*[:=]?\s*[#v]?(\d+(?:[.,]\d+)*)(?:\s*{units})?", text, re.I):
            try:
                unit = m[2] if m.lastindex and m.lastindex >= 2 else None
                add(m, label, "number", parse_number(m[1], de), unit=unit, confidence=0.85)
            except ValueError:
                continue  # Multi-component versions are not scalar numbers.

    # Date patterns - use standalone date extraction instead of raw regex to reduce hallucinations
    for pattern, _fmt in [
        (r"\b\d{4}-\d{2}-\d{2}\b", "%Y-%m-%d"),
        (r"\b\d{4}/\d{2}/\d{2}\b", "%Y/%m/%d"),
        (r"\b\d{1,2} [A-Z][a-z]+ \d{4}\b", "%d %B %Y"),
        (r"\b[A-Z][a-z]+ \d{1,2},? \d{4}\b", "%B %d %Y"),
    ]:
        for m in re.finditer(pattern, text):
            date_str = m[0].replace(",", "")
            # Validate against known formats using the utility function
            validated_date = validate_date_format(date_str)
            if validated_date:
                # Search for date label keyword (published, event_date, etc.) in surrounding text
                label_match = re.search(
                    r"\b(published|event|created|updated)\s*(?:date)?\s*[:=]?",
                    text[max(0, m.start() - 40):m.start()],
                    re.I,
                )
                field_name = label_match[1].lower() + "_date" if label_match else "date"
                add(m, field_name, "datetime", date=validated_date, confidence=1)

    return facts
