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

SECTIONS = 15
STEPS = 40
FILLER = "Prose between the tables, long enough that the page scrolls past each of them. " * 6


def _page(title: str, tables: int) -> str:
    head = "| " + " | ".join(f"Measurementvalue{c:02d}" for c in range(9)) + " |"
    rule = "|" + "---|" * 9
    rows = "\n".join("| " + " | ".join(f"v{r}{c}" for c in range(9)) + " |" for r in range(12))
    # Both pages have the same 15 sections, so whatever a page pays per
    # heading while scrolling (the contents' scroll-spy forces a pass per
    # section it measures) is the same in both, and only the number of
    # wide tables differs. With 3 sections against 15 that spy alone
    # put the two counts 53 passes apart under instant scrolling.
    table = f"{head}\n{rule}\n{rows}"
    sections = [
        f"## Part {t} {{#t{t}}}\n\n{FILLER}\n\n{table if t < tables else FILLER + chr(10) * 2 + FILLER}\n\n{FILLER}\n"
        for t in range(SECTIONS)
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


# The kit sets `scroll-behavior: smooth` on <html>, so a bare
# scrollTo(0, y) starts an animation: on a loaded runner the page was
# still near the top when the sweep "ended", and the stuck flags
# described a page in motion. `behavior: 'instant'` lands each step at
# once. Two frames then are the pass's own signal: the scroll event is
# dispatched in the next frame before its rAF callbacks, so the pass it
# queues runs in that frame, and the second frame comes after it.
FRAMES = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))"
SWEEP = f"""async () => {{
  const frames = {FRAMES};
  const H = document.documentElement.scrollHeight - innerHeight;
  for (let i = 1; i <= {STEPS}; i++) {{
    window.scrollTo({{ top: H * i / {STEPS}, behavior: 'instant' }});
    await frames();
  }}
  return {{ landed: Math.abs(window.scrollY - H) <= 1 }};
}}"""

# Each wrap's flag against the geometry it is meant to describe, read in
# the same call: the invariant is "the flag says what the page shows",
# not a count that depends on where the tables happen to sit.
FLAGS_AGREE = """() => [...document.querySelectorAll('.okt-table-wrap')].map((w, i) => {
  const g = w.querySelector('.okt-table-ghost'), head = w.querySelector('.okt-table-scroll thead');
  const cell = head.querySelector('th'), table = head.closest('table');
  const stuck = g && !g.hidden
    ? g.getBoundingClientRect().top > head.getBoundingClientRect().top + 0.5
    : cell.getBoundingClientRect().top > table.getBoundingClientRect().top + 0.5;
  return { i, flag: w.dataset.stuck === '1', stuck };
}).filter((t) => t.flag !== t.stuck)"""


def _measure(browser, html: Path, tables: int, cpu: float = 1) -> tuple[int, int]:
    context = browser.new_context(viewport={"width": 800, "height": 900})
    pg = context.new_page()
    pg.goto(html.as_uri(), wait_until="load")
    page_quiet(pg)
    fits = pg.evaluate("[...document.querySelectorAll('.okt-table-scroll')].map(s => s.dataset.fit).join('')")
    assert fits == "0" * tables, f"{html.name}: every table should be wide, data-fit {fits}"
    cdp = context.new_cdp_session(pg)
    if cpu > 1:
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": cpu})
    doc = cdp.send("Runtime.evaluate", {"expression": "document"})["result"]["objectId"]
    listeners = cdp.send("DOMDebugger.getEventListeners", {"objectId": doc})["listeners"]
    scroll = sum(1 for x in listeners if x["type"] == "scroll")
    browser.start_tracing(
        page=pg, categories=["devtools.timeline", "disabled-by-default-devtools.timeline.stack"]
    )
    swept = pg.evaluate(SWEEP)
    trace = json.loads(browser.stop_tracing())
    stale = pg.evaluate(FLAGS_AGREE)
    context.close()
    events = trace["traceEvents"] if isinstance(trace, dict) else trace
    # Forced passes whose stack is the stuck-header pass itself. A total
    # over the page is the wrong measure: flipping a table's flag is the
    # point of the pass, and the NEXT reader in the frame (the contents'
    # scroll-spy) then pays the restyle, so a page with more tables that
    # flip pays more there however the pass is written (measured: 39
    # readStuck passes per layout kind on both pages, the spy 43 vs 60).
    forced = sum(
        1
        for e in events
        if e.get("name") in ("UpdateLayoutTree", "Layout")
        and any(
            f.get("functionName") in ("readStuck", "syncStuck")
            for f in (
                (e.get("args", {}).get("beginData") or {}).get("stackTrace")
                or (e.get("args", {}).get("data") or {}).get("stackTrace")
                or []
            )
        )
    )
    assert swept["landed"], f"{html.name}: the sweep did not reach the end of the page"
    assert stale == [], f"{html.name}: a stuck flag disagrees with the page after the last scroll: {stale}"
    return scroll, forced


def test_scrolling_costs_the_same_for_3_tables_and_15(built, browser) -> None:
    few_listeners, few_forced = _measure(browser, built / "few.html", 3)
    many_listeners, many_forced = _measure(browser, built / "many.html", 15)
    assert many_listeners == few_listeners, (
        f"document scroll listeners: {few_listeners} with 3 tables, {many_listeners} with 15"
    )
    # At most one style and one layout pass per scrolled frame, whatever
    # the number of tables: a pass that wrote between reads would force
    # one per table.
    assert many_forced <= 2 * STEPS and few_forced <= 2 * STEPS, (
        f"forced passes in the stuck-header pass over {STEPS} steps: {few_forced} with 3 tables, {many_forced} with 15"
    )


def test_the_flags_agree_with_the_page_on_a_slow_cpu(built, browser) -> None:
    """CI failed here at load, reading flags before a smooth scroll had
    landed. At 6x CPU throttling the sweep still lands and every flag
    still says what the page shows."""
    _measure(browser, built / "few.html", 3, cpu=6)


def test_the_shadow_follows_the_scroll(built, browser) -> None:
    """The flag lands one frame late at most, and lands: the batching
    did not drop the write."""
    context = browser.new_context(viewport={"width": 800, "height": 900})
    pg = context.new_page()
    pg.goto((built / "many.html").as_uri(), wait_until="load")
    page_quiet(pg)
    pg.evaluate(
        "() => { const w = document.querySelectorAll('.okt-table-wrap')[7];"
        " window.scrollTo({ top: scrollY + w.getBoundingClientRect().top + 200, behavior: 'instant' }); }"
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
