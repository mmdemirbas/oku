"""A reader's saved column width survives the move to the kit's own key.

The width choice was stored under a key carrying the kit's former name.
The key is `oku-content-width` now, and a choice saved under the old one
is moved once — read, written under the new key, and the old key
removed — so nobody's saved width resets with the rename.
"""

from __future__ import annotations

import http.server
import json
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet

pytestmark = pytest.mark.browser

OLD, NEW = "htmldoc-content-width", "oku-content-width"


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs: Path = tmp_path_factory.mktemp("width") / "docs"
    docs.mkdir()
    (docs / "width.md").write_text("---\ntitle: Width\n---\n\n## A {#a}\n\nText.\n", encoding="utf-8")
    (docs / "width.html").write_text(cli._stub_for("Width"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _load_with(page, base: str, stored: dict) -> dict:
    # Seeded once per context, before the kit runs, and not again on a
    # reload — the reload is what shows the move is permanent.
    page.add_init_script(
        "if (!sessionStorage.getItem('seeded')) { sessionStorage.setItem('seeded', '1');"
        f" for (const [k, v] of Object.entries({json.dumps(stored)})) localStorage.setItem(k, v); }}"
    )
    page.goto(f"{base}/width.html", wait_until="load")
    page_quiet(page)
    return page.evaluate(
        f"""() => ({{ body: document.body.getAttribute('data-content-width'),
                     now: localStorage.getItem('{NEW}'), before: localStorage.getItem('{OLD}') }})"""
    )


def test_a_width_saved_under_the_old_key_is_moved(page, base):
    got = _load_with(page, base, {OLD: "narrow"})
    assert got == {"body": "narrow", "now": "narrow", "before": None}, got
    page.reload(wait_until="load")
    page_quiet(page)
    assert page.evaluate("() => document.body.getAttribute('data-content-width')") == "narrow"


def test_a_retired_mode_under_the_old_key_still_resolves(page, base):
    got = _load_with(page, base, {OLD: "wide"})
    assert got == {"body": "comfortable", "now": "comfortable", "before": None}, got


def test_the_new_key_wins_over_a_leftover_old_one(page, base):
    got = _load_with(page, base, {OLD: "narrow", NEW: "max"})
    assert got == {"body": "max", "now": "max", "before": None}, got
