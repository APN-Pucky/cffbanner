# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

import argparse

import pytest

import cffbanner


def test_registers_argparse_mode_and_adds_citation_flag(capsys):
    parser = argparse.ArgumentParser()
    cffbanner.register_argparse(parser, "demo", citation_banner="Please cite demo.")

    assert "demo" in cffbanner._registry[cffbanner.CitationMode.ARGPARSE]

    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--citation"])

    assert exc_info.value.code == 0
    assert capsys.readouterr().err == "Please cite demo.\n"


def test_parsing_without_the_flag_behaves_normally():
    parser = argparse.ArgumentParser()
    parser.add_argument("positional")
    cffbanner.register_argparse(parser, "demo", citation_banner="Please cite demo.")

    args = parser.parse_args(["value"])

    assert args.positional == "value"
    assert not hasattr(args, "citation")


def test_supports_custom_flag_names(capsys):
    parser = argparse.ArgumentParser()
    cffbanner.register_argparse(
        parser,
        "demo",
        citation_banner="Please cite demo.",
        name_or_flags=("--cite", "-c"),
    )

    with pytest.raises(SystemExit):
        parser.parse_args(["-c"])

    assert capsys.readouterr().err == "Please cite demo.\n"


def test_argparse_integration_without_registering_a_package():
    """register_argparse(parser, None) should add the flag without registering anything."""
    parser = argparse.ArgumentParser()
    cffbanner.register_argparse(parser, None)

    assert all(mode_registry == {} for mode_registry in cffbanner._registry.values())

    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--citation"])

    assert exc_info.value.code == 0


def test_citation_flag_shows_every_argparse_registered_package(capsys):
    """Only one call should add the --citation flag; additional libraries just
    register with CitationMode.ARGPARSE to appear under the same flag."""
    parser = argparse.ArgumentParser()
    cffbanner.register(
        "one",
        citation_banner="Cite one.",
        citation_mode=cffbanner.CitationMode.ARGPARSE,
    )
    cffbanner.register_argparse(parser, "two", citation_banner="Cite two.")

    with pytest.raises(SystemExit):
        parser.parse_args(["--citation"])

    err = capsys.readouterr().err
    assert "Cite one." in err
    assert "Cite two." in err


def test_citation_flag_also_shows_passively_registered_packages(capsys):
    """--citation shows every registered banner, including passive (NONE-mode)
    registrations, not just ones registered through register_argparse."""
    parser = argparse.ArgumentParser()
    cffbanner.register(
        "passive",
        citation_banner="Passive banner.",
        citation_mode=cffbanner.CitationMode.NONE,
    )
    cffbanner.register_argparse(parser, "active", citation_banner="Active banner.")

    with pytest.raises(SystemExit):
        parser.parse_args(["--citation"])

    err = capsys.readouterr().err
    assert "Active banner." in err
    assert "Passive banner." in err


def test_citation_flag_clears_the_registry_to_avoid_a_duplicate_atexit_banner():
    """The action empties the registry after showing it, so that an ATEXIT
    registration doesn't print a second time when the process exits via
    parser.exit() -> sys.exit()."""
    parser = argparse.ArgumentParser()
    cffbanner.register_argparse(parser, "demo", citation_banner="Cite demo.")
    cffbanner.register(
        "other", citation_banner="Other.", citation_mode=cffbanner.CitationMode.ATEXIT
    )

    with pytest.raises(SystemExit):
        parser.parse_args(["--citation"])

    assert all(mode_registry == {} for mode_registry in cffbanner._registry.values())
