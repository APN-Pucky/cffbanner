# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

import io
import sys

import cffbanner


def test_show_writes_to_explicit_stream():
    stream = io.StringIO()
    banner = cffbanner.CitationBanner(banner="Please cite demo.", stream=stream)

    banner.show()

    assert stream.getvalue() == "Please cite demo.\n"


def test_show_defaults_to_stderr(capsys):
    banner = cffbanner.CitationBanner(banner="Please cite demo.")

    banner.show()

    captured = capsys.readouterr()
    assert captured.err == "Please cite demo.\n"
    assert captured.out == ""


def test_default_stream_is_resolved_at_call_time(monkeypatch):
    """A banner with no explicit stream must honor sys.stderr being swapped later."""
    banner = cffbanner.CitationBanner(banner="Please cite demo.")

    redirected = io.StringIO()
    monkeypatch.setattr(sys, "stderr", redirected)

    banner.show()

    assert redirected.getvalue() == "Please cite demo.\n"
