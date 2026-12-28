"""A table column is drawn as what it holds, and its text stays the author's.

Two halves of one reading of the column (`__okuTypeColumns`). An author
asks for a bar or a small line with `show` on a header; numbers, levels,
states and yes/no are recognised with nothing written. A wrong guess
tells the reader something false and a missed one looks as it always did,
so most of the cases below are columns that must be left alone.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import os
import re
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

SALES = """```oku-table
{"headers":["Product",{"label":"Sold","show":"bar"},"Change",{"label":"Weeks","show":"line"},{"label":"Cost","align":"left"}],
"rows":[["Simit",412,"+18",[300,361,412],"7"],["Loaf",206,"-4",[400,404,388],"12"],["Bun",0,"0",[0,5],"3"],
["Cake","—","—","","4"]]}
```"""

PAGE = f"""---
title: Columns
summary: Columns of every kind.
lang: en
---

## Drawn {{#drawn}}

{SALES}

## Signed {{#signed}}

```oku-table
{{"headers":["Month",{{"label":"Profit","show":"bar"}}],"rows":[["Jan","-1,250 USD"],["Feb","3,750 USD"],["Mar","soon"]]}}
```

## Known {{#known}}

| Job | Priority | Cost | Paid | Status | Size | Rate |
|---|---|---|---|---|---|---|
| Roof | **Critical** | 48,500 | Yes | Blocked | 900 MB | 5% |
| Pipes | High | 850 | No | In-progress | 1,200 MB | 12.5% |
| Paint | low | — | Yes | Done | 85 MB | 100% |
| Lamp | Medium | 9,400 | No | Not started | 7 MB | 0.5% |

## Left {{#left}}

| Year | Code | Version | Port | Phone | # | Mixed | Literal | Link | Word | Risk | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1998 | 0042 | 1.2 | 80 | 555 123 456 | 1 | 5 ms | `8` | [4](#known) | 12 | High, for now | yes |
| 2024 | 0117 | 1.10 | 8080 | 555 987 654 | 2 | 3 s | `16` | [7](#known) | about 9 | Low | maybe |
| 2025 | 0230 | 2.0 | 443 | 555 000 111 | 3 | 1 min | `32` | [9](#known) | 7 | None | no |

## Aligned {{#aligned}}

| Job | Cost | Total | Status |
|---|:---|:---:|---:|
| a | 1 | 10 | Done |
| b | 200 | 2000 | Blocked |

## Plain {{#plain}}

<!-- oku-table: plain -->

| Job | Cost | Status |
|---|---|---|
| a | 1 | Done |
| b | 200 | Blocked |

```oku-table
{{"types":false,"headers":["Job","Cost","Paid"],"rows":[["a","1","Yes"],["b","200","No"]]}}
```
"""

PAGE_TR = """---
title: Sütunlar
summary: Türkçe tablo.
lang: tr
---

## Satış {#satis}

```oku-table
{"headers":["Ürün",{"label":"Satış","show":"bar"},{"label":"Hafta","show":"line"},"Oran"],
"rows":[["Simit","1.250",[352,361,412],"%12,5"],["Ekmek","625",[401,388],"%7"]]}
```

| İş | Önem | Tutar (TL) | Fatura | Durum |
|---|---|---|---|---|
| Çatı | Kritik | 48.500 | Evet | Takıldı |
| Boya | Düşük | 850 | Hayır | Başlamadı |
"""


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    docs = tmp_path_factory.mktemp("columns") / "docs"
    docs.mkdir()
    for name, text in (("en", PAGE), ("tr", PAGE_TR)):
        (docs / f"{name}.md").write_text(text, encoding="utf-8")
        (docs / f"{name}.html").write_text(cli._stub_for("Columns"), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist"


@pytest.fixture(scope="module")
def site(dist):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Quiet, directory=str(dist / "site"))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def _open(browser, url: str, **context):
    ctx = browser.new_context(**{"viewport": {"width": 1280, "height": 900}, **context})
    page = ctx.new_page()
    page.goto(url, wait_until="load")
    page_quiet(page)
    page.evaluate(
        "() => { window.T = (id, n) => document.querySelectorAll('#' + id + ' .okt-table-scroll > table')[n || 0]; }"
    )
    return page


@pytest.fixture()
def page(browser, dist):
    pg = _open(browser, (dist / "standalone" / "en.html").as_uri())
    yield pg
    pg.context.close()


COLUMN = """([id, col, n]) => [...T(id, n).tBodies[0].rows].filter(r => r.cells.length > 1).map(r => r.cells[col].textContent.trim())"""
MARKS = """([id, n]) => [...T(id, n).tHead.rows[0].cells].map((th, i) => {
  const tds = [...T(id, n).tBodies[0].rows].map(r => r.cells[i]);
  if (th.classList.contains('okt-num')) return tds.every(td => getComputedStyle(td).textAlign === 'right') ? 'number' : 'broken';
  const dots = tds.map(td => { const d = td.querySelector('.okt-dot'); return d ? d.dataset.tone : ''; });
  return dots.some(Boolean) ? dots.join(' ') : '';
})"""


def test_columns_are_read_as_what_they_hold(page) -> None:
    assert page.evaluate(MARKS, ["known", 0]) == [
        "",
        "bad warn mute info",
        "number",
        "yes no yes no",
        "bad info good hollow",
        "number",
        "number",
    ]


def test_names_made_of_digits_and_doubtful_columns_are_left_alone(page) -> None:
    assert page.evaluate(MARKS, ["left", 0]) == [""] * 12
    assert page.evaluate("() => T('left').querySelectorAll('.okt-dot, .okt-num, .okt-delta').length") == 0


def test_digits_end_at_one_edge_under_their_label(page) -> None:
    edges = page.evaluate("""() => { const t = T('known');
      const right = (el) => { const r = document.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect().right; };
      return { body: [...t.tBodies[0].rows].map(r => right(r.cells[2])),
               head: right(t.tHead.rows[0].cells[2].querySelector('.okt-sort-btn')) }; }""")
    assert max(edges["body"]) - min(edges["body"]) < 1.5
    assert abs(edges["head"] - edges["body"][0]) < 3


def test_the_authors_alignment_wins_and_the_dot_stays(page) -> None:
    assert page.evaluate(MARKS, ["aligned", 0]) == ["", "", "", "good bad"]
    assert page.evaluate(
        "() => [...T('aligned').tBodies[0].rows[0].cells].map(td => getComputedStyle(td).textAlign)"
    ) == ["start", "left", "center", "right"]
    # `align` on an oku-table header is the same sentence.
    assert page.evaluate("() => getComputedStyle(T('drawn').tBodies[0].rows[0].cells[4]).textAlign") == "left"


@pytest.mark.parametrize("n", [0, 1])
def test_a_table_can_be_drawn_as_written(page, n: int) -> None:
    assert page.evaluate(MARKS, ["plain", n]) == ["", "", ""]
    assert "oku-table" not in page.locator("#plain").inner_text()


def test_signs_get_an_arrow_and_zero_gets_none(page) -> None:
    assert page.evaluate("""() => [...T('drawn').tBodies[0].rows].map(r => {
      const d = r.cells[2].querySelector('.okt-delta'); return d ? d.dataset.dir : ''; })""") == [
        "up",
        "down",
        "",
        "",
    ]


BARS = """(id) => [...T(id).tBodies[0].rows].map(r => { const b = r.cells[1].querySelector('.okt-cellbar-t > i');
  const t = b && b.parentNode.getBoundingClientRect(), q = b && b.getBoundingClientRect();
  return b ? [(q.left - t.left) / t.width, q.width / t.width].map(v => Math.round(v * 100) / 100) : null; })"""


def test_bars_share_a_scale_from_zero_that_a_filter_does_not_move(page) -> None:
    before = page.evaluate(BARS, "drawn")
    assert before == [[0, 1], [0, 0.5], None, None]
    page.locator("#drawn .okt-filter input").fill("loaf")
    until(page, "() => T('drawn').tBodies[0].rows.length === 1", what="the filter ran")
    assert page.evaluate(BARS, "drawn") == [[0, 0.5]]


def test_a_negative_bar_grows_left_of_zero_and_a_word_gets_none(page) -> None:
    assert page.evaluate(BARS, "signed") == [[0, 0.25], [0.25, 0.75], None]
    assert page.evaluate(COLUMN, ["signed", 1, 0]) == ["-1,250 USD", "3,750 USD", "soon"]


def _sort(page, table: str, col: int) -> list[str]:
    head = page.locator(f"#{table} .okt-table-scroll th").nth(col)
    before = head.get_attribute("aria-sort")
    head.click()
    until(
        page,
        f"() => T('{table}').tHead.rows[0].cells[{col}].getAttribute('aria-sort') !== {before!r}".replace(
            "None", "null"
        ),
        what="the sort ran",
    )
    return page.evaluate(COLUMN, [table, 0, 0])


def test_columns_sort_by_value_with_empty_cells_last_both_ways(page) -> None:
    # Lines, by the change from first to last: -3%, +37%, and up from zero.
    assert _sort(page, "drawn", 3) == ["Loaf", "Simit", "Bun", "Cake"]
    assert _sort(page, "drawn", 3) == ["Bun", "Simit", "Loaf", "Cake"]
    assert _sort(page, "drawn", 1) == ["Bun", "Loaf", "Simit", "Cake"]
    assert _sort(page, "drawn", 1) == ["Simit", "Loaf", "Bun", "Cake"]
    # A unit does not turn numbers into words: 1,200 MB is the largest.
    assert _sort(page, "known", 5) == ["Lamp", "Paint", "Roof", "Pipes"]
    assert _sort(page, "known", 2) == ["Pipes", "Lamp", "Roof", "Paint"]


def test_both_copies_carry_the_authors_values(page) -> None:
    tsv, md, known = page.evaluate(
        "() => [__okuTableTsv(T('drawn')), __okuTableMarkdown(T('drawn')), __okuTableMarkdown(T('known'))]"
    )
    assert tsv.split("\n")[1] == "Simit\t412\t+18\t300 361 412\t7"
    assert md.split("\n")[2] == "| Simit | 412 | +18 | 300 361 412 | 7 |"
    # What the kit chose is not written into the author's alignment row.
    assert known.split("\n")[1] == "| " + " | ".join(["---"] * 7) + " |"


READING = {
    "en": "first 300, last 412, min 300, max 412, change +37%",
    "tr": "ilk 352, son 412, en küçük 352, en büyük 412, değişim +%17",
}


@pytest.mark.parametrize("lang", ["en", "tr"])
@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_a_line_names_its_reading_in_the_page_language(browser, dist, site, mode: str, lang: str) -> None:
    url = (dist / mode / f"{lang}.html").as_uri() if mode == "standalone" else f"{site}/{lang}.html"
    page = _open(browser, url)
    until(
        page,
        f"() => document.querySelector('.okt-table-scroll .okt-cellline').getAttribute('aria-label') === {READING[lang]!r}",
        what="the line says its reading",
    )
    names = page.evaluate(
        "() => [...new Set([...document.querySelectorAll('.okt-cellline')].map(e => e.getAttribute('aria-label')))]"
    )
    assert all(n and ("ilk" in n) == (lang == "tr") for n in names)
    page.context.close()


SHOWN = "() => { const t = document.querySelector('.okt-cell-tip.visible'); return t ? t.textContent : ''; }"


def test_a_line_is_read_by_pointer_and_by_keyboard(page) -> None:
    line = page.locator("#drawn .okt-table-scroll .okt-cellline").first
    line.scroll_into_view_if_needed()
    box = line.bounding_box()
    page.mouse.move(box["x"] + 20, box["y"] + 10)
    until(page, f"() => ({SHOWN})().includes('412')", what="the reading is up")
    assert page.evaluate(SHOWN).startswith("Weeks")
    page.mouse.move(5, 5)
    until(page, f"() => !({SHOWN})()", what="the reading went")
    page.locator("#drawn thead .okt-sort-btn").last.focus()
    page.keyboard.press("Tab")
    until(page, f"() => ({SHOWN})().includes('412')", what="Tab reads the line")
    page.keyboard.press("Escape")
    until(page, f"() => !({SHOWN})()", what="Escape closes it")


def test_on_a_phone_a_tap_reads_a_line_and_nothing_scrolls_sideways(browser, dist) -> None:
    page = _open(
        browser,
        (dist / "standalone" / "en.html").as_uri(),
        viewport={"width": 390, "height": 664},
        has_touch=True,
        is_mobile=True,
    )
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390
    line = page.locator("#drawn .okt-table-scroll .okt-cellline").first
    line.scroll_into_view_if_needed()
    # The area a finger can hit, not the 30px the line is drawn in.
    reach = page.evaluate("""() => { const l = document.querySelector('#drawn .okt-table-scroll .okt-cellline');
      const r = l.getBoundingClientRect(), x = r.left + r.width / 2; let n = 0;
      for (let y = r.top - 20; y < r.bottom + 20; y++) { const e = document.elementFromPoint(x, y); if (e && l.contains(e)) n++; }
      return n; }""")
    assert reach >= 43
    line.tap()
    until(page, f"() => ({SHOWN})().includes('412')", what="a tap reads the line")
    assert page.evaluate(
        "() => [...document.querySelectorAll('.okt-cell-tip :is(dt, dd)')].every(e => e.offsetHeight < 24)"
    )
    line.tap()
    until(page, f"() => !({SHOWN})()", what="a second tap closes it")
    # The card view keeps the drawing, on the same scale, and the reading.
    page.evaluate("() => { document.querySelector('#drawn .okt-table-wrap').dataset.view = 'cards'; }")
    card = page.locator("#drawn .okt-card .okt-cellline").first
    card.scroll_into_view_if_needed()
    card.tap()
    until(page, f"() => ({SHOWN})().includes('412')", what="a line in a card reads too")
    assert page.evaluate(
        "() => [...document.querySelectorAll('#drawn .okt-card .okt-cellbar-t > i')].map(i => i.style.width)"
    ) == ["100%", "50%"]
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390
    page.context.close()


def test_a_turkish_page_reads_turkish_numbers_and_words(browser, dist) -> None:
    page = _open(browser, (dist / "standalone" / "tr.html").as_uri())
    assert page.evaluate(MARKS, ["satis", 1]) == ["", "bad mute", "number", "yes no", "bad hollow"]
    assert page.evaluate(MARKS, ["satis", 0])[3] == "number"
    # 1.250 is a thousand here: the 625 beside it is half its bar.
    assert page.evaluate(BARS, "satis") == [[0, 1], [0, 0.5]]
    page.context.close()


def test_a_phone_breaks_no_label_inside_a_word(browser, dist) -> None:
    page = _open(
        browser,
        (dist / "standalone" / "tr.html").as_uri(),
        viewport={"width": 390, "height": 664},
        has_touch=True,
        is_mobile=True,
    )
    # The column is as wide as arrow and word together.
    assert (
        page.evaluate("""() => { const b = T('satis', 1).tHead.rows[0].cells[2].querySelector('.okt-sort-btn');
      const r = document.createRange(); r.setStart(b.firstChild, 0); r.setEnd(b.firstChild, 'Tutar'.length);
      return r.getClientRects().length; }""")
        == 1
    )
    page.context.close()


NUMBERS = [
    *[
        "412",
        "1,250",
        "1.250",
        "1 250",
        "12.5",
        "%12,5",
        "12.5%",
        "-4",
        "−4",
        "+18",
        "~3",
        "$1,200.50",
        "1.200,50 TL",
    ],
    *["₺ 5", "5 $", "3×", "1'234"],
]
NOT_NUMBERS = [
    *[
        "1.2.3",
        "12:30",
        "2026-12-28",
        "12.04.2025",
        "5 of 7",
        "3/4",
        "10-20",
        "12 apples",
        "v2",
        "+-5",
        "$5 USD",
        "1.23.456",
        "1.234.5",
    ],
    *["", "—", "٣"],
]


def test_the_check_and_the_page_read_the_same_numbers(page) -> None:
    source = (Path(cli.KIT_DIR) / "chrome.js").read_text(encoding="utf-8")
    units = re.search(r"var OKU_CELL_UNITS = (.*?);", source, re.S)
    assert units and "|".join(re.findall(r"'([^']*)'", units[1])).replace("||", "|") == cli._CELL_UNITS
    cases = [*NUMBERS, *NOT_NUMBERS, *(f"7 {u}" for u in cli._CELL_UNITS.split("|"))]
    drawn = page.evaluate("(cs) => cs.map(c => { const n = __okuCellNumber(c); return n && n.unit; })", cases)
    assert dict(zip(cases, drawn, strict=True)) == {c: cli._cell_number(c) for c in cases}
    assert all(cli._cell_number(c) is not None for c in NUMBERS)
    assert all(cli._cell_number(c) is None for c in NOT_NUMBERS)
    lines = ["352 361 412", "3,5; 4,25", "[1, 2.5, -3]", "1, 2, 3", "7", "1 x", "[1, a]", "−2 4"]
    assert page.evaluate("(cs) => cs.map(c => !!__okuLineValues(c))", lines) == [
        cli._is_line_cell(c) for c in lines
    ]
    assert page.evaluate("() => __okuLineValues('3,5; 4,25')") == [3.5, 4.25]
