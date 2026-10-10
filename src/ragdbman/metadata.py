# SPDX-FileCopyrightText: 2026 Bela Istvan MIHALIK
# SPDX-License-Identifier: Apache-2.0

"""Deterministic, explicitly labeled facts and keyword vocabulary."""

import re
from datetime import datetime
from typing import Optional

# Utility function for robust date parsing (previously in utils.py)
def _safe_parse_date(date_string: str) -> Optional[datetime]:
    """Attempts to parse a date string using flexible date parsing.
    
    Uses dateutil.parser.parse with graceful fallback handling.
    Returns None if the date cannot be parsed.
    """
    if not date_string:
        return None
    try:
        # dateutil.parser.parse is highly flexible and handles most common formats.
        import dateutil.parser
        dt = dateutil.parser.parse(date_string)
        return dt
    except (ValueError, OverflowError):
        # If parsing fails, it's not a date we can handle.
        return None

STOPWORDS = set(
    "the and for with that this from have has are was were will would could should into "
    "your you our their its not".split()
)
# Comprehensive currency symbols to 3-letter codes mapping
# Uses raw strings for regex special characters and actual Unicode symbols
CURRENCIES = {
    # US Dollar variants - use actual $ symbol
    "$": "USD",
    "U.S.$": "USD",
    "US$": "USD",
    "US Dllr": "USD",
    "U.S. Dollar": "USD",
    "Dollars": "USD",

    # Canadian Dollar - use text labels for disambiguation  
    "CA\\$": "CAD",
    "Can\\$": "CAD",
    "Canadian Dollar": "CAD",

    # Eurozone - actual Unicode character
    "€": "EUR",
    "EUR €": "EUR",
    "Euros": "EUR",

    # British Pound
    "£": "GBP",
    "UK\\£": "GBP",
    "Great Britain \\£": "GBP",

    # Japanese Yen  
    "¥": "JPY",
    r"\u00a5": "JPY",
    "Japanese Yen": "JPY",

    # Australian Dollar (uses A$ label for disambiguation)
    r"A\\$": "AUD",  # Must use raw string to avoid invalid escape warning

    # Norwegian, Danish, Swedish Krona
    "NOK kr": "NOK",
    "SEK kr": "SEK",
    "kr": "DKK",

    # Swiss Franc
    "CHF CHF": "CHF",

    # Additional major currencies with symbols
    r"\u20bd": "RUB",  # Russian Ruble (₽)
    r"\u20ac": "EUR",  # Euro (alternate)
    r"\u00a3": "GBP",  # Pound alternate

    # Indian Rupee  
    r"\u20b9": "INR",

    # Chinese Yuan
    r"\u20b0": "CNY",  # CN¥
}

# Additional currencies without symbols (code-only matching)
ADDITIONAL_CURRENCIES = {
    "EUR": "EUR",
    "USD": "USD", 
    "GBP": "GBP",
    "JPY": "JPY",
    "CHF": "CHF",
    "CAD": "CAD",
    "AUD": "AUD",
    "NZD": "NZD",
    "SEK": "SEK",
    "NOK": "NOK",
    "DKK": "DKK",
    "PLN": "PLN",
    "CZK": "CZK",
    "HUF": "HUF",
    "RON": "RON",
    "BGN": "BGN",
    "HRK": "HRK",
    "RSD": "RSD",
    "ISK": "ISK",
    "TRY": "TRY",
    "AED": "AED",
    "SAR": "SAR",
    "EGP": "EGP",
    "ILS": "ILS",
    "KRW": "KRW",
    "IDR": "IDR",
    "THB": "THB",
    "MYR": "MYR",
    "SGD": "SGD",
    "PHP": "PHP",
    "VND": "VND",
    "ZAR": "ZAR",
}

# Merge additional currencies into main dictionary
CURRENCIES.update(ADDITIONAL_CURRENCIES)
SYSTEM_FIELDS = {
    "price": ("currency", ["cost"]),
    "amount": ("currency", []),
    "total": ("currency", []),
    "discount_percent": ("percentage", ["discount"]),
    "tax_percent": ("percentage", ["tax"]),
    **{
        name: ("number", [])
        for name in ("rating", "score", "rank", "count", "quantity", "version", "weight", "length")
    },
    **{
        name: ("date", [])
        for name in ("date", "published_date", "event_date", "created_date", "updated_date")
    },
}


def candidate_terms(text: str) -> list[str]:
    return list(
        dict.fromkeys(
            m.lower() for m in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", text) if m.lower() not in STOPWORDS
        )
    )


def parse_number(text: str, de_style: bool = False) -> float:
    return float(text.replace(".", "").replace(",", ".") if de_style else text.replace(",", ""))


def extract_facts(text: str, locale: str = "en") -> list[dict]:
    facts = []
    de = locale.lower().startswith(("de", "hu"))

    def add(match, name, kind, number=None, date=None, currency=None, unit=None, confidence=0.9):
        facts.append(
            dict(
                field=name,
                kind=kind,
                raw_value=match[0].strip(),
                normalized_number=number,
                normalized_date_utc=date,
                currency_code=currency,
                unit=unit,
                confidence=confidence,
                char_start=match.start(),
                char_end=match.end(),
            )
        )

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
    for label in ["discount", "tax"]:
        for m in re.finditer(rf"\b{label}\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*%", text, re.I):
            value = parse_number(m[1], de)
            add(m, label + "_percent", "percentage", value, unit=str(value / 100))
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
    patterns = [
        (r"\b\d{4}-\d{2}-\d{2}\b", "%Y-%m-%d"),
        (r"\b\d{4}/\d{2}/\d{2}\b", "%Y/%m/%d"),
        (r"\b\d{1,2} [A-Z][a-z]+ \d{4}\b", "%d %B %Y"),
        (r"\b[A-Z][a-z]+ \d{1,2},? \d{4}\b", "%B %d %Y"),
    ]
    for pattern, fmt in patterns:
        for m in re.finditer(pattern, text):
            date_str = m[0].replace(",", "")
            # Use the robust date parsing utility instead of strptime()
            dt = _safe_parse_date(date_str)
            if dt is not None:
                # Search for date label keyword (published, event_date, etc.) in surrounding text
                label = re.search(
                    r"\b(published|event|created|updated)\s*(?:date)?\s*[:=]?\s*$",
                    text[max(0, m.start() - 40) : m.start()],
                    re.I,
                )
                field_name = label[1].lower() + "_date" if label else "date"
                add(m, field_name, "date", date=dt.strftime("%Y-%m-%dT00:00:00Z"), confidence=1)
    return facts
