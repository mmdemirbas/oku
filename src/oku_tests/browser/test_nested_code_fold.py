"""A fold inside a fold keeps its own state when the outer one opens.

Folding toggled `okt-line-hidden` over the pressed marker's range with
that marker's new state. Opening the outer block therefore showed the
inner block's lines too, while the inner marker kept `okt-folded` and
`aria-expanded="false"`: the marker said folded over visible lines, and
the next press "unfolded" what was already showing. Which lines are
hidden is now derived from every folded marker.
"""

from __future__ import annotations

import http.server
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

PAGE = """---
title: Folds
---

## Code {#code}

```js
function outer() {
  const a = 1;
  if (a) {
    call(a);
    call(a);
  }
  return a;
}
```
"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs: Path = tmp_path_factory.mktemp("folds") / "docs"
    docs.mkdir()
    (docs / "folds.md").write_text(PAGE, encoding="utf-8")
    (docs / "folds.html").write_text(cli._stub_for("Folds"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


STATE = """() => {
    const lines = [...document.querySelectorAll('pre code > .okt-code-line')];
    const marker = i => lines[i].querySelector(':scope > .okt-fold-marker');
    return {
      hidden: lines.map((l, i) => l.classList.contains('okt-line-hidden') ? i : -1).filter(i => i >= 0),
      inner: marker(2).getAttribute('aria-expanded'),
      outer: marker(0).getAttribute('aria-expanded'),
    };
}"""


def _press(page, line: int) -> dict:
    page.locator("pre code > .okt-code-line").nth(line).locator(":scope > .okt-fold-marker").click()
    return page.evaluate(STATE)


def test_opening_the_outer_block_leaves_the_inner_one_folded(page, base):
    page.goto(f"{base}/folds.html", wait_until="load")
    page_quiet(page)
    until(
        page,
        "() => document.querySelectorAll('.okt-fold-marker.okt-foldable').length === 2",
        what="two folds",
    )

    assert _press(page, 2) == {"hidden": [3, 4], "inner": "false", "outer": "true"}
    assert _press(page, 0) == {"hidden": [1, 2, 3, 4, 5, 6], "inner": "false", "outer": "false"}
    # The defect: here the inner lines showed under a marker saying folded.
    assert _press(page, 0) == {"hidden": [3, 4], "inner": "false", "outer": "true"}
    # And one press on the inner marker opens it, not two.
    assert _press(page, 2) == {"hidden": [], "inner": "true", "outer": "true"}
