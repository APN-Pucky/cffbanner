# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

from __future__ import annotations

import argparse
import atexit
from dataclasses import dataclass
from email.utils import getaddresses
from enum import Enum, auto
from importlib.metadata import PackageNotFoundError, metadata
import os
import sys
from typing import TextIO
from types import ModuleType
from importlib.resources import files
import warnings

import yaml
from collections.abc import Callable
from textwrap import fill

from cffconvert import Citation
from ruamel.yaml.error import YAMLError

_atexit_registered = False

DEFAULT_BANNER_FORMAT = """\
Please cite this software:

{apalike}
"""

def simple_banner(citation: CitationContext) -> str:
    """A minimal example formatter function, equivalent to DEFAULT_BANNER_FORMAT."""
    return f"Please cite this software:\n\n{citation['apalike']}"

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


@dataclass(frozen=True, slots=True)
class CitationBanner:
    banner: str
    stream: TextIO | None = None # None is stderr too, but it may be redirected in course of programm running.

    def show(self) -> None:
        print(
            self.banner,
            file=self.stream if self.stream is not None else sys.stderr,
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

    def __missing__(self, key):
        converter = getattr(self.citation, f"as_{key}", None)
        if converter is None:
            warnings.warn(
                f"No citation data available for placeholder {key!r}.",
                stacklevel=2,
            )
            value = f"[missing citation field: {key}]"
        else:
            value = converter()

        self[key] = value
        return value


BannerFormatter = str | Callable[[CitationContext], str]

def _citations_disabled() -> bool:
    """
    Check env var NO_CITATION if automatic citation prints should be avoided.
    """
    return os.environ.get("NO_CITATION", "").lower() in {
        "1", "true", "yes", "on"
    }

def show() -> None:
    if _citations_disabled():
        return
    for citation in _registry[CitationMode.ATEXIT].values():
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

    authors = [
        {"name": name or email}
        for name, email in getaddresses(
            meta.get_all("Author-email") or []
        )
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

def register(
        package: str | ModuleType,
        citation_banner:str | None = None,
        citation_cff_string:str | None = None,
        citation_mode : CitationMode = CitationMode.NONE,
        citation_cff_filename:str = "CITATION.cff",
        citation_banner_format:BannerFormatter = DEFAULT_BANNER_FORMAT,
        ) -> None:
    name = package if isinstance(package, str) else package.__name__

    if citation_mode == CitationMode.ATEXIT and not _atexit_registered:
        register_atexit()

    if citation_banner is None:
        if citation_cff_string is None:
            try:
                path = files(package).joinpath(citation_cff_filename)
                found = path.is_file()
            except (ModuleNotFoundError, TypeError, OSError):
                found = False

            if found:
                # Parse and store in registry.
                citation_cff_string = path.read_text(encoding="utf-8")
            else:
                citation_cff_string = generate_cff(name)

            if citation_cff_string is None:
                warnings.warn(
                    f"No citation information found for {name!r}.",
                stacklevel=2,
                )
                # Nothing could be discovered: skip registration rather than
                # crash the host application.
                return

        try:
            citation = Citation(citation_cff_string)
        except (ValueError, YAMLError) as error:
            warnings.warn(
                f"Could not parse citation information for {name!r}: {error}",
                stacklevel=2,
            )
            return

        context = CitationContext(citation)
        if isinstance(citation_banner_format, str):
            citation_banner = citation_banner_format.format_map(context)
        else:
            citation_banner = citation_banner_format(context)


    banner = CitationBanner(banner=citation_banner)
    _registry[citation_mode][name] = banner
    if citation_mode == CitationMode.IMMEDIATE and not _citations_disabled():
        banner.show()

def unregister(
    package: str | ModuleType | None = None, # None means unregister all
    citation_mode : CitationMode | None = None, # None means unregister all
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
            for citation in mode_registry.values():
                citation.show()
        unregister()
        parser.exit()

def register_argparse(
    parser: argparse.ArgumentParser,
    package : str | ModuleType,
    *citation_args,
    name_or_flags: tuple[str, ...] = ("--citation",),
    **citation_kwargs,
) -> None:
    if package is not None:
        register(
            package,
            *citation_args,
            citation_mode = CitationMode.ARGPARSE,
            **citation_kwargs,
        )
    parser.add_argument(
        *name_or_flags,
        action=CitationAction,
        default=argparse.SUPPRESS,
        help="Show software citation information and exit.",
    )
