"""`highlight`: what the page talks about comes forward, on every type that
is made of named things, and a tap brings another one forward."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from oku import cli

from ._charts import PHONE, ask, build, opened

pytestmark = pytest.mark.browser

EXAMPLES = json.loads(
    (Path(__file__).resolve().parents[3] / "kit" / "schema" / "examples.json").read_text(encoding="utf-8")
)["charts"]


def _swept() -> dict[str, dict]:
    """Every shipped example whose type can be asked for a name, asked for
    its second one."""
    out = {}
    for kind, payload in sorted(EXAMPLES.items()):
        names = list(dict.fromkeys(cli._highlight_names(payload) or []))
        if len(names) > 1:
            out[kind] = {**copy.deepcopy(payload), "highlight": [names[1]]}
    return out


SWEPT = _swept()
MONTHS = [f"2025-{m:02}" for m in range(1, 7)]
BRANCHES = {"Kale": 800, "Çarşı": 650, "Sahil": 230, "Yamaç": 300, "Kıyı": 420}
LINES = {
    "type": "line",
    "title": "Sahil'in yılı: Sahil büyüdü, Sahilin ve Karasahil değil",
    "subtitle": "Ayda ödünç kitap",
    "source": "[Kayıtlar](https://example.org/k), 2025",
    "highlight": ["Sahil"],
    "series": [
        {
            "label": k,
            "data": [{"x": m, "y": v + i * (90 if k == "Sahil" else 3)} for i, m in enumerate(MONTHS)],
        }
        for k, v in BRANCHES.items()
    ],
}
ROWS = [{"label": k, "value": v} for k, v in BRANCHES.items()]
CHARTS = {
    "lines": LINES,
    "two": {**LINES, "title": "KIYI ile Çarşı", "highlight": ["Kıyı", "Çarşı"]},
    "bars": {
        "type": "bar",
        "title": "Sahil önde",
        "subtitle": "S",
        "source": "K",
        "highlight": "Sahil",
        "rows": ROWS,
    },
    "stacked": {
        "type": "stacked-bar",
        "title": "Test büyüyor",
        "highlight": ["test"],
        "categories": ["a", "b"],
        "series": [{"label": "kod", "values": [3, 4]}, {"label": "test", "values": [2, 5]}],
    },
    "category": {
        "type": "grouped-bar",
        "highlight": ["b"],
        "categories": ["a", "b"],
        "series": [{"label": "kod", "values": [3, 4]}, {"label": "test", "values": [2, 5]}],
    },
    "points": {
        "type": "scatter",
        "title": "T",
        "highlight": ["q"],
        "series": [{"label": "s", "data": [{"x": i, "y": i * i, "label": n} for i, n in enumerate("pqrs")]}],
    },
    "unknown": {**LINES, "highlight": ["Liman"]},
    "grid": {
        "child_type": "line",
        "title": "G",
        "subtitle": "alt satır",
        "source": "defter",
        "panels": [{"label": "p", "series": LINES["series"], "highlight": ["Kale"]}],
    },
}


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return build(
        tmp_path_factory.mktemp("highlight"), {**CHARTS, **{f"x-{k}": v for k, v in SWEPT.items()}}, lang="tr"
    )


@pytest.fixture
def page(browser, dist):
    with opened(browser, dist) as page:
        yield page


FRONT = """return [...el.querySelectorAll('.okc-series')].filter(g => g.classList.contains('okc-front')).map(g => +g.dataset.seriesIdx)"""


def _where(page, name, series, share=0.5):
    """A point on a line of the chart, in px of the window, on screen."""
    page.locator(f"section:has(#{name}) svg.okc-svg").first.scroll_into_view_if_needed()
    return ask(
        page,
        name,
        """const p = el.querySelector(`.okc-series[data-series-idx="${arg[0]}"] .okc-line`);
        const q = p.getPointAtLength(p.getTotalLength() * arg[1]).matrixTransform(p.getScreenCTM());
        return [q.x, q.y];""",
        [series, share],
    )


def test_the_named_line_is_the_coloured_and_heavy_one(page):
    got = ask(
        page,
        "lines",
        """return [...el.querySelectorAll('.okc-series')].map(g => { const c = getComputedStyle(g.querySelector('.okc-line'));
          return [+g.dataset.seriesIdx, c.stroke, parseFloat(c.strokeWidth)]; })""",
    )
    # Drawn last, so none of the others crosses it.
    assert got[-1][0] == 2
    assert len({c for _, c, _ in got[:-1]}) == 1 and got[-1][1] != got[0][1]
    assert got[-1][2] > 2 * got[0][2]


def test_the_lines_are_named_at_their_ends(page):
    assert ask(page, "lines", "el.querySelectorAll('.okc-end-label').length") == len(BRANCHES)


def test_the_name_in_the_title_is_whole_words_only(page):
    def coloured(name):
        return ask(page, name, "[...el.querySelectorAll('.okc-title-name')].map(e => e.textContent)")

    assert coloured("lines") == ["Sahil", "Sahil"]
    # In the page's language `KIYI` is `kıyı`, and the author's order picks the hue.
    assert coloured("two") == ["KIYI", "Çarşı"]
    assert coloured("bars") == ["Sahil"]
    ink = ask(
        page,
        "lines",
        "[getComputedStyle(el.querySelector('.okc-title-name')).color, getComputedStyle(el.querySelector('.okc-series.okc-front .okc-line')).stroke, getComputedStyle(el.querySelector('.okc-title')).color]",
    )
    assert ink[0] == ink[1] != ink[2]
    assert ask(page, "lines", "el.querySelector('.okc-title').textContent") == LINES["title"]


def test_the_pointer_brings_a_line_forward_and_lets_go(page):
    x, y = _where(page, "lines", 0)
    page.mouse.move(x, y)
    assert ask(page, "lines", FRONT) == [0]
    tip = ask(page, "lines", "el.querySelector('.okc-tooltip').innerText")
    assert "Kale" in tip and "Sahil" not in tip
    page.mouse.move(2, 2)
    assert ask(page, "lines", FRONT) == [2]


def test_a_tap_holds_another_line_until_a_tap_elsewhere(browser, dist):
    with opened(browser, dist, **PHONE) as page:
        for series in (0, 3):
            page.touchscreen.tap(*_where(page, "lines", series))
            assert ask(page, "lines", FRONT) == [series]
        page.touchscreen.tap(
            *page.evaluate(
                "() => { const r = document.querySelector('#lines + p').getBoundingClientRect(); return [r.x + 5, Math.max(120, r.y + 5)]; }"
            )
        )
        assert ask(page, "lines", FRONT) == [2]


def test_the_keyboard_brings_a_line_forward(page):
    page.locator("section:has(#lines) .okc-legend-chip").first.focus()
    first = ask(page, "lines", "+document.activeElement.dataset.seriesIdx")
    page.keyboard.press("Enter")
    assert ask(page, "lines", FRONT) == [first]
    assert ask(page, "lines", "document.activeElement.getAttribute('aria-pressed')") == "true"
    page.keyboard.press("Escape")
    assert ask(page, "lines", FRONT) == [2]


BAR_INK = "[...el.querySelectorAll('.bar-fill')].map(f => getComputedStyle(f).backgroundColor)"


def test_a_bar_comes_forward_and_another_one_on_a_tap(page):
    ink = ask(page, "bars", BAR_INK)
    assert ink.count(ink[0]) == 4 and ink[2] != ink[0]
    page.locator("section:has(#bars) .bar-fill").first.click()
    turned = ask(page, "bars", BAR_INK)
    assert turned[0] == ink[2] and turned[2] == ink[0]
    page.mouse.click(5, 300)
    assert ask(page, "bars", BAR_INK) == ink
    page.locator("section:has(#bars) .bar-row").nth(1).focus()
    page.keyboard.press("Enter")
    assert ask(page, "bars", BAR_INK)[1] == ink[2]


def test_a_part_of_stacked_bars_or_a_whole_category(page):
    ink = ask(page, "stacked", BAR_INK)
    assert ink[0] == ink[2] != ink[1] == ink[3]
    page.locator("section:has(#stacked) .bar-chart-legend-chip").first.click()
    assert ask(page, "stacked", BAR_INK)[0] == ink[1]
    faded = ask(
        page, "category", "[...el.querySelectorAll('.bar-track')].map(t => +getComputedStyle(t).opacity)"
    )
    assert faded[0] < faded[1] == 1


def test_a_point_is_found_by_its_name(page):
    ink = ask(page, "points", "[...el.querySelectorAll('.okc-dot')].map(d => getComputedStyle(d).fill)")
    assert ink[0] == ink[2] == ink[3] != ink[1]


def test_a_name_nothing_carries_changes_nothing(page):
    assert not ask(
        page, "unknown", "el.matches('.okc-has-front') || el.querySelector('.okc-back, .okc-title-name')"
    )


@pytest.mark.parametrize("kind", sorted(SWEPT))
def test_every_type_made_of_named_things_answers(page, kind):
    """The named one is in colour, the rest in the grey of everything else,
    and a click on one of the rest swaps them."""
    colours = """const own = getComputedStyle(el), out = {};
      for (let i = 0; i < 60; i++) { const v = own.getPropertyValue('--okc-i' + i).trim(); if (v) out[i] = v; } return out;"""
    at = ask(page, f"x-{kind}", colours)
    other = [i for i, v in at.items() if "chart-other" in v]
    assert at and len(other) == len(at) - len([v for v in at.values() if "chart-other" not in v])
    assert other and len(other) < len(at), at
    drawn = ask(
        page,
        f"x-{kind}",
        "/--okc-i\\d+/.test([...el.querySelectorAll('svg, .bar-fill')].map(e => e.outerHTML).join())",
    )
    assert drawn, "the drawing does not use the colours"
    if "bar" in kind and kind != "range-bar":
        return
    hit = ask(
        page,
        f"x-{kind}",
        """const m = [...el.querySelectorAll('[data-hover-payload], .okc-slice, .okc-treemap-cell rect, .okc-funnel-band, .okc-dot')]
          .find(e => el._itemAt(e) !== null && !el._okuFront.author.includes(el._itemAt(e)));
        if (!m) return null; const i = el._itemAt(m); m.dispatchEvent(new MouseEvent('click', { bubbles: true })); return i;""",
    )
    assert hit is not None, "no mark of another one to click"
    turned = ask(page, f"x-{kind}", colours)
    assert "chart-other" not in turned[str(hit)]
    assert [v for v in turned.values() if "chart-other" not in v] == [turned[str(hit)]]


@pytest.mark.parametrize("served", [False, True])
def test_the_lines_round_a_figure(browser, dist, served):
    with opened(browser, dist, served=served) as page:
        order = ask(
            page,
            "lines",
            "[...el.children].map(c => ['okc-title', 'okc-subtitle', 'okc-svg', 'okc-source', 'okt-bar'].find(k => c.classList.contains(k))).filter(Boolean)",
        )
        assert order == ["okc-title", "okc-subtitle", "okc-svg", "okc-source", "okt-bar"]
        assert ask(page, "lines", "el.querySelector('.okc-source').innerText") == "Kaynak: Kayıtlar, 2025"
        assert ask(page, "lines", "el.querySelector('.okc-source a').href") == "https://example.org/k"
        assert ask(page, "bars", "el.querySelector('.okc-source').innerText") == "Kaynak: K"
        grid = page.evaluate(
            "() => [...document.querySelectorAll('.okt-chart-grid > :is(.okc-subtitle, .okc-source)')].map(p => p.innerText)"
        )
        assert grid == ["alt satır", "Kaynak: defter"]


def test_on_a_phone_the_lines_keep_their_names(browser, dist):
    with opened(browser, dist, **PHONE) as page:
        assert ask(page, "lines", "el.querySelectorAll('.okc-end-label').length") == len(BRANCHES)
        assert page.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
