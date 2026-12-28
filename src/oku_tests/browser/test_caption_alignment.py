"""Every figure's caption starts on the line its title starts on.

A chart's, a table's and an image's caption was centred and a diagram's
stood at the left, so two figures in a row were named in two places. A
figure's title is at the left of its card in every style, and its caption
is on that line now, on screen and on paper.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet

pytestmark = pytest.mark.browser


CHART = {
    "rows": [{"label": "a", "value": 3}, {"label": "b", "value": 5}],
    "title": "Title",
    "caption": "Cap.",
}
LINE = {"series": [{"data": [{"x": 0, "y": 1}, {"x": 1, "y": 3}]}], "title": "Title", "caption": "Cap."}


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n"


BODY = "\n".join(
    [
        "## One\n\nWords.\n",
        _fence("oku-chart", {"type": "bar", **CHART}),
        _fence("oku-chart", {"type": "line", **LINE}),
        "```mermaid\nflowchart LR\n  A[one] --> B[two]\n```\n\n*Cap.*\n",
        _fence("oku-table", {"headers": ["k", "v"], "rows": [["a", "1"]], "caption": "Cap."}),
        _fence(
            "oku-chart-grid", {"title": "Title", "child_type": "bar", "panels": [CHART], "caption": "Cap."}
        ),
        "![A box](box.svg)\n\n*Cap.*\n",
    ]
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("captions-line")
    (root / "p.md").write_text("---\ntitle: T\nlazy_figures: false\n---\n\n" + BODY, encoding="utf-8")
    (root / "box.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="60" height="30"><rect width="60" height="30"/></svg>',
        encoding="utf-8",
    )
    cwd = os.getcwd()
    os.chdir(root)
    try:
        assert cli.cmd_init(argparse.Namespace()) in (0, None)
        assert cli.cmd_build(argparse.Namespace(clean=False, allow_errors=False)) == 0
    finally:
        os.chdir(cwd)
    return root / "dist"


LEFTS = """() => {
  const left = (el) => { const r = document.createRange(); r.selectNodeContents(el);
    return [...r.getClientRects()].find((b) => b.width > 0).left; };
  const column = document.querySelector('main section p').getBoundingClientRect().left;
  return {
    captions: [...document.querySelectorAll('.okt-numcap, .okd-caption, figure.okt-figure > figcaption:not(.okt-numcap)')]
      .map((c) => [c.parentElement.querySelector('oku-chart, .bar-chart, .okt-chart-grid, .okt-table-wrap, img') &&
        !c.matches('.okd-caption') ? c.previousElementSibling?.className || 'table' : 'diagram', left(c) - column]),
    titles: [...document.querySelectorAll('figure > .bar-chart > .bar-chart-title, figure > oku-chart > .okc-title')].map((t) => left(t) - column),
    grid: left(document.querySelector('.okt-chart-grid-title')) - column,
    image: document.querySelector('figure.okt-figure img').getBoundingClientRect().left - column };
}"""


@pytest.mark.parametrize("width", [390, 1440])
@pytest.mark.parametrize("style", ["spectrum", "calm", "cards"])
def test_every_caption_starts_on_its_figures_line(browser, dist, width, style):
    page = browser.new_page(viewport={"width": width, "height": 800})
    page.add_init_script(f"try {{ localStorage.setItem('oku-style', '{style}'); }} catch (e) {{}}")
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    assert page.evaluate("document.documentElement.dataset.okuStyle || 'spectrum'") == style
    got = page.evaluate(LEFTS)
    page.close()
    assert len(got["captions"]) == 6 and len(got["titles"]) == 2, got
    bar, line, diagram, table, grid, image = [x for _, x in got["captions"]]
    for name, x in (("bar", bar), ("line", line), ("diagram", diagram), ("table", table)):
        assert abs(x - got["titles"][0]) <= 1.5, (name, got)
    assert abs(got["titles"][0] - got["titles"][1]) <= 1.5, got
    assert abs(grid - got["grid"]) <= 1.5, got
    assert abs(image - got["image"]) <= 1.5, got
