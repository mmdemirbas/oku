"""`page_quiet` waits for what the walk started, not for a quiet spell.

`__okuRendered` marks the end of the renderer's walk, and three passes
the walk starts finish later, each behind a fetch: Mermaid drawing a
diagram, Prism highlighting code, KaTeX setting a formula. While the
fetch is in flight nothing in the document changes, so a waiter that
polls for the page to stop changing returns in the gap. That is how CI
compared a `dist/site` page whose diagram still read `Rendering…`
against a standalone one where it was drawn
(`test_delivery_parity.py`: okt-host 1 vs 2, svg 4 vs 9, 88 vs 84
characters), while the same tree passed locally where the fetch was
quick.

Each case HOLDS the one request its pass is waiting on, so the gap is
as long as the test wants rather than as long as the network happens to
make it. The kit counts the in-flight work (`window.__okuBusy()`), and
`page_quiet` must not return while it is above zero. Release is an
abort, so the pass ends in its failure state (an error card, plain code,
the TeX as written) and nothing here needs the network.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import os
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

PAGE = """---
title: Late work
summary: A diagram, code and a formula.
---

## Figures {#figures}

```mermaid
flowchart LR
  A["in"] --> B["out"]
```

```python
def f(x):
    return x + 1
```

```math
\\int_0^1 x^2\\,dx = \\frac{1}{3}
```
"""

CASES = {
    "mermaid": "() => [...document.querySelectorAll('oku-diagram')]"
    ".every(d => d._rendered || !!d.querySelector('.okd-error'))",
    "prism": "() => !!document.querySelector('pre code .okt-code-line')",
    "katex": "() => [...document.querySelectorAll('oku-math')].every(m => !!m.querySelector('.katex')"
    " || m.classList.contains('okt-math-unloaded') || m.classList.contains('okt-math-error'))",
    # A face that lands later widens the text and moves a link out from
    # under a pointer that is still, so its hover card never opens.
    "woff2": "() => document.fonts.status === 'loaded'",
}


@pytest.fixture(scope="module")
def site_url(tmp_path_factory):
    docs = tmp_path_factory.mktemp("latework") / "docs"
    docs.mkdir(parents=True)
    (docs / "page.md").write_text(PAGE, encoding="utf-8")
    (docs / "page.html").write_text(cli._stub_for("Late work"), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(docs / "dist" / "site"))
    handler.log_message = lambda *a, **k: None  # type: ignore[method-assign]  # quiet test server
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.mark.parametrize("needle", sorted(CASES))
def test_page_quiet_waits_while_a_fetch_the_walk_started_is_held(browser, site_url, needle) -> None:
    if needle == "woff2" and not cli.vendor_fonts_present():
        pytest.skip("the faces were never fetched, so the build names none")
    held: list = []
    state = {"holding": True}

    def route(r) -> None:
        url = r.request.url
        if needle in url:
            if state["holding"]:
                held.append(r)
            else:
                r.abort()
        elif url.startswith(site_url):
            r.continue_()
        else:
            # Every other remote origin is refused, so the case does not
            # depend on the network and only the held pass is in flight.
            r.abort()

    context = browser.new_context(viewport={"width": 1280, "height": 900})
    try:
        # `**/*`, never `https://**`, which matches nothing (CLAUDE.md).
        context.route("**/*", route)
        page = context.new_page()
        # Not `load`: a script added before that event delays it, so where
        # the page renders before its first faces arrive, `load` waits for
        # the very request held here.
        page.goto(f"{site_url}/page.html", wait_until="domcontentloaded")
        until(page, "() => window.__okuRendered === true", what="the page rendered")
        assert page.evaluate("() => typeof window.__okuBusy === 'function' && window.__okuBusy()") >= 1, (
            f"the kit does not count the {needle} pass"
        )
        with pytest.raises(AssertionError):
            page_quiet(page, timeout=1500)
        # The hold has to be real, or this is a test of the happy path.
        assert held, f"no request for {needle} was seen to hold"

        state["holding"] = False
        for r in held:
            r.abort()
        page_quiet(page)
        assert page.evaluate("() => window.__okuBusy()") == 0
        assert page.evaluate(CASES[needle]), f"page_quiet returned before the {needle} pass finished"
    finally:
        context.close()
