"""A scatter-matrix variable's name stays inside its own diagonal cell.

The name is the diagonal cell's only content. It was written on one
line, centred and unfitted, so a name longer than a word ran across the
neighbouring cells and over their dots — found by the figure sweep
(text-overflows-shape) at every width with long names, 42.6px past the
cell at 320px and 53.4px at 390px with text scale 1.25. It now wraps to
the cell in up to three lines, the last shortened with the whole name in
a <title>.
"""

from __future__ import annotations

import pytest

from oku_tests._examples import WORDY, longify

from ._dense import CHARTS, open_page, serve, variant

pytestmark = pytest.mark.browser

EXAMPLE = CHARTS["scatter-matrix"]

OVERFLOW = r"""(id) => {
  const svg = document.querySelector('#' + id + ' svg.okc-svg');
  if (!svg) return null;
  const cells = [...svg.querySelectorAll('rect.okc-sm-cell-diag')].map((c) => c.getBoundingClientRect());
  return [...svg.querySelectorAll('text.okc-sm-label')].map((t, i) => {
    const r = t.getBoundingClientRect(), c = cells[i];
    const over = Math.max(c.left - r.left, r.right - c.right, c.top - r.top, r.bottom - c.bottom);
    return { name: t.textContent.slice(0, 40), over: Math.round(over * 10) / 10 };
  });
}"""


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    figures = {"base": EXAMPLE, "wordy": longify(EXAMPLE, WORDY), "manywordy": variant(EXAMPLE, "manywordy")}
    with serve(tmp_path_factory.mktemp("smnames").resolve(), {"sm": figures}) as url:
        yield url, figures


@pytest.mark.parametrize("width", [320, 390, 1440])
def test_every_name_stays_in_its_cell(browser, served, width):
    url, figures = served
    pg = open_page(browser, f"{url}/sm.html", width)
    try:
        got = {name: pg.evaluate(OVERFLOW, f"c-{name}") for name in figures}
    finally:
        pg.close()
    assert all(got.values()), f"a figure drew no names: { {k: bool(v) for k, v in got.items()} }"
    out = [(fig, r["name"], r["over"]) for fig, rows in got.items() for r in rows if r["over"] > 1]
    assert not out, f"names past their cell at {width}px: " + "; ".join(
        f"{f} {n!r} by {o}px" for f, n, o in out[:8]
    )
