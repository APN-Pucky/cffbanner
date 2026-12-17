# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

import argparse
import os
import sys
from contextlib import nullcontext, redirect_stdout
from functools import partial
from importlib import import_module

import cffbanner


def _lookup(name: str, template: str | None) -> cffbanner.CitationBanner | None:
    try:
        package = import_module(name)
    except ImportError as error:
        # A distribution may have a different import name or missing dependencies.
        try:
            meta = cffbanner.metadata(name)
        except cffbanner.PackageNotFoundError:
            raise ValueError(f"Cannot import {name!r}: {error}") from error
        return cffbanner.CitationBanner(
            partial(
                cffbanner._distribution_banner,
                meta,
                template or cffbanner.DEFAULT_BANNER_FORMAT,
                name,
            )
        )

    for banners in cffbanner._registry.values():
        if name in banners:
            banner = banners[name]
            if template is None:
                return banner
            if banner.render is not None:
                return cffbanner.CitationBanner(partial(banner.render, template))

    cffbanner.register(
        package, citation_banner_format=template or cffbanner.DEFAULT_BANNER_FORMAT
    )
    return cffbanner._registry[cffbanner.CitationMode.NONE].get(name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cffbanner", description="Show a Python package's citation banner."
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument(
        "--citation", action="store_true", help="Show cffbanner's own citation."
    )
    target.add_argument(
        "package", nargs="?", help="Import name of the package to cite."
    )
    output = parser.add_mutually_exclusive_group()
    output.add_argument(
        "--format",
        choices=("default", "bibtex", "apalike", "preferred", "cff", "ris", "endnote"),
        default="default",
        help="Print the selected format to stdout or the default banner to stderr.",
    )
    output.add_argument(
        "--bibtex",
        dest="format",
        action="store_const",
        const="bibtex",
        help="Print only BibTeX to stdout (same as --format=bibtex).",
    )
    args = parser.parse_args(argv)
    template = None if args.format == "default" else "{" + args.format + "}"

    # Collect import-time registrations silently, including those of dependencies.
    try:
        previous = os.environ.get("NO_CITATION")
        os.environ["NO_CITATION"] = "1"
        try:
            # Keep package import messages out of machine-readable output.
            with redirect_stdout(sys.stderr) if template else nullcontext():
                banner = _lookup(
                    "cffbanner" if args.citation else args.package, template
                )
        finally:
            if previous is None:
                os.environ.pop("NO_CITATION", None)
            else:
                os.environ["NO_CITATION"] = previous

        if banner is None or not banner.banner:
            parser.exit(
                1, f"{parser.prog}: No citation available for the requested format.\n"
            )
        if template:
            print(banner.banner.rstrip("\n"))
        else:
            banner.show()
        return 0
    except ValueError as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    finally:
        cffbanner.unregister()


if __name__ == "__main__":
    raise SystemExit(main())
