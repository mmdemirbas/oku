"""A chart grid's panels keep inside their cells and can be read on a phone.

At 390px two panels stood side by side in about 150px each. A sparkline
measured its end value in a smaller size than it is drawn in, so `230` broke
into `23` and `0` and the second panel ran past the card. A chart with axes
was scaled down until its labels were 8px.
"""

from __future__ import annotations

import json

import pytest

from ._trees import built
from ._wait import page_quiet

pytestmark = pytest.mark.browser


def _fence(payload: dict) -> str:
    return f"```oku-chart-grid\n{json.dumps(payload)}\n```\n\n"


NAMES = ["payments", "notices", "search"]
VALUES = [[200, 220, 260, 470, 300, 230], [93, 97, 104, 118, 127, 1135], [140, 150, 149, 160, 171, 168]]


def _line(name: str, values: list[int]) -> dict:
    return {
        "label": name,
        "series": [{"label": name, "data": [{"x": i + 1, "y": v} for i, v in enumerate(values)]}],
    }


BODY = (
    "## Sparklines\n\nWords.\n\n"
    + _fence({"cols": 2, "panels": [{"label": n, "values": v} for n, v in zip(NAMES, VALUES)]})
    + "## Lines\n\nWords.\n\n"
    + _fence({"cols": 2, "child_type": "line", "panels": [_line(n, v) for n, v in zip(NAMES, VALUES)]})
    + "## Bars\n\nWords.\n\n"
    + _fence(
        {
            "cols": 2,
            "child_type": "bar",
            "panels": [
                {"label": n, "rows": [{"label": f"week {i}", "value": x} for i, x in enumerate(v)]}
                for n, v in zip(NAMES, VALUES)
            ],
        }
    )
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("t"), BODY)


GRIDS = """() => [...document.querySelectorAll('.okt-chart-grid')].map((g) => {
  const box = g.getBoundingClientRect();
  return { cells: [...g.querySelectorAll('.okt-chart-grid-cell')].map((c) => {
    const b = c.getBoundingClientRect(), out = [];
    for (const e of c.querySelectorAll('oku-chart, .bar-chart, svg.okc-svg, text, .okc-sparkline-end-label, .okt-bar button')) {
      const r = e.getBoundingClientRect();
      if (r.width && (r.right > b.right + 1 || r.left < b.left - 1)) out.push(e.tagName + '.' + (e.getAttribute('class') || ''));
    }
    const svg = c.querySelector('svg.okc-svg'), vb = svg && svg.viewBox.baseVal.width;
    const end = c.querySelector('.okc-sparkline-end-label'), lines = document.createRange();
    if (end) lines.selectNodeContents(end);
    return { left: b.left, right: b.right, out, scale: vb ? svg.getBoundingClientRect().width / vb : 1,
      lines: end ? new Set([...lines.getClientRects()].map((r) => Math.round(r.top))).size : 0 };
  }), right: box.right }; })"""


@pytest.mark.parametrize("width", [320, 390, 768, 1440])
def test_a_panel_keeps_inside_its_cell(browser, dist, width):
    page = browser.new_page(viewport={"width": width, "height": 800})
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    grids = page.evaluate(GRIDS)
    sideways = page.evaluate("() => document.documentElement.scrollWidth - innerWidth")
    page.close()
    assert len(grids) == 3 and sideways <= 0
    for grid in grids:
        for cell in grid["cells"]:
            assert not cell["out"] and cell["right"] <= grid["right"] + 1, (width, cell)
            assert cell["scale"] >= 0.99, f"{width}: drawn at {cell['scale']:.2f} of its size"
    assert [c["lines"] for c in grids[0]["cells"]] == [1, 1, 1], "a value stays on one line"
    if width <= 390:
        for grid in grids[1:]:
            assert len({round(c["left"]) for c in grid["cells"]}) == 1, "one under the other"
    else:
        assert len({round(c["left"]) for c in grids[1]["cells"]}) == 2, "two columns where they can be read"


def test_a_large_text_size_keeps_them_in_too(browser, dist):
    """At twice the size a phone's column is narrower than one panel's floor."""
    page = browser.new_page(viewport={"width": 360, "height": 800})
    page.add_init_script("localStorage.setItem('oku-text-scale', '2')")
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    assert page.evaluate("() => document.documentElement.scrollWidth - innerWidth") <= 1
    page.close()
