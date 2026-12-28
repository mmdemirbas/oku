"""The way back out of a page, for a reader with no browser around it.

An oku page opened from an app on an iPhone's home screen has no back
button of the browser's, and the reader was stuck on it. The kit draws
one beside the Contents button: only where it leads somewhere, never in
a frame (the board has its own), and one press leaves the page however
many sections were visited on it.

Every case runs in both delivery trees and three ways: Chromium, whose
Navigation API lists the entries; Chromium with that API taken away; and
WebKit, the engine the reader who asked for this is on. Between them the
counted fallback and the listed path are both walked.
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

from oku import cli, pack

from ._wait import page_quiet, scroll_stable, until

pytestmark = pytest.mark.browser

BACK = ".ctrl-btn.page-back"

BODY = """---
title: {title}
order: {order}
lang: {lang}
summary: {title} notes.
---

## First {{#first}}

[other](other.md) and [in a tab](#tab).

{filler}

## Second {{#second}}

{filler}

| Name | Value |
|---|---|
| one | 1 |
| two | 2 |

## Third {{#third}}

{filler}
"""

# A place that is not the kit's: links out to the page under test, one per
# way a page can be reached.
OUTSIDE = """<!doctype html><title>outside</title><h1>outside</h1>
<a id="same" href="{url}">same</a>
<a id="hidden" rel="noreferrer" href="{url}">hidden</a>
<a id="tab" target="_blank" href="{url}">tab</a>
<a id="direct" target="_blank" rel="noreferrer" href="{url}">direct</a>
"""


def _tree(root: Path, *, door: bool) -> Path:
    docs = root / "docs"
    docs.mkdir(parents=True)
    filler = "\n\n".join(["A line of plain text for the page to be long enough to scroll."] * 30)
    (docs / "kit.json").write_text(json.dumps({"name": "Tree"}), encoding="utf-8")
    for i, (name, title, lang) in enumerate(
        (("page", "Page", "en"), ("other", "Other", "en"), ("sayfa", "Sayfa", "tr"))
    ):
        (docs / f"{name}.md").write_text(
            BODY.format(title=title, order=i, lang=lang, filler=filler), encoding="utf-8"
        )
    (docs / "plain.md").write_text(
        f"---\ntitle: Plain\nsummary: No sections.\nlang: en\n---\n\n{filler}\n\n{filler}\n", encoding="utf-8"
    )
    if door:
        # As `oku init` writes it: the front door's shell carries the manifest.
        (docs / "index.html").write_text(
            cli._stub_for("Documentation", inline_manifest=cli.compute_manifest(docs)), encoding="utf-8"
        )
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs


@pytest.fixture(scope="module")
def trees(tmp_path_factory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("back")
    return {"door": _tree(root / "door", door=True), "bare": _tree(root / "bare", door=False)}


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module", params=["site", "standalone"])
def place(request, trees, tmp_path_factory):
    """`url(tree, page)` for a page under test, `outside(url)` for a page of
    somewhere else that links to it."""
    servers = []

    def serve(folder: Path) -> str:
        httpd = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(_Quiet, directory=str(folder))
        )
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        servers.append(httpd)
        return f"http://127.0.0.1:{httpd.server_address[1]}"

    away = tmp_path_factory.mktemp("away")
    if request.param == "site":
        bases = {name: serve(docs / "dist" / "site") for name, docs in trees.items()}
        away_base = serve(away)
    else:
        bases = {name: (docs / "dist" / "standalone").as_uri() for name, docs in trees.items()}
        away_base = away.as_uri()

    class Place:
        mode = request.param

        @staticmethod
        def url(tree: str, page: str) -> str:
            return f"{bases[tree]}/{page}.html"

        @staticmethod
        def outside(url: str, html: str = OUTSIDE) -> str:
            name = f"p{len(list(away.iterdir()))}.html"
            (away / name).write_text(html.format(url=url), encoding="utf-8")
            return f"{away_base}/{name}"

    yield Place
    for httpd in servers:
        httpd.shutdown()


@pytest.fixture(scope="module", params=["listed", "counted", "webkit"])
def engine(request, playwright):
    kind = playwright.webkit if request.param == "webkit" else playwright.chromium
    if not Path(kind.executable_path).exists() and not os.environ.get("OKU_REQUIRE_BROWSER"):
        pytest.skip(f"{kind.name} is not installed")
    launched = kind.launch()
    yield launched, request.param
    launched.close()


@pytest.fixture
def ctx(engine):
    launched, name = engine
    context = launched.new_context(viewport={"width": 390, "height": 664}, has_touch=True)
    context.set_default_timeout(15000)
    if name == "counted":
        context.add_init_script("Object.defineProperty(window, 'navigation', { value: undefined })")
    yield context
    context.close()


def _ready(page) -> None:
    page.wait_for_function("() => window.__okuRendered === true")
    page_quiet(page)


def _arrive(ctx, start: str, link: str, *, kit: bool = True):
    """The page under test, reached from `start` by one of its links."""
    page = ctx.new_page()
    page.goto(start)
    if link in ("tab", "direct"):
        with ctx.expect_page() as opened:
            page.click(f"#{link}")
        page = opened.value
    else:
        page.click(f"#{link}")
        page.wait_for_url(lambda u: u != start)
    if kit:
        _ready(page)
    return page


def _walk_sections(page) -> None:
    """Follow two section links, each of which adds a history entry."""
    for anchor in ("second", "third"):
        before = page.evaluate("history.length")
        page.evaluate(
            """(id) => { const a = document.createElement('a'); a.href = '#' + id;
                 document.querySelector('main').appendChild(a); a.click(); a.remove(); }""",
            anchor,
        )
        until(page, f"() => history.length === {before + 1}", what=f"#{anchor} became a history entry")


def _follow(page, selector: str) -> None:
    """Click a link in the text once the page holds still under it.

    Left to bring the link into view by itself, Playwright parks it under
    the band of corner buttons, finds it covered, scrolls again and clicks
    during that second, smooth scroll: the press landed on the link and the
    release, 12 px on, on the paragraph beside it, which is no click."""
    page.eval_on_selector(selector, "(a) => a.scrollIntoView({ block: 'center', behavior: 'instant' })")
    scroll_stable(page)
    page.click(selector)


def _press(page) -> None:
    page.click(BACK)


def test_one_press_leaves_the_page_past_every_section_visited(ctx, place):
    start = place.outside(place.url("door", "page"))
    page = _arrive(ctx, start, "same")
    _walk_sections(page)
    _press(page)
    page.wait_for_url(start)


def test_a_link_that_hides_where_it_came_from_still_leads_back(ctx, place):
    start = place.outside(place.url("bare", "page"))
    page = _arrive(ctx, start, "hidden")
    assert page.evaluate("document.referrer") == ""
    _press(page)
    page.wait_for_url(start)


def test_a_reload_keeps_the_way_back(ctx, place):
    start = place.outside(place.url("bare", "page"))
    page = _arrive(ctx, start, "same")
    _walk_sections(page)
    page.reload()
    _ready(page)
    _press(page)
    page.wait_for_url(start)


@pytest.mark.parametrize("how", ["reload", "return"])
def test_a_page_with_no_section_keeps_the_readers_place(ctx, place, how):
    """The count is written on the entry, and a browser may drop the scroll
    offset it keeps there; with no section, nothing else holds the place."""
    if place.mode == "site":
        pytest.skip("drawn after a fetch, too late for the browser to scroll it")
    page = _arrive(ctx, place.outside(place.url("bare", "plain")), "same")
    page.evaluate("() => window.scrollTo({ top: 900, behavior: 'instant' })")
    page_quiet(page)
    # WebKit saves the offset a moment after the scroll stops, and shows
    # nobody when: a reload at once loses it on any page, with or without
    # the kit's write (6 of 6 each way; 600 ms later, none of 6).
    page.wait_for_timeout(1000)
    if how == "reload":
        page.reload()
    else:
        page.goto(place.outside("about:blank"))
        page.go_back()
    _ready(page)
    until(page, "() => Math.abs(window.scrollY - 900) < 5", what="the reader is where they were")


def test_the_section_the_address_already_names_is_no_new_entry(ctx, place):
    """Following it again replaces the entry and drops its state."""
    start = place.outside(place.url("bare", "page"))
    page = _arrive(ctx, start, "same")
    _walk_sections(page)
    for _ in range(2):
        page.evaluate("() => { location.hash = location.hash; }")
        page.evaluate(
            """() => { const a = document.createElement('a'); a.href = location.hash;
                 document.querySelector('main').appendChild(a); a.click(); a.remove(); }"""
        )
    _press(page)
    page.wait_for_url(start)


def test_from_page_to_page_of_a_tree_and_back_out(ctx, place):
    first, other = place.url("bare", "page"), place.url("bare", "other")
    start = place.outside(first)
    page = _arrive(ctx, start, "same")
    _walk_sections(page)
    _follow(page, "main a[href='other.html']")
    until(page, "() => (document.querySelector('main h1') || {}).textContent.trim() === 'Other'")
    _ready(page)
    assert page.url.split("#")[0] == other
    _walk_sections(page)
    _press(page)
    until(page, "() => (document.querySelector('main h1') || {}).textContent.trim() === 'Page'")
    _ready(page)
    assert page.url.split("#")[0] == first
    _press(page)
    page.wait_for_url(start)


def test_coming_back_to_a_page_it_still_leads_on(ctx, place):
    start = place.outside(place.url("bare", "page"))
    page = _arrive(ctx, start, "same")
    _walk_sections(page)
    page.goto(place.outside("about:blank"))
    page.go_back()
    _ready(page)
    _press(page)
    page.wait_for_url(start)


def test_a_tab_a_page_of_the_tree_opened_goes_to_that_page(ctx, place):
    if place.mode == "standalone":
        pytest.skip("a page on disk is told no referrer")
    first, other = place.url("door", "page"), place.url("door", "other")
    page = ctx.new_page()
    page.goto(first)
    _ready(page)
    with ctx.expect_page() as opened:
        page.evaluate("(u) => window.open(u, '_blank', 'noopener')", other)
    tab = opened.value
    _ready(tab)
    assert tab.evaluate("[history.length, document.referrer !== '']") == [1, True]
    _walk_sections(tab)
    _press(tab)
    tab.wait_for_url(first)
    _ready(tab)
    # The page left is this one's referrer now. Offering it would send the
    # reader back and forth: from here the way out is the front door.
    _press(tab)
    tab.wait_for_url(place.url("door", "index"))
    _ready(tab)
    assert tab.locator(BACK).count() == 0


@pytest.mark.parametrize("link", ["tab", "direct"])
def test_a_tab_with_no_history_goes_to_the_front_door(ctx, place, link):
    page = _arrive(ctx, place.outside(place.url("door", "page")), link)
    page.wait_for_selector(BACK)
    _walk_sections(page)
    page.reload()
    _ready(page)
    _press(page)
    page.wait_for_url(place.url("door", "index"))
    _ready(page)
    assert page.locator(BACK).count() == 0


def test_a_page_with_nowhere_to_go_has_no_button(ctx, place):
    page = _arrive(ctx, place.outside(place.url("bare", "page")), "direct")
    _walk_sections(page)
    assert page.evaluate("history.length") == 3
    assert page.locator(".page-back").count() == 0
    assert page.locator(".drawer-toggle").bounding_box()["x"] == 16


def test_a_file_handed_over_without_its_tree_has_no_button(ctx, place, trees, tmp_path):
    """Its manifest names a front door that is not beside it any more."""
    if place.mode == "site":
        pytest.skip("a site is not handed over a file at a time")
    lone = tmp_path / "page.html"
    lone.write_bytes((trees["door"] / "dist" / "standalone" / "page.html").read_bytes())
    page = _arrive(ctx, place.outside(lone.as_uri()), "direct")
    until(
        page, "() => !document.querySelector('link[rel=preload][as=script]')", what="the door was looked for"
    )
    assert page.locator(".page-back").count() == 0


def test_a_step_that_goes_nowhere_does_not_stay_a_dead_button(ctx, place):
    """A page put in the first entry's place has a long history and nothing
    before it: the browser refuses the step without a word."""
    url = place.url("bare", "other")
    page = _arrive(ctx, place.outside(place.outside("about:blank")), "direct", kit=False)
    page.click("#same")
    page.wait_for_url("about:blank")
    page.go_back()
    page.evaluate("(u) => location.replace(u)", url)
    page.wait_for_url(url)
    _ready(page)
    if page.locator(BACK).count():
        _press(page)
    page.wait_for_selector(".page-back", state="detached")


def test_a_packed_page_leads_back_and_never_to_a_door_it_left_behind(ctx, place, trees, tmp_path):
    """A package holds the pages it was asked for. The tree's front door is
    not one of them, so a page of it opened directly has nowhere to go."""
    if place.mode == "standalone":
        pytest.skip("a package is served")
    out = tmp_path / "host" / "d" / "x"
    out.parent.mkdir(parents=True)
    assert pack.run([str(trees["door"] / "page.md")], str(out)) == 0
    httpd = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(_Quiet, directory=str(tmp_path / "host"))
    )
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{httpd.server_address[1]}/d/x/page.html"
        start = place.outside(url)
        alone = _arrive(ctx, start, "direct")
        assert alone.locator(".page-back").count() == 0
        page = _arrive(ctx, start, "same")
        _walk_sections(page)
        _press(page)
        page.wait_for_url(start)
    finally:
        httpd.shutdown()


def test_a_framed_page_has_no_button(ctx, place):
    """The board shows a built page in a frame, under its own back button."""
    url = place.url("door", "page")
    host = place.outside(
        url,
        '<!doctype html><title>host</title><iframe src="{url}" sandbox="allow-scripts"'
        ' style="width:380px;height:600px"></iframe><iframe src="{url}" style="width:380px;height:600px"></iframe>',
    )
    page = ctx.new_page()
    page.goto(host)
    frames = [f for f in page.frames if f is not page.main_frame]
    assert len(frames) == 2
    # The sandboxed one may not fetch a site's page, so only the other is
    # asked for its text.
    frames[1].wait_for_selector("main h1", state="attached")
    for frame in frames:
        frame.wait_for_selector(".drawer-toggle")
        assert frame.locator(".page-back").count() == 0


def test_an_open_drawer_closes_before_the_page_is_left(ctx, place):
    start = place.outside(place.url("door", "page"))
    page = _arrive(ctx, start, "same")
    page.click(".drawer-toggle")
    until(page, "() => document.body.classList.contains('drawer-modal')")
    here = page.url
    _press(page)
    until(page, "() => !document.body.classList.contains('drawer-open')")
    assert page.url == here
    _press(page)
    page.wait_for_url(start)


def test_its_name_is_in_the_pages_language_and_the_keyboard_works_it(ctx, place):
    for name, word in (("page", "Back"), ("sayfa", "Geri")):
        start = place.outside(place.url("door", name))
        page = _arrive(ctx, start, "same")
        until(page, f"() => document.querySelector('{BACK}').getAttribute('aria-label') === '{word}'")
        assert page.locator(BACK).get_attribute("title") == word
        page.focus(BACK)
        page.keyboard.press("Enter")
        page.wait_for_url(start)


@pytest.mark.parametrize("width", [320, 360, 390, 768, 1440])
def test_the_top_row_has_room_for_it(ctx, place, width):
    """44px, on the screen at every scroll position, and over nothing: not
    the Contents button, the capsule, the filter or a pinned table header."""
    page = _arrive(ctx, place.outside(place.url("door", "page")), "same")
    page.set_viewport_size({"width": width, "height": 664})
    page.evaluate("() => window.scrollTo({ top: 1500, behavior: 'instant' })")
    page_quiet(page)
    until(
        page,
        "() => { const r = document.querySelector('.okt-rail').getBoundingClientRect(),"
        " t = document.querySelector('.drawer-toggle').getBoundingClientRect(); return r.left >= t.right; }",
        what="the capsule moved over",
    )
    row = page.evaluate(
        """() => { const b = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
          const q = s => document.querySelector(s);
          return { back: b(q('.page-back')), toggle: b(q('.drawer-toggle')), rail: b(q('.okt-rail')),
                   line: b(q('.okt-rail-track')), cluster: b(q('.okt-chrome-cluster')),
                   parts: [...document.querySelectorAll('.okt-rail-track, .okt-rail-pct')]
                     .filter(e => e.offsetWidth).map(b),
                   wide: document.documentElement.scrollWidth <= innerWidth,
                   z: q('.okt-rail').getBoundingClientRect().width }; }"""
    )
    back, toggle, rail, cluster = row["back"], row["toggle"], row["rail"], row["cluster"]
    assert back[2] - back[0] >= 44 and back[3] - back[1] >= 44, row
    assert back[0] >= 0 and back[1] >= 0, row
    assert back[1] == toggle[1] and toggle[0] >= back[2], row
    assert rail[0] >= toggle[2] + 8 and rail[2] <= cluster[0] - 8, row
    assert cluster[2] <= width and row["wide"], row
    assert row["line"][2] - row["line"][0] >= 24, row
    for part in row["parts"]:
        assert part[0] >= rail[0] and part[2] <= rail[2] + 0.5, row

    # Pinned already where the window has room for it.
    if not page.evaluate("() => document.body.classList.contains('drawer-open')"):
        page.click(".drawer-toggle")
    until(page, "() => document.querySelector('page-nav').getBoundingClientRect().left === 0")
    field = page.locator(".page-nav-filter").bounding_box()
    under = [toggle[2] <= field["x"], toggle[3] <= field["y"]]
    assert any(under), (field, row)
    assert field["width"] >= 120, field


def test_it_is_as_quiet_as_the_other_corner_buttons(ctx, place):
    page = _arrive(ctx, place.outside(place.url("door", "page")), "same")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.mouse.move(700, 600)
    page.mouse.move(705, 605)
    level = f"() => parseFloat(getComputedStyle(document.querySelector('{BACK}')).opacity)"
    until(page, f"() => Math.abs(({level})() - 0.32) < 0.01", what="dimmed")
    box = page.locator(BACK).bounding_box()
    page.mouse.move(box["x"] + 20, box["y"] + 20)
    until(page, f"() => ({level})() === 1", what="at full strength")
    page.emulate_media(media="print")
    assert page.locator(BACK).is_visible() is False
