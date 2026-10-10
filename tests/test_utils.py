# SPDX-FileCopyrightText: 2026 Bela Istvan MIHALIK
# SPDX-License-Identifier: Apache-2.0

"""Tests for ragdbman.utils.CURRENCIES currency mapping."""

import pytest

from ragdbman.utils import CURRENCIES, COMMON_SYMBOLS


class TestCURRENCIES:
    """Test CURRENCIES currency symbol mapping."""

    def test_usd_codes(self):
        """All USD symbol variants map to 'USD'."""
        assert CURRENCIES["$"] == "USD"
        assert CURRENCIES["U.S.$"] == "USD"
        assert CURRENCIES["US$"] == "USD"
        assert CURRENCIES["US Dllr"] == "USD"
        assert CURRENCIES["U.S. Dollar"] == "USD"
        assert CURRENCIES["Dollars"] == "USD"

    def test_eur_codes(self):
        """All EUR symbol variants map to 'EUR'."""
        assert CURRENCIES["€"] == "EUR"
        assert CURRENCIES["Euros"] == "EUR"

    def test_gbp_codes(self):
        """All GBP symbol variants map to 'GBP'."""
        assert CURRENCIES["£"] == "GBP"
        assert CURRENCIES["UK\\£"] == "GBP"

    def test_jpy_code(self):
        """Japanese Yen maps to JPY."""
        assert CURRENCIES["¥"] == "JPY"

    def test_aud_raw_string_key(self):
        """Australian Dollar uses raw string key 'A\\$'."""
        assert CURRENCIES[r"A\\$"] == "AUD"

    def test_nzd_code_entry(self):
        """New Zealand Dollar exists via code entry (from ADDITIONAL_CURRENCIES)."""
        assert CURRENCIES["NZD"] == "NZD"

    def test_cny_unicode_key(self):
        """Chinese Yuan maps to CNY via unicode key."""
        assert CURRENCIES[r"\u20b0"] == "CNY"

    def test_common_currencies_exist(self):
        """Major currency codes are present as self-referencing entries."""
        common = {"USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"}
        assert all(code in CURRENCIES for code in common)

    def test_currency_codes_are_idempotent(self):
        """A currency code maps to itself."""
        for code in ["USD", "EUR", "GBP", "JPY", "CHF"]:
            assert CURRENCIES[code] == code

    def test_total_currency_count(self):
        """Check that we have a reasonable number of currency mappings."""
        expected_min = 40  # ~25 symbol variants + ~15 code-only entries
        assert len(CURRENCIES) >= expected_min

    def test_safe_parse_date_exists(self):
        """Ensure safe_parse_date function is importable."""
        from ragdbman.utils import safe_parse_date
        result = safe_parse_date("2026-01-01")
        assert result is not None


class TestCOMMON_SYMBOLS:
    """Test COMMON_SYMBOLS reverse mapping."""

    def test_common_symbols_has_entries(self):
        """Common symbols dict has expected entries with raw string key."""
        # r"\$" is a raw string containing literal backslash and dollar sign
        assert r"\$" in COMMON_SYMBOLS
        # Check that it maps to list of currencies for disambiguation
        usd_candidates = COMMON_SYMBOLS[r"\$"]
        assert "USD" in usd_candidates
        assert "CAD" in usd_candidates
        assert "AUD" in usd_candidates
        assert "NZD" in usd_candidates
