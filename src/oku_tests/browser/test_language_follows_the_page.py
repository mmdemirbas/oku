"""A move to a page in another language draws that page's chrome in its language.

The site tree lists base pages, so on a bilingual site every tree row
clicked from a Turkish page is a move to an English one. Served and in
`dist/site` that move was an in-place render: the address, the text and
`<html lang>` turned English while every control the kit had built and
translated on the Turkish page stayed Turkish. Two things kept it there.
`__okuI18n.load()` returned for `en` without dropping the Turkish table,
so words built after the move were still looked up in it; and the
localize pass only maps English to a target, so nothing maps a Turkish
label back. A move across languages is now a full load.

`dist/standalone` is not here: there each file is opened by the browser's
own navigation and carries its own table, so the defect cannot occur.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

TABLE = """
| Ad | Puan |
|---|---|
| a | 1 |
| b | 2 |
"""


@pytest.fixture(scope="module")
def tree(tmp_path_factory) -> Path:
    docs = tmp_path_factory.mktemp("langmove") / "docs"
    docs.mkdir()
    (docs / "kit.json").write_text(
        json.dumps(
            {
                "languages": [{"code": "en", "label": "English"}, {"code": "tr", "label": "Türkçe"}],
                "defaultLanguage": "en",
            }
        ),
        encoding="utf-8",
    )
    (docs / "one.md").write_text(
        "---\ntitle: One\norder: 10\n---\n\n## Body {#body}\n\nGo to [two](two.md).\n" + TABLE,
        encoding="utf-8",
    )
    (docs / "one.tr.md").write_text(
        "---\ntitle: Bir\norder: 10\n---\n\n## Body {#body}\n\n"
        "İngilizce [iki](two.md) ve Türkçe [iki](two.tr.md).\n" + TABLE,
        encoding="utf-8",
    )
    (docs / "two.md").write_text(
        "---\ntitle: Two\norder: 20\n---\n\n## Body {#body}\n\nSecond page.\n" + TABLE, encoding="utf-8"
    )
    (docs / "two.tr.md").write_text(
        "---\ntitle: İki\norder: 20\n---\n\n## Body {#body}\n\nİkinci sayfa.\n" + TABLE, encoding="utf-8"
    )
    for name in ("one", "one.tr", "two", "two.tr"):
        (docs / f"{name}.html").write_text(cli._stub_for(name), encoding="utf-8")
    # The front door: an index with no page of its own, drawn from the
    # manifest in the tree's language (`defaultLanguage`, English). The
    # shell carries a manifest, as the one `oku init` writes does; the
    # build refreshes it.
    stale = {
        "schema_version": 1,
        "root": ".",
        "pages": [{"path": "one.html", "source": "one.md", "title": "One"}],
    }
    (docs / "index.html").write_text(cli._stub_for("Documentation", inline_manifest=stale), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs


@pytest.fixture(scope="module", params=["served", "site"])
def base(request, tree):
    if request.param == "served":
        handler = cli._make_serve_handler(tree)
    else:
        handler = functools.partial(
            http.server.SimpleHTTPRequestHandler, directory=str(tree / "dist" / "site")
        )
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


CHROME = """() => ({
    lang: document.documentElement.lang,
    path: location.pathname.split('/').pop(),
    sameDocument: window.__okuMarker === 1,
    menu: document.querySelector('.ctrl-btn.menu-toggle').getAttribute('aria-label'),
    filter: (document.querySelector('.okt-filter input') || {}).placeholder || null,
    table: !!(window.__okuI18n && window.__okuI18n.table()),
})"""


def _open(page, url: str) -> None:
    page.goto(url, wait_until="load")
    page_quiet(page)
    until(
        page,
        "() => !!document.querySelector('.ctrl-btn.menu-toggle') && !!document.querySelector('.okt-filter input')",
    )


def _follow(page, href: str, title: str, *, reload: bool) -> dict:
    """Click the link and wait for the page it leads to.

    A move across languages is a full load, and the address bar names the
    target BEFORE that load starts: the click pushes the URL, the kit
    fetches the page, sees another language and reloads. Waiting on
    `location` and `readyState` therefore passed on the OLD document, and
    `page_quiet` then polled a document the reload was tearing down (CI,
    one run in two: "nan polls, last changes: None"). `expect_navigation`
    is no answer either: Playwright counts the pushState as a navigation
    and returns on it. The page's `load` event fires for a new document
    only, so the reload is waited for as that, and only the new document
    is asked anything. A move within one language renders in place and has no
    navigation to wait for; `__okuCurrentPage` changes at the click, so
    what is waited for is the new page's own heading."""
    page.evaluate("() => { window.__okuMarker = 1; }")
    link = page.locator(f'main a[href^="{href}"]')
    if reload:
        with page.expect_event("load"):
            link.click()
    else:
        link.click()
        until(
            page,
            f"() => ((document.querySelector('main h1') || {{}}).textContent || '').trim().startsWith('{title}')",
        )
    page_quiet(page)
    until(page, "() => !!document.querySelector('.okt-filter input')")
    return page.evaluate(CHROME)


def test_a_turkish_page_shows_turkish_chrome(page, base):
    """The precondition: without it the next case passes on a page that
    was never translated."""
    _open(page, f"{base}/one.tr.html")
    got = page.evaluate(CHROME)
    assert got["lang"] == "tr", got
    assert got["menu"] != "Display settings", got
    assert got["filter"] != "Filter…", got


def test_a_move_to_an_english_page_draws_english_chrome(page, base):
    _open(page, f"{base}/one.tr.html")
    got = _follow(page, "two.html", "Two", reload=True)
    assert got["lang"] == "en", got
    assert got["menu"] == "Display settings", got
    assert got["filter"] == "Filter…", got
    assert got["table"] is False, got
    assert got["sameDocument"] is False, "a move across languages is a full load"


def test_a_move_within_one_language_stays_in_place(page, base):
    """The full load is for a change of language only; a move between two
    Turkish pages keeps the in-place render and everything it keeps."""
    _open(page, f"{base}/one.tr.html")
    got = _follow(page, "two.tr.html", "İki", reload=False)
    assert got["lang"] == "tr", got
    assert got["sameDocument"] is True, "a move within one language renders in place"
    assert got["menu"] != "Display settings", got


def test_a_move_to_the_front_door_in_another_language_is_a_full_load(page, base):
    """The front door is drawn in place from the manifest, and that path
    returned before the language was compared: from a Turkish page the
    way back drew the English door under Turkish controls, then set
    `<html lang>` to `en`, so the next move from the door compared `en`
    with `en` and kept them too. The door is asked its language first,
    as a page is."""
    _open(page, f"{base}/one.tr.html")
    page.evaluate("() => { window.__okuMarker = 1; }")
    with page.expect_event("load"):
        page.eval_on_selector("page-nav .page-nav-home", "a => a.click()")
    page_quiet(page)
    until(page, "() => !!document.querySelector('.ctrl-btn.menu-toggle')")
    got = page.evaluate(
        """() => ({
        lang: document.documentElement.lang,
        path: location.pathname.split('/').pop(),
        sameDocument: window.__okuMarker === 1,
        menu: document.querySelector('.ctrl-btn.menu-toggle').getAttribute('aria-label'),
        table: !!(window.__okuI18n && window.__okuI18n.table()),
    })"""
    )
    assert got["path"] == "index.html", got
    assert got["lang"] == "en", got
    assert got["sameDocument"] is False, "a move across languages is a full load, the front door's too"
    assert got["menu"] == "Display settings", got
    assert got["table"] is False, got
