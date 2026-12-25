"""Figures drawn as they near the screen, when a page asks for it.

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
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pytest

from oku import cli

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
