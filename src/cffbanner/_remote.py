# SPDX-FileCopyrightText: 2026-present Alexander Puck Neuwirth <alexander@neuwirth-informatik.de>
#
# SPDX-License-Identifier: MIT

import logging
import re
from functools import cache
from importlib.metadata import PackageMetadata
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

from cffconvert import Citation

_MAX_BYTES = 256 * 1024
_LABELS = {"repository", "source", "source code", "code"}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def discover(meta: PackageMetadata) -> str | None:
    entries = []
    for value in meta.get_all("Project-URL") or []:
        label, _, url = value.partition(",")
        entries.append((label.strip().lower() not in _LABELS, url.strip()))
    entries.append((True, meta.get("Home-page", "")))

    for _, url in sorted(entries, key=lambda entry: entry[0]):
        try:
            parsed = urlsplit(url)
        except ValueError:
            continue
        host = parsed.netloc.lower()
        if parsed.scheme != "https" or host not in {
            "github.com",
            "gitlab.com",
            "codeberg.org",
        }:
            continue
        parts = parsed.path.strip("/").split("/")
        if host == "gitlab.com" and "-" in parts:
            parts = parts[: parts.index("-")]
        elif host != "gitlab.com":
            parts = parts[:2]
        if len(parts) < 2:
            continue
        parts[-1] = parts[-1].removesuffix(".git")
        if all(re.fullmatch(r"[\w.-]+", p) and p not in {".", ".."} for p in parts):
            return fetch(host, "/".join(parts), meta.get("Version", ""))
    return None


def _raw_url(host: str, repo: str, ref: str) -> str:
    if host == "github.com":
        return f"https://raw.githubusercontent.com/{repo}/{ref or 'HEAD'}/CITATION.cff"
    if host == "gitlab.com":
        project = quote(repo, safe="")
        url = f"https://gitlab.com/api/v4/projects/{project}/repository/files/CITATION.cff/raw"
        return f"{url}?ref={ref}" if ref else url
    if ref:
        return f"https://codeberg.org/{repo}/raw/tag/{ref}/CITATION.cff"
    return f"https://codeberg.org/api/v1/repos/{repo}/raw/CITATION.cff"


@cache
def fetch(host: str, repo: str, version: str) -> str | None:
    refs = [""]
    if re.fullmatch(r"[0-9][\w.+-]*", version):
        refs = [f"v{version}", version, ""]
    opener = build_opener(_NoRedirect)
    for ref in refs:
        try:
            with opener.open(_raw_url(host, repo, quote(ref)), timeout=1) as response:
                data = response.read(_MAX_BYTES + 1)
            if len(data) > _MAX_BYTES:
                return None
            text = data.decode("utf-8")
            Citation(text).validate()
            return text
        except HTTPError as error:
            error.close()
            if error.code != 404:
                return None
        except Exception:
            logging.getLogger(__name__).debug(
                "Remote citation unavailable", exc_info=True
            )
            return None
    return None
