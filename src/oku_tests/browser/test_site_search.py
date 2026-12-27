"""Search takes the reader to what it found, in the page's language.

Five defects, each a reader's dead end, all in one modal:

  - the site index was each page's markdown SOURCE in one hidden
    paragraph, so an excerpt read `> [!TLDR] > **…**`, and with no
    heading in it Pagefind had no section to link to: every hit opened at
    the top of the page, however deep the word sat;
  - ten results were fetched and the rest were unreachable, under a
    status line counting all of them;
  - the modal is built on first open, after the localize pass and outside
    every scope it walks, so a Turkish page searched in English;
  - it sat at z-index 400 under the file viewer's 1000, so Ctrl+K with a
    file open put the box out of sight, and one Escape closed the search
    AND the viewer;
  - an in-page hit (all a standalone file has) scrolled the page behind
    the modal and left the modal open over it.

Both delivery modes, because they search differently: the site asks
Pagefind, a standalone file searches itself.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet

pytestmark = pytest.mark.browser

FILLER = "\n\n".join(
    f"Filler paragraph {i} about nothing in particular, long enough to push the page." for i in range(12)
)

GUIDE_MD = (
    "---\ntitle: Guide\nsummary: The guide.\n---\n\n"
    "> [!TLDR]\n> **Quillwort** opens this page.\n\n"
    + "".join(f"## Section {n} {{#s{n}}}\n\n{FILLER}\n\n" for n in range(1, 6))
    + "## Deep section {#deep}\n\nThe word zephyrine lives only here.\n\n"
    + f"{FILLER}\n\n"
    + "## Notes {#notes}\n\nA file: [notes.txt](#f/notes.txt).\n"
)

TR_MD = "---\ntitle: Türkçe\nsummary: Türkçe sayfa.\nlang: tr\n---\n\n## Giriş {#giris}\n\nKelime yaprakbiti burada.\n"

COMMON = 13  # pages holding the word below: more than one batch of ten


def _pagefind_available() -> bool:
    try:
        return (
            subprocess.run([sys.executable, "-m", "pagefind", "--version"], capture_output=True).returncode
            == 0
        )
    except OSError:
        return False


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    if not _pagefind_available():
        pytest.skip("pagefind is not installed (uv sync --extra search)")
    docs = tmp_path_factory.mktemp("search") / "docs"
    docs.mkdir(parents=True)
    pages = {"guide": GUIDE_MD, "tr": TR_MD}
    for i in range(COMMON):
        pages[f"p{i:02d}"] = (
            f"---\ntitle: Page {i}\n---\n\n## Part {{#part}}\n\nThe word marshwort, page {i}.\n"
        )
    for name, md in pages.items():
        (docs / f"{name}.md").write_text(md, encoding="utf-8")
        (docs / f"{name}.html").write_text(cli._stub_for(name), encoding="utf-8")
    (docs / "notes.txt").write_text("a note\n", encoding="utf-8")
    (docs / "kit.json").write_text('{"rebuild_command": false}', encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=False, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    assert (docs / "dist" / "site" / "pagefind" / "pagefind.js").exists(), "no index was built"
    return docs / "dist"


@pytest.fixture(scope="module")
def site(built):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):  # noqa: D401
            pass

    srv = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Quiet, directory=str(built / "site"))
    )
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


def _url(mode, built, site, name):
    return site + f"{name}.html" if mode == "site" else (built / "standalone" / f"{name}.html").as_uri()


def _open(browser, url, width=1440, height=900, touch=False):
    context = browser.new_context(viewport={"width": width, "height": height}, has_touch=touch)
    page = context.new_page()
    page.goto(url, wait_until="load")
    page_quiet(page)
    page.evaluate("() => window.__okuI18n.load()")
    return context, page


def _search(page, query, *, settled="li.search-result"):
    page.keyboard.press("Control+k")
    page.wait_for_selector(".search-modal.open .search-input")
    page.fill(".search-input", query)
    page.wait_for_selector(f".search-modal {settled}")


IN_VIEW = """(id) => { const e = document.getElementById(id); if (!e) return null;
  const r = e.getBoundingClientRect(); return {top: Math.round(r.top), h: innerHeight}; }"""
MODAL_OPEN = "() => document.querySelector('.search-modal').classList.contains('open')"
# The heading lands at its :target scroll margin (80px), clear of the
# chrome buttons; a hit routed as a pushState skipped it and sat at 18px.
LANDED = (
    "() => { const r = document.getElementById('deep').getBoundingClientRect();"
    " return r.top >= 70 && r.top <= 90; }"
)


@pytest.mark.parametrize("width", [1440, 390])
def test_a_site_hit_links_to_its_section_and_lands_there(browser, built, site, width):
    context, page = _open(browser, _url("site", built, site, "guide"), width=width, touch=width < 600)
    try:
        assert page.evaluate(
            "() => document.getElementById('deep').getBoundingClientRect().top > innerHeight"
        )
        _search(page, "zephyrine")
        sub = page.locator(".search-subs a").first
        assert sub.get_attribute("href").endswith("guide.html#deep")
        assert page.text_content(".search-subs .search-sub-title").strip() == "Deep section"
        sub.click()
        page.wait_for_function("() => location.hash === '#deep'")
        page.wait_for_function(LANDED)
        assert not page.evaluate(MODAL_OPEN)
        # One element named `deep`: the index's copy is prefixed.
        assert page.evaluate("() => document.querySelectorAll('[id=\"deep\"]').length") == 1
    finally:
        context.close()


def test_a_site_excerpt_shows_words_not_markdown(browser, built, site):
    context, page = _open(browser, _url("site", built, site, "guide"))
    try:
        _search(page, "quillwort")
        text = page.text_content(".search-results")
        assert "Quillwort" in text or "quillwort" in text.lower()
        for syntax in ("[!TLDR]", "**", "{#", "&gt;", "> "):
            assert syntax not in text, syntax
    finally:
        context.close()


def test_every_counted_site_result_is_reachable(browser, built, site):
    context, page = _open(browser, _url("site", built, site, "guide"))
    try:
        _search(page, "marshwort")
        page.wait_for_selector(".search-more button")
        assert page.text_content(".search-status").strip() == f"Results: {COMMON}"
        assert page.locator(".search-results > .search-result").count() == 10
        page.click(".search-more button")
        page.wait_for_function(
            f"() => document.querySelectorAll('.search-results > .search-result').length === {COMMON}"
        )
        assert page.locator(".search-more").count() == 0
    finally:
        context.close()


@pytest.mark.parametrize("mode", ["site", "standalone"])
def test_the_modal_speaks_the_pages_language(browser, built, site, mode):
    context, page = _open(browser, _url(mode, built, site, "tr"))
    try:
        _search(page, "yaprakbiti")
        assert page.get_attribute(".search-input", "placeholder") == "Sitede ara…"
        assert page.get_attribute(".search-input", "aria-label") == "Arama sorgusu"
        assert page.get_attribute(".search-close", "aria-label") == "Kapat"
        assert page.get_attribute(".search-modal", "aria-label") == "Ara"
        status = page.text_content(".search-status").strip()
        assert status.startswith("Sonuç: " if mode == "site" else "Bu sayfada: "), status
        assert page.text_content(".search-close").strip() == "", "the close control is a cross, not a word"
        # getComputedStyle cannot reach that pseudo-element, so the parsed
        # sheet is asked instead: the rule is there and Chrome kept it.
        native = page.evaluate(
            """() => [...document.styleSheets].some(sh => { try { return [...sh.cssRules].some(r =>
                (r.selectorText || '').includes('.search-input::-webkit-search-cancel-button')
                && r.style.appearance === 'none'); } catch (e) { return false; } })"""
        )
        assert native, "the browser's clear cross is drawn beside the close cross"
    finally:
        context.close()


@pytest.mark.parametrize("mode", ["site", "standalone"])
def test_search_opens_above_the_file_viewer_and_escape_closes_only_it(browser, built, site, mode):
    context, page = _open(browser, _url(mode, built, site, "guide"))
    try:
        page.click(".okt-fp[data-status='ok'] .okt-fp-label")
        page.wait_for_selector(".okt-lightbox.open")
        page.keyboard.press("Control+k")
        page.wait_for_selector(".search-modal.open .search-input")
        on_top = page.evaluate(
            """() => { const i = document.querySelector('.search-input').getBoundingClientRect();
                return document.elementFromPoint(i.x + i.width / 2, i.y + i.height / 2)
                  === document.querySelector('.search-input'); }"""
        )
        assert on_top, "the search box is under the viewer"
        page.wait_for_function("() => document.activeElement === document.querySelector('.search-input')")
        page.keyboard.press("Escape")
        assert not page.evaluate(MODAL_OPEN)
        assert page.locator(".okt-lightbox.open").count() == 1, (
            "Escape closed the viewer behind the search too"
        )
        page.keyboard.press("Escape")
        page.wait_for_function("() => !document.querySelector('.okt-lightbox.open')")
    finally:
        context.close()


@pytest.mark.parametrize("width", [1440, 390])
def test_an_in_page_hit_closes_the_modal_and_lands_on_the_section(browser, built, site, width):
    context, page = _open(browser, _url("standalone", built, site, "guide"), width=width, touch=width < 600)
    try:
        _search(page, "zephyrine")
        assert page.text_content(".search-status").startswith("On this page: 1")
        link = page.locator(".search-results a").first
        assert link.get_attribute("href") == "#deep"
        # The excerpt is the section's words: its heading is the title
        # above it, and the heading's `#` permalink is no word at all.
        excerpt = page.text_content(".search-result-excerpt").strip()
        assert excerpt.startswith("The word zephyrine"), excerpt
        link.click()
        page.wait_for_function(LANDED)
        assert not page.evaluate(MODAL_OPEN)
        # The page scrolls smoothly and the scroll-spy names the section
        # under the line as it passes, so the hash is read once it settles.
        page.wait_for_function("() => location.hash === '#deep'")
        # A hash already equal to the target scrolls nowhere by itself.
        page.evaluate("() => scrollTo({top: 0, behavior: 'instant'})")
        page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        page.evaluate("() => history.replaceState(null, '', '#deep')")
        assert page.evaluate(
            "() => document.getElementById('deep').getBoundingClientRect().top > innerHeight"
        )
        _search(page, "zephyrine")
        page.locator(".search-results a").first.click()
        page.wait_for_function(LANDED)
    finally:
        context.close()


def test_the_arrow_keys_walk_the_results_and_enter_follows_the_first(browser, built, site):
    """The results were reachable by Tab alone; the Contents filter
    already answers Up and Down, so the two search surfaces disagreed."""
    context, page = _open(browser, _url("site", built, site, "guide"))
    try:
        _search(page, "marshwort")
        page.wait_for_selector(".search-more button")
        focused = "() => { const a = document.activeElement; return a.getAttribute('href') || a.className; }"
        links = page.eval_on_selector_all(".search-results a", "els => els.map(a => a.getAttribute('href'))")
        page.keyboard.press("ArrowDown")
        assert page.evaluate(focused) == links[0]
        page.keyboard.press("ArrowDown")
        assert page.evaluate(focused) == links[1]
        page.keyboard.press("ArrowUp")
        page.keyboard.press("ArrowUp")
        assert page.evaluate(focused) == "search-input"
        for _ in range(len(links) + 3):
            page.keyboard.press("ArrowDown")
        assert page.evaluate("() => document.activeElement.closest('.search-more') !== null")
        assert not page.evaluate("() => document.activeElement.closest('.search-modal') === null")
    finally:
        context.close()
    context, page = _open(browser, _url("standalone", built, site, "guide"))
    try:
        _search(page, "zephyrine")
        page.keyboard.press("Enter")
        page.wait_for_function(LANDED)
        assert not page.evaluate(MODAL_OPEN)
    finally:
        context.close()


@pytest.mark.parametrize("before", ["", "Filler paragraph 3"], ids=["nothing listed", "another query listed"])
def test_enter_right_behind_the_last_letter_follows_what_was_typed(browser, built, site, before):
    """The search waits for the typing to stop, so Enter came first: it
    did nothing on an empty list, and on a full one it followed the
    first result of the query before."""
    context, page = _open(browser, _url("standalone", built, site, "guide"))
    try:
        if before:
            _search(page, before)
        else:
            page.keyboard.press("Control+k")
            page.wait_for_selector(".search-modal.open .search-input")
        page.evaluate(
            """() => { const i = document.querySelector('.search-input'); i.focus(); i.value = 'zephyrine';
              i.dispatchEvent(new Event('input', { bubbles: true }));
              i.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); }"""
        )
        page.wait_for_function(LANDED)
        assert not page.evaluate(MODAL_OPEN)
    finally:
        context.close()
