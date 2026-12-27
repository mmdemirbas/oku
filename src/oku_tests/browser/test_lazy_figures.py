"""Figures drawn as they near the screen, and the reader kept in place.

A chart draws the moment it is connected and a diagram asks Mermaid at
once, so a page of many figures draws all of them before the reader
can scroll; measured on a 40-chart, 20-diagram page, one 2.5 s task for
the diagrams. `__okuFigures` draws a figure when it comes within one and
a half screens and the rest one per idle slot, but only for a page that
opts in (`data-oku-lazy-figures` / `window.__okuLazyFigures`): drawing
late moves what a reader is reading on a browser without scroll
anchoring, so it is not the default.

Held here: without the opt-in every chart is drawn by `oku:rendered`, as
before; with it the far ones wait, all of them arrive without a scroll,
and `beforeprint` draws whatever is still waiting, synchronously.

And the two things that make a late figure safe to read around: a
reader who lands on a deep link with diagrams and charts above it is
still looking at the same line once every figure has drawn — in Chromium
(native scroll anchoring, figures excluded as anchors), in Chromium with
native anchoring off and the kit's manual anchoring forced on, and in
WebKit at 390 px — eager and lazy alike, since an eager page's diagrams
also draw after a fetch. And `lazy_figures` in front matter or kit.json
reaches the runtime in both trees, and follows the page on an in-place
move.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pytest

from oku import cli

from ._trees import tree_url
from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

CHARTS = 12
FILLER = "A paragraph long enough that a few of them fill a screen. " * 20
CHART = (
    '```oku-chart\n{"type":"scatter","series":[{"label":"s","data":'
    '[{"x":1,"y":2},{"x":2,"y":3},{"x":3,"y":1}]}]}\n```'
)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("lazyfigures") / "docs"
    docs.mkdir(parents=True)
    body = "\n\n".join(f"## Part {i} {{#p{i}}}\n\n{FILLER}\n\n{FILLER}\n\n{CHART}\n" for i in range(CHARTS))
    (docs / "page.md").write_text(
        f"---\ntitle: Figures\nsummary: Many charts.\n---\n\n{body}", encoding="utf-8"
    )
    (docs / "page.html").write_text(cli._stub_for("Figures"), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return (docs / "dist" / "standalone" / "page.html").as_uri()


DRAWN = "() => document.querySelectorAll('oku-chart svg.okc-svg').length"
AT_RENDER = """(() => { window.addEventListener('oku:rendered', () => {
  window.__drawnAtRender = document.querySelectorAll('oku-chart svg.okc-svg').length; }); })()"""


def _open(browser, url: str, lazy: bool, idle: bool = True):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    if lazy:
        context.add_init_script("window.__okuLazyFigures = true;")
    if not idle:
        # No idle slot ever comes, so only what is near the screen draws.
        context.add_init_script("window.requestIdleCallback = () => 0;")
    context.add_init_script(AT_RENDER)
    page = context.new_page()
    page.goto(url, wait_until="load")
    until(page, "() => window.__okuRendered === true", what="the page rendered")
    return context, page


def test_without_the_opt_in_every_chart_is_drawn_by_render(built, browser) -> None:
    context, page = _open(browser, built, lazy=False)
    try:
        assert page.evaluate("window.__drawnAtRender") == CHARTS
    finally:
        context.close()


def test_with_it_the_far_charts_wait_and_then_all_arrive(built, browser) -> None:
    context, page = _open(browser, built, lazy=True)
    try:
        assert page.evaluate("window.__drawnAtRender") < CHARTS, (
            "every chart was drawn before the page showed"
        )
        until(
            page,
            f"() => ({DRAWN})() === {CHARTS} && window.__okuFigures.pending() === 0",
            what="every chart drawn in idle time, with no scroll",
        )
        assert page.evaluate("window.scrollY") == 0
        page_quiet(page)
    finally:
        context.close()


def test_print_draws_whatever_is_still_waiting(built, browser) -> None:
    context, page = _open(browser, built, lazy=True, idle=False)
    try:
        got = page.evaluate(
            f"""() => {{ const before = window.__okuFigures.pending();
              window.dispatchEvent(new Event('beforeprint'));
              return {{ before, after: window.__okuFigures.pending(), drawn: ({DRAWN})() }}; }}"""
        )
        assert got["before"] > 0, f"nothing was waiting, so this tested nothing: {got}"
        assert got["after"] == 0 and got["drawn"] == CHARTS, got
    finally:
        context.close()


# ---- the reader stays on the line they landed on ----

SECTIONS = 10
TARGET_AT = 7
DIAGRAM = "```mermaid\nflowchart TB\n  A[Start] --> B[Load] --> C[Parse] --> D[Draw] --> E[Done]\n```"


@pytest.fixture(scope="module")
def deep(tmp_path_factory):
    docs = tmp_path_factory.mktemp("lazydeep") / "docs"
    docs.mkdir(parents=True)
    parts = []
    for i in range(SECTIONS):
        anchor = "target" if i == TARGET_AT else f"s{i}"
        parts.append(f"## Part {i} {{#{anchor}}}\n\n{FILLER}\n\n{DIAGRAM}\n\n{FILLER}\n\n{CHART}\n")
    (docs / "page.md").write_text(
        "---\ntitle: Deep\nsummary: Figures above a deep link.\n---\n\n" + "\n\n".join(parts),
        encoding="utf-8",
    )
    (docs / "page.html").write_text(cli._stub_for("Deep"), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return (docs / "dist" / "standalone" / "page.html").as_uri()


# Sampled AFTER each frame (a task queued from rAF), so a sample is what
# that frame painted: read inside rAF, layout is taken before the frame's
# ResizeObserver callbacks run, which is a state the reader never sees.
SAMPLER = """(() => { window.__tops = [];
  const tick = () => { setTimeout(() => { const el = document.getElementById('target');
    if (el) window.__tops.push([el.getBoundingClientRect().top, window.scrollY]); }, 0);
    requestAnimationFrame(tick); };
  requestAnimationFrame(tick); })()"""
# Landed: the first frame in which the target is on screen and has not
# moved since the frame before — the fragment scroll is smooth, and a
# frame in the middle of it is not where the reader arrives.
LANDED = """(t, vh) => { for (let i = 1; i < t.length; i++) {
    const [a] = t[i - 1], [b, sy] = t[i];
    if (sy > 0 && b >= 0 && b < vh && Math.abs(a - b) < 1) return i; }
  return -1; }"""
ALL_DRAWN = f"""() => window.__okuFigures.pending() === 0 && window.__okuBusy() === 0
  && document.querySelectorAll('oku-chart svg.okc-svg').length === {SECTIONS}
  && [...document.querySelectorAll('oku-diagram')].every((d) => d._rendered)"""


# Figures wait for the reader and nothing else runs them: idle callbacks
# are kept, not dropped, because the kit counts a chart's label fit (idle
# work too) as unfinished, and `RELEASE` hands them all back.
HELD_BACK = """window.__okuLazyFigures = true; window.__idle = [];
  window.__ric = window.requestIdleCallback || ((cb) => setTimeout(cb, 1));
  window.requestIdleCallback = (cb) => { window.__idle.push(cb); return 0; };"""
RELEASE = """() => { window.requestIdleCallback = window.__ric; window.__okuFigures.renderAll();
  window.__idle.splice(0).forEach((cb) => window.__ric(cb)); }"""


def _drift(browser, url: str, *, lazy: bool, width: int, manual: bool = False) -> dict:
    context = browser.new_context(viewport={"width": width, "height": 664 if width < 600 else 900})
    context.add_init_script(f"window.__okuLazyFigures = {'true' if lazy else 'false'};")
    if manual:
        context.add_init_script(
            "window.__okuManualAnchor = true; document.addEventListener('DOMContentLoaded', () => "
            "document.documentElement.style.overflowAnchor = 'none');"
        )
    context.add_init_script(SAMPLER)
    page = context.new_page()
    try:
        page.goto(url + "#target", wait_until="load")
        until(page, ALL_DRAWN, timeout=60000, what="every figure drawn")
        page.wait_for_timeout(300)
        got = page.evaluate(
            f"""() => {{ const t = window.__tops; const i = ({LANDED})(t, innerHeight);
              const landed = i < 0 ? null : t[i][0];
              const after = t.slice(i);
              return {{ landed, final: t[t.length - 1][0], frames: after.length,
                max: Math.max(...after.map(([top]) => Math.abs(top - landed))),
                manual: window.__okuFigures.manualAnchor(),
                above: [...document.querySelectorAll('oku-diagram')].filter((d) =>
                  d.compareDocumentPosition(document.getElementById('target')) & 4).length }}; }}"""
        )
    finally:
        context.close()
    assert got["landed"] is not None, f"the page never scrolled to the target: {got}"
    assert got["above"] >= TARGET_AT, f"no figure sat above the target, so this tested nothing: {got}"
    assert got["manual"] == manual or not manual, got
    return got


@pytest.mark.parametrize("lazy", [True, False], ids=["lazy", "eager"])
def test_chromium_keeps_the_deep_link_target_in_place(deep, browser, lazy: bool) -> None:
    got = _drift(browser, deep, lazy=lazy, width=1440)
    assert abs(got["final"] - got["landed"]) <= 2, got


@pytest.mark.parametrize("lazy", [True, False], ids=["lazy", "eager"])
def test_manual_anchoring_keeps_the_target_where_the_browser_does_not(deep, browser, lazy: bool) -> None:
    """Chromium with its own anchoring off is a browser without it, which
    is the case manual anchoring exists for (iPhone Safari)."""
    got = _drift(browser, deep, lazy=lazy, width=390, manual=True)
    assert got["manual"] is True, got
    assert abs(got["final"] - got["landed"]) <= 2, got


@pytest.fixture(scope="module")
def webkit_browser(playwright):
    try:
        b = playwright.webkit.launch()
    except Exception as e:  # noqa: BLE001 - an absent engine is a skip, not a failure
        pytest.skip(f"webkit not installed: {e}")
    yield b
    b.close()


@pytest.mark.parametrize("lazy", [True, False], ids=["lazy", "eager"])
def test_webkit_keeps_the_deep_link_target_in_place(deep, webkit_browser, lazy: bool) -> None:
    got = _drift(webkit_browser, deep, lazy=lazy, width=390)
    assert abs(got["final"] - got["landed"]) <= 2, got


# ---- the keys reach the runtime, in both trees ----


@pytest.fixture(scope="module")
def keyed(tmp_path_factory):
    docs = tmp_path_factory.mktemp("lazykeys") / "docs"
    docs.mkdir(parents=True)
    (docs / "kit.json").write_text('{"name":"probe","lazy_figures":false}', encoding="utf-8")
    body = "\n\n".join(f"## Part {i} {{#p{i}}}\n\n{FILLER}\n\n{FILLER}\n\n{CHART}\n" for i in range(CHARTS))
    for stem, front in (("tree", ""), ("on", "lazy_figures: true\n")):
        link = "\n\n[the other page](tree.md)\n" if stem == "on" else ""
        (docs / f"{stem}.md").write_text(
            f"---\ntitle: {stem}\nsummary: Many charts.\n{front}---\n{link}\n{body}", encoding="utf-8"
        )
        (docs / f"{stem}.html").write_text(cli._stub_for(stem), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        cli._tree_kit_cache.clear()
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
        cli._tree_kit_cache.clear()
    return docs / "dist"


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_front_matter_and_kit_json_reach_the_runtime(keyed, browser, mode: str) -> None:
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    context.add_init_script("window.requestIdleCallback = () => 0;")
    context.add_init_script(AT_RENDER)
    page = context.new_page()
    try:
        with tree_url(keyed, mode) as url:
            page.goto(url.format("on"), wait_until="load")
            until(page, "() => window.__okuRendered === true", what="the page rendered")
            on = page.evaluate("() => [window.__okuFigures.lazy(), window.__okuFigures.pending()]")
            assert on[0] is True and on[1] > 0, (
                f"front matter's lazy_figures: true did not hold figures back: {on}"
            )
            page.goto(url.format("tree"), wait_until="load")
            until(page, "() => window.__okuRendered === true", what="the page rendered")
            tree = page.evaluate("() => [window.__okuFigures.lazy(), window.__drawnAtRender]")
            assert tree == [False, CHARTS], f"kit.json's lazy_figures: false was not honoured: {tree}"
    finally:
        context.close()


def test_an_in_place_move_takes_the_next_page_s_setting(keyed, browser) -> None:
    """The site tree renders a sibling page in place; the attribute the
    first page carried must not decide the second's figures."""
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    try:
        with tree_url(keyed, "site") as url:
            page.goto(url.format("on"), wait_until="load")
            until(page, "() => window.__okuRendered === true", what="the page rendered")
            assert page.evaluate("() => window.__okuFigures.lazy()") is True
            page.evaluate("() => { window.__okuRendered = false; window.__marker = 1; }")
            page.click("main a[href$='tree.html']")
            until(
                page, "() => window.__okuRendered === true && document.title.startsWith('tree')", what="moved"
            )
            got = page.evaluate(
                "() => [window.__marker, document.documentElement.getAttribute('data-oku-lazy-figures'),"
                " window.__okuFigures.lazy()]"
            )
            assert got == [1, "false", False], f"in place, and the next page's setting: {got}"
    finally:
        context.close()


@pytest.mark.parametrize("manual", [False, True], ids=["native", "manual"])
def test_after_the_reader_scrolls_a_figure_drawing_above_moves_nothing(deep, browser, manual: bool) -> None:
    """Landing ends with the reader's first scroll; from then on a figure
    that grows above the screen is answered by the browser's anchoring
    (figures excluded as anchors) or, without it, by the kit's."""
    _scrolled_then_drawn(browser, deep, manual)


def test_webkit_without_anchoring_keeps_a_scrolled_reader_in_place(deep, webkit_browser) -> None:
    _scrolled_then_drawn(webkit_browser, deep, True)


def _scrolled_then_drawn(browser, deep: str, manual: bool) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 664})
    context.add_init_script(HELD_BACK)
    if manual:
        context.add_init_script(
            "window.__okuManualAnchor = true; document.addEventListener('DOMContentLoaded', () => "
            "document.documentElement.style.overflowAnchor = 'none');"
        )
    page = context.new_page()
    try:
        page.goto(deep + "#target", wait_until="load")
        until(page, "() => window.__okuRendered === true && window.scrollY > 0", what="landed")
        page.wait_for_timeout(1200)
        page.mouse.move(195, 400)
        page.mouse.wheel(0, -200)
        page.wait_for_timeout(400)
        before = page.evaluate(
            """() => { const el = [...document.querySelectorAll('main > section > p')].find((p) => {
                const r = p.getBoundingClientRect(); return r.bottom > 80 && r.top < innerHeight; });
              el.setAttribute('data-probe', '1');
              return { top: el.getBoundingClientRect().top, pending: window.__okuFigures.pending() }; }"""
        )
        assert before["pending"] > 0, f"no figure was left to draw above the reader: {before}"
        page.evaluate(RELEASE)
        until(page, ALL_DRAWN, timeout=60000, what="every figure drawn")
        page.wait_for_timeout(300)
        after = page.evaluate("() => document.querySelector('[data-probe]').getBoundingClientRect().top")
        assert abs(after - before["top"]) <= 2, {"before": before, "after": after}
    finally:
        context.close()


def test_a_reader_who_leaves_by_the_scrollbar_is_not_pulled_back(deep, browser) -> None:
    """A scrollbar drag sends no wheel, touch, key or pointer event, so
    leaving the target by more than a screen is what ends landing; a
    figure drawn after that must not scroll the reader back to it."""
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    context.add_init_script(HELD_BACK)
    page = context.new_page()
    try:
        page.goto(deep + "#target", wait_until="load")
        until(page, "() => window.__okuRendered === true && window.scrollY > 0", what="landed")
        until(
            page,
            "() => Math.abs(document.getElementById('target').getBoundingClientRect().top - 80) < 2",
            what="on the target",
        )
        page.evaluate(
            "() => { document.documentElement.style.scrollBehavior = 'auto'; window.scrollTo(0, 0); }"
        )
        until(page, "() => window.scrollY === 0", what="back at the top")
        assert page.evaluate("() => window.__okuFigures.pending()") > 0, (
            "nothing left to draw: this tests nothing"
        )
        page.evaluate(RELEASE)
        until(page, ALL_DRAWN, timeout=60000, what="every figure drawn")
        page.wait_for_timeout(300)
        assert page.evaluate("() => window.scrollY") == 0
    finally:
        context.close()


@pytest.mark.parametrize("manual", [False, True], ids=["native", "manual"])
def test_figures_that_finish_together_are_not_the_reader_leaving(deep, browser, manual: bool) -> None:
    """Under load, figures above the target finish in one gap between two
    frames. A scroll event in that frame read the target's box before
    the frame's anchoring had answered the growth, took "screens away"
    for the reader leaving, and ended landing; the browser then put the
    target back and manual anchoring added the same growth again (the
    target ended 3,000 px above the screen). Made deterministic here: a
    1 px scroll so a scroll event is due, and in the same task every
    figure above the target grows by more than two screens. Against the
    kit before the fix the manual case already loses the target while
    the diagrams finish, before the burst. The native case is the guard
    on the rule that replaced it: Chromium's own adjustment can be
    partial, which scrolls more than a screen and leaves the target low,
    and that is not the reader leaving."""
    context = browser.new_context(viewport={"width": 390, "height": 664})
    context.add_init_script("window.__okuLazyFigures = true;")
    if manual:
        context.add_init_script(
            "window.__okuManualAnchor = true; document.addEventListener('DOMContentLoaded', () => "
            "document.documentElement.style.overflowAnchor = 'none');"
        )
    page = context.new_page()
    try:
        page.goto(deep + "#target", wait_until="load")
        until(page, ALL_DRAWN, timeout=60000, what="every figure drawn")
        on_target = "() => Math.abs(document.getElementById('target').getBoundingClientRect().top - 80) < 2"
        until(page, on_target, what="on the target")
        grown = page.evaluate(
            """() => { const t = document.getElementById('target');
              document.documentElement.style.scrollBehavior = 'auto';
              window.scrollBy(0, 1);
              const above = [...document.querySelectorAll('oku-chart, oku-diagram')]
                .filter((f) => f.compareDocumentPosition(t) & Node.DOCUMENT_POSITION_FOLLOWING);
              above.forEach((f) => { f.style.paddingBottom = '600px'; });
              return { n: above.length, px: above.length * 600, vh: innerHeight }; }"""
        )
        assert grown["px"] > 2 * grown["vh"], (
            f"the burst is under two screens, so this tests nothing: {grown}"
        )
        page.wait_for_timeout(500)
        top = page.evaluate("() => document.getElementById('target').getBoundingClientRect().top")
        assert abs(top - 80) <= 2, {"top": top, **grown}
    finally:
        context.close()
