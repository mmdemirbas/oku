"""A log scale the reader can turn, and a line that says where it stops
being a measurement."""

from __future__ import annotations

import pytest

from ._charts import PHONE, ask, build, opened

pytestmark = pytest.mark.browser


def _series(label, ys, ranged=0):
    rows = [{"x": f"2025-{i + 1:02}", "y": y} for i, y in enumerate(ys)]
    for p in rows[len(rows) - ranged :] if ranged else []:
        p["lo"], p["hi"] = round(p["y"] * 0.7), round(p["y"] * 1.5)
    return {"label": label, "data": rows}


BIG, SMALL = [40, 100, 250, 600, 1500, 4000, 10000, 24000], [3, 8, 19, 45, 110, 300, 750, 1800]
TWO = [_series("free", BIG, 2), _series("paid", SMALL, 2)]
CHARTS = {
    "log": {"type": "line", "title": "T", "y_scale": "log", "forecast_from": "2025-06", "series": TWO},
    "linear": {"type": "line", "title": "T", "y_scale": "linear", "series": TWO},
    "area": {"type": "area", "title": "T", "forecast_from": "2025-06", "series": [TWO[0]]},
    "smooth": {"type": "line", "curve": "smooth", "title": "T", "forecast_from": "2025-06", "series": TWO},
    "zero": {
        "type": "line",
        "title": "T",
        "y_scale": "log",
        "series": [_series("a", [5, 50, 0, -3, 500, 90])],
    },
    "none": {"type": "line", "title": "T", "y_scale": "log", "series": [_series("a", [0, 0, -3])]},
    "narrow": {"type": "scatter", "title": "T", "y_scale": "log", "series": [_series("a", [12, 18, 33])]},
    "plain": {"type": "line", "title": "T", "series": [_series("a", BIG)]},
}


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return build(tmp_path_factory.mktemp("scale"), CHARTS, lang="tr")


@pytest.fixture(scope="module")
def page(browser, dist):
    with opened(browser, dist) as page:
        yield page


HEIGHTS = """const at = {}; el.querySelectorAll('.okc-dot').forEach(d => (at[d.dataset.pointKey] = +d.getAttribute('cy'))); return at;"""


def test_equal_growth_runs_parallel_on_a_log_axis(page):
    at = ask(page, "log", HEIGHTS)
    big, small = at["0-0"] - at["0-7"], at["1-0"] - at["1-7"]
    assert big == pytest.approx(small, rel=0.03)
    flat = ask(page, "linear", HEIGHTS)
    assert flat["0-0"] - flat["0-7"] > 8 * (flat["1-0"] - flat["1-7"])


def test_the_reader_turns_the_scale_and_back(browser, dist):
    with opened(browser, dist) as page:
        before = ask(page, "log", HEIGHTS)
        pressed = "[...el.querySelectorAll('.okc-scale-switch button')].map(b => [b.dataset.scale, b.getAttribute('aria-pressed')])"
        assert ask(page, "log", pressed) == [["linear", "false"], ["log", "true"]]
        says = ask(page, "log", "el.querySelector('.okc-scale-says').textContent")
        page.locator("section:has(#log) .okc-scale-switch button").first.focus()
        page.keyboard.press("Enter")
        assert ask(page, "log", pressed) == [["linear", "true"], ["log", "false"]]
        assert ask(page, "log", HEIGHTS) != before
        assert ask(page, "log", "el.querySelector('.okc-scale-says').textContent") != says
        page.locator("section:has(#log) .okc-scale-switch button").last.click()
        assert ask(page, "log", HEIGHTS) == before


def test_the_switch_moves_and_ends_where_a_still_one_does(browser, dist):
    with opened(browser, dist, reduced_motion="no-preference") as page:
        page.evaluate(
            "() => { const el = document.querySelector('section:has(#log) oku-chart'); window.__steps = new Set();"
            " new MutationObserver(() => { const d = el.querySelector('.okc-dot'); if (d) window.__steps.add(d.getAttribute('cy')); })"
            ".observe(el, { childList: true }); el.querySelector('.okc-scale-switch button').click(); }"
        )
        page.wait_for_function("() => !window.__okuBusy()")
        moving = ask(page, "log", HEIGHTS)
        assert page.evaluate("() => window.__steps.size") > 3
    with opened(browser, dist) as page:
        ask(page, "log", "el.querySelector('.okc-scale-switch button').click()")
        assert ask(page, "log", HEIGHTS) == moving


def test_a_value_with_no_place_on_a_log_axis_breaks_the_line(page):
    drawn = ask(
        page,
        "zero",
        """return { d: el.querySelector('.okc-line').getAttribute('d'), dots: el.querySelectorAll('.okc-dot').length,
        bad: /NaN|Infinity/.test(el.innerHTML) };""",
    )
    assert drawn["dots"] == 4 and drawn["d"].count("M") == 2 and not drawn["bad"]
    # Nothing positive at all: an even axis, and no switch that would do nothing.
    assert not ask(page, "none", "el.querySelector('.okc-scale-switch') || /NaN|Infinity/.test(el.innerHTML)")


def test_a_short_log_axis_still_names_two_values(page):
    ticks = ask(
        page, "narrow", "[...el.querySelectorAll('.okc-tick[text-anchor=end]')].map(t => t.textContent)"
    )
    assert len(set(ticks)) >= 2


@pytest.mark.parametrize("name", ["log", "area", "smooth"])
def test_the_forecast_is_dashed_from_the_last_measurement(page, name):
    got = ask(
        page,
        name,
        """const x = (k) => +el.querySelector(`.okc-dot[data-point-key="${k}"]`).getAttribute('cx');
        const line = el.querySelector('.okc-forecast'), from = el.querySelector('.okc-forecast-from');
        const start = (p) => +/M ([\\d.]+)/.exec(p.getAttribute('d'))[1];
        const end = (p) => p.getPointAtLength(p.getTotalLength()).x;
        return { from: [x('0-5'), +from.getAttribute('x1'), start(line), end(el.querySelector('.okc-line:not(.okc-forecast)'))],
          dash: getComputedStyle(line).strokeDasharray, last: [end(line), x('0-7')],
          bands: el.querySelectorAll('.okc-forecast-band').length,
          word: [...el.querySelectorAll('.okc-note')].map(t => t.textContent) };""",
    )
    assert max(got["from"]) - min(got["from"]) < 0.2
    assert got["dash"] != "none" and got["last"][0] == pytest.approx(got["last"][1], abs=0.2)
    assert got["bands"] == (1 if name == "area" else 2)
    assert got["word"] == ["Tahmin"]


@pytest.mark.parametrize("served", [False, True])
def test_a_reading_names_the_forecast_and_its_range(browser, dist, served):
    with opened(browser, dist, served=served) as page:
        label = ask(
            page, "area", """el.querySelector('.okc-dot[data-point-key="0-7"]').getAttribute('aria-label')"""
        )
        assert label.endswith("tahmin, 16800 – 36000")
        svg = page.locator("section:has(#area) svg.okc-svg").first
        svg.scroll_into_view_if_needed()
        box = svg.bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.97, box["y"] + box["height"] * 0.8)
        tip = ask(page, "area", "el.querySelector('.okc-tooltip').innerText")
        assert "Ağustos 2025 (tahmin)" in tip and "en az – en çok" in tip and "16800 – 36000" in tip
        words = ask(
            page,
            "log",
            "el.innerText + [...el.querySelectorAll('[aria-label]')].map(e => e.getAttribute('aria-label')).join(' ')",
        )
        for english in ("Linear", "Logarithmic", "Forecast", "forecast", "gridline", "axis"):
            assert english not in words, english


def test_a_chart_that_asks_for_none_of_it_has_none_of_it(page):
    assert not ask(
        page,
        "plain",
        "el.querySelector('.okc-scale-switch, .okc-scale-says, .okc-forecast, .okc-note-marks, .okc-notes')",
    )


def test_the_switch_is_a_fingers_size_on_a_phone(browser, dist):
    with opened(browser, dist, **PHONE) as page:
        sizes = ask(
            page,
            "log",
            "[...el.querySelectorAll('.okc-scale-switch button')].map(b => { const r = b.getBoundingClientRect(); return [r.width, r.height]; })",
        )
        assert all(w >= 44 and h >= 44 for w, h in sizes), sizes
        assert page.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
