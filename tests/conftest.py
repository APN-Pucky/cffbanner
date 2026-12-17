# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

import socket
from unittest.mock import Mock

import pytest

import cffbanner


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Fail before a real DNS lookup or connection can reach the sandbox."""

    def unexpected_network(*args, **kwargs):
        # pytest.fail bypasses the normal fallback on network exceptions.
        pytest.fail("Unexpected network access. Mock the HTTP response in this test.")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected_network)
    monkeypatch.setattr(socket.socket, "connect", unexpected_network)
    monkeypatch.setattr(socket.socket, "connect_ex", unexpected_network)


@pytest.fixture(autouse=True)
def isolated_registry(monkeypatch):
    """Keep each test's registrations and atexit hook isolated from the rest of the suite."""
    monkeypatch.delenv("NO_CITATION", raising=False)
    monkeypatch.setattr(
        cffbanner, "_registry", {mode: {} for mode in cffbanner.CitationMode}
    )
    monkeypatch.setattr(cffbanner, "_atexit_registered", False)
    monkeypatch.setattr(cffbanner.atexit, "register", Mock())
    yield
