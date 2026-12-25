"""Below 900px the Contents drawer is a modal dialog, and behaves as one.

The modal state was a scrim and `overflow: hidden`, which cover the page
for the eye only: Tab walked into the links behind the scrim and a
screen reader read the page under the panel. Now the page behind is
`inert`, the panel is `role="dialog"` with `aria-modal`, focus moves
into it on open and back to the Contents button on close. What is drawn
above the scrim — the Contents button, the corner cluster — stays live,
because the Contents button is how a phone reader closes the panel.
"""

from __future__ import annotations

import http.server
import threading
from pathlib import Path

import pytest

from oku import cli

from ._drawer import reader_chose_unpinned
from ._wait import box_stable, page_quiet, until

pytestmark = pytest.mark.browser

PAGE = """---
title: Drawer
---

## First {#first}

A [link](#second) in the page behind.

## Second {#second}

Another [link](#first).

## Third {#third}

Text.
"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs: Path = tmp_path_factory.mktemp("drawer") / "docs"
    docs.mkdir()
    (docs / "drawer.md").write_text(PAGE, encoding="utf-8")
    (docs / "drawer.html").write_text(cli._stub_for("Drawer"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


STATE = """() => {
    const nav = document.querySelector('page-nav');
    const main = document.querySelector('main');
    const a = document.activeElement;
    return {
      modal: document.body.classList.contains('drawer-modal'),
      role: nav.getAttribute('role'),
      ariaModal: nav.getAttribute('aria-modal'),
      mainInert: !!main.closest('[inert]'),
      toggleInert: !!document.querySelector('.ctrl-btn.drawer-toggle').closest('[inert]'),
      clusterInert: !!document.getElementById('oku-chrome-cluster').closest('[inert]'),
      focusInNav: nav.contains(a),
      focusOnToggle: !!(a && a.matches && a.matches('.ctrl-btn.drawer-toggle')),
    };
}"""


def _open(page, base: str, width: int) -> None:
    page.set_viewport_size({"width": width, "height": 800})
    reader_chose_unpinned(page)
    page.goto(f"{base}/drawer.html", wait_until="load")
    page_quiet(page)


def test_the_scrim_layer_the_kit_names_is_the_one_the_stylesheet_draws(page, base):
    """What counts as "behind" is decided against the scrim's z-index; a
    second copy of that number that drifts makes the wrong things inert."""
    _open(page, base, 390)
    page.click(".ctrl-btn.drawer-toggle")
    until(page, "() => document.body.classList.contains('drawer-modal')")
    z = page.evaluate("() => getComputedStyle(document.body, '::before').zIndex")
    assert z == str(page.evaluate("() => DRAWER_SCRIM_Z")), z


def test_opening_the_modal_drawer_makes_a_dialog_and_moves_focus_into_it(page, base):
    _open(page, base, 390)
    page.click(".ctrl-btn.drawer-toggle")
    until(page, "() => document.body.classList.contains('drawer-modal')")
    box_stable(page, "page-nav")
    got = page.evaluate(STATE)
    assert got["role"] == "dialog" and got["ariaModal"] == "true", got
    assert got["mainInert"], got
    assert not got["toggleInert"] and not got["clusterInert"], got
    assert got["focusInNav"], got


def test_tab_never_reaches_the_page_behind(page, base):
    _open(page, base, 390)
    page.click(".ctrl-btn.drawer-toggle")
    until(page, "() => document.body.classList.contains('drawer-modal')")
    escaped = []
    for _ in range(30):
        page.keyboard.press("Tab")
        where = page.evaluate("() => { const a = document.activeElement; return a && !!a.closest('main'); }")
        if where:
            escaped.append(page.evaluate("() => document.activeElement.outerHTML.slice(0, 80)"))
    assert not escaped, escaped


def test_escape_closes_it_and_hands_focus_back(page, base):
    _open(page, base, 390)
    page.focus(".ctrl-btn.drawer-toggle")
    page.keyboard.press("Enter")
    until(page, "() => document.body.classList.contains('drawer-modal')")
    page.keyboard.press("Escape")
    until(page, "() => !document.body.classList.contains('drawer-modal')")
    got = page.evaluate(STATE)
    assert got["role"] is None and got["ariaModal"] is None, got
    assert not got["mainInert"], got
    assert got["focusOnToggle"], got


def test_the_pinned_drawer_is_not_a_dialog(page, base):
    """At desk width the drawer pins beside the text the reader keeps
    reading, so nothing may become inert."""
    _open(page, base, 1440)
    page.click(".ctrl-btn.drawer-toggle")
    until(page, "() => document.body.classList.contains('drawer-pinned')")
    got = page.evaluate(STATE)
    assert got["role"] is None and not got["mainInert"], got
