# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

from email.message import Message

import yaml

import cffbanner


def make_metadata(**headers: str | list[str]) -> Message:
    """Build a fake importlib.metadata.metadata() result from keyword headers.

    Underscores in keyword names become hyphens (e.g. Home_page -> Home-page) and
    list values are added as repeated headers (e.g. multiple Author-email entries).
    """
    message = Message()
    for key, value in headers.items():
        header_name = key.replace("_", "-")
        if isinstance(value, list):
            for item in value:
                message.add_header(header_name, item)
        else:
            message[header_name] = value
    return message


def test_returns_none_when_distribution_is_not_installed(monkeypatch):
    def raise_not_found(name):
        raise cffbanner.PackageNotFoundError(name)

    monkeypatch.setattr(cffbanner, "metadata", raise_not_found)

    assert cffbanner.generate_cff("does-not-exist") is None


def test_builds_cff_from_author_email_header(monkeypatch):
    meta = make_metadata(
        Name="demo",
        Version="1.0.0",
        **{"Author_email": ["Jane Doe <jane@example.com>"]},
    )
    monkeypatch.setattr(cffbanner, "metadata", lambda name: meta)

    cff_text = cffbanner.generate_cff("demo")

    assert cff_text is not None
    data = yaml.safe_load(cff_text)
    assert data["cff-version"] == "1.2.0"
    assert data["type"] == "software"
    assert data["title"] == "demo"
    assert data["version"] == "1.0.0"
    assert data["authors"] == [{"name": "Jane Doe"}]


def test_falls_back_to_author_header_without_email(monkeypatch):
    meta = make_metadata(Name="demo", Version="1.0.0", Author="Jane Doe")
    monkeypatch.setattr(cffbanner, "metadata", lambda name: meta)

    data = yaml.safe_load(cffbanner.generate_cff("demo"))

    assert data["authors"] == [{"name": "Jane Doe"}]


def test_returns_none_without_any_author_information(monkeypatch):
    meta = make_metadata(Name="demo", Version="1.0.0")
    monkeypatch.setattr(cffbanner, "metadata", lambda name: meta)

    assert cffbanner.generate_cff("demo") is None


def test_includes_optional_fields_when_present(monkeypatch):
    meta = make_metadata(
        Name="demo",
        Version="1.0.0",
        Author="Jane Doe",
        Summary="A demo package.",
        **{"Home_page": "https://example.com/demo", "License_Expression": "MIT"},
    )
    monkeypatch.setattr(cffbanner, "metadata", lambda name: meta)

    data = yaml.safe_load(cffbanner.generate_cff("demo"))

    assert data["abstract"] == "A demo package."
    assert data["url"] == "https://example.com/demo"
    assert data["license"] == "MIT"


def test_omits_optional_fields_when_absent(monkeypatch):
    meta = make_metadata(Name="demo", Version="1.0.0", Author="Jane Doe")
    monkeypatch.setattr(cffbanner, "metadata", lambda name: meta)

    data = yaml.safe_load(cffbanner.generate_cff("demo"))

    assert "abstract" not in data
    assert "url" not in data
    assert "license" not in data
