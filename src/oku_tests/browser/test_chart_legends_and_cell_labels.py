"""Two chart defects the audit sweep measured, each held from the reader's side.

A legend drawn one row per item at a fixed stride ran past its own
viewBox once the list was long: with each shipped example's items
repeated four times, the last chips of a donut and a pie sat 18-95px
below the figure, a waffle's 36-116px, and a radar's legend row ran
67-237px off the right edge. The browser clipped them, so the colour
key for those items was simply missing. Donut, pie and waffle now grow
to hold their legend; the radar's row wraps.

A treemap writes each cell's name in --surface on the cell's colour, and
drew that colour at 0.82 opacity: on --accent the name measured 3.3:1
and the value 2.9:1 in the light theme. The fill is opaque now and the
accent is the strong one.

Cases are derived from kit/schema/examples.json, so a renamed field or a
new palette colour in an example is covered on the day it lands.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path

import pytest

from oku import cli

from ._paint import LABELS
from ._wait import page_quiet

pytestmark = pytest.mark.browser

CHARTS = json.loads(
    (Path(__file__).resolve().parents[3] / "kit" / "schema" / "examples.json").read_text(encoding="utf-8")
)["charts"]

# The list each legend is drawn from, per chart type.
LEGEND_LISTS = {"pie": "slices", "donut": "slices", "waffle": "segments", "radar": "series"}


def _many(kind: str, n: int = 16) -> dict:
    out = copy.deepcopy(CHARTS[kind])
    key = LEGEND_LISTS[kind]
    base = out[key]
    out[key] = [dict(copy.deepcopy(base[i % len(base)]), label=f"Item {i + 1}") for i in range(n)]
    return out


def _fence(payload: dict) -> str:
    return "```oku-chart\n" + json.dumps(payload) + "\n```"


PAGE_MD = (
    "---\ntitle: Legends and cell labels\nsummary: Fixture.\n---\n\n"
    + "\n\n".join(f"## {k} {{#l-{k}}}\n\n{_fence(_many(k))}" for k in LEGEND_LISTS)
    + f"\n\n## treemap {{#t-treemap}}\n\n{_fence(CHARTS['treemap'])}\n"
)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("legends-cells") / "docs"
    docs.mkdir(parents=True)
    (docs / "page.md").write_text(PAGE_MD, encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist" / "standalone" / "page.html"


@pytest.fixture(scope="module", params=["light", "dark"])
def page(request, built, browser):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    context.add_init_script(
        f"try {{ localStorage.setItem('theme-pref', '{request.param}'); }} catch (e) {{}}"
    )
    page = context.new_page()
    page.goto(built.as_uri(), wait_until="load")
    page_quiet(page)
    assert page.evaluate("() => document.documentElement.getAttribute('data-theme')") == request.param
    yield request.param, page
    context.close()


def _chart(page, anchor: str):
    return page.evaluate_handle(
        f"() => document.getElementById({anchor!r}).closest('section').querySelector('oku-chart')"
    )


OUTSIDE = """(c) => {
  const svg = c.querySelector('svg.okc-svg');
  const box = svg.getBoundingClientRect();
  const chips = [...svg.querySelectorAll('[class$="-legend"] rect, [class$="-legend"] text')];
  return { n: chips.length, out: chips.map((e) => {
    const r = e.getBoundingClientRect();
    const past = Math.max(box.left - r.left, r.right - box.right, box.top - r.top, r.bottom - box.bottom);
    return past > 1 ? (e.textContent || e.tagName).trim().slice(0, 20) + ' ' + past.toFixed(1) + 'px' : null;
  }).filter(Boolean) };
}"""


@pytest.mark.parametrize("kind", list(LEGEND_LISTS))
def test_every_legend_chip_is_inside_its_figure(page, kind):
    _, pg = page
    got = pg.evaluate(OUTSIDE, _chart(pg, f"l-{kind}"))
    assert got["n"] >= 32, f"{kind}: expected a chip and a label per item, measured {got['n']}"
    assert got["out"] == [], f"{kind}: legend items drawn outside the figure: {got['out']}"


def test_every_treemap_label_clears_four_and_a_half_on_its_cell(page):
    theme, pg = page
    labels = [r for r in pg.evaluate(LABELS, _chart(pg, "t-treemap")) if r["text"]]
    assert len(labels) >= 4, labels
    worst = sorted(labels, key=lambda r: r["ratio"])[:4]
    assert worst[0]["ratio"] >= 4.5, f"treemap in {theme}: {worst}"
