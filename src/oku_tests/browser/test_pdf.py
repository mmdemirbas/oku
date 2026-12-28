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

import json
import re
import zlib
from pathlib import Path

import pytest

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

<details><summary>More</summary>

Folded prose with the word Foxglove.

</details>

[a neighbour](neighbour.md), [the ledger](#ledger), [the web](https://example.com/page) and ığüşöç İĞÜŞÖÇ.

## Ledger {{#ledger}}

| Ledgerkey | Amount |
| --- | --- |
""" + "".join(f"| row{i:03d} | {i * 7} |\n" for i in range(ROWS))


# ---------------------------------------------------------------- reading

_OBJ = re.compile(rb"(\d+) 0 obj(.*?)endobj", re.S)
_STREAM = re.compile(rb"stream\r?\n(.*?)endstream", re.S)


def _objects(data: bytes) -> dict[int, tuple[bytes, bytes]]:
    objs = {}
    for m in _OBJ.finditer(data):
        body = m.group(2)
        sm = _STREAM.search(body)
        head = body[: sm.start()] if sm else body
        raw = sm.group(1) if sm else b""
        if sm and b"/FlateDecode" in head:
            # An object, not `decompress`: the line end before `endstream` is
            # left on, since the data itself may end in the same byte.
            raw = zlib.decompressobj().decompress(raw)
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


def pdf_pages_runs(data: bytes) -> list[list[tuple[str, float]]]:
    """Each page's text runs, in page order, with the size a run is drawn at
    in points: the font size times whatever the transforms around it do."""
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
        runs: list[tuple[str, float]] = []
        text: list[str] = []
        cmap: dict[bytes, str] = {}
        size, tm, scale, saved = 0.0, 1.0, 1.0, []
        num = rb"(-?[\d.]+)\s+"
        tokens = (
            rb"/([A-Za-z0-9_.+-]+)\s+([\d.]+)\s+Tf|<([0-9A-Fa-f]*)>|(?<![\w/])(ET|q|Q)(?!\w)|"
            + num * 6
            + rb"(cm|Tm)(?!\w)"
        )
        for tok in re.finditer(tokens, content):
            if tok.group(1):
                cmap, size = fonts.get(tok.group(1), {}), float(tok.group(2))
            elif tok.group(4) == b"q":
                saved.append(scale)
            elif tok.group(4) == b"Q":
                scale = saved.pop() if saved else scale
            elif tok.group(4) == b"ET":
                runs.append(("".join(text), size * tm * scale))
                text, tm = [], 1.0
            elif tok.group(11):
                a, b, c, d = (float(tok.group(k)) for k in (5, 6, 7, 8))
                by = abs(a * d - b * c) ** 0.5
                if tok.group(11) == b"cm":
                    scale *= by
                else:
                    tm = by
            else:
                raw = bytes.fromhex(tok.group(3).decode())
                width = len(next(iter(cmap))) if cmap else 2
                text.extend(cmap.get(raw[i : i + width], "") for i in range(0, len(raw), width))
        pages.append(runs)
    return pages


def _squash(s: str) -> str:
    return re.sub(r"\s+", "", s)


# ---------------------------------------------------------------- the test


def test_a_page_prints_whole_from_local_files(tmp_path: Path, browser) -> None:
    md = tmp_path / "ledger.md"
    md.write_text(PAGE, encoding="utf-8")
    (tmp_path / "neighbour.md").write_text("---\ntitle: N\n---\n\nx\n", encoding="utf-8")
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

    drawn = pdf_pages_runs(data)
    pages = [_squash("".join(t for t, _ in runs)) for runs in drawn]
    assert len(pages) == stats["pages"]
    whole = "".join(pages)
    # Prose, the chart's labels, the diagram's nodes, the code, the table.
    for word in (
        "Quillwort",
        "Northmeadow",
        "Sorrelgate",
        "Thistlebank",
        "Bramblecount",
        "Foxglove",  # the body of a closed <details>: paper cannot open it
        "ığüşöçİĞÜŞÖÇ",
        "row000",
        f"row{ROWS - 1:03d}",
    ):
        assert word in whole, f"{word} is not in the PDF"
    # A diagram whose labels were measured wrong kept its words at a tenth
    # of their size, so finding them is not enough.
    sizes = [size for runs in drawn for t, size in runs if "Sorrel" in t]
    assert sizes and min(sizes) >= 6, sizes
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
    # A variable face is written as Type 3 glyphs, which have a name in the
    # font's descriptor and no BaseFont.
    fonts = set(re.findall(rb"/FontName\s*/[A-Z]{6}\+([A-Za-z0-9-]+)", data))
    names = b" ".join(fonts)
    for face in (b"Atkinson", b"Bricolage", b"JetBrains", b"KaTeX"):
        assert face in names, f"{face.decode()} is not embedded: {sorted(fonts)}"
    assert b"/FontFile2" in data or b"/FontFile3" in data

    # A link to a neighbouring page pointed into the directory this one was
    # built in, gone when the command ends. The web link is kept, which
    # says the scan reads links at all.
    uris = re.findall(rb"/URI\s*\((.*?)\)", data)
    assert b"https://example.com/page" in uris, uris
    assert not [u for u in uris if u.startswith(b"file:")], uris

    # Nothing left the machine. The request listener fired (the page asked
    # for its kit files), and the one remote request the page makes — its
    # image — was refused by the route rather than never made.
    assert stats["requests"], "the request listener never fired"
    remote = [u for u in stats["requests"] if not u.startswith(("file:", "data:", "blob:", "about:"))]
    assert remote == [REMOTE], remote
    assert stats["blocked"] == [REMOTE], stats["blocked"]
    assert not stats["errors"], stats["errors"]
    assert not [p for p in stats["problems"] if "remote" not in p], stats["problems"]


def test_a_dark_reader_prints_dark_words_on_white(tmp_path: Path, browser) -> None:
    """Cmd-P from a page read in the dark theme, which `oku pdf` itself
    never meets: every line of text is dark, on a sheet with no fill."""
    text = "---\ntitle: Night\nsummary: s\n---\n\n> [!WARNING]\n> Careful.\n\n## A\n\nProse and `code`.\n\n| K | V |\n| --- | --- |\n| a | b |\n\n```python\nx = 1\n```\n"
    md = tmp_path / "night.md"
    md.write_text(text, encoding="utf-8")
    html = okupdf.build_page(md, text, tmp_path / "build")
    ctx = browser.new_context(color_scheme="dark")
    try:
        page = ctx.new_page()
        page.goto(html.as_uri())
        page.wait_for_function("() => window.__okuRendered === true")
        assert page.evaluate("() => document.documentElement.getAttribute('data-theme')") == "dark"
        probe = """() => {
          const c = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
          const light = (v) => { c.clearRect(0, 0, 1, 1); c.fillStyle = v; c.fillRect(0, 0, 1, 1);
            const [r, g, b] = c.getImageData(0, 0, 1, 1).data; return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
          return [...document.querySelectorAll('main h1, main h2, main p, main td, main th, main pre code')]
            .filter((e) => e.getClientRects().length)
            .map((e) => [e.tagName, light(getComputedStyle(e).color)]); }"""
        assert max(v for _, v in page.evaluate(probe)) > 150, "the page is not dark on screen"
        page.emulate_media(media="print")
        words = page.evaluate(probe)
        assert len(words) >= 6 and max(v for _, v in words) < 130, words
        assert page.evaluate("() => getComputedStyle(document.body).backgroundColor") == "rgb(255, 255, 255)"
    finally:
        ctx.close()


# ---------------------------------------------------------------- where a sheet ends


def _sheets(tmp_path: Path, browser, body: str, heights: range) -> list[list[str]]:
    """The words of every sheet, once per height of the block that pushes
    `body` down the first one: its place on the sheet is what decides."""
    text = '---\ntitle: T\n---\n\n## A\n\n<div style="height:77777px"></div>\n\n' + body
    md = tmp_path / "p.md"
    md.write_text(text, encoding="utf-8")
    html = okupdf.build_page(md, text, tmp_path / "build")
    source = html.read_text(encoding="utf-8")
    assert "77777px" in source
    out = []
    for height in heights:
        html.write_text(source.replace("77777px", f"{height}px"), encoding="utf-8")
        okupdf.render_pdf(html, tmp_path / "o.pdf", browser=browser)
        runs = pdf_pages_runs((tmp_path / "o.pdf").read_bytes())
        out.append([_squash("".join(t for t, _ in page)) for page in runs])
    return out


def _on(sheets: list[str], word: str) -> int:
    return next(i for i, words in enumerate(sheets) if word in words)


def test_a_details_title_is_on_the_sheet_its_first_line_is_on(tmp_path: Path, browser) -> None:
    body = "<details>\n<summary>Foxtitle</summary>\n\nFoxbody words.\n\n</details>\n"
    runs = _sheets(tmp_path, browser, body, range(640, 780, 14))
    titles = [_on(sheets, "Foxtitle") for sheets in runs]
    assert {0, 1} == set(titles), "the sweep never reached the foot of the sheet"
    assert titles == [_on(sheets, "Foxbody") for sheets in runs]


def test_a_details_longer_than_a_sheet_runs_on(tmp_path: Path, browser) -> None:
    lines = "\n\n".join(f"Fox{i:03d} words." for i in range(90))
    body = f"<details>\n<summary>Foxtitle</summary>\n\n{lines}\n\n</details>\n"
    (sheets,) = _sheets(tmp_path, browser, body, range(400, 401))
    assert _on(sheets, "Foxtitle") == _on(sheets, "Fox000") == 0, "it starts where it stands"
    assert _on(sheets, "Fox089") >= 2


def test_a_tables_labels_are_not_left_over_a_single_row(tmp_path: Path, browser) -> None:
    rows = "\n".join(f"| row{i:03d} | x |" for i in range(60))
    runs = _sheets(tmp_path, browser, f"| Ledgerkey | V |\n|---|---|\n{rows}\n", range(520, 700, 15))
    counts = []
    for sheets in runs:
        per = [len(re.findall(r"row\d{3}", words)) for words in sheets]
        assert sum(per) == 60
        for words, n in zip(sheets, per, strict=True):
            assert ("Ledgerkey" in words) == (n > 0), per
        assert min(n for n in per if n) >= 3, per
        counts.append(per[0])
    assert 0 in counts and max(counts) >= 3, f"the sweep never reached the foot of the sheet: {counts}"


@pytest.mark.parametrize("grid", [False, True])
def test_a_chart_of_bars_is_on_one_sheet_with_its_notes(tmp_path: Path, browser, grid) -> None:
    """The printed page has no toolbars, and the class that positioned a
    chart of bars came with one: its notes stood at the top of sheet 1.
    In a grid's panel they did so with the class, too."""
    bars = {
        "rows": [
            {"label": "Foxone", "value": 41},
            {"label": "Foxtwo", "value": 73},
            {"label": "Foxlast", "value": 52},
        ],
        "annotate": [{"x": "Foxtwo", "text": "Foxnote"}],
    }
    chart = {"type": "bar", "title": "Foxtitle", **bars}
    panels = {"title": "Foxtitle", "child_type": "bar", "panels": [{"label": "p", **bars}]}
    body = f"```oku-chart{'-grid' if grid else ''}\n{json.dumps(panels if grid else chart)}\n```\n"
    runs = _sheets(tmp_path, browser, body, range(560, 780, 20))
    first = [_on(sheets, "Foxtitle") for sheets in runs]
    assert {0, 1} == set(first), "the sweep never reached the foot of the sheet"
    for word in ("Foxone", "Foxlast", "Foxnote"):
        assert first == [_on(sheets, word) for sheets in runs], word
