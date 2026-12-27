"""Every figure is one system, whatever drew it.

Fifty-three renderers had grown one at a time: titles centred inside the
drawing at their own sizes, labels measured in units of a 640-unit
viewBox and so 6px on a phone and 16px in a wide column, and ordinary
categories drawn in green, amber and red. PRESENTATION-RULES.md → "Every
figure is one system" states what replaced that; these are its decidable
parts, swept over every example the kit ships, so a chart type added
tomorrow is held to them.
"""

from __future__ import annotations

import copy

import pytest

from ._dense import CHARTS, open_page, serve

pytestmark = pytest.mark.browser

WIDTHS = [390, 1440]


def _plain(node):
    """The payload with every authored colour taken out, so what is left
    on the page is the kit's own choice."""
    if isinstance(node, dict):
        return {k: _plain(v) for k, v in node.items() if k not in ("color", "tone", "_color")}
    if isinstance(node, list):
        return [_plain(v) for v in node]
    return node


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    titled = copy.deepcopy(dict(CHARTS))
    for payload in titled.values():
        payload.setdefault("title", "Requests by region")
    pages = {"titled": titled, "plain": {k: _plain(v) for k, v in CHARTS.items()}}
    with serve(tmp_path_factory.mktemp("figuresystem").resolve(), pages) as url:
        yield url


@pytest.fixture(scope="module", params=WIDTHS)
def titled(request, browser, served):
    pg = open_page(browser, f"{served}/titled.html", request.param)
    yield pg
    pg.close()


TYPE = r"""() => {
  const out = [], seen = new Set();
  document.querySelectorAll('svg.okc-svg').forEach((svg) => {
    const chart = svg.closest('section').id.replace(/^c-/, '');
    const vb = svg.viewBox.baseVal, r = svg.getBoundingClientRect();
    if (!vb.width || !r.width) return;
    seen.add(chart);
    const scale = r.width / vb.width;
    svg.querySelectorAll('text').forEach((t) => {
      if (!t.checkVisibility() || !t.textContent.trim() || t.closest('defs')) return;
      const px = parseFloat(getComputedStyle(t).fontSize) * scale;
      if (px < 11) out.push(chart + ' ' + (t.getAttribute('class') || '') + ' ' + px.toFixed(1) + 'px "' + t.textContent.trim().slice(0, 20) + '"');
    });
  });
  return { seen: seen.size, out: [...new Set(out)] };
}"""


def test_no_label_is_drawn_smaller_than_the_page_can_be_read(titled):
    """A fixed viewBox scaled to its column drew 12-unit labels at 6px on
    a phone. One unit is one CSS px now, at every width."""
    got = titled.evaluate(TYPE)
    assert got["seen"] > 40, f"only {got['seen']} charts measured"
    assert not got["out"], f"{len(got['out'])} labels under 11px: " + "; ".join(got["out"][:12])


def test_a_drawing_is_laid_out_at_the_size_it_is_shown(titled):
    off = titled.evaluate(
        r"""() => [...document.querySelectorAll('svg.okc-svg')].map((svg) => {
          const vb = svg.viewBox.baseVal, r = svg.getBoundingClientRect();
          return [svg.closest('section').id, r.width / vb.width];
        }).filter(([, k]) => k && Math.abs(k - 1) > 0.02)"""
    )
    assert not off, f"drawn at another size than laid out: {off}"


def test_every_title_starts_at_its_cards_left_edge(titled):
    rows = titled.evaluate(
        r"""() => [...document.querySelectorAll('.okc-title, .bar-chart-title')].map((t) => {
          const card = t.parentElement, cs = getComputedStyle(card), r = card.getBoundingClientRect();
          const run = document.createRange(); run.selectNodeContents(t);
          return { id: t.closest('section').id, tag: t.namespaceURI.includes('svg') ? 'svg' : 'html',
                   size: getComputedStyle(t).fontSize,
                   off: run.getBoundingClientRect().left - (r.left + parseFloat(cs.borderLeftWidth) + parseFloat(cs.paddingLeft)) };
        })"""
    )
    assert len(rows) > 45, f"only {len(rows)} titles found"
    bad = [r for r in rows if r["tag"] != "html" or abs(r["off"]) > 1.5]
    assert not bad, f"titles away from the left edge: {bad[:8]}"
    assert len({r["size"] for r in rows}) == 1, f"titles in { ({r['size'] for r in rows}) }"


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_no_figure_picks_a_status_colour_by_itself(browser, served, theme):
    """Green and red say good and bad. A chart whose author named no
    colour has not said either."""
    pg = open_page(browser, f"{served}/plain.html", 1440)
    try:
        pg.evaluate("(t) => { document.documentElement.setAttribute('data-theme', t); }", theme)
        hits = pg.evaluate(
            r"""() => {
              const css = getComputedStyle(document.documentElement), probe = document.createElement('i');
              document.body.appendChild(probe);
              const rgb = (v) => { probe.style.color = ''; probe.style.color = v; return getComputedStyle(probe).color; };
              const names = ['--success', '--warning', '--danger'];
              const status = names.map((n) => [n, rgb(css.getPropertyValue(n).trim())]);
              const series = Array.from({ length: 10 }, (_, i) => rgb(css.getPropertyValue('--series-' + (i + 1)).trim()));
              const out = [];
              document.querySelectorAll('oku-chart svg.okc-svg *, .bar-chart .bar-fill, .bar-chart-multi .bar-fill').forEach((e) => {
                if (e.closest('.okt-bar')) return;
                const cs = getComputedStyle(e);
                for (const v of [cs.fill, cs.stroke, cs.backgroundColor]) for (const [n, c] of status)
                  if (v === c && !series.includes(c)) out.push(e.closest('section').id + ' ' + (e.getAttribute('class') || e.tagName) + ' ' + n);
              });
              probe.remove();
              return [...new Set(out)];
            }"""
        )
    finally:
        pg.close()
    assert not hits, f"status colours nobody asked for ({theme}): {hits[:12]}"


def test_a_bars_value_stands_at_the_end_of_its_bar(titled):
    if titled.viewport_size["width"] < 600:
        pytest.skip("a narrow card puts the value at the end of the label's own line")
    rows = titled.evaluate(
        r"""() => [...document.querySelectorAll('#c-bar .bar-row, #c-bar-h .bar-row, section .bar-chart .bar-row')].map((row) => {
          const fill = row.querySelector('.bar-fill'), val = row.querySelector('.bar-value');
          if (!fill || !val || row.closest('.bar-chart-vertical, .bar-chart-stacked') || row.querySelectorAll('.bar-fill').length > 1) return null;
          const f = fill.getBoundingClientRect(), v = val.getBoundingClientRect();
          return { id: row.closest('section').id, gap: v.left - f.right, dy: (v.top + v.height / 2) - (f.top + f.height / 2) };
        }).filter(Boolean)"""
    )
    assert rows, "no horizontal bars found"
    bad = [r for r in rows if not (2 <= r["gap"] <= 16) or abs(r["dy"]) > 3]
    assert not bad, f"values away from their bars: {bad[:6]}"


def test_a_connected_scatters_names_stand_off_its_path(titled):
    """The path runs through every point, so the usual place beside the
    dot is as often as not on the line."""
    got = titled.evaluate(
        r"""() => { const c = document.querySelector('#c-connected-scatter').closest('section'), svg = c.querySelector('svg.okc-svg'), m = svg.getScreenCTM();
          const at = []; svg.querySelectorAll('.okc-conn-line').forEach((p) => { const n = p.getTotalLength(); for (let s = 0; s <= n; s += 3) { const q = p.getPointAtLength(s); at.push([q.x * m.a + m.e, q.y * m.d + m.f]); } });
          return [...svg.querySelectorAll('.okc-conn-label')].filter((t) => !t.classList.contains('okc-label-hidden')).map((t) => { const r = t.getBoundingClientRect();
            return [t.textContent, at.filter(([x, y]) => x > r.left && x < r.right && y > r.top + 2 && y < r.bottom - 2).length]; }); }"""
    )
    assert got, "no names drawn"
    crossed = [g for g in got if g[1] > 1]
    assert not crossed, f"names with the path drawn through them: {crossed}"
