"""Browser-level regression tests.

These pin the UI invariants from CLAUDE.md as numeric Playwright
assertions — pytest alone can't see spatial overlap, off-canvas
geometry, or script execution. They run against the REAL serve
handler (markdown→page synthesis included) on an ephemeral port,
in headless chromium.

The whole package auto-skips when the chromium binary isn't
installed (`uv run playwright install chromium` to enable).
"""

from __future__ import annotations

import http.server
import os
import threading
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")

from oku import cli  # noqa: E402


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    """Text is measured in some tests. Linux hints each glyph to whole pixels, so a
    string's width there is not proportional to its size; macOS ignores the flag."""
    args = [*browser_type_launch_args.get("args", []), "--font-render-hinting=none"]
    return {**browser_type_launch_args, "args": args}


@pytest.fixture(scope="session", autouse=True)
def _cpu_throttle(request, _require_chromium):
    # After the chromium check: that check opens a Playwright of its own,
    # and two sync instances cannot be open at once.
    """`--cpu-throttle 4` runs every page at a quarter of the CPU.

    A test that waits on a signal holds at any speed; one that waits on
    the clock, or reads a value the page has not finished writing, fails
    here first — which is how the CI flakes are reproduced on a fast
    machine. Pages are made through `BrowserContext.new_page` and
    `Browser.new_page` in this suite, so both are wrapped; the CDP
    sessions are kept, because a collected session may take its
    emulation with it. The rate is read back from each page by timing a
    fixed loop against an unthrottled page, so a throttle that silently
    did not apply fails the run instead of passing it.
    """
    rate = request.config.getoption("--cpu-throttle")
    if not rate or rate <= 1:
        yield
        return
    from playwright.sync_api import Browser, BrowserContext

    sessions = []

    def throttle(page):
        cdp = page.context.new_cdp_session(page)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": rate})
        sessions.append(cdp)
        return page

    ctx_new_page, browser_new_page = BrowserContext.new_page, Browser.new_page
    BrowserContext.new_page = lambda self, *a, **k: throttle(ctx_new_page(self, *a, **k))
    Browser.new_page = lambda self, *a, **k: throttle(browser_new_page(self, *a, **k))
    try:
        browser = request.getfixturevalue("browser")
        loop = "() => { const t = performance.now(); let x = 0; for (let i = 0; i < 2e7; i++) x += i % 7; return performance.now() - t; }"
        plain = browser_new_page(browser)
        slow = browser.new_page()
        ratio = slow.evaluate(loop) / plain.evaluate(loop)
        plain.close()
        slow.close()
        assert ratio > rate * 0.5, f"--cpu-throttle {rate} measured a {ratio:.1f}x slowdown: not applied"
        yield
    finally:
        BrowserContext.new_page, Browser.new_page = ctx_new_page, browser_new_page


@pytest.fixture(scope="session", autouse=True)
def _require_chromium():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        exe = Path(p.chromium.executable_path)
    if exe.exists():
        return
    # Locally, a missing browser is a setup detail and skipping is right.
    # In CI it is the difference between "the UI suite passed" and "the
    # UI suite never ran", which reads identically in a green summary —
    # so CI sets OKU_REQUIRE_BROWSER=1 and this fails loudly instead.
    message = "chromium not installed — run `playwright install chromium`"
    if os.environ.get("OKU_REQUIRE_BROWSER"):
        pytest.fail(f"OKU_REQUIRE_BROWSER is set but {message}")
    pytest.skip(message)


@pytest.fixture(scope="session")
def site_url():
    """The repo served by the real dev-server handler on an ephemeral
    port — same markdown→page synthesis path `oku serve` uses."""
    root = Path(__file__).resolve().parents[3]
    handler = cli._make_serve_handler(root)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
