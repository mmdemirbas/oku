"""A Pareto writes the number of its largest bar at every width.

The cumulative line starts on the first bar, so that bar was never held to
have room over it, and its number was drawn only where it fitted inside:
on a phone the largest cause of all was the one with no number.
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


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n"


CAUSES = [412, 265, 148, 97, 61, 33, 21, 12]
NAMES = ["Timeouts", "Bad input", "Search down", "Quota", "Rounding", "Locale", "Clock", "Other"]


def _chart(title: str, values: list[int]) -> str:
    rows = [{"label": NAMES[i % 8], "value": v} for i, v in enumerate(values)]
    return _fence("oku-chart", {"type": "pareto", "title": title, "rows": rows})


BODY = "## Causes {#causes}\n\nWords.\n\n" + "\n".join(
    [
        _chart("eight", CAUSES),
        _chart("twelve", [412, 265, 148, 97, 61, 33, 21, 12, 9, 7, 5, 3]),
        _chart("steep", [9400, 120, 80, 60, 40, 30, 20, 10]),
        _chart("one", [412]),
        _chart("three", [412, 265, 148]),
    ]
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("pareto")
    (root / "p.md").write_text("---\ntitle: T\nlazy_figures: false\n---\n\n" + BODY, encoding="utf-8")
    cwd = os.getcwd()
    os.chdir(root)
    try:
        assert cli.cmd_init(argparse.Namespace()) in (0, None)
        assert cli.cmd_build(argparse.Namespace(clean=False, allow_errors=False)) == 0
    finally:
        os.chdir(cwd)
    return root / "dist"


BOXES = """() => [...document.querySelectorAll('.okc-pareto')].map((svg) => {
  const box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  const line = svg.querySelector('.okc-pareto-line'), ctm = line.getScreenCTM(), dots = [];
  for (let d = 0, n = line.getTotalLength(); d <= n; d += 1) {
    const p = line.getPointAtLength(d).matrixTransform(ctm); dots.push([p.x, p.y]);
  }
  const words = [...svg.querySelectorAll('.okc-value')];
  return { first: words.length ? words[0].textContent : null, svg: box(svg), dots,
    bar: box(svg.querySelector('.okc-pareto-bar')),
    words: words.map((t) => ({ text: t.textContent, over: !t.classList.contains('okc-ink'), box: box(t) })) };
})"""


@pytest.mark.parametrize("width", [320, 390, 768, 1440])
def test_the_largest_bar_has_its_number_and_nothing_runs_through_one(browser, dist, width):
    page = browser.new_page(viewport={"width": width, "height": 800})
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    charts = page.evaluate(BOXES)
    page.close()
    assert [c["first"] for c in charts] == ["412", "412", "9400", "412", "412"]
    for c in charts:
        first = c["words"][0]["box"]
        middle = (first[0] + first[2]) / 2
        assert c["bar"][0] <= middle <= c["bar"][2], "the number stands on its own bar"
        for i, w in enumerate(c["words"]):
            left, top, right, bottom = w["box"]
            assert top >= c["svg"][1] - 1 and left >= c["svg"][0] - 1, w
            if w["over"]:
                hit = [p for p in c["dots"] if left < p[0] < right and top + 3 < p[1] < bottom - 3]
                assert not hit, f"the line runs through {w['text']} at {width}px"
            for other in c["words"][i + 1 :]:
                o = other["box"]
                apart = right <= o[0] or o[2] <= left or bottom - 3 <= o[1] or o[3] - 3 <= top
                assert apart, f"{w['text']} over {other['text']} at {width}px"
