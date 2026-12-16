# cffbanner

Show users how to cite your Python package using its
[`CITATION.cff`](https://citation-file-format.github.io/).

```sh
pip install cffbanner
```

Include `CITATION.cff` beside your package’s `__init__.py` in the wheel.
If the file is missing, cffbanner tries the installed package metadata.

## Show a citation at exit

Add this to `__init__.py` to print the citation to stderr when Python exits.

```python
from cffbanner import CitationMode, register

register(__name__, citation_mode=CitationMode.ATEXIT)
```

Use `CitationMode.IMMEDIATE` to print on registration. Omit `citation_mode`
to register silently. For BibTeX output, pass `citation_banner_format="{bibtex}"`.

## Add a CLI flag

```python
import argparse
from cffbanner import register_argparse

parser = argparse.ArgumentParser()
register_argparse(parser, "my_package")
args = parser.parse_args()
```

Replace `my_package` with your package’s import name. Running with
`--citation` prints all registered citations to stderr and exits.

Set `NO_CITATION=1` to silence automatic output. Explicit `--citation` requests still work.

[MIT license](https://spdx.org/licenses/MIT.html)
