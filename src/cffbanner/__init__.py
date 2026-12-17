# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import argparse
import atexit
import logging
import os
import re
import sys
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from email.utils import getaddresses
from enum import Enum, auto
from functools import cached_property, partial
from importlib.metadata import PackageMetadata, PackageNotFoundError, metadata
from importlib.resources import files
from textwrap import fill
from types import ModuleType
from typing import TextIO

import yaml
from cffconvert import Citation

logger = logging.getLogger(__name__)
_atexit_registered = False

DEFAULT_BANNER_FORMAT = "{message}\n\n{preferred}"


def simple_banner(citation: CitationContext) -> str:
    """A minimal example formatter function, equivalent to DEFAULT_BANNER_FORMAT."""
    return DEFAULT_BANNER_FORMAT.format_map(citation)


@dataclass(frozen=True)
class CustomBannerFormatter:
    width: int = 80
    separator: str = "="
    include_bibtex: bool = False

    def __call__(self, citation: CitationContext) -> str:
        lines = [
            self.separator * self.width,
            "Please cite this software".center(self.width),
            "",
            fill(citation["apalike"], self.width),
        ]

        if self.include_bibtex:
            lines.extend(["", citation["bibtex"]])

        lines.append(self.separator * self.width)

        return "\n".join(lines)


class CitationBanner:
    """Load and cache the banner text on first access."""

    def __init__(
        self,
        banner: str | Callable[[], str],
        stream: TextIO | None = None,
        *,
        render: Callable[[BannerFormatter], str] | None = None,
    ) -> None:
        self._load = banner if callable(banner) else lambda: banner
        self.stream = stream
        self.render = render

    @cached_property
    def banner(self) -> str:
        try:
            return self._load()
        except Exception as error:
            logger.debug("Could not load citation banner", exc_info=True)
            warnings.warn(f"Could not load citation banner: {error}", stacklevel=3)
            return ""

    def show(self) -> None:
        if self.banner:
            print(
                self.banner, file=self.stream if self.stream is not None else sys.stderr
            )


class CitationMode(Enum):
    IMMEDIATE = auto()
    ATEXIT = auto()
    ARGPARSE = auto()
    NONE = auto()


_registry: dict[CitationMode, dict[str, CitationBanner]] = {
    mode: {} for mode in CitationMode
}


class CitationContext(dict):
    def __init__(self, citation: Citation, **kwargs):
        super().__init__(kwargs)
        self.citation = citation

    def _preferred(self) -> str:
        work = self.citation.cffobj.get("preferred-citation")
        if not isinstance(work, dict) or not work.get("title"):
            return self["apalike"]

        # cffconvert formats top-level records and uses date-released for the year.
        record = {"cff-version": "1.2.0", **work}
        if published := work.get("date-published"):
            record["date-released"] = str(published)
        if journal := work.get("journal"):
            details = str(journal)
            if volume := work.get("volume"):
                details += f", {volume}"
            if issue := work.get("issue"):
                details += f"({issue})"
            if start := work.get("start"):
                details += f", {start}"
                if end := work.get("end"):
                    details += f"–{end}"
            record["title"] = f"{str(work['title']).rstrip('.')}. {details}."
        try:
            return Citation(yaml.safe_dump(record)).as_apalike()
        except Exception:
            logger.debug("Could not format preferred citation", exc_info=True)
            return self["apalike"]

    def __missing__(self, key):
        if key == "message":
            message = self.citation.cffobj.get("message")
            self[key] = str(message or "").strip() or "Please cite this software:"
            return self[key]
        if key == "preferred":
            self[key] = self._preferred()
            return self[key]
        converter = getattr(self.citation, f"as_{key}", None)
        if converter is None:
            warnings.warn(
                f"No citation data available for placeholder {key!r}.",
                stacklevel=2,
            )
            value = f"[missing citation field: {key}]"
        elif key == "bibtex":
            name = self.get("package") or self.citation.cffobj.get("title", "")
            reference = re.sub(r"[^a-zA-Z0-9_.-]+", "-", name).strip("-")
            value = converter(reference=reference or "software")
        else:
            value = converter()

        self[key] = value
        return value


BannerFormatter = str | Callable[[CitationContext], str]


def _citations_disabled() -> bool:
    """
    Check env var NO_CITATION if automatic citation prints should be avoided.
    """
    return os.environ.get("NO_CITATION", "").lower() in {"1", "true", "yes", "on"}


def show() -> None:
    if _citations_disabled():
        return
    for citation in list(_registry[CitationMode.ATEXIT].values()):
        citation.show()


def register_atexit() -> None:
    global _atexit_registered

    if not _atexit_registered:
        atexit.register(show)
        _atexit_registered = True


def generate_cff(package: str) -> str | None:
    """
    Fallback if there is no CITATION.cff found.
    """
    try:
        meta = metadata(package)
    except PackageNotFoundError:
        return None

    return _metadata_cff(meta)


def _metadata_cff(meta: PackageMetadata) -> str | None:
    authors = [
        {"name": name or email}
        for name, email in getaddresses(meta.get_all("Author-email") or [])
        if name or email
    ]

    if not authors and meta.get("Author"):
        authors = [{"name": meta["Author"]}]

    if not authors:
        return None

    cff = {
        "cff-version": "1.2.0",
        "message": "Please cite this software.",
        "type": "software",
        "title": meta["Name"],
        "version": meta["Version"],
        "authors": authors,
    }

    if summary := meta.get("Summary"):
        cff["abstract"] = summary

    if url := meta.get("Home-page"):
        cff["url"] = url

    if license := meta.get("License-Expression"):
        cff["license"] = license

    return yaml.safe_dump(cff, sort_keys=False)


def _format_cff(text: str, formatter: BannerFormatter, name: str) -> str:
    context = CitationContext(Citation(text), package=name)
    if isinstance(formatter, str):
        return formatter.format_map(context)
    return formatter(context)


def _distribution_banner(
    meta: PackageMetadata, formatter: BannerFormatter, name: str
) -> str:
    sources = [_metadata_cff]
    if not _citations_disabled():
        from . import _remote

        sources.insert(0, _remote.discover)
    for source in sources:
        try:
            if text := source(meta):
                return _format_cff(text, formatter, name)
        except Exception:
            # Even valid CFF may fail conversion to the requested format.
            logger.debug("Could not resolve citation with %s", source, exc_info=True)
    return ""


def _resolve_banner(
    package: str | ModuleType,
    filename: str,
    text: str | None,
    formatter: BannerFormatter,
) -> str:
    name = package if isinstance(package, str) else package.__name__
    if text is None:
        try:
            root = files(package)
            for candidate in dict.fromkeys((filename, "CITATION.cff")):
                path = root.joinpath(candidate)
                if path.is_file():
                    text = path.read_text(encoding="utf-8")
                    break
        except Exception:
            logger.debug("Could not read local citation for %s", name, exc_info=True)

    if text is None:
        try:
            meta = metadata(name)
        except Exception:
            logger.debug("Could not read metadata for %s", name, exc_info=True)
            warnings.warn(f"No citation information found for {name!r}.", stacklevel=3)
            return ""
        return _distribution_banner(meta, formatter, name)

    try:
        return _format_cff(text, formatter, name)
    except Exception as error:
        logger.debug("Could not format citation for %s", name, exc_info=True)
        warnings.warn(
            f"Could not parse citation information for {name!r}: {error}",
            stacklevel=3,
        )
        return ""


def register(
    package: str | ModuleType,
    citation_banner: str | Callable[[], str] | None = None,
    citation_cff_string: str | None = None,
    citation_mode: CitationMode = CitationMode.NONE,
    citation_cff_filename: str = "CITATION.cff",
    citation_banner_format: BannerFormatter = DEFAULT_BANNER_FORMAT,
) -> None:
    name = package if isinstance(package, str) else package.__name__

    if citation_mode == CitationMode.ATEXIT and not _atexit_registered:
        register_atexit()

    # Keep the citation source available for explicit CLI format overrides.
    render = partial(
        _resolve_banner, package, citation_cff_filename, citation_cff_string
    )
    if citation_banner is None:
        citation_banner = partial(render, citation_banner_format)
    banner = CitationBanner(citation_banner, render=render)
    _registry[citation_mode][name] = banner
    if citation_mode == CitationMode.IMMEDIATE and not _citations_disabled():
        banner.show()


def unregister(
    package: str | ModuleType | None = None,  # None means unregister all
    citation_mode: CitationMode | None = None,  # None means unregister all
):
    if package is None:
        name = None
    else:
        name = package if isinstance(package, str) else package.__name__

    modes = [citation_mode] if citation_mode is not None else list(CitationMode)
    for mode in modes:
        if name is None:
            _registry[mode].clear()
        else:
            _registry[mode].pop(name, None)


class CitationAction(argparse.Action):
    def __init__(self, option_strings, dest, **kwargs):
        super().__init__(
            option_strings,
            dest,
            nargs=0,
            **kwargs,
        )

    def __call__(self, parser, namespace, values, option_string=None):
        for mode_registry in _registry.values():
            for citation in list(mode_registry.values()):
                citation.show()
        unregister()
        parser.exit()


def register_argparse(
    parser: argparse.ArgumentParser,
    package: str | ModuleType,
    *citation_args,
    name_or_flags: tuple[str, ...] = ("--citation",),
    **citation_kwargs,
) -> None:
    if package is not None:
        # Let Python reject any caller-supplied citation_mode.
        register(  # type: ignore[misc]
            package,
            *citation_args,
            citation_mode=CitationMode.ARGPARSE,
            **citation_kwargs,
        )
    parser.add_argument(
        *name_or_flags,
        action=CitationAction,
        default=argparse.SUPPRESS,
        help="Show software citation information and exit.",
    )
