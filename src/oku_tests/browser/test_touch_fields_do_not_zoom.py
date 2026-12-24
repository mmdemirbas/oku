"""On a touch screen every field the kit draws is at least 16px.

iPhone Safari zooms the page when a field under 16px takes focus and
leaves it zoomed after blur. The Contents filter was 13px and a table's
filter 12px, so each filter a phone reader typed into cost a pinch to get
the page back. The zoom itself cannot be reproduced in a headless
browser, so this holds its cause: the computed size under
`(pointer: coarse)`, and the desk size unchanged beside it.
"""

from __future__ import annotations

import http.server
import json
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

SNIPPET = json.dumps({"src": "<p>hi</p>"})

PAGE = f"""---
title: Fields
---

## Table {{#table}}

| Name | Kind | Score |
|---|---|---|
| a | x | 1 |
| b | y | 2 |
| c | x | 3 |

## Snippet {{#snippet}}

```oku-live-snippet
{SNIPPET}
```
"""

# The real elements where the page has them; the config panels'
# fields are opened by a click the test does not need, so they are
# measured as the same element in the same container.
SIZES = """() => {
    const made = [];
    const add = (html) => { const d = document.createElement('div'); d.innerHTML = html;
      document.body.appendChild(d); made.push(d); return d.firstElementChild; };
    add('<div class="okt-config-popover"><select class="okt-groupby-select"></select><input class="okt-cfg-colfilter"></div>');
    add('<select class="okc-cfg-select"></select>');
    add('<input class="okc-cfg-num" type="number">');
    add('<label class="personalize-field"><input type="text"></label>');
    const px = (sel) => { const e = document.querySelector(sel); return e ? parseFloat(getComputedStyle(e).fontSize) : null; };
    const out = {
      contents: px('page-nav .page-nav-filter-input'),
      tableFilter: px('main .okt-filter input'),
      groupBy: px('main .okt-groupby-select'),
      panelGroupBy: px('.okt-config-popover .okt-groupby-select'),
      columnFilter: px('.okt-cfg-colfilter'),
      chartSelect: px('.okc-cfg-select'),
      chartNumber: px('.okc-cfg-num'),
      placeholder: px('.personalize-field input'),
      snippet: px('oku-snippet .okt-snippet-editor'),
      snippetShadow: px('oku-snippet .okt-snippet-editor-shadow code'),
    };
    made.forEach(d => d.remove());
    return out;
}"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs: Path = tmp_path_factory.mktemp("fields") / "docs"
    docs.mkdir()
    (docs / "fields.md").write_text(PAGE, encoding="utf-8")
    (docs / "fields.html").write_text(cli._stub_for("Fields"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _sizes(browser, base: str, *, touch: bool) -> dict:
    ctx = browser.new_context(
        viewport={"width": 390, "height": 800} if touch else {"width": 1440, "height": 900}, has_touch=touch
    )
    try:
        page = ctx.new_page()
        page.goto(f"{base}/fields.html", wait_until="load")
        page_quiet(page)
        until(
            page,
            "() => !!document.querySelector('oku-snippet .okt-snippet-editor') && !!document.querySelector('main .okt-filter input')",
        )
        coarse = page.evaluate("() => matchMedia('(pointer: coarse)').matches")
        assert coarse is touch, "the pointer emulation did not take"
        return page.evaluate(SIZES)
    finally:
        ctx.close()


def test_every_field_is_16px_on_a_touch_screen(browser, base):
    got = _sizes(browser, base, touch=True)
    assert all(v is not None for v in got.values()), got
    small = {k: v for k, v in got.items() if v < 16}
    assert not small, f"fields under 16px on a touch screen: {small}"


def test_the_desk_sizes_are_unchanged(browser, base):
    """The rule is for a coarse pointer only: at the desk the fields keep
    the sizes the kit was drawn with."""
    got = _sizes(browser, base, touch=False)
    assert got["contents"] == 13 and got["tableFilter"] == 12, got
