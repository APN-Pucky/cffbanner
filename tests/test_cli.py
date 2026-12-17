# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

import os
from email.message import Message

import pytest

import cffbanner
from cffbanner.__main__ import main


def test_own_citation(monkeypatch, capsys):
    monkeypatch.setenv("NO_CITATION", "yes")
    assert main(["--citation"]) == 0
    assert "Neuwirth A.P. cffbanner" in capsys.readouterr().err
    assert os.environ["NO_CITATION"] == "yes"


@pytest.mark.parametrize("mode", cffbanner.CitationMode)
def test_imported_registration_wins_once(mode, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("NO_CITATION", raising=False)
    monkeypatch.syspath_prepend(str(tmp_path))
    name = f"example_{mode.name}"
    package = tmp_path / name
    package.mkdir()
    (package / "__init__.py").write_text(
        "from cffbanner import CitationMode, register\n"
        "register('dependency', 'Other', citation_mode=CitationMode.IMMEDIATE)\n"
        f"register(__name__, 'Custom', citation_mode=CitationMode.{mode.name})\n"
    )
    assert main([name]) == 0
    cffbanner.show()
    assert capsys.readouterr().err == "Custom\n"
    assert "NO_CITATION" not in os.environ


def test_unregistered_package_with_cff(capsys):
    assert main(["pkg_with_cff"]) == 0
    assert "Example Package" in capsys.readouterr().err


def test_distribution_without_import(monkeypatch, capsys):
    meta = Message()
    meta["Name"] = "example-distribution"
    meta["Version"] = "1"
    meta["Author"] = "Jane Doe"
    monkeypatch.setattr(cffbanner, "metadata", lambda name: meta)
    assert main(["example-distribution"]) == 0
    assert "example-distribution" in capsys.readouterr().err


def test_unknown_package(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["missing_example_package"])
    assert exc.value.code == 1
    assert "missing_example_package" in capsys.readouterr().err


@pytest.mark.parametrize("flag", ["--bibtex", "--format=bibtex"])
def test_bibtex_only(flag, capsys):
    assert main(["--citation", flag]) == 0
    out, err = capsys.readouterr()
    assert not err
    assert out.startswith("@misc{cffbanner,\n")
    assert "title = {cffbanner}" in out
    assert out.endswith("}\n")
    assert "If you wish" not in out


def test_format_overrides_imported_banner(tmp_path, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(tmp_path))
    (tmp_path / "custom_export.py").write_text(
        "from cffbanner import register, CitationMode\n"
        "print('Import message')\n"
        "register(__name__, citation_mode=CitationMode.ATEXIT, "
        "citation_banner_format='Custom {apalike}', citation_cff_string='''"
        "cff-version: 1.2.0\nmessage: Cite me\ntitle: Registered work\n"
        "authors:\n  - name: Example\n''')\n"
    )
    assert main(["--bibtex", "custom_export"]) == 0
    out, err = capsys.readouterr()
    assert err == "Import message\n"
    assert out.startswith("@misc{custom_export,\n")
    assert "title = {Registered work}" in out
    assert "Custom" not in out


@pytest.mark.parametrize(
    ("format_name", "prefix"),
    [
        ("cff", "cff-version:"),
        ("ris", "TY  - GEN"),
        ("endnote", "%0"),
        ("apalike", "Doe J."),
        ("preferred", "Doe J."),
    ],
)
def test_export_formats(format_name, prefix, capsys):
    assert main(["pkg_with_cff", "--format", format_name]) == 0
    out, err = capsys.readouterr()
    assert not err
    assert out.startswith(prefix)


def test_default_preserves_custom_banner(capsys):
    cffbanner.register("pkg_with_cff", citation_banner="Custom")
    assert main(["--format=default", "pkg_with_cff"]) == 0
    assert capsys.readouterr() == ("", "Custom\n")


def test_export_uses_cff_even_with_literal_banner(capsys):
    cffbanner.register("pkg_with_cff", citation_banner="Custom")
    assert main(["pkg_with_cff", "--bibtex"]) == 0
    out, err = capsys.readouterr()
    assert not err
    assert out.startswith("@misc{pkg_with_cff,\n")
    assert "Example Package" in out


def test_export_without_citation_data(monkeypatch, capsys):
    monkeypatch.setenv("NO_CITATION", "1")
    cffbanner.register("pkg_without_cff", citation_banner="Custom")
    with pytest.warns(UserWarning), pytest.raises(SystemExit) as exc:
        main(["pkg_without_cff", "--bibtex"])
    assert exc.value.code == 1
    assert not capsys.readouterr().out
