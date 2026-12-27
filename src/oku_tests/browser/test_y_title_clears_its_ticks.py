"""A Cartesian chart's y title stays clear of its tick labels, zoomed or not.

The y title lies above the axis now, at the figure's left edge. It used
to stand on its side at x=14, where the tick labels end a few units left
of the plot. The gutter between was sized from the labels alone: its floor
counted the title's column, the widened gutter did not. So a zoom that
made the labels finer grew the gutter by exactly the labels, and ran
them into the title — found by the figure sweep's zoom pass on area,
bubble, line, quadrant and scatter, by 1.4-5.6px.

Every example in `kit/schema/examples.json` that draws a y title,
as shipped, with values times ten million and with values two million
up, at rest and after the reader zooms in.
"""

from __future__ import annotations

import pytest

from ._dense import _sweep, CHARTS, open_page, serve, variant

pytestmark = pytest.mark.browser

TITLED = sorted(kind for kind, payload in CHARTS.items() if payload.get("y_label"))

OVERLAPS = r"""(id) => {
  const svg = document.querySelector('#' + id + ' svg.okc-svg');
  if (!svg) return null;
  const title = [...svg.querySelectorAll('text.okc-axis-label')].find((t) => t.getAttribute('x') === '0');
  if (!title) return null;
  const a = title.getBoundingClientRect();
  return [...svg.querySelectorAll('text.okc-tick')].filter((t) => {
    const b = t.getBoundingClientRect();
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return w > 0.5 && h > 0.5;
  }).map((t) => t.textContent);
}"""


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    figures = {}
    for kind in TITLED:
        figures[f"{kind}-base"] = CHARTS[kind]
        figures[f"{kind}-huge"] = variant(CHARTS[kind], "huge")
        # Values two million up with their spread unchanged: fmtTicks spells
        # every tick in full (`2000025`), the widest labels an axis draws.
        figures[f"{kind}-shifted"] = _sweep.mapnum(
            CHARTS[kind], lambda n, k: n if k in _sweep.NO_NEG else n + 2_000_000
        )
    with serve(tmp_path_factory.mktemp("ytitle").resolve(), {"titled": figures}) as url:
        yield url, figures


@pytest.mark.parametrize("width", [390, 1440])
def test_the_y_title_never_sits_on_a_tick_label(browser, served, width):
    url, figures = served
    pg = open_page(browser, f"{url}/titled.html", width)
    hits, drawn = [], 0
    try:
        for name in figures:
            sid = f"c-{name}"
            rest = pg.evaluate(OVERLAPS, sid)
            if rest is None:
                continue
            drawn += 1
            if rest:
                hits.append((name, "at rest", rest))
            box = pg.evaluate(
                "(id) => { const s = document.querySelector('#' + id + ' svg.okc-svg');"
                " s.scrollIntoView({block: 'center'}); const r = s.getBoundingClientRect();"
                " return {x: r.left + r.width / 2, y: r.top + r.height / 2}; }",
                sid,
            )
            pg.mouse.move(box["x"], box["y"])
            for _ in range(4):
                pg.mouse.wheel(0, -240)
                pg.wait_for_timeout(60)
            pg.wait_for_timeout(300)
            zoomed = pg.evaluate(OVERLAPS, sid)
            if zoomed:
                hits.append((name, "zoomed", zoomed))
            pg.mouse.move(2, 2)
    finally:
        pg.close()
    assert drawn >= len(TITLED), f"only {drawn} y titles found for {len(figures)} figures"
    assert not hits, f"y title over tick labels at {width}px: " + "; ".join(
        f"{n} ({when}) {labels}" for n, when, labels in hits[:8]
    )
