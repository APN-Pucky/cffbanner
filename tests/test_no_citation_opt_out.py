# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

import argparse

import pytest

import cffbanner


def test_disabled_is_false_by_default(monkeypatch):
    monkeypatch.delenv("NO_CITATION", raising=False)
    assert cffbanner._citations_disabled() is False


@pytest.mark.parametrize("value", ["1", "true", "yes", "on", "TRUE", "On"])
def test_disabled_is_true_for_recognized_values(monkeypatch, value):
    monkeypatch.setenv("NO_CITATION", value)
    assert cffbanner._citations_disabled() is True


@pytest.mark.parametrize("value", ["0", "", "false", "no", "off", "random"])
def test_disabled_is_false_for_unrecognized_values(monkeypatch, value):
    monkeypatch.setenv("NO_CITATION", value)
    assert cffbanner._citations_disabled() is False


def test_immediate_mode_is_suppressed(monkeypatch, capsys):
    monkeypatch.setenv("NO_CITATION", "1")

    cffbanner.register(
        "demo",
        citation_banner="Immediate banner.",
        citation_mode=cffbanner.CitationMode.IMMEDIATE,
    )

    assert capsys.readouterr().err == ""
    # Registration itself still happens -- only display is suppressed.
    assert "demo" in cffbanner._registry[cffbanner.CitationMode.IMMEDIATE]


def test_atexit_mode_is_suppressed(monkeypatch, capsys):
    cffbanner.register(
        "demo",
        citation_banner="Exit banner.",
        citation_mode=cffbanner.CitationMode.ATEXIT,
    )

    monkeypatch.setenv("NO_CITATION", "1")
    cffbanner.show()

    assert capsys.readouterr().err == ""


def test_opt_out_is_resolved_at_display_time_not_registration_time(monkeypatch, capsys):
    """Setting NO_CITATION after registration still suppresses the exit banner,
    and unsetting it again lets a later one through."""
    cffbanner.register(
        "demo",
        citation_banner="Exit banner.",
        citation_mode=cffbanner.CitationMode.ATEXIT,
    )

    monkeypatch.setenv("NO_CITATION", "1")
    cffbanner.show()
    assert capsys.readouterr().err == ""

    monkeypatch.delenv("NO_CITATION")
    cffbanner.show()
    assert capsys.readouterr().err == "Exit banner.\n"


def test_explicit_citation_flag_is_not_suppressed(monkeypatch, capsys):
    monkeypatch.setenv("NO_CITATION", "1")

    parser = argparse.ArgumentParser()
    cffbanner.register_argparse(parser, "demo", citation_banner="Please cite demo.")

    with pytest.raises(SystemExit):
        parser.parse_args(["--citation"])

    assert capsys.readouterr().err == "Please cite demo.\n"


def test_explicit_show_call_is_not_suppressed(monkeypatch, capsys):
    monkeypatch.setenv("NO_CITATION", "1")

    banner = cffbanner.CitationBanner(banner="Please cite demo.")
    banner.show()

    assert capsys.readouterr().err == "Please cite demo.\n"
