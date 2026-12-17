# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

import argparse
from email.message import Message
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError, URLError
from urllib.request import HTTPSHandler
from urllib.response import addinfourl

import pytest

import cffbanner
from cffbanner import CitationMode, _remote
from cffbanner.__main__ import main

PACKAGE = "pkg_without_cff"
CFF = (Path(__file__).parent / "fixtures/pkg_with_cff/CITATION.cff").read_bytes()


@pytest.fixture
def meta(monkeypatch):
    data = Message()
    data["Name"] = PACKAGE
    data["Version"] = "1.0"
    data["Author"] = "Local Author"
    data["Project-URL"] = "Issues, https://github.com/wrong/repo/issues"
    data["Project-URL"] = "Source, https://github.com/team/demo.git"
    monkeypatch.setattr(cffbanner, "metadata", lambda name: data)
    return data


@pytest.fixture
def request_file(monkeypatch, meta):
    monkeypatch.delenv("NO_CITATION", raising=False)
    _remote.fetch.cache_clear()
    opener = Mock()
    opener.open.return_value = BytesIO(CFF)
    monkeypatch.setattr(_remote, "build_opener", lambda handler: opener)
    yield opener.open
    _remote.fetch.cache_clear()


def test_local_and_explicit_take_priority(request_file, capsys):
    for package, text in [("pkg_with_cff", None), (PACKAGE, CFF.decode())]:
        cffbanner.register(
            package, citation_cff_string=text, citation_mode=CitationMode.IMMEDIATE
        )
    assert capsys.readouterr().err.count("Example Package") == 2
    request_file.assert_not_called()


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        (
            "Repository, https://github.com/team/demo.git/",
            "https://raw.githubusercontent.com/team/demo/v1.0/CITATION.cff",
        ),
        (
            "Source Code, https://gitlab.com/group/team/demo",
            "https://gitlab.com/api/v4/projects/group%2Fteam%2Fdemo/repository/files/CITATION.cff/raw?ref=v1.0",
        ),
        (
            "Code, https://codeberg.org/team/demo",
            "https://codeberg.org/team/demo/raw/tag/v1.0/CITATION.cff",
        ),
    ],
)
def test_repository_priority_and_lazy_fetch(
    meta, request_file, capsys, entry, expected
):
    del meta["Project-URL"]
    meta["Project-URL"] = "Documentation, https://github.com/wrong/repo"
    meta["Project-URL"] = entry
    del meta["Author"]
    cffbanner.register(
        PACKAGE,
        citation_mode=CitationMode.ATEXIT,
        citation_banner_format="Cite {apalike}",
    )
    request_file.assert_not_called()
    cffbanner.show()
    assert "Cite Doe" in capsys.readouterr().err
    request_file.assert_called_once_with(expected, timeout=1)


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/team/demo",
        "https://github.com.evil.example/team/demo",
        "https://github.com@evil.example/team/demo",
        "https://gitlab.example/team/demo",
        "https://github.com/../demo",
        "https://[broken",
    ],
)
def test_unrecognized_urls(meta, request_file, url, capsys):
    del meta["Project-URL"]
    meta["Project-URL"] = f"Source, {url}"
    cffbanner.register(PACKAGE, citation_mode=CitationMode.IMMEDIATE)
    assert "Local Author" in capsys.readouterr().err
    request_file.assert_not_called()


def missing():
    return HTTPError("https://github.com", 404, "missing", Message(), None)


def test_release_tags_then_default_branch_and_cache(request_file, capsys):
    request_file.side_effect = [missing(), missing(), BytesIO(CFF)]
    for _ in range(2):
        assert main([PACKAGE]) == 0
    assert capsys.readouterr().err.count("Example Package") == 2
    assert [call.args[0] for call in request_file.call_args_list] == [
        f"https://raw.githubusercontent.com/team/demo/{ref}/CITATION.cff"
        for ref in ("v1.0", "1.0", "HEAD")
    ]


@pytest.mark.parametrize(
    "failure",
    [
        TimeoutError(),
        URLError("offline"),
        HTTPError("url", 403, "denied", Message(), None),
        BytesIO(b"cff-version: 1.2.0\nauthors: ["),
        BytesIO(b"cff-version: 1.2.0\n"),
        BytesIO(b"\xff"),
        BytesIO(CFF + b" " * _remote._MAX_BYTES),
    ],
    ids=["timeout", "offline", "http", "yaml", "invalid-cff", "encoding", "oversize"],
)
def test_failed_fetch_cached_across_modes(request_file, failure, capsys):
    request_file.side_effect = [failure]
    cffbanner.register(PACKAGE, citation_mode=CitationMode.IMMEDIATE)
    cffbanner.register(PACKAGE, citation_mode=CitationMode.ATEXIT)
    cffbanner.show()
    assert capsys.readouterr().err.count("Local Author") == 2
    request_file.assert_called_once()


def test_missing_on_all_refs(request_file, capsys):
    request_file.side_effect = [missing(), missing(), missing()]
    assert main(["example-distribution"]) == 0
    assert "Local Author" in capsys.readouterr().err
    assert request_file.call_count == 3


def test_disabled_skips_discovery_but_explicit_requests_work(
    monkeypatch, request_file, capsys
):
    monkeypatch.setenv("NO_CITATION", "on")
    files = Mock(wraps=cffbanner.files)
    monkeypatch.setattr(cffbanner, "files", files)
    parser = argparse.ArgumentParser()
    cffbanner.register_argparse(parser, PACKAGE)
    cffbanner.register("pkg_with_cff", citation_mode=CitationMode.IMMEDIATE)
    cffbanner.show()
    files.assert_not_called()
    assert not capsys.readouterr().err
    with pytest.raises(SystemExit):
        parser.parse_args(["--citation"])
    output = capsys.readouterr().err
    assert "Local Author" in output and "Example Package" in output
    assert main([PACKAGE]) == 0
    assert "Local Author" in capsys.readouterr().err
    request_file.assert_not_called()


def test_redirect_is_not_followed(meta, monkeypatch, capsys):
    monkeypatch.delenv("NO_CITATION", raising=False)
    del meta["Project-URL"]
    meta["Project-URL"] = "Source, https://github.com/team/redirect"
    headers = Message()
    headers["Location"] = "https://example.org/CITATION.cff"
    redirect = addinfourl(BytesIO(), headers, "https://raw.githubusercontent.com", 302)
    redirect.msg = "Found"
    send = Mock(return_value=redirect)
    monkeypatch.setattr(HTTPSHandler, "https_open", send)
    cffbanner.register(PACKAGE, citation_mode=CitationMode.IMMEDIATE)
    send.assert_called_once()
    assert "Local Author" in capsys.readouterr().err


def test_disable_after_registration(monkeypatch, request_file, capsys):
    cffbanner.register(PACKAGE, citation_mode=CitationMode.ATEXIT)
    monkeypatch.setenv("NO_CITATION", "1")
    cffbanner.show()
    request_file.assert_not_called()
    assert not capsys.readouterr().err
    monkeypatch.delenv("NO_CITATION")
    cffbanner.show()
    request_file.assert_called_once()
    assert "Example Package" in capsys.readouterr().err


def test_custom_file_before_bundled_file(tmp_path, monkeypatch, request_file, capsys):
    monkeypatch.setattr(cffbanner, "files", lambda package: tmp_path)
    (tmp_path / "CITATION.cff").write_bytes(CFF)
    (tmp_path / "custom.cff").write_bytes(CFF.replace(b"Example Package", b"Custom"))
    cffbanner.register(
        PACKAGE,
        citation_cff_filename="custom.cff",
        citation_mode=CitationMode.IMMEDIATE,
    )
    assert "Custom" in capsys.readouterr().err
    request_file.assert_not_called()
