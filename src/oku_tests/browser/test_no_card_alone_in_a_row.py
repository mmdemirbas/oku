"""No card is left alone in part of a row.

Three options were laid out two and one, the third in half a row beside a
hole; three tiles did the same on a phone.
"""

from __future__ import annotations

import json

import pytest

from ._trees import built
from ._wait import page_quiet

pytestmark = pytest.mark.browser


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n\n"


def _cards(n: int) -> str:
    return f"## C{n} {{#c{n}}}\n\nWords.\n\n" + _fence(
        "oku-compare-grid", {"cards": [{"t": f"Option {i}", "b": "What it costs."} for i in range(n)]}
    )


def _tiles(n: int) -> str:
    return f"## K{n} {{#k{n}}}\n\nWords.\n\n" + _fence(
        "oku-kpi-grid", {"tiles": [{"num": str(i), "label": f"tile {i}"} for i in range(n)]}
    )


COUNTS = [2, 3, 4, 5, 6, 7]
BODY = "".join(_cards(n) + _tiles(n) for n in COUNTS)


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("t"), BODY)


def _open(browser, dist, width: int, **more):
    page = browser.new_page(viewport={"width": width, "height": 800}, **more)
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    return page


ROWS = """(id) => {
  const grid = document.getElementById(id).querySelector('.compare-grid, .kpi-grid'), g = grid.getBoundingClientRect(), rows = {};
  for (const c of grid.children) { const r = c.getBoundingClientRect(); (rows[Math.round(r.top)] ||= []).push(r); }
  return Object.values(rows).map((r) => ({ n: r.length, hole: Math.round(g.right - Math.max(...r.map((c) => c.right))) })); }"""


@pytest.mark.parametrize("width", [390, 800, 1440])
def test_a_last_row_of_one_fills_it(browser, dist, width):
    page = _open(browser, dist, width)
    for n in COUNTS:
        for kind in "ck":
            rows = page.evaluate(ROWS, f"{kind}{n}")
            assert not [r for r in rows if r["n"] == 1 and r["hole"] > 1], (kind, n, width, rows)
            assert sum(r["n"] for r in rows) == n
    page.close()


def test_three_options_stand_side_by_side(browser, dist):
    page = _open(browser, dist, 1440)
    assert [r["n"] for r in page.evaluate(ROWS, "c3")] == [3]
    assert [r["n"] for r in page.evaluate(ROWS, "c4")] == [2, 2]
    page.close()
