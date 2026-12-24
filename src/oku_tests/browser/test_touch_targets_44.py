"""On a touch screen the table toolbar's buttons and the contents
chevrons are targets a finger can hit: 44px each way.

Measured at 390px with touch: the table toolbar's buttons were 28x24 and
a contents chevron 10x14, beside a row that is itself a link, so a
finger aimed at "open this section" landed on the section. The size is
asked of the browser where it counts, by `elementFromPoint` at the four
corners of a 44px square, so a box that is clipped, or covered by its
neighbour, fails. At the desk both keep their sizes.
"""

from __future__ import annotations

import http.server
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import box_stable, page_quiet, until

pytestmark = pytest.mark.browser

PAGE = """---
title: Targets
---

## Table {#table}

| Name | Score | Note |
|---|---|---|
| beta | 2 | b |
| alpha | 3 | a |

## Parent {#parent}

### Child one {#child-one}

Text.

### Child two {#child-two}

Text.

## Second parent {#second-parent}

### Child three {#child-three}

Text.
"""

# For each element: its box, and whether a point 2px inside each corner
# of a 44px square centred on it lands on the element itself.
HITS = """(sel) => [...document.querySelectorAll(sel)]
  .filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden')
  .map(e => {
    const r = e.getBoundingClientRect();
    const cx = r.x + r.width / 2, cy = r.y + r.height / 2;
    const pts = [[-20, -20], [20, -20], [-20, 20], [20, 20]];
    const hit = pts.every(([dx, dy]) => {
      const at = document.elementFromPoint(cx + dx, cy + dy);
      return !!at && (at === e || e.contains(at));
    });
    return { w: Math.round(r.width), h: Math.round(r.height), hit, label: e.getAttribute('aria-label') };
  })"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs: Path = tmp_path_factory.mktemp("targets") / "docs"
    docs.mkdir()
    (docs / "targets.md").write_text(PAGE, encoding="utf-8")
    (docs / "targets.html").write_text(cli._stub_for("Targets"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _open(browser, base: str, *, touch: bool):
    size = {"width": 390, "height": 800} if touch else {"width": 1440, "height": 900}
    ctx = browser.new_context(viewport=size, has_touch=touch)
    page = ctx.new_page()
    page.goto(f"{base}/targets.html", wait_until="load")
    page_quiet(page)
    until(page, "() => document.querySelectorAll('main .okt-table-controls button').length >= 3")
    assert page.evaluate("() => matchMedia('(pointer: coarse)').matches") is touch
    return ctx, page


def test_table_toolbar_buttons_take_a_finger(browser, base):
    ctx, page = _open(browser, base, touch=True)
    try:
        page.locator("main .okt-table-wrap").scroll_into_view_if_needed()
        got = page.evaluate(
            HITS, "main .okt-table-controls > button, main .okt-table-controls .okt-view-switch button"
        )
        assert got, "no toolbar buttons measured"
        small = [g for g in got if g["w"] < 44 or g["h"] < 44 or not g["hit"]]
        assert not small, small
    finally:
        ctx.close()


def test_contents_chevrons_take_a_finger(browser, base):
    ctx, page = _open(browser, base, touch=True)
    try:
        page.click(".ctrl-btn.drawer-toggle")
        until(page, "() => document.body.classList.contains('drawer-modal')")
        box_stable(page, "page-nav")
        got = page.evaluate(HITS, "page-nav .toc-head button.chevron")
        assert len(got) == 2, got
        small = [g for g in got if g["w"] < 44 or g["h"] < 44 or not g["hit"]]
        assert not small, small
        # The label beside each chevron did not move to make the room.
        x = page.evaluate(
            """() => [...document.querySelectorAll('page-nav .toc-head')].map(h => {
                 const a = h.querySelector('a'); return Math.round(a.getBoundingClientRect().x - h.getBoundingClientRect().x); })"""
        )
        assert len(set(x)) == 1, x
    finally:
        ctx.close()


def test_the_desk_keeps_its_sizes(browser, base):
    ctx, page = _open(browser, base, touch=False)
    try:
        got = page.evaluate(
            """() => ({
              button: (b => [Math.round(b.width), Math.round(b.height)])(
                document.querySelector('main .okt-table-controls button[data-copy]').getBoundingClientRect()),
              chevron: Math.round(getComputedStyle(document.querySelector('page-nav .toc-head .chevron')).width === '10px'),
            })"""
        )
        assert got["button"][1] < 44 and got["button"][0] < 44, got
        assert got["chevron"] == 1, got
    finally:
        ctx.close()
