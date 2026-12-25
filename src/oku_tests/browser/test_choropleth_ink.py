"""A choropleth cell's words take the ink its fill can carry, in both themes.

Geo and tile-map cells are the accent at an opacity that encodes the
value, so one cell sits near the page colour and the next near the
accent, and which end is dark depends on the theme. Every label was
--text: measured 1.62:1 on the strongest cell of the shipped tile-map
example in the dark theme. `__okuGeoInk` composites each cell over what
is behind the figure and picks --text, --surface, or black/white where
neither clears 4.5:1 (the middle of the ramp), and runs again on a theme
flip because the fills follow the theme without the chart redrawing.

Cases come from kit/schema/examples.json. The placeholder codes on
cells with no data are a muted token by design and are not measured.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from oku import cli

from ._menu import flip_theme
from ._paint import LABELS
from ._wait import frames, measured, page_quiet

pytestmark = pytest.mark.browser

CHARTS = json.loads(
    (Path(__file__).resolve().parents[3] / "kit" / "schema" / "examples.json").read_text(encoding="utf-8")
)["charts"]
KINDS = [k for k in ("geo", "tile-map") if k in CHARTS]

PAGE_MD = "---\ntitle: Choropleth ink\nsummary: Fixture.\n---\n\n" + "\n\n".join(
    f"## {k} {{#g-{k}}}\n\n```oku-chart\n{json.dumps(CHARTS[k])}\n```" for k in KINDS
)

ON_CELL_TEXT = """(c) => [...c.querySelectorAll('.okc-geo-cell-on text')].map((t) => t.textContent.trim())"""


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("choropleth") / "docs"
    docs.mkdir(parents=True)
    (docs / "page.md").write_text(PAGE_MD, encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist" / "standalone" / "page.html"


def _open(browser, built, theme):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    context.add_init_script(f"try {{ localStorage.setItem('theme-pref', '{theme}'); }} catch (e) {{}}")
    page = context.new_page()
    page.goto(built.as_uri(), wait_until="load")
    page_quiet(page)
    return context, page


def _worst(page, kind):
    chart = page.evaluate_handle(
        f"() => document.getElementById('g-{kind}').closest('section').querySelector('oku-chart')"
    )
    chart.evaluate("(c) => c.scrollIntoView({ block: 'center' })")
    on = set(page.evaluate(ON_CELL_TEXT, chart))
    labels = [r for r in page.evaluate(LABELS, chart) if r["text"] in on]
    assert len(labels) >= 4, f"{kind}: {len(labels)} cell labels measured"
    return sorted(labels, key=lambda r: r["ratio"])[:3]


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("kind", KINDS)
def test_every_cell_label_clears_four_and_a_half(browser, built, kind, theme):
    context, page = _open(browser, built, theme)
    try:
        assert page.evaluate("() => document.documentElement.getAttribute('data-theme')") == theme
        worst = _worst(page, kind)
        assert worst[0]["ratio"] >= 4.5, f"{kind} in {theme}: {worst}"
    finally:
        context.close()


@pytest.mark.parametrize("kind", KINDS)
def test_the_ink_follows_a_theme_flip(browser, built, kind):
    """The chart is not drawn again on a flip; the ink has to be."""
    context, page = _open(browser, built, "light")
    try:
        flip_theme(page)
        page.wait_for_function("() => document.documentElement.getAttribute('data-theme') === 'dark'")
        # The ink is chosen again in the frame after `oku:theme-changed`;
        # the computed fill then settles any colour transition.
        frames(page, 2)
        measured(
            page,
            "() => [...document.querySelectorAll('.okc-geo-cell-on text')]"
            ".map((t) => t.style.fill + '|' + getComputedStyle(t).fill)",
        )
        worst = _worst(page, kind)
        assert worst[0]["ratio"] >= 4.5, f"{kind} after a flip to dark: {worst}"
    finally:
        context.close()
