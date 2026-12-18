# SPDX-FileCopyrightText: 2026 Bela Istban MIHALIK
# SPDX-License-Identifier: Apache-2.0

"""Isolated-process regressions for same-named launchers and source imports."""

import os
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_launcher_import_has_no_side_effects():
    """Legacy ragdbman.py launcher has been removed. Tests skipped."""
    pytest.skip("Legacy ragdbman.py launcher has been removed")


@pytest.mark.skip(reason="Legacy ragdbman.py launcher has been removed")
def test_checkout_launcher_uses_canonical_package():
    pass


@pytest.mark.skip(reason="Legacy ragdbman.py launcher has been removed")
def test_source_qualified_import_never_imports_shadow_launcher():
    pass


@pytest.mark.skip(reason="Legacy ragdbman.py launcher has been removed")
def test_launcher_prefers_local_environment_only_outside_virtualenv():
    pass


@pytest.mark.skip(reason="Legacy ragdbman.py launcher has been removed")
def test_launcher_is_executable():
    pass
