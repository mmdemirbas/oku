#!/usr/bin/env python3
"""Give every page of the assembled Pages tree its public address.

    site_addresses.py <out-dir>

`site/sitemap.xml` is written with the landing page and names that page only,
and the documentation under `docs/` is built in CI. After the two are
assembled, this lists every page in `sitemap.xml` and adds a canonical link to
the pages that have none. The address the site is served from is read from the
`Sitemap:` line of `<out-dir>/robots.txt`, so it is written in one place.
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

# Kit files, the search index and images are not pages.
_SKIP_DIRS = {"_oku", "pagefind", "assets"}
_HEAD_RE = re.compile(r"<head\b[^>]*>", re.I)


def base_url(out: Path) -> str:
    for line in (out / "robots.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("Sitemap:") and line.rstrip().endswith("sitemap.xml"):
            return line.split(":", 1)[1].strip().removesuffix("sitemap.xml")
    raise SystemExit(f"{out / 'robots.txt'}: no `Sitemap: <base>sitemap.xml` line")


def pages(out: Path) -> list[tuple[str, Path]]:
    """`(address below the base, file)` for every page, sorted by address."""
    found = []
    for page in out.rglob("*.html"):
        rel = page.relative_to(out)
        if _SKIP_DIRS.intersection(rel.parts[:-1]):
            continue
        if 'http-equiv="refresh"' in page.read_text(encoding="utf-8", errors="replace"):
            continue  # a redirect stub names another page
        path = rel.as_posix()
        if rel.name == "index.html":
            path = path.removesuffix("index.html")
        found.append((path, page))
    return sorted(found)


def publish(out: Path) -> int:
    base = base_url(out)
    listed = pages(out)
    for path, page in listed:
        text = page.read_text(encoding="utf-8")
        if 'rel="canonical"' in text:
            continue
        link = f'\n<link rel="canonical" href="{html.escape(base + path)}">'
        text, added = _HEAD_RE.subn(lambda m: m.group(0) + link, text, count=1)
        if not added:
            raise SystemExit(f"{page}: no <head> to put the canonical link in")
        page.write_text(text, encoding="utf-8")
    body = "".join(f"  <url><loc>{html.escape(base + p)}</loc></url>\n" for p, _ in listed)
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n",
        encoding="utf-8",
    )
    return len(listed)


if __name__ == "__main__":
    print(f"sitemap.xml: {publish(Path(sys.argv[1]))} pages")
