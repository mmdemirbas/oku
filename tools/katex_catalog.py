#!/usr/bin/env python3
"""Regenerate `src/oku/katex_catalog.json` from the pinned KaTeX release.

`oku check` reports a formula KaTeX will refuse, and the most common
refusal is a command KaTeX does not define — `\\Q`, `\\eqref`, `\\ce`
without mhchem. Python cannot run KaTeX, so the check needs the list of
names KaTeX answers to, and the only authority for that list is the
release itself: every function, symbol and macro KaTeX defines appears
in `katex.min.js` as a string literal `"\\\\name"`. Reading those gives a
superset (a few internal names come with them), which is the safe
direction for a warning: a command that is not in it is one KaTeX cannot
draw.

Generated rather than hand-written, and committed rather than read at
check time, so `oku check` answers the same on a fresh clone with no
vendor directory and no network. Re-run it when `_KATEX_VERSION` moves;
`test_math.py` holds the file against the version the CLI pins.

    uv run tools/katex_catalog.py
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "oku" / "katex_catalog.json"
sys.path.insert(0, str(ROOT / "src"))

from oku import cli  # noqa: E402


def katex_source() -> str:
    """The pinned katex.min.js: the vendored copy when it is the pinned
    release, else the CDN's, refused unless its digest is the pin's."""
    pin = cli._KATEX_FILES["katex.min.js"]
    local = cli.vendor_dir() / "katex" / "katex.min.js"
    if local.exists():
        data = local.read_bytes()
    else:
        with urllib.request.urlopen(cli._KATEX_CDN + "katex.min.js", timeout=30) as r:  # noqa: S310 - pinned https CDN
            data = r.read()
    sri = "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode("ascii")
    if sri != pin:
        raise SystemExit(f"katex.min.js is not the pinned release ({sri} != {pin})")
    return data.decode("utf-8")


def commands(js: str) -> list[str]:
    names = set(re.findall(r"[\"']\\\\([A-Za-z]+)\*?[\"']", js))
    return sorted(names)


def main() -> int:
    names = commands(katex_source())
    OUT.write_text(
        json.dumps({"katex": cli._KATEX_VERSION, "commands": names}, indent=0, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {OUT.relative_to(ROOT)}: {len(names)} commands, katex {cli._KATEX_VERSION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
