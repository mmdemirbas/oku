"""A copy button works on a page that has no `navigator.clipboard`.

The asynchronous clipboard exists only in a secure context, so a site
served over plain http on a LAN name or address has none. Code blocks
then drew no copy button at all, and the path, chip, chart and rebuild
buttons drew one that did nothing when pressed. Every plain-text copy
now goes through one helper with the selected-textarea fallback the
table copy already had.

127.0.0.1 is a secure context, so the test takes the clipboard away
before the kit runs and asserts that it did.
"""

from __future__ import annotations

import http.server
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import highlighted, page_quiet, until

pytestmark = pytest.mark.browser

PAGE = """---
title: Copy
---

## Code {#code}

```python
print("copied without a clipboard API")
```

See [the file](#f/notes.txt).
"""

NO_CLIPBOARD = """
Object.defineProperty(Navigator.prototype, 'clipboard', { get: () => undefined, configurable: true });
window.__copied = [];
document.addEventListener('copy', (e) => {
  const t = e.target;
  const text = (t && 'value' in t && typeof t.selectionStart === 'number')
    ? t.value.slice(t.selectionStart, t.selectionEnd)
    : String(document.getSelection());
  window.__copied.push(text);
}, true);
"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    root: Path = tmp_path_factory.mktemp("copy")
    (root / "kit.json").write_text("{}", encoding="utf-8")
    (root / "notes.txt").write_text("a note\n", encoding="utf-8")
    (root / "copy.md").write_text(PAGE, encoding="utf-8")
    (root / "copy.html").write_text(cli._stub_for("Copy"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(root))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture
def opened(page, base):
    page.add_init_script(NO_CLIPBOARD)
    page.goto(f"{base}/copy.html", wait_until="load")
    page_quiet(page)
    assert page.evaluate("() => navigator.clipboard === undefined"), "the clipboard was not taken away"
    return page


def test_a_code_block_has_a_copy_button_that_copies(opened):
    highlighted(opened, "main pre code")
    btn = opened.locator("main .okt-code-bar .copy-btn")
    assert btn.count() == 1, "no copy button on a page without navigator.clipboard"
    btn.click()
    until(opened, "() => window.__copied.length > 0", what="a copy event fired")
    assert opened.evaluate("() => window.__copied") == ['print("copied without a clipboard API")']
    until(opened, "() => document.querySelector('main .copy-btn').classList.contains('copied')")


def test_a_file_chip_copies_its_path(opened):
    copy = opened.locator("main oku-filepath .okt-fp-copy")
    assert copy.count() == 1
    copy.click()
    until(opened, "() => window.__copied.length > 0", what="a copy event fired")
    assert opened.evaluate("() => window.__copied") == ["notes.txt"]
    until(opened, "() => document.querySelector('main .okt-fp-copy').classList.contains('okt-flash-ok')")
