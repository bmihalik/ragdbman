# SPDX-FileCopyrightText: 2026 Bela Istvan MIHALIK
# SPDX-License-Identifier: Apache-2.0

"""Utility functions for ragdbman."""

from dateutil.parser import parse
from datetime import datetime
from typing import Optional


def safe_parse_date(date_string: str) -> Optional[datetime]:
    """
    Attempts to parse a date string using robust date parsing library.

    Args:
        date_string: The string suspected to contain a date.

    Returns:
        A datetime object if successful, otherwise None.
    """
    if not date_string:
        return None
    try:
        # dateutil.parser.parse is highly flexible and handles most common formats.
        dt = parse(date_string)
        return dt
    except ValueError:
        # If parsing fails, it's not a date we can handle.
        return None
    except OverflowError:
        # Handle dates outside standard datetime range.
        return None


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


# Reverse mapping for common symbols (used in metadata.py)
COMMON_SYMBOLS = {
    r"\$": ["USD", "CAD", "MXN", "BRL", "AUD", "NZD"],
    "€": ["EUR"],
    "£": ["GBP", "SHP", "GGP", "IMR", "JEP"],
    "¥": ["JPY", "CNY", "HKD", "SGD", "KRW", "TWD"],
    r"\u20b9": ["INR"],  # Indian Rupee
}

# Common stopwords for term extraction
STOPWORDS = set(
    "the and for with that this from have has are was were will would could should into "
    "your you our their its not".split()
)

# Field type mappings and alias suggestions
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
