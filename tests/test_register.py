# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

import io

import pkg_with_cff
import pkg_without_cff
import pytest

import cffbanner

NONE = cffbanner.CitationMode.NONE
IMMEDIATE = cffbanner.CitationMode.IMMEDIATE
ATEXIT = cffbanner.CitationMode.ATEXIT


def registered(name: str, mode: cffbanner.CitationMode = NONE) -> str:
    """The banner text registered for `name` under `mode` (default: NONE)."""
    return cffbanner._registry[mode][name].banner


def test_explicit_banner_bypasses_all_discovery():
    # "nonexistent-package" is never imported or looked up: an explicit banner
    # must win outright, without touching resources, metadata or cffconvert.
    cffbanner.register("nonexistent-package", citation_banner="Please cite me.")

    assert registered("nonexistent-package") == "Please cite me."


def test_explicit_cff_string_is_formatted_with_default_format():
    cffbanner.register(
        "demo",
        citation_cff_string=(
            "cff-version: 1.2.0\n"
            "message: Please cite this.\n"
            "title: Demo\n"
            'version: "1.0"\n'
            "authors:\n"
            "  - family-names: Doe\n"
            "    given-names: Jane\n"
        ),
    )

    banner = registered("demo")
    assert "Please cite this software:" in banner
    assert "Doe" in banner


def test_custom_string_format():
    cffbanner.register(
        "demo",
        citation_cff_string=(
            "cff-version: 1.2.0\n"
            "message: Please cite this.\n"
            "title: Demo\n"
            'version: "1.0"\n'
            "authors:\n"
            "  - family-names: Doe\n"
            "    given-names: Jane\n"
        ),
        citation_banner_format="{apalike}\n{bibtex}",
    )

    banner = registered("demo")
    assert "Doe" in banner
    assert "@misc" in banner


def test_custom_callable_function_format():
    def custom_banner(context):
        return f"CUSTOM: {context['apalike']}"

    cffbanner.register(
        "demo",
        citation_cff_string=(
            "cff-version: 1.2.0\n"
            "message: Please cite this.\n"
            "title: Demo\n"
            'version: "1.0"\n'
            "authors:\n"
            "  - family-names: Doe\n"
            "    given-names: Jane\n"
        ),
        citation_banner_format=custom_banner,
    )

    assert registered("demo").startswith("CUSTOM: ")


def test_custom_callable_class_format():
    formatter = cffbanner.CustomBannerFormatter(width=40, include_bibtex=True)
    cffbanner.register(
        "demo",
        citation_cff_string=(
            "cff-version: 1.2.0\n"
            "message: Please cite this.\n"
            "title: Demo\n"
            'version: "1.0"\n'
            "authors:\n"
            "  - family-names: Doe\n"
            "    given-names: Jane\n"
        ),
        citation_banner_format=formatter,
    )

    banner = registered("demo")
    assert "=" * 40 in banner
    assert "@misc" in banner


def test_immediate_mode_shows_banner_at_registration(capsys):
    cffbanner.register(
        "demo",
        citation_banner="Immediate banner.",
        citation_mode=cffbanner.CitationMode.IMMEDIATE,
    )

    assert capsys.readouterr().err == "Immediate banner.\n"


def test_none_mode_does_not_show_automatically(capsys):
    cffbanner.register(
        "demo",
        citation_banner="Silent banner.",
        citation_mode=cffbanner.CitationMode.NONE,
    )

    assert capsys.readouterr().err == ""


def test_atexit_mode_registers_the_exit_hook_once():
    cffbanner.register(
        "demo-a",
        citation_banner="A",
        citation_mode=cffbanner.CitationMode.ATEXIT,
    )
    cffbanner.register(
        "demo-b",
        citation_banner="B",
        citation_mode=cffbanner.CitationMode.ATEXIT,
    )

    assert cffbanner.atexit.register.call_count == 1
    assert cffbanner.atexit.register.call_args.args == (cffbanner.show,)


def test_show_only_displays_atexit_registrations(capsys):
    cffbanner.register(
        "a", citation_banner="A", citation_mode=cffbanner.CitationMode.NONE
    )
    cffbanner.register(
        "b", citation_banner="B", citation_mode=cffbanner.CitationMode.ATEXIT
    )
    cffbanner.register(
        "c", citation_banner="C", citation_mode=cffbanner.CitationMode.IMMEDIATE
    )
    capsys.readouterr()  # discard the immediate banner for "c"

    cffbanner.show()

    assert capsys.readouterr().err == "B\n"


def test_discovers_bundled_citation_cff_resource():
    cffbanner.register(pkg_with_cff.__name__)

    assert "Example Package" in registered(pkg_with_cff.__name__)


def test_accepts_a_module_object_instead_of_a_string():
    cffbanner.register(pkg_with_cff)

    assert "pkg_with_cff" in cffbanner._registry[NONE]


def test_explicit_cff_string_overrides_bundled_resource():
    cffbanner.register(
        pkg_with_cff.__name__,
        citation_cff_string=(
            "cff-version: 1.2.0\n"
            "message: Please cite the override.\n"
            "title: Overridden Title\n"
            'version: "9.9.9"\n'
            "authors:\n"
            "  - family-names: Smith\n"
            "    given-names: Alex\n"
        ),
    )

    banner = registered(pkg_with_cff.__name__)
    assert "Overridden Title" in banner
    assert "Smith" in banner
    assert "Doe" not in banner  # the bundled fixture's author must not leak in.


def test_falls_back_to_distribution_metadata_when_no_cff_is_bundled(
    monkeypatch, recwarn
):
    from email.message import Message

    meta = Message()
    meta["Name"] = "pkg_without_cff"
    meta["Version"] = "0.1.0"
    meta["Author"] = "Jane Doe"
    monkeypatch.setattr(cffbanner, "metadata", lambda name: meta)

    # A successful metadata fallback shouldn't warn -- only a total failure to
    # discover anything should.
    cffbanner.register(pkg_without_cff.__name__)

    assert len(recwarn) == 0
    assert "Jane Doe" in registered(pkg_without_cff.__name__)


def test_multiple_packages_register_independently():
    cffbanner.register("pkg-one", citation_banner="One")
    cffbanner.register("pkg-two", citation_banner="Two")

    assert set(cffbanner._registry[NONE]) == {"pkg-one", "pkg-two"}


def test_registering_the_same_package_and_mode_twice_overwrites_not_duplicates():
    cffbanner.register("pkg-one", citation_banner="First.")
    cffbanner.register("pkg-one", citation_banner="Second.")

    assert len(cffbanner._registry[NONE]) == 1
    assert registered("pkg-one") == "Second."


def test_registering_the_same_package_under_different_modes_keeps_both():
    cffbanner.register("pkg-one", citation_banner="Passive.", citation_mode=NONE)
    cffbanner.register("pkg-one", citation_banner="Immediate.", citation_mode=IMMEDIATE)

    assert registered("pkg-one", NONE) == "Passive."
    assert registered("pkg-one", IMMEDIATE) == "Immediate."


def test_unregister_filters_by_package_name_only():
    cffbanner.register(
        "pkg-one", citation_banner="1-none", citation_mode=cffbanner.CitationMode.NONE
    )
    cffbanner.register(
        "pkg-one",
        citation_banner="1-immediate",
        citation_mode=cffbanner.CitationMode.IMMEDIATE,
    )
    cffbanner.register(
        "pkg-two", citation_banner="2-none", citation_mode=cffbanner.CitationMode.NONE
    )

    cffbanner.unregister("pkg-one")

    assert "pkg-one" not in cffbanner._registry[NONE]
    assert "pkg-one" not in cffbanner._registry[IMMEDIATE]
    assert "pkg-two" in cffbanner._registry[NONE]


def test_unregister_filters_by_mode_only():
    cffbanner.register(
        "pkg-one", citation_banner="1", citation_mode=cffbanner.CitationMode.NONE
    )
    cffbanner.register(
        "pkg-two", citation_banner="2", citation_mode=cffbanner.CitationMode.IMMEDIATE
    )

    cffbanner.unregister(None, cffbanner.CitationMode.NONE)

    assert cffbanner._registry[NONE] == {}
    assert "pkg-two" in cffbanner._registry[IMMEDIATE]


def test_unregister_filters_by_name_and_mode():
    cffbanner.register(
        "pkg-one", citation_banner="1-none", citation_mode=cffbanner.CitationMode.NONE
    )
    cffbanner.register(
        "pkg-one",
        citation_banner="1-immediate",
        citation_mode=cffbanner.CitationMode.IMMEDIATE,
    )
    cffbanner.register(
        "pkg-two", citation_banner="2-none", citation_mode=cffbanner.CitationMode.NONE
    )

    cffbanner.unregister("pkg-one", cffbanner.CitationMode.NONE)

    assert "pkg-one" not in cffbanner._registry[NONE]
    assert "pkg-one" in cffbanner._registry[IMMEDIATE]
    assert "pkg-two" in cffbanner._registry[NONE]


def test_unregister_with_no_filters_clears_everything():
    cffbanner.register("pkg-one", citation_banner="1")
    cffbanner.register(
        "pkg-two", citation_banner="2", citation_mode=cffbanner.CitationMode.IMMEDIATE
    )

    cffbanner.unregister(None, None)

    assert all(mode_registry == {} for mode_registry in cffbanner._registry.values())


def test_citation_banner_dataclass_supports_an_arbitrary_stream():
    stream = io.StringIO()
    banner = cffbanner.CitationBanner(banner="Please cite.", stream=stream)

    banner.show()

    assert stream.getvalue() == "Please cite.\n"


def test_register_warns_and_skips_when_nothing_can_be_discovered():
    """A package with no bundled CITATION.cff and no usable distribution
    metadata at all should warn and skip registration, not crash the caller."""
    with pytest.warns(UserWarning, match="No citation information found"):
        cffbanner.register("sys")

    assert cffbanner._registry[NONE] == {}


def test_register_warns_and_skips_on_malformed_cff_content():
    """A CFF string missing the required cff-version key should warn and skip
    registration, not propagate cffconvert's ValueError."""
    with pytest.warns(UserWarning, match="Could not parse citation information"):
        cffbanner.register("demo", citation_cff_string="title: Demo\n")

    assert cffbanner._registry[NONE] == {}


@pytest.mark.parametrize("content", ["title: Demo\n", "cff-version: 1.2.0\nauthors: ["])
def test_register_warns_and_skips_on_malformed_bundled_cff(
    tmp_path, monkeypatch, content
):
    """Skip both missing CFF versions and invalid YAML in package resources."""
    cff_path = tmp_path / "CITATION.cff"
    cff_path.write_text(content, encoding="utf-8")
    monkeypatch.setattr(cffbanner, "files", lambda package: tmp_path)

    with pytest.warns(UserWarning, match="Could not parse citation information"):
        cffbanner.register("broken_cff_pkg")

    assert cffbanner._registry[NONE] == {}


def test_register_treats_an_unimportable_package_as_not_found(monkeypatch):
    """If files(package) can't even resolve the package, that should be treated
    like "no bundled CITATION.cff" rather than propagating the lookup error."""

    def raise_not_found(package):
        raise ModuleNotFoundError(package)

    monkeypatch.setattr(cffbanner, "files", raise_not_found)

    with pytest.warns(UserWarning, match="No citation information found"):
        cffbanner.register("sys")

    assert cffbanner._registry[NONE] == {}


def test_metadata_fallback_works_for_a_module_object(monkeypatch, recwarn):
    """generate_cff() must be called with the resolved string name, not the raw
    `package` argument, so the metadata fallback also works for a ModuleType."""
    from email.message import Message

    meta = Message()
    meta["Name"] = "pkg_without_cff"
    meta["Version"] = "0.1.0"
    meta["Author"] = "Jane Doe"
    monkeypatch.setattr(cffbanner, "metadata", lambda name: meta)

    cffbanner.register(pkg_without_cff)

    assert len(recwarn) == 0
    assert "Jane Doe" in registered("pkg_without_cff")
