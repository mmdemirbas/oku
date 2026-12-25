"""No mark a chart draws reaches past its own figure.

Found by the figure sweep: horizon's hover slices were `plotW / n` wide
and centred on every point, so the end slices hung half a slice past both
plot ends — over the lane labels and past the viewBox, 33.7px at 1440 on
the shipped example; and hexbin's grid was anchored on the plot corner,
so a point at the extreme of its range drew a cell a radius past the
axis (4.4px at 1440). A transparent hit slice is still a mark: it takes
the pointer over the labels beside the plot.

Every chart type in `kit/schema/examples.json`, as shipped and grown four
times, so a renderer added tomorrow is held to this on the day it lands.
"""

from __future__ import annotations

from collections import Counter

import pytest

from ._dense import CHARTS, open_page, serve, variant

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    pages = {
        "base": dict(CHARTS),
        "many": {kind: variant(payload, "many") for kind, payload in CHARTS.items()},
    }
    with serve(tmp_path_factory.mktemp("marksinfigure").resolve(), pages) as url:
        yield url


# Every visible mark, measured against the svg it is drawn in. A mark
# under a clip-path inside the svg is cut by that clip and cannot leak,
# which is how the Cartesian charts keep a panned point inside the plot.
OUTSIDE = r"""() => {
  const SHAPES = 'rect, circle, ellipse, path, polygon, line, polyline';
  const out = [];
  let seen = 0;
  document.querySelectorAll('svg.okc-svg').forEach((svg) => {
    const sec = svg.closest('section');
    const chart = sec && sec.id ? sec.id.replace(/^c-/, '') : '?';
    const sr = svg.getBoundingClientRect();
    svg.querySelectorAll(SHAPES).forEach((s) => {
      if (s.closest('defs, clipPath, mask, marker, pattern, .okc-tooltip')) return;
      if (!s.checkVisibility({ visibilityProperty: true })) return;
      const r = s.getBoundingClientRect();
      if (r.width < 0.3 && r.height < 0.3) return;
      seen++;
      const over = Math.max(sr.left - r.left, r.right - sr.right, sr.top - r.top, r.bottom - sr.bottom);
      if (over <= 2) return;
      for (let n = s; n && n !== svg; n = n.parentElement) {
        if (n.getAttribute('clip-path') || getComputedStyle(n).clipPath !== 'none') return;
      }
      out.push({ chart, el: s.tagName + '.' + (s.getAttribute('class') || ''), px: Math.round(over * 10) / 10 });
    });
  });
  return { seen, out };
}"""


@pytest.mark.parametrize(("page", "width"), [("base", 390), ("base", 1440), ("many", 390)])
def test_no_mark_is_drawn_past_its_figure(browser, served, page, width):
    pg = open_page(browser, f"{served}/{page}.html", width)
    try:
        got = pg.evaluate(OUTSIDE)
    finally:
        pg.close()
    assert got["seen"] > 500, f"only {got['seen']} marks measured — the page stopped drawing charts"
    out = got["out"]
    assert not out, (
        f"{len(out)} marks past their svg at {width}px ({page}): {Counter(o['chart'] for o in out).most_common(8)}; "
        + "; ".join(f"{o['chart']} {o['el']} by {o['px']}px" for o in out[:6])
    )
