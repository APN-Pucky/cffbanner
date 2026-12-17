# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

import textwrap

import pytest
from cffconvert import Citation

import cffbanner

SAMPLE_CFF = textwrap.dedent("""\
    cff-version: 1.2.0
    message: "If you use this software, please cite it as below."
    title: "Example Package"
    version: "1.2.3"
    doi: 10.5281/zenodo.1234567
    authors:
      - family-names: "Doe"
        given-names: "Jane"
        orcid: "https://orcid.org/0000-0000-0000-0000"
    """)


class FakeCitation:
    """A duck-typed stand-in for cffconvert.Citation that counts conversions."""

    def __init__(self):
        self.apalike_calls = 0

    def as_apalike(self):
        self.apalike_calls += 1
        return "APALIKE RESULT"


def test_conversions_are_cached_after_first_access():
    fake = FakeCitation()
    context = cffbanner.CitationContext(fake)

    assert context["apalike"] == "APALIKE RESULT"
    assert context["apalike"] == "APALIKE RESULT"

    assert fake.apalike_calls == 1


def test_conversions_not_requested_are_never_computed():
    fake = FakeCitation()
    context = cffbanner.CitationContext(fake)

    context["apalike"]

    assert fake.apalike_calls == 1
    # as_bibtex was never called because {bibtex} was never requested.
    assert "bibtex" not in context


def test_unknown_placeholder_warns_and_returns_a_fallback_instead_of_raising():
    fake = FakeCitation()
    context = cffbanner.CitationContext(fake)

    with pytest.warns(UserWarning, match="not_a_real_placeholder"):
        value = context["not_a_real_placeholder"]

    assert "not_a_real_placeholder" in value


def test_unknown_placeholder_fallback_is_cached_and_does_not_rewarn():
    fake = FakeCitation()
    context = cffbanner.CitationContext(fake)

    with pytest.warns(UserWarning):
        first = context["not_a_real_placeholder"]

    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        second = context["not_a_real_placeholder"]

    assert first == second
    assert "not_a_real_placeholder" in context


@pytest.fixture
def real_context():
    return cffbanner.CitationContext(Citation(SAMPLE_CFF))


@pytest.mark.parametrize(
    ("placeholder", "expected_substring"),
    [
        ("apalike", "Example Package"),
        ("bibtex", "@misc{Example-Package,"),
        ("ris", "TY  - GEN"),
        ("endnote", "%T Example Package"),
        ("codemeta", '"@type": "SoftwareSourceCode"'),
        ("schemaorg", '"@type": "SoftwareSourceCode"'),
        ("zenodo", '"title": "Example Package"'),
        ("cff", "cff-version: 1.2.0"),
    ],
)
def test_real_conversions_are_produced_lazily(
    real_context, placeholder, expected_substring
):
    assert placeholder not in real_context

    result = real_context[placeholder]

    assert expected_substring in result
    assert placeholder in real_context


def test_format_map_renders_a_banner_template(real_context):
    rendered = "Please cite:\n{apalike}".format_map(real_context)

    assert "Example Package" in rendered


def test_default_prefers_paper_and_preserves_software_placeholders():
    text = (
        SAMPLE_CFF
        + """\
preferred-citation:
  type: article
  title: The paper
  authors:
    - family-names: Smith
      given-names: Alex
  date-published: 2026-10-06
  journal: Journal of Open Source Software
  volume: 11
  issue: 126
  start: 11128
  doi: 10.21105/joss.11128
"""
    )
    context = cffbanner.CitationContext(Citation(text))
    banner = cffbanner.DEFAULT_BANNER_FORMAT.format_map(context)
    assert banner.startswith("If you use this software, please cite it as below.\n\n")
    assert "Smith A. (2026). The paper" in banner
    assert "Journal of Open Source Software, 11(126), 11128" in banner
    assert "10.21105/joss.11128" in banner
    assert "Example Package" not in banner
    assert "10.5281" not in banner
    assert cffbanner.simple_banner(context) == banner
    assert "Example Package" in context["apalike"]
    assert "Example Package" in context["bibtex"]


def test_default_without_message_or_usable_preferred_work():
    text = "\n".join(
        line for line in SAMPLE_CFF.splitlines() if not line.startswith("message:")
    )
    context = cffbanner.CitationContext(Citation(text + "\npreferred-citation: {}\n"))
    assert (
        cffbanner.simple_banner(context)
        == f"Please cite this software:\n\n{context['apalike']}"
    )
