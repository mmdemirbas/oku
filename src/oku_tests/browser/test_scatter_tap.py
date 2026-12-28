"""A tap on a scatter names the point under the finger.

On a phone a crowded scatter hides the names it has no room for, half of
them on a 26-point one, so the tap is the only way to those names. It
answered by x alone: a finger a few px off a dot read the name of whatever
point was nearest across, wherever it was up the plot, and a tap on a
second point only took the first reading down.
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


# A grid of points with neighbours close across and far apart up the plot.
POINTS = [
    {"x": 10 + (i * 37 % 80) + i * 0.13, "y": 20 + (i * 23 % 60), "label": f"Town {i:02d}"} for i in range(26)
]
BODY = "## Towns {#towns}\n\nWords.\n\n" + _fence(
    "oku-chart",
    {
        "type": "scatter",
        "x_label": "Reach",
        "y_label": "Rate",
        "series": [{"label": "North", "data": POINTS[:13]}, {"label": "South", "data": POINTS[13:]}],
    },
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("tap")
    (root / "p.md").write_text("---\ntitle: T\nlazy_figures: false\n---\n\n" + BODY, encoding="utf-8")
    cwd = os.getcwd()
    os.chdir(root)
    try:
        assert cli.cmd_init(argparse.Namespace()) in (0, None)
        assert cli.cmd_build(argparse.Namespace(clean=False, allow_errors=False)) == 0
    finally:
        os.chdir(cwd)
    return root / "dist"


@pytest.fixture
def page(browser, dist):
    context = browser.new_context(viewport={"width": 390, "height": 664}, has_touch=True, is_mobile=True)
    page = context.new_page()
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    page.evaluate(
        "document.querySelector('oku-chart').scrollIntoView({block: 'center', behavior: 'instant'})"
    )
    yield page
    context.close()


READING = "() => { const t = document.querySelector('.okc-tooltip.visible'); return t ? t.innerText : ''; }"
COVERED = "([x, y]) => !!document.elementFromPoint(x, y).closest('.okc-tooltip')"
DOTS = """() => [...document.querySelectorAll('.okc-dot')].map((d) => { const r = d.getBoundingClientRect();
  return { name: d.dataset.pointLabel, key: d.dataset.pointKey, x: r.x + r.width / 2, y: r.y + r.height / 2 }; })"""


def _alone(dot: dict, dots: list[dict], dx: float, dy: float) -> bool:
    """Whether a finger `dx, dy` off this dot is still nearest to it."""
    at = (dot["x"] + dx, dot["y"] + dy)
    near = min(dots, key=lambda d: (d["x"] - at[0]) ** 2 + (d["y"] - at[1]) ** 2)
    return near is dot


def test_every_name_is_read_with_one_tap_each(page):
    dots = page.evaluate(DOTS)
    assert len(dots) == 26
    hidden = page.evaluate("document.querySelectorAll('.okc-label-hidden').length")
    assert hidden, "no name is hidden, so this page asks nothing"
    asked, straight, held = 0, 0, None
    for dot in dots:
        dx, dy = (6, 5) if _alone(dot, dots, 6, 5) else (0, 0)
        asked += dx > 0
        if held and page.evaluate(COVERED, [dot["x"] + dx, dot["y"] + dy]):
            # The reading that is up stands over this dot: put it away first,
            # as a reader does, by tapping its own point again.
            page.touchscreen.tap(*held)
            held = None
        straight += held is not None
        page.touchscreen.tap(dot["x"] + dx, dot["y"] + dy)
        held = (dot["x"] + dx, dot["y"] + dy)
        assert dot["name"] in page.evaluate(READING), dot
        shown = page.evaluate(
            "(k) => getComputedStyle(document.querySelector(`.okc-point-label[data-point-key='${k}']`)).opacity",
            dot["key"],
        )
        assert shown == "1", f"{dot['name']} is named on the figure too"
    assert asked > 13, "most taps are off the dot's centre"
    assert straight > 8, "one tap goes from a reading to the next"


def test_the_same_tap_takes_it_down_and_leaves_no_name_behind(page):
    dot = page.evaluate(DOTS)[3]
    page.touchscreen.tap(dot["x"], dot["y"])
    assert dot["name"] in page.evaluate(READING)
    page.touchscreen.tap(dot["x"], dot["y"])
    assert page.evaluate(READING) == ""
    assert page.evaluate("document.querySelectorAll('.okc-point-label.hovered').length") == 0
