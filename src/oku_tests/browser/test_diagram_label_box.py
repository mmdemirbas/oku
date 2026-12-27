"""A diagram's label is measured at the size and in the face it is drawn in."""

from __future__ import annotations

import http.server
import threading

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

PAGE = """---
title: Labels
---

## One

```mermaid
flowchart LR
  A[settings file and defaults] --> B[loader]
```
"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs = tmp_path_factory.mktemp("labels") / "docs"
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


def test_a_diagram_label_fills_the_box_it_was_measured_for(browser, base):
    """Labels were measured at Mermaid's 16px and drawn at 13: a label that
    took two lines at 16 stood on one line in the top half of its box."""
    ctx, page = _open(browser, base, width=1440, height=900)
    try:
        page.evaluate("() => document.querySelector('oku-diagram').scrollIntoView()")
        until(page, "() => document.querySelector('oku-diagram svg foreignObject')")
        page_quiet(page)
        got = page.evaluate(
            """() => [...document.querySelectorAll('oku-diagram svg .node')].map(n => {
              const box = n.querySelector('rect, polygon, path').getBoundingClientRect();
              const span = document.createRange(); span.selectNodeContents(n.querySelector('foreignObject'));
              const t = span.getBoundingClientRect();
              return { text: n.textContent.trim(), off: Math.abs((t.top + t.bottom) / 2 - (box.top + box.bottom) / 2),
                       size: getComputedStyle(n.querySelector('foreignObject span, foreignObject p')).fontSize }; })"""
        )
        assert len(got) == 2, got
        for g in got:
            assert g["off"] <= 3, f"the label is not in the middle of its box: {g}"
    finally:
        ctx.close()
