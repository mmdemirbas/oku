"""A closed Contents drawer takes no Tab stop.

Closed, the drawer is parked off-canvas at `left: -100%`, out of sight
and still in the tab order: measured on the kit's reference page, Tab
from the Contents button walked 21 links and buttons at x = -1370 before
it reached the page, at the desk and on a phone, and a screen reader read
them as page content. Closed, the panel is `inert`. The Contents button
lives outside it, so the way in stays reachable, and every state that
shows the panel lifts the flag.
"""

from __future__ import annotations

import http.server
import threading
from pathlib import Path

import pytest

from oku import cli

from ._drawer import reader_chose_unpinned
from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

PAGE = """---
title: Drawer
---

## First {#first}

A [link](#second) in the page.

## Second {#second}

### Inner {#inner}

Another [link](#first).
"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs: Path = tmp_path_factory.mktemp("closed") / "docs"
    docs.mkdir()
    (docs / "drawer.md").write_text(PAGE, encoding="utf-8")
    (docs / "drawer.html").write_text(cli._stub_for("Drawer"), encoding="utf-8")
    (docs / "other.md").write_text("---\ntitle: Other\n---\n\n## A {#a}\n\nText.\n", encoding="utf-8")
    (docs / "other.html").write_text(cli._stub_for("Other"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _open(browser, base: str, width: int, *, touch: bool = False, pinned: bool = False):
    ctx = browser.new_context(viewport={"width": width, "height": 800}, has_touch=touch)
    if pinned:
        ctx.add_init_script("localStorage.setItem('oku-drawer-pinned', '1')")
    page = ctx.new_page()
    reader_chose_unpinned(page)
    page.goto(f"{base}/drawer.html", wait_until="load")
    page_quiet(page)
    until(page, "() => !!document.querySelector('page-nav .page-nav-filter-input')")
    return ctx, page


def _tab_walk(page, presses: int = 40) -> list[dict]:
    stops = []
    for _ in range(presses):
        page.keyboard.press("Tab")
        stops.append(
            page.evaluate(
                """() => { const a = document.activeElement;
                  return { inNav: !!(a && a.closest && a.closest('page-nav')),
                           toggle: !!(a && a.matches && a.matches('.ctrl-btn.drawer-toggle')),
                           what: a ? (a.tagName + '.' + a.className).slice(0, 60) : null }; }"""
            )
        )
    return stops


@pytest.mark.parametrize(("width", "touch"), [(1440, False), (390, True)])
def test_tab_skips_the_closed_drawer_and_reaches_its_button(browser, base, width, touch):
    ctx, page = _open(browser, base, width, touch=touch)
    try:
        assert page.evaluate("() => !document.body.classList.contains('drawer-open')"), "precondition: closed"
        stops = _tab_walk(page)
        inside = [s["what"] for s in stops if s["inNav"]]
        assert not inside, f"Tab reached {len(inside)} stops in the closed drawer: {inside[:5]}"
        assert any(s["toggle"] for s in stops), "the Contents button is no longer reachable"
    finally:
        ctx.close()


def test_opening_the_drawer_from_the_keyboard_lets_tab_in(browser, base):
    ctx, page = _open(browser, base, 1440)
    try:
        page.focus(".ctrl-btn.drawer-toggle")
        page.keyboard.press("Enter")
        until(page, "() => document.body.classList.contains('drawer-pinned')")
        assert any(s["inNav"] for s in _tab_walk(page, 6)), "an open drawer must take Tab"
        # Closed again with focus inside it: focus goes back to the button,
        # not to <body>, and the panel is inert once more.
        page.focus("page-nav .page-nav-filter-input")
        page.evaluate("() => setDrawerState('closed')")
        got = page.evaluate(
            "() => ({ inert: document.querySelector('page-nav').inert,"
            " toggle: document.activeElement.matches('.ctrl-btn.drawer-toggle') })"
        )
        assert got == {"inert": True, "toggle": True}, got
    finally:
        ctx.close()


def test_a_remembered_pin_opens_a_drawer_that_takes_tab(browser, base):
    """The pin is restored before the panel exists on a standalone page and
    early on a served one; the panel has to take the state on arrival."""
    ctx, page = _open(browser, base, 1440, pinned=True)
    try:
        until(page, "() => document.body.classList.contains('drawer-pinned')")
        assert page.evaluate("() => document.querySelector('page-nav').inert") is False
    finally:
        ctx.close()
