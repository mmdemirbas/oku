"""A glossary term opens its card: by hover at the desk, by a tap on a phone.

An audit reported that the card never appeared, at the desk or on touch.
It looked for `[class*=gloss], [role=tooltip]`, and the kit's card is a
`div.oku-tooltip`, so the audit could not see it. These cases hold what
the reader needs, in the kit's own terms: the card opens with the
definition in it, stays inside a phone's screen, and a tap elsewhere
closes it.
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

PAGE = """---
title: Terms
---

## Body {#body}

A table format promises [ACID](#g/ACID) transactions.

## More {#more}

Text to tap on.
"""

CARD = """() => {
    const c = document.querySelector('.oku-tooltip');
    if (!c) return null;
    const r = c.getBoundingClientRect();
    return { text: c.innerText, x: r.x, right: r.right, w: r.width, vw: innerWidth };
}"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs: Path = tmp_path_factory.mktemp("terms") / "docs"
    docs.mkdir()
    (docs / "kit.json").write_text(json.dumps({"domains": ["data-platforms"]}), encoding="utf-8")
    (docs / "terms.md").write_text(PAGE, encoding="utf-8")
    (docs / "terms.html").write_text(cli._stub_for("Terms"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _open(browser, base: str, *, touch: bool):
    size = {"width": 390, "height": 800} if touch else {"width": 1440, "height": 900}
    ctx = browser.new_context(viewport=size, has_touch=touch)
    page = ctx.new_page()
    page.goto(f"{base}/terms.html", wait_until="load")
    page_quiet(page)
    until(
        page,
        "() => { const t = document.querySelector('glossary-term'); return !!t && !!t.getAttribute('data-def'); }",
    )
    return ctx, page


def test_hovering_a_term_at_the_desk_opens_its_card(browser, base):
    ctx, page = _open(browser, base, touch=False)
    try:
        box = page.locator("glossary-term").bounding_box()
        page.mouse.move(box["x"] + 2, box["y"] + 2)
        page.mouse.move(box["x"] + 6, box["y"] + 4)
        until(page, "() => !!document.querySelector('.oku-tooltip')", what="the card opened on hover")
        card = page.evaluate(CARD)
        assert "atomic" in card["text"].lower(), card
    finally:
        ctx.close()


def test_tapping_a_term_on_a_phone_opens_its_card_on_screen(browser, base):
    ctx, page = _open(browser, base, touch=True)
    try:
        page.locator("glossary-term").tap()
        until(page, "() => !!document.querySelector('.oku-tooltip')", what="the card opened on tap")
        card = page.evaluate(CARD)
        assert "atomic" in card["text"].lower(), card
        assert card["x"] >= 0 and card["right"] <= card["vw"], card
        page.locator("main h2").nth(1).tap()
        until(page, "() => !document.querySelector('.oku-tooltip')", what="a tap elsewhere closed it")
    finally:
        ctx.close()
