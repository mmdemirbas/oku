"""A table wider than a phone keeps rows a reader can take in.

The floor under a column of sentences is in chrome.css; wireTable marks
the columns and the fit measurement leaves the floor out.
"""

from __future__ import annotations

import http.server
import threading

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

LONG = "The setting is read once at start-up, so a change to it needs a restart before anything uses it. " * 2

PAGE = f"""---
title: Rows
---

## One

| Key | Default | Type | What it does |
|---|---|---|---|
| `alpha` | 1 | number | {LONG} |
| `beta` | off | flag | {LONG} |
"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs = tmp_path_factory.mktemp("phonerows") / "docs"
    docs.mkdir()
    (docs / "page.md").write_text(PAGE, encoding="utf-8")
    (docs / "page.html").write_text(cli._stub_for("Page"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _open(browser, base, *, width, height=664, touch=False):
    ctx = browser.new_context(viewport={"width": width, "height": height}, has_touch=touch)
    page = ctx.new_page()
    page.goto(f"{base}/page.html", wait_until="load")
    page_quiet(page)
    return ctx, page


def test_a_row_on_a_phone_is_not_a_value_over_an_empty_band(browser, base):
    """A column of sentences to the right of the screen was squeezed to
    its longest word and ran to a dozen lines, so every row on screen was
    one short value over some 300px of nothing."""
    ctx, page = _open(browser, base, width=390, touch=True)
    try:
        until(page, "() => document.querySelector('.okt-table-scroll[data-fit=\"0\"]')")
        got = page.evaluate(
            """() => { const s = document.querySelector('.okt-table-scroll'); const t = s.querySelector('table');
              return { rows: [...t.tBodies[0].rows].map(r => Math.round(r.getBoundingClientRect().height)),
                       prose: Math.round(t.tHead.rows[0].cells[3].getBoundingClientRect().width),
                       page: document.documentElement.scrollWidth, view: innerWidth }; }"""
        )
        assert got["prose"] >= 200, got
        assert max(got["rows"]) <= 210, f"a two-line value stands in a row {max(got['rows'])}px tall: {got}"
        assert got["page"] <= got["view"], got
    finally:
        ctx.close()


def test_the_phone_floor_does_not_decide_whether_a_table_fits(browser, base):
    """The floor makes the table wider than it has to be, so the width it
    is drawn at cannot answer "would it fit". Narrow then wide must end
    where wide alone does."""
    ctx, page = _open(browser, base, width=390)
    try:
        until(page, "() => document.querySelector('.okt-table-scroll[data-fit=\"0\"]')")
        page.set_viewport_size({"width": 760, "height": 900})
        until(page, "() => document.querySelector('.okt-table-scroll[data-fit=\"1\"]')")
        page.set_viewport_size({"width": 390, "height": 664})
        until(page, "() => document.querySelector('.okt-table-scroll[data-fit=\"0\"]')")
    finally:
        ctx.close()
