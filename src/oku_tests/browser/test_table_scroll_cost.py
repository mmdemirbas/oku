"""Scrolling a page costs the same however many wide tables it holds.

Every wide table's sticky header said whether it was stuck from a
scroll listener of its own on the document. N tables ran N handlers per
scroll event, and each read two rects right after the previous handler
had written its `data-stuck`, so every handler after the first made the
browser restyle the page before it could answer. `__okuStuckHeads` is
one listener: a scroll asks for one frame, every table is read in it,
then only the changes are written.

Stated so it does not care which code is at fault: two pages, 3 wide
tables against 15, scrolled top to bottom the same way, must register
the same number of scroll listeners on the document and force about the
same number of style and layout passes while scrolling.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

FILLER = "Prose between the tables, long enough that the page scrolls past each of them. " * 6


def _page(title: str, tables: int) -> str:
    head = "| " + " | ".join(f"Measurementvalue{c:02d}" for c in range(9)) + " |"
    rule = "|" + "---|" * 9
    rows = "\n".join("| " + " | ".join(f"v{r}{c}" for c in range(9)) + " |" for r in range(12))
    sections = [
        f"## Table {t} {{#t{t}}}\n\n{FILLER}\n\n{head}\n{rule}\n{rows}\n\n{FILLER}\n" for t in range(tables)
    ]
    return f"---\ntitle: {title}\nsummary: Wide tables.\n---\n\n" + "\n".join(sections)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("scrollcost") / "docs"
    docs.mkdir(parents=True)
    for name, n in (("few", 3), ("many", 15)):
        (docs / f"{name}.md").write_text(_page(name, n), encoding="utf-8")
        (docs / f"{name}.html").write_text(cli._stub_for(name), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist" / "standalone"


SWEEP = """async () => {
  const H = document.documentElement.scrollHeight - innerHeight;
  for (let i = 1; i <= 40; i++) {
    window.scrollTo(0, H * i / 40);
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  }
}"""


def _measure(browser, html: Path, tables: int) -> tuple[int, int]:
    context = browser.new_context(viewport={"width": 800, "height": 900})
    pg = context.new_page()
    pg.goto(html.as_uri(), wait_until="load")
    page_quiet(pg)
    fits = pg.evaluate("[...document.querySelectorAll('.okt-table-scroll')].map(s => s.dataset.fit).join('')")
    assert fits == "0" * tables, f"{html.name}: every table should be wide, data-fit {fits}"
    cdp = context.new_cdp_session(pg)
    doc = cdp.send("Runtime.evaluate", {"expression": "document"})["result"]["objectId"]
    listeners = cdp.send("DOMDebugger.getEventListeners", {"objectId": doc})["listeners"]
    scroll = sum(1 for x in listeners if x["type"] == "scroll")
    browser.start_tracing(
        page=pg, categories=["devtools.timeline", "disabled-by-default-devtools.timeline.stack"]
    )
    pg.evaluate(SWEEP)
    trace = json.loads(browser.stop_tracing())
    stuck = pg.evaluate("document.querySelectorAll('.okt-table-wrap[data-stuck]').length")
    context.close()
    events = trace["traceEvents"] if isinstance(trace, dict) else trace
    forced = sum(
        1
        for e in events
        if e.get("name") in ("UpdateLayoutTree", "Layout")
        and (
            (e.get("args", {}).get("beginData") or {}).get("stackTrace")
            or (e.get("args", {}).get("data") or {}).get("stackTrace")
        )
    )
    assert stuck <= 1, f"{html.name}: {stuck} tables say stuck at the end of the page"
    return scroll, forced


def test_scrolling_costs_the_same_for_3_tables_and_15(built, browser) -> None:
    few_listeners, few_forced = _measure(browser, built / "few.html", 3)
    many_listeners, many_forced = _measure(browser, built / "many.html", 15)
    assert many_listeners == few_listeners, (
        f"document scroll listeners: {few_listeners} with 3 tables, {many_listeners} with 15"
    )
    assert many_forced <= few_forced + 10, (
        f"forced style/layout passes while scrolling: {few_forced} with 3 tables, {many_forced} with 15"
    )


def test_the_shadow_follows_the_scroll(built, browser) -> None:
    """The flag lands one frame late at most, and lands: the batching
    did not drop the write."""
    context = browser.new_context(viewport={"width": 800, "height": 900})
    pg = context.new_page()
    pg.goto((built / "many.html").as_uri(), wait_until="load")
    page_quiet(pg)
    pg.evaluate(
        "() => { const w = document.querySelectorAll('.okt-table-wrap')[7];"
        " window.scrollTo(0, scrollY + w.getBoundingClientRect().top + 200); }"
    )
    until(
        pg,
        "() => document.querySelectorAll('.okt-table-wrap')[7].dataset.stuck === '1'",
        what="the 8th table stuck",
    )
    # Every table below the one being read is at rest. (One scrolled
    # past keeps its ghost at the foot of its own box, off screen.)
    below = pg.evaluate(
        "[...document.querySelectorAll('.okt-table-wrap')].slice(8).filter(w => w.dataset.stuck).length"
    )
    assert below == 0, f"{below} tables below the one being read say stuck"
    assert pg.evaluate("window.__okuStuckHeads.size()") == 15
    context.close()
