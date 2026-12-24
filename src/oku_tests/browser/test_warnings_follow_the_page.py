"""The warning badge belongs to the page it warns about.

The list was cleared on every `hashchange`, a rule written for the old
hash router, where a hash change meant a page change. Under path routing
a hash change is a contents row or any `#anchor` link, so the first one
a reader clicked emptied the list of a page that still had the defect.
And a move to another page goes through `pushState`, which fires no
`hashchange`, so the old page's warnings stayed on the badge over the
new one. The list is now cleared where another page is rendered.
"""

from __future__ import annotations

import http.server
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs: Path = tmp_path_factory.mktemp("warnings") / "docs"
    docs.mkdir()
    (docs / "one.md").write_text(
        "---\ntitle: One\norder: 10\n---\n\n## First {#first}\n\nTo [the second section](#second) "
        "or [page two](two.md).\n\n## Second {#second}\n\nMore.\n",
        encoding="utf-8",
    )
    (docs / "two.md").write_text(
        "---\ntitle: Two\norder: 20\n---\n\n## Body {#body}\n\nText.\n", encoding="utf-8"
    )
    for name in ("one", "two"):
        (docs / f"{name}.html").write_text(cli._stub_for(name), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


BADGE = """() => {
    const b = document.querySelector('.warning-indicator');
    return !!b && b.style.display !== 'none';
}"""

WARN = """() => window.dispatchEvent(new CustomEvent('oku:warnings',
    { detail: [{ code: 'test-warning', msg: 'something on this page failed', level: 'warn' }] }))"""


def _open_with_a_warning(page, base: str) -> None:
    page.goto(f"{base}/one.html", wait_until="load")
    page_quiet(page)
    page.evaluate(WARN)
    until(page, BADGE, what="the badge showed for the warning")


def test_an_anchor_link_keeps_the_warning(page, base):
    _open_with_a_warning(page, base)
    page.click('main a[href="#second"]')
    until(page, "() => location.hash === '#second'")
    # A hashchange handler runs in the task after the hash moved; one
    # frame later it has run.
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
    assert page.evaluate(BADGE), "a #anchor link cleared the warning of the page it is still on"


def test_a_move_to_another_page_drops_the_warning(page, base):
    _open_with_a_warning(page, base)
    page.click('main a[href^="two.html"]')
    until(page, "() => location.pathname.endsWith('/two.html') && window.__okuCurrentPage === 'two.html'")
    page_quiet(page)
    assert not page.evaluate(BADGE), "the previous page's warning stayed on the badge"
