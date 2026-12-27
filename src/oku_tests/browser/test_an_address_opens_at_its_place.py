"""An address with a fragment opens at that place, and stays there.

The browser alone does not manage it. `dist/site` draws its text after a
fetch, and a page whose text arrived after the browser had stopped
looking for the fragment stayed at the top; an in-place move has no
fragment scroll at all, and its anchor reached the document
percent-encoded, so a Turkish or Chinese section was never found. Then
the scroll-spy, which keeps the address on the section being read,
rewrote the address of a short section near the foot of the page to the
last one on screen, so the link the reader opened was not the one they
could copy.

And a page drawn in place of another starts at its top at once: gliding
up from the last page's offset is what hid the offer to continue
reading, which stands down for a page that is already scrolled.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pytest

from oku import cli

from ._trees import tree_url
from ._wait import frames, page_quiet, until

pytestmark = pytest.mark.browser

FILLER = "A paragraph long enough that a few of them fill a screen of text here. " * 14
PARTS = "\n\n".join(f"## Part {i} {{#p{i}}}\n\n{FILLER}\n\n{FILLER}\n" for i in range(9))
TAILS = "\n\n".join(f"## Tail {i} {{#t{i}}}\n\nShort tail {i}.\n" for i in range(5))
PAGES = {
    "a": f"[the other page](b.md), [its section](b.md#özet) and [a tail](#t2).\n\n{PARTS}\n\n{TAILS}\n\n"
    "And [the other page again](b.md).\n",
    "b": f"{PARTS}\n\n## Özet\n\n{FILLER}\n\n{FILLER}\n\n{FILLER}\n\n{FILLER}\n",
}
# 80px is `:target`'s scroll-margin, where a contents row and a rail mark
# land a heading too.
TOP = "(id) => document.getElementById(id).getBoundingClientRect().top"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("address") / "docs"
    docs.mkdir(parents=True)
    for stem, body in PAGES.items():
        (docs / f"{stem}.md").write_text(
            f"---\ntitle: Page {stem.upper()}\nsummary: A long page.\n---\n\n{body}", encoding="utf-8"
        )
        (docs / f"{stem}.html").write_text(cli._stub_for(f"Page {stem.upper()}"), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist"


@pytest.fixture
def page(browser):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    yield context.new_page()
    context.close()


def _lands(page, anchor: str) -> None:
    until(
        page,
        f"() => Math.abs(({TOP})({anchor!r}) - 80) < 3",
        what=f"#{anchor} at its place under the chrome",
    )


def _settled(page) -> None:
    """Past the spy's own hold on the address (600 ms after a move)."""
    page.wait_for_timeout(700)
    frames(page, 3)


def test_a_page_whose_text_comes_late_still_opens_at_the_section(built, page) -> None:
    held = []

    def hold(route):
        held.append(route.request.url)
        page.wait_for_timeout(600)
        route.continue_()

    page.route("**/a.json*", hold)
    with tree_url(built, "site") as url:
        page.goto(url.format("a") + "#p6", wait_until="load")
        page_quiet(page)
        assert held, "the page's JSON was not held, so this tested the easy case"
        _lands(page, "p6")


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_the_address_of_a_short_section_near_the_end_stays_its_own(built, page, mode: str) -> None:
    said = """() => [location.hash, document.querySelector('.okt-rail-where').textContent,
      document.querySelector('page-toc .toc-h2.active').dataset.target]"""
    with tree_url(built, mode) as url:
        page.goto(url.format("a") + "#t2", wait_until="load")
        page_quiet(page)
        _settled(page)
        assert page.evaluate(
            "() => scrollY > 0 && scrollY + innerHeight >= document.body.scrollHeight - 4"
        ), "the section is not near enough to the end to test this"
        assert page.evaluate(said) == ["#t2", "Tail 2", "t2"], "by address"

        page.evaluate("() => window.scrollTo({ top: 0, behavior: 'instant' })")
        page.mouse.move(600, 400)
        page.mouse.wheel(0, 10)
        _settled(page)
        page.click("main a[href='#t2']")
        until(page, "() => scrollY + innerHeight >= document.body.scrollHeight - 4", what="at the end")
        _settled(page)
        assert page.evaluate(said) == ["#t2", "Tail 2", "t2"], "by a link in the prose"


def test_an_in_place_move_finds_a_section_not_written_in_english(built, page) -> None:
    with tree_url(built, "site") as url:
        page.goto(url.format("a"), wait_until="load")
        page_quiet(page)
        page.evaluate("() => { window.__same = 1; }")
        page.click("main a[href*='b.html#']")
        until(page, "() => document.title.startsWith('Page B')", what="moved")
        _lands(page, "özet")
        assert page.evaluate("() => window.__same") == 1, "a full load, so this tested nothing"
        page.evaluate("() => document.querySelector(\"page-nav a[href$='a.html']\").click()")
        until(page, "() => document.title.startsWith('Page A')", what="moved on")
        page.go_back()
        until(page, "() => document.title.startsWith('Page B')", what="came back")
        _lands(page, "özet")


def test_a_move_while_the_scroll_has_just_stopped_lands_on_the_section(built, page) -> None:
    """The line is written a moment after scrolling stops. The address is
    the next page's by then and the text is not, so the line of the page
    being left was kept as the next page's."""
    held = []

    def hold(route):
        held.append(route.request.url)
        page.wait_for_timeout(800)
        route.continue_()

    page.route("**/b.json*", hold)
    with tree_url(built, "site") as url:
        page.goto(url.format("a"), wait_until="load")
        page_quiet(page)
        _settled(page)
        page.evaluate(
            f"""() => {{ window.scrollBy({{ top: ({TOP})('p5') + 300, behavior: 'instant' }});
              const a = document.querySelector("main a[href='b.html']"); a.href = 'b.html#p5';
              requestAnimationFrame(() => a.click()); }}"""
        )
        until(page, "() => document.title.startsWith('Page B')", what="moved")
        assert held, "the page's JSON was not held, so the move was too quick to test this"
        page_quiet(page)
        _lands(page, "p5")


def test_a_page_drawn_in_place_starts_at_its_top_and_offers_to_continue(built, page) -> None:
    with tree_url(built, "site") as url:
        page.goto(url.format("b"), wait_until="load")
        page_quiet(page)
        page.evaluate("() => window.scrollTo({ top: 5000, behavior: 'instant' })")
        until(page, "() => (localStorage.getItem('oku-resume') || '').includes('/b.html')", what="place kept")
        page.goto(url.format("a"), wait_until="load")
        page_quiet(page)
        page.evaluate("() => window.scrollTo({ top: document.body.scrollHeight, behavior: 'instant' })")
        frames(page, 3)
        page.evaluate(
            """() => { window.__tops = [];
              window.addEventListener('oku:rendered', () => { let n = 30;
                const tick = () => { window.__tops.push(scrollY); if (--n) requestAnimationFrame(tick); };
                requestAnimationFrame(tick); });
              [...document.querySelectorAll("main a[href='b.html']")].pop().click(); }"""
        )
        until(page, "() => window.__tops.length === 30", what="thirty frames of the next page")
        assert set(page.evaluate("() => window.__tops")) == {0}, "the next page was shown scrolled"
        page.wait_for_selector(".okt-resume", timeout=5000)


def _reads_past(page, anchor: str) -> None:
    """300px past a heading, where the address names the section and only
    the history entry can name the line."""
    page.evaluate(f"() => window.scrollBy({{ top: ({TOP})({anchor!r}) + 300, behavior: 'instant' }})")
    until(page, f"() => location.hash === '#{anchor}'", what="the spy named the section")


def _on_the_line(page, anchor: str) -> None:
    until(page, f"() => Math.abs(({TOP})({anchor!r}) + 300) < 3", what=f"back on the line under #{anchor}")


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_a_reload_goes_back_to_the_line_and_not_to_the_heading(built, page, mode: str) -> None:
    """A served page is drawn after a fetch, too late for the browser to
    put the reader back: they returned to the top of the page."""
    with tree_url(built, mode) as url:
        page.goto(url.format("a"), wait_until="load")
        page_quiet(page)
        _settled(page)
        _reads_past(page, "p5")
        until(page, "() => history.state && history.state.okuTop < 0", what="the line kept while reading")
        page.reload(wait_until="load")
        page_quiet(page)
        _on_the_line(page, "p5")
        _settled(page)
        _on_the_line(page, "p5")


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_back_within_the_page_returns_to_the_line(built, page, mode: str) -> None:
    with tree_url(built, mode) as url:
        page.goto(url.format("a"), wait_until="load")
        page_quiet(page)
        _settled(page)
        _reads_past(page, "p5")
        page.evaluate("() => document.querySelector(\"main a[href='#t2']\").click()")
        until(page, "() => scrollY + innerHeight >= document.body.scrollHeight - 4", what="at the link's end")
        page.go_back()
        _on_the_line(page, "p5")
        _settled(page)
        _on_the_line(page, "p5")


def test_back_to_a_page_drawn_in_place_returns_to_the_line(built, page) -> None:
    with tree_url(built, "site") as url:
        page.goto(url.format("a"), wait_until="load")
        page_quiet(page)
        _settled(page)
        _reads_past(page, "p5")
        page.evaluate("() => document.querySelector(\"main a[href='b.html']\").click()")
        until(page, "() => document.title.startsWith('Page B')", what="moved")
        page.go_back()
        until(page, "() => document.title.startsWith('Page A')", what="came back")
        _on_the_line(page, "p5")
        _settled(page)  # and stays: a glide to the heading passes the line too
        _on_the_line(page, "p5")


def test_a_reader_who_scrolls_away_while_figures_draw_is_left_alone(built, page) -> None:
    """A scrollbar drag sends no input event, so it is the offset itself
    that says the reader moved: here less than a screen."""
    with tree_url(built, "standalone") as url:
        page.goto(url.format("a") + "#p6", wait_until="load")
        page_quiet(page)
        _lands(page, "p6")
        page.evaluate("() => window.scrollBy({ top: 200, behavior: 'instant' })")
        frames(page, 3)
        before = page.evaluate(TOP, "p6")
        page.evaluate("() => { document.querySelector('#p8').style.paddingBottom = '900px'; }")
        frames(page, 4)
        assert abs(page.evaluate(TOP, "p6") - before) < 2
