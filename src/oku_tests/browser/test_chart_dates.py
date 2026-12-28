"""An x axis of dates: every point at its own day, gridlines that say where
a reader is, and the date in words wherever a value is read."""

from __future__ import annotations

import pytest

from ._charts import ask, build, opened

pytestmark = pytest.mark.browser

DAYS = ["2025-09-03", "2025-09-29", "2025-11-12", "2026-01-20", "2026-08-19"]


def _line(xs, ys=None, **more) -> dict:
    ys = ys or [(i * 7) % 5 + 1 for i in range(len(xs))]
    data = [{"x": x, "y": y} for x, y in zip(xs, ys, strict=True)]
    return {"type": "line", "title": "T", "series": [{"label": "a", "data": data}], **more}


CHARTS = {
    "days": _line(DAYS, [62, 55, 47, 63, 58]),
    "months": _line([f"{y}-{m:02}" for y in (2024, 2025, 2026) for m in range(1, 13)]),
    "week": _line([f"2025-12-{d}" for d in range(24, 32)] + ["2026-01-01", "2026-01-02"]),
    "hours": _line(["2025-03-04T09:15", "2025-03-04T17:40", "2025-03-05T02:00"]),
    "decades": _line(["1950-01", "1987-06", "2024-01"]),
    "one": _line(["2025-03-04"]),
    "scatter": {**_line(DAYS), "type": "scatter", "x_label": "Day"},
    "path": {**_line(DAYS), "type": "connected-scatter"},
    "records": {"type": "line", "title": "T", "data": [{"x": x, "y": i} for i, x in enumerate(DAYS)]},
    "bars": {"type": "bar", "rows": [{"label": x, "value": i + 1} for i, x in enumerate(DAYS)]},
    "names": _line(["2025-09", "later"]),
    "numbers": _line([1, 2, 3, 4]),
}


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return build(tmp_path_factory.mktemp("dates"), CHARTS, lang="tr")


@pytest.fixture(scope="module", params=[1280, 390])
def page(request, browser, dist):
    with opened(browser, dist, viewport={"width": request.param, "height": 900}) as page:
        yield page


@pytest.mark.parametrize("name", ["days", "scatter", "path", "records"])
def test_a_point_stands_at_its_own_day(page, name):
    at = ask(
        page, name, "[...el.querySelectorAll('.okc-dot, .okc-conn-dot')].map(d => +d.getAttribute('cx'))"
    )
    share = [(x - at[0]) / (at[-1] - at[0]) for x in at]
    days = [0, 26, 70, 139, 350]
    assert share == pytest.approx([d / 350 for d in days], abs=0.01)


@pytest.mark.parametrize("name", ["days", "months", "week", "hours", "decades", "one", "scatter", "path"])
def test_the_gridlines_are_named_apart(page, name):
    rows = ask(
        page,
        name,
        """const box = (t) => { const r = t.getBoundingClientRect(); return [r.left, r.right, t.textContent, r.top]; };
        const foot = [...el.querySelectorAll('.okc-tick:not([data-oku-fit-hidden])')].filter(t => t.getAttribute('text-anchor') !== 'end' || t.matches('.okc-tick-era') || /[^\\d.,k]/.test(t.textContent));
        return { ticks: foot.filter(t => !t.matches('.okc-tick-era')).map(box), eras: foot.filter(t => t.matches('.okc-tick-era')).map(box) };""",
    )
    assert rows["ticks"], "no gridline on the axis"
    for row in rows.values():
        row.sort()
        for a, b in zip(row, row[1:], strict=False):
            assert a[1] <= b[0], f"{a[2]!r} runs into {b[2]!r}"


def test_each_scale_says_its_unit_and_the_year_once(page):
    def texts(name, cls):
        return ask(page, name, f"[...el.querySelectorAll('{cls}')].map(t => t.textContent)")

    assert {"2025", "2026"} <= set(texts("days", ".okc-tick-era"))
    eras = texts("months", ".okc-tick-era")
    assert len(eras) == len(set(eras)) and "2026" in eras
    assert "Oca" in texts("months", ".okc-tick")
    assert any("Mar" in e for e in texts("hours", ".okc-tick-era"))
    assert any(":" in t for t in texts("hours", ".okc-tick"))
    assert not texts("decades", ".okc-tick-era")


def test_a_reading_says_the_date_in_the_pages_words(page):
    label = ask(page, "days", "el.querySelector('.okc-dot').getAttribute('aria-label')")
    assert "3 Eylül 2025" in label and "62" in label
    assert "Ocak 2024" in ask(page, "months", "el.querySelector('.okc-dot').getAttribute('aria-label')")
    svg = page.locator("#days svg.okc-svg, section:has(#days) svg.okc-svg").first
    svg.scroll_into_view_if_needed()
    box = svg.bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.98, box["y"] + box["height"] * 0.5)
    assert ask(page, "days", "el.querySelector('.okc-tt-label').textContent") == "19 Ağustos 2026"


def test_the_first_the_highest_and_the_last_value_are_written(page):
    assert ask(page, "days", "[...el.querySelectorAll('.okc-note-value')].map(t => t.textContent)") == [
        "62",
        "63",
        "58",
    ]


def test_a_zoom_goes_from_months_to_days(browser, dist):
    with opened(browser, dist) as page:
        svg = page.locator("section:has(#days) svg.okc-svg").first
        svg.scroll_into_view_if_needed()
        box = svg.bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        for _ in range(26):
            page.mouse.wheel(0, -120)
        ticks = ask(
            page,
            "days",
            "[...el.querySelectorAll('.okc-tick')].map(t => t.textContent).filter(t => /[a-z]/i.test(t))",
        )
        assert ticks and all(t.split()[0].isdigit() for t in ticks), ticks


def test_a_copy_hands_over_the_dates_as_written(browser, dist):
    with opened(browser, dist) as page:
        page.evaluate(
            "() => { window.__copied = null; const write = (t) => { window.__copied = t; return Promise.resolve(); };"
            " Object.defineProperty(navigator, 'clipboard', { value: { writeText: write }, configurable: true }); }"
        )
        ask(page, "days", "el.querySelectorAll('.okt-bar button')[1].click()")
        assert page.evaluate("() => window.__copied").splitlines()[1] == "a\t2025-09-03\t62\t"


def test_what_is_no_date_stays_a_name(page):
    assert ask(page, "bars", "[...el.querySelectorAll('.bar-label')].map(t => t.textContent)") == DAYS
    assert not ask(page, "numbers", "el.querySelector('.okc-tick-era, .okc-note-value')")
    # One x that is no date leaves the axis alone; `oku check` names it.
    assert not ask(page, "names", "el.querySelector('.okc-tick-era')")
