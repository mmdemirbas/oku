"""`oku pdf` prints the page the build ships: every figure drawn, the
long table's labels on every sheet, numbered pages, the vendored faces
embedded, and nothing asked of the network.

The text is read out of the PDF with a few lines of stdlib below rather
than pypdf: no PDF library is a dependency of this repo, and Chromium's
output is regular enough (plain page and font objects, Flate streams,
a ToUnicode CMap per font, glyphs as hex strings) that inflating the
streams and mapping the glyphs back is all reading it takes.
"""

from __future__ import annotations

import re
import zlib
from pathlib import Path

from oku import cli
from oku import pdf as okupdf

ROWS = 70
REMOTE = "https://example.com/remote.png"

PAGE = f"""---
title: Printable ledger
summary: A page holding every kind of figure that draws late.
---

## Overview {{#overview}}

Paragraph prose with the word Quillwort to find again.

![remote]({REMOTE})

```oku-chart
{{"type":"bar","title":"Harvest by field","rows":[{{"label":"Northmeadow","value":60}},{{"label":"Southmeadow","value":80}}]}}
```

```mermaid
flowchart LR
  Sorrelgate --> Thistlebank
```

```python
def tally(rows):
    return sum(r.value for r in rows)  # Bramblecount
```

```math
E = mc^2
```

## Ledger {{#ledger}}

| Ledgerkey | Amount |
| --- | --- |
""" + "".join(f"| row{i:03d} | {i * 7} |\n" for i in range(ROWS))


# ---------------------------------------------------------------- reading

_OBJ = re.compile(rb"(\d+) 0 obj(.*?)endobj", re.S)
_STREAM = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.S)


def _objects(data: bytes) -> dict[int, tuple[bytes, bytes]]:
    objs = {}
    for m in _OBJ.finditer(data):
        body = m.group(2)
        sm = _STREAM.search(body)
        head = body[: sm.start()] if sm else body
        raw = sm.group(1) if sm else b""
        if sm and b"/FlateDecode" in head:
            raw = zlib.decompress(raw)
        objs[int(m.group(1))] = (head, raw)
    return objs


def _cmap(raw: bytes) -> dict[bytes, str]:
    out: dict[bytes, str] = {}

    def uni(h: bytes) -> str:
        return bytes.fromhex(h.decode()).decode("utf-16-be", "replace")

    for block in re.findall(rb"beginbfchar(.*?)endbfchar", raw, re.S):
        for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            out[bytes.fromhex(src.decode())] = uni(dst)
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", raw, re.S):
        for a, b, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            lo, hi, width = int(a, 16), int(b, 16), len(a) // 2
            first = int(dst, 16)
            for k in range(hi - lo + 1):
                out[(lo + k).to_bytes(width, "big")] = chr(first + k)
    return out


def _ref(head: bytes, key: bytes) -> int | None:
    m = re.search(rb"/" + key + rb"\s+(\d+) 0 R", head)
    return int(m.group(1)) if m else None


def pdf_pages_text(data: bytes) -> list[str]:
    """The text on each page, in page order, glyph by glyph."""
    objs = _objects(data)
    pages = []
    for head, _ in objs.values():
        if not re.search(rb"/Type\s*/Page(?![a-zA-Z])", head):
            continue
        res = head
        rnum = _ref(head, b"Resources")
        if rnum is not None:
            res = objs[rnum][0]
        fonts: dict[bytes, dict[bytes, str]] = {}
        fm = re.search(rb"/Font\s*(?:(\d+) 0 R|<<(.*?)>>)", res, re.S)
        fdict = (objs[int(fm.group(1))][0] if fm.group(1) else fm.group(2)) if fm else b""
        for name, num in re.findall(rb"/([A-Za-z0-9_.+-]+)\s+(\d+) 0 R", fdict):
            tu = _ref(objs[int(num)][0], b"ToUnicode")
            fonts[name] = _cmap(objs[tu][1]) if tu is not None else {}
        cm = re.search(rb"/Contents\s*(?:(\d+) 0 R|\[(.*?)\])", head, re.S)
        nums = [int(cm.group(1))] if cm.group(1) else [int(n) for n in re.findall(rb"(\d+) 0 R", cm.group(2))]
        content = b"".join(objs[n][1] for n in nums)
        text, cmap = [], {}
        for tok in re.finditer(rb"/([A-Za-z0-9_.+-]+)\s+[\d.]+\s+Tf|<([0-9A-Fa-f]*)>|(ET)", content):
            if tok.group(1):
                cmap = fonts.get(tok.group(1), {})
            elif tok.group(3):
                text.append(" ")
            else:
                raw = bytes.fromhex(tok.group(2).decode())
                width = len(next(iter(cmap))) if cmap else 2
                text.extend(cmap.get(raw[i : i + width], "") for i in range(0, len(raw), width))
        pages.append("".join(text))
    return pages


def _squash(s: str) -> str:
    return re.sub(r"\s+", "", s)


# ---------------------------------------------------------------- the test


def test_a_page_prints_whole_from_local_files(tmp_path: Path, browser) -> None:
    md = tmp_path / "ledger.md"
    md.write_text(PAGE, encoding="utf-8")
    report = cli.check_buffer(md, PAGE)
    assert not [i for i in report["issues"] if i["severity"] == "error"], report["issues"]

    out = tmp_path / "out" / "ledger.pdf"
    html = okupdf.build_page(md, PAGE, tmp_path / "build")
    stats = okupdf.render_pdf(html, out, browser=browser)

    data = out.read_bytes()
    assert data.startswith(b"%PDF-")
    # 70 rows of a table, a chart, a diagram, code and a formula: more than
    # a sheet, far less than a page per block.
    assert 2 <= stats["pages"] <= 6, stats["pages"]
    assert stats["theme"] == "light"

    pages = [_squash(t) for t in pdf_pages_text(data)]
    assert len(pages) == stats["pages"]
    whole = "".join(pages)
    # Prose, the chart's labels, the diagram's nodes, the code, the table.
    for word in (
        "Quillwort",
        "Northmeadow",
        "Sorrelgate",
        "Thistlebank",
        "Bramblecount",
        "row000",
        f"row{ROWS - 1:03d}",
    ):
        assert word in whole, f"{word} is not in the PDF"
    # The column labels repeat on every sheet the table runs onto.
    table_pages = [p for p in pages if re.search(r"row\d{3}", p)]
    assert len(table_pages) >= 2, "the fixture table did not run onto a second sheet"
    assert all("Ledgerkey" in p for p in table_pages), "a sheet of the table lost its header"
    # Page numbers in the footer, out of the total.
    n = len(pages)
    for i, p in enumerate(pages, 1):
        assert f"{i}/{n}" in p, f"page {i} has no '{i} / {n}'"
    # No screen chrome on paper.
    for chrome in ("Copy", "Contents", "Resetzoom"):
        assert chrome not in whole, f"{chrome!r} printed"

    # The type is the vendored type, embedded.
    fonts = set(re.findall(rb"/BaseFont\s*/[A-Z]{6}\+([A-Za-z0-9-]+)", data))
    names = b" ".join(fonts)
    for face in (b"Literata", b"Inter", b"JetBrains", b"KaTeX"):
        assert face in names, f"{face.decode()} is not embedded: {sorted(fonts)}"
    assert b"/FontFile2" in data or b"/FontFile3" in data

    # Nothing left the machine. The request listener fired (the page asked
    # for its kit files), and the one remote request the page makes — its
    # image — was refused by the route rather than never made.
    assert stats["requests"], "the request listener never fired"
    remote = [u for u in stats["requests"] if not u.startswith(("file:", "data:", "blob:", "about:"))]
    assert remote == [REMOTE], remote
    assert stats["blocked"] == [REMOTE], stats["blocked"]
    assert not stats["errors"], stats["errors"]
