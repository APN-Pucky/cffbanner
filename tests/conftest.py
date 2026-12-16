# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

from unittest.mock import Mock

import pytest

import cffbanner


@pytest.fixture(autouse=True)
def isolated_registry(monkeypatch):
    """Keep each test's registrations and atexit hook isolated from the rest of the suite."""
    monkeypatch.setattr(
        cffbanner, "_registry", {mode: {} for mode in cffbanner.CitationMode}
    )
    monkeypatch.setattr(cffbanner, "_atexit_registered", False)
    monkeypatch.setattr(cffbanner.atexit, "register", Mock())
    yield
