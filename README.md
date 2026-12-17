# cffbanner

Show users how to cite your Python package using its
[`CITATION.cff`](https://citation-file-format.github.io/).

With immediate banners enabled in `pylhe`, users see its preferred citation
as soon as they import it.

```pycon
>>> import pylhe
Please cite the following works when using this software.

Neuwirth A.P., Feickert M., Heinrich L., Rodrigues E. (2026). pylhe: A Lightweight
Python interface to Les Houches Event files. Journal of Open Source Software,
11(126), 11128. DOI: 10.21105/joss.11128
URL: https://joss.theoj.org/papers/10.21105/joss.11128
```

## Show a citation on import

Install cffbanner and add it to your package’s dependencies.

```sh
pip install cffbanner
```

Include `CITATION.cff` beside your package’s `__init__.py` in the wheel.
This lets users cite your package offline.

Add these lines to `__init__.py` to print the banner to stderr on first import.

```python
from cffbanner import CitationMode, register

register(__name__, citation_mode=CitationMode.IMMEDIATE)
```

Use `CitationMode.ATEXIT` to print when Python exits. Omit `citation_mode`
to register silently. For BibTeX output, pass `citation_banner_format="{bibtex}"`.

## What the banner shows

The default banner prints the CFF `message` followed by the
`preferred-citation` when present. For example, a package can ask users to
cite a journal article. Without a preferred work, the banner cites the
software itself.

The default template is `"{message}\n\n{preferred}"`. Use `{apalike}` or
`{bibtex}` in a custom template to cite the software record explicitly.

## How citation discovery works

When a banner is first requested, cffbanner checks these sources in order.

1. An explicit `citation_banner` string or callable.
2. An explicit `citation_cff_string`.
3. A custom file named by `citation_cff_filename` inside the package.
4. The package’s bundled `CITATION.cff`.
5. A remote `CITATION.cff` at the root of the source repository.
6. A CFF record generated from the installed distribution’s metadata.

Citation discovery is lazy. cffbanner waits until the first request for a
banner to search for files, read metadata, parse CFF, and run your formatter.
It caches the result for that registration. Missing or malformed citations
produce warnings at lookup time. With `CitationMode.IMMEDIATE`, the first
request happens during registration unless automatic output is disabled.

For a custom banner, pass a string or a zero-argument function that returns
a string to `register(__name__, citation_banner=load_banner)`. Pass the
function itself so cffbanner can call it on demand.

**Remote lookup is enabled by default.** cffbanner prefers `Project-URL`
entries labeled Repository, Source, Source Code, or Code. It accepts HTTPS URLs on github.com, gitlab.com, and codeberg.org.
It tries the installed version with and without a leading `v`, then the default
branch if the files are missing. Requests can reveal the repository and
installed version to the host. Each request uses a one-second socket timeout,
rejects redirects, and accepts at most 256 KiB. Failed and successful lookups
are cached per repository and version for the life of the process.

Set `NO_CITATION=1` to disable automatic banners and all remote lookups.
Explicit citation requests still use local files, supplied data, and
installed metadata.

## Command-line tools

### Look up a citation

```sh
cffbanner --citation
cffbanner pylhe
```

The first command shows cffbanner’s own citation. The second imports
`pylhe` and prints its registered banner to stderr. If the package hasn't
registered a banner, cffbanner uses the discovery order above. Use a trusted
package name since importing it runs its initialization code.

You can also run `python -m cffbanner` with the same arguments. Importing
cffbanner alone leaves the registry empty.

### Export a citation

```sh
cffbanner pylhe --bibtex > pylhe.bib
cffbanner --format=ris pylhe > pylhe.ris
cffbanner --citation --format=bibtex
```

`--bibtex` is shorthand for `--format=bibtex`. Both write only the software
record’s BibTeX entry to stdout. The package name is the citation key,
so you can use `\cite{pylhe}` in LaTeX. Use `--format=preferred` for the preferred
work as plain text. Other export formats are `apalike`, `cff`, `endnote`,
and `ris`. Exports use the underlying citation data even when a package
provides a custom banner. If no data is available, the command exits with
an error and leaves stdout empty.

`--format=default` preserves the usual banner on stderr.

### Add a CLI flag

```python
import argparse
from cffbanner import register_argparse

parser = argparse.ArgumentParser()
register_argparse(parser, "my_package")
args = parser.parse_args()
```

Replace `my_package` with your package’s import name. Running with
`--citation` prints all registered citations to stderr and exits.

## Run tests offline

The full suite runs without internet access. Remote discovery tests use
mock HTTP responses, so no tests need to be skipped in a network sandbox.
To avoid unrelated pytest plugins that open sockets during startup, run

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest
```

[MIT license](https://spdx.org/licenses/MIT.html)
