"""Notes on a figure stand where they cover nothing, and turn into numbers
with a list where there is no such place."""

from __future__ import annotations

import pytest

from ._charts import DESK, OVERLAPS, PHONE, ask, build, opened

pytestmark = pytest.mark.browser

WEEKS = [30, 31, 29, 32, 33, 31, 32, 34, 33, 52, 71, 64, 48, 37, 34, 33, 32, 31, 31, 30, 30, 29, 29, 28]
DATES = [f"{2025 + i // 12}-{i % 12 + 1:02}" for i in range(24)]
NOTES = [
    {"x": [10, 13], "text": "Snow closed the roads"},
    {"y": 36, "text": "Promised: 36 hours"},
    {"x": 11, "y": 71, "text": "Worst week: 71 hours"},
    {"x": 16, "y": 33, "text": "Night runs began"},
]
DATED = [
    {**n, "x": [DATES[x - 1] for x in n["x"]] if isinstance(n["x"], list) else DATES[n["x"] - 1]}
    if "x" in n
    else n
    for n in NOTES
]


def _plot(kind="line", xs=None, ys=None, **more) -> dict:
    xs, ys = xs or range(1, 25), ys or WEEKS
    data = [{"x": x, "y": y} for x, y in zip(xs, ys, strict=True)]
    return {
        "type": kind,
        "title": "T",
        "x_label": "Week",
        "y_label": "Hours",
        "annotate": NOTES,
        "series": [{"label": "a", "data": data}],
        **more,
    }


ROWS = [
    {"label": d, "value": v}
    for d, v in zip(["Mon", "Tue", "Wed", "Thu", "Fri"], [41, 44, 39, 73, 52], strict=True)
]
BAR_NOTES = [
    {"y": 60, "text": "Capacity: 60"},
    {"x": "Thu", "text": "Campaign day"},
    {"x": ["Mon", "Tue"], "text": "Old rota"},
]
STACK = {
    "categories": ["a", "b", "c"],
    "series": [{"label": "s", "values": [12, 14, 11]}, {"label": "t", "values": [8, 10, 12]}],
}
CHARTS = {
    "line": _plot(),
    "area": _plot("area"),
    "scatter": _plot("scatter"),
    "bubble": _plot("bubble"),
    "dates": _plot(xs=DATES, annotate=DATED),
    "log": _plot(xs=DATES, annotate=DATED, y_scale="log", forecast_from="2026-06"),
    "moments": _plot(annotate=[{"x": 5, "text": "First release"}, {"x": 7, "text": "Second release"}, {"y": [40, 60], "text": "Watch closely"}]),
    "above": _plot(annotate=[{"y": 140, "text": "Limit"}, {"x": 30, "text": "Deadline"}]),
    "crowd": _plot(annotate=[{"x": i, "y": WEEKS[i - 1], "text": f"Note number {i} with quite a few words in it"} for i in range(1, 25)]),
    "lost": _plot(annotate=[{"x": "soon", "y": 1, "text": "no place"}]),
    "bar": {"type": "bar", "title": "T", "rows": ROWS, "annotate": BAR_NOTES},
    "column": {"type": "bar", "title": "T", "orientation": "vertical", "rows": ROWS, "annotate": BAR_NOTES},
    "stacked": {"type": "stacked-bar", "title": "T", **STACK, "annotate": [{"y": 28, "text": "Budget"}, {"x": "b", "text": "New compiler"}]},
    "grouped": {"type": "grouped-bar", "title": "T", "orientation": "vertical", **STACK, "annotate": [{"y": [5, 9], "text": "Usual"}, {"x": "c", "y": 12, "text": "Peak"}]},
    "struck": {"type": "scatter", "title": "T", "annotate": [{"y": 50, "text": "Pass"}], "series": [{"label": "s", "data": [{"x": i * 10, "y": 48 + i % 5, "label": f"City {i}"} for i in range(1, 9)]}]},
    "grid": {"cols": 3, "child_type": "line", "panels": [{"label": "p", **{k: v for k, v in _plot().items() if k in ("annotate", "series")}}, {"label": "q", "series": _plot()["series"]}]},
    "bare": {k: v for k, v in _plot().items() if k != "annotate"},
}  # fmt: skip
PLACED = [k for k in CHARTS if k not in ("crowd", "lost", "bare")]


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return build(tmp_path_factory.mktemp("notes"), CHARTS)


@pytest.fixture(scope="module", params=["desk", "phone"])
def page(request, browser, dist):
    with opened(browser, dist, **(PHONE if request.param == "phone" else DESK)) as page:
        page.kind = request.param
        yield page


@pytest.mark.parametrize("name", PLACED)
def test_no_note_covers_anything(page, name):
    assert ask(page, name, OVERLAPS) == []


@pytest.mark.parametrize("name", PLACED)
def test_every_note_is_there_in_words_or_as_a_number(page, name):
    payload = CHARTS[name]["panels"][0] if "panels" in CHARTS[name] else CHARTS[name]
    want = [n["text"] for n in payload["annotate"]]
    got = ask(
        page,
        name,
        """const list = el.querySelector('.okc-notes'), text = (s) => [...el.querySelectorAll(s)].map(e => e.textContent);
        const li = [...list.children].map(l => l.lastChild.textContent);
        return { li, seen: list.getBoundingClientRect().width > 2, numbers: text('.okc-note-no, .okc-bar-no').sort(),
          words: [...el.querySelectorAll('.okc-note:not(.okc-note-value), .okc-bar-note')].map(e => [...(e.children.length ? e.children : [e])].map(c => c.textContent).join(' ').replace(/\\n/g, ' ')).sort() };""",
    )
    assert got["li"] == want
    if page.kind == "phone" or name == "grid":
        assert got["seen"] and got["numbers"] == [str(i + 1) for i in range(len(want))]
    else:
        assert (got["seen"], got["numbers"]) == (False, []), got
        assert got["words"] == sorted([*want, *(["Forecast"] if name == "log" else [])])


def test_a_crowd_of_notes_becomes_numbers_on_any_width(page):
    assert ask(page, "crowd", "el.querySelectorAll('.okc-note-no').length") == 24
    assert ask(page, "crowd", "el.querySelector('.okc-notes').getBoundingClientRect().height") > 200


@pytest.mark.parametrize("name", ["line", "dates", "log", "area", "scatter"])
def test_a_mark_stands_on_what_it_marks(page, name):
    got = ask(
        page,
        name,
        """const at = (k, a) => +el.querySelector(`.okc-dot[data-point-key="0-${k}"]`).getAttribute(a);
        const ring = [...el.querySelectorAll('.okc-note-ring')].map(r => [+r.getAttribute('cx'), +r.getAttribute('cy')]);
        const zone = el.querySelector('.okc-note-zone'), z = +zone.getAttribute('x');
        return { ring, dots: [[at(10, 'cx'), at(10, 'cy')], [at(15, 'cx'), at(15, 'cy')]], zone: [z, z + +zone.getAttribute('width')], span: [at(9, 'cx'), at(12, 'cx')] };""",
    )
    for ring, dot in zip(got["ring"], got["dots"], strict=True):
        assert ring == pytest.approx(dot, abs=0.2)
    assert got["zone"] == pytest.approx(got["span"], abs=0.2)


def test_what_stands_outside_the_data_is_inside_the_frame(page):
    got = ask(
        page,
        "above",
        """const axis = [...el.querySelectorAll('.okc-axis')].pop().getBoundingClientRect(), box = el.querySelector('svg.okc-svg').getBoundingClientRect();
        const level = el.querySelector('.okc-note-level').getBoundingClientRect(), moment = el.querySelector('.okc-note-moment').getBoundingClientRect();
        return [level.top - box.top, moment.left <= axis.right + 1];""",
    )
    assert got[0] > 0 and got[1]


@pytest.mark.parametrize("name,way", [("bar", "left"), ("column", "top")])
def test_a_level_on_bars_stands_on_their_scale(page, name, way):
    """60 on a scale whose longest bar is 73."""
    got = ask(
        page,
        name,
        """const tall = [...el.querySelectorAll('.bar-fill')][3].getBoundingClientRect(), line = el.querySelector('.okc-bar-level').getBoundingClientRect();
        return arg === 'left' ? (line.left - tall.left) / tall.width : (tall.bottom - line.top) / tall.height;""",
        way,
    )
    assert got == pytest.approx(60 / 73, abs=0.015)


@pytest.mark.parametrize("name", ["bar", "column", "grouped"])
def test_the_span_a_note_names_is_shaded(page, name):
    ink = ask(
        page, name, "[...el.querySelectorAll('.okc-note-zone')].map(z => getComputedStyle(z).backgroundColor)"
    )
    assert len(ink) == 1 and ink[0] not in ("rgba(0, 0, 0, 0)", "transparent")


def test_no_point_name_is_struck_out_by_a_level(page):
    assert (
        ask(
            page,
            "struck",
            """const y = el.querySelector('.okc-note-level').getBoundingClientRect().top;
            return [...el.querySelectorAll('.okc-point-label:not(.okc-label-hidden), .okc-name-no')].filter(l => { const b = l.getBoundingClientRect(); return b.top < y && b.bottom > y; }).length;""",
        )
        == 0
    )


def test_a_note_with_no_place_is_left_out(page):
    assert not ask(
        page, "lost", "el.querySelector('.okc-notes, .okc-note, .okc-note-no') || /NaN/.test(el.innerHTML)"
    )
    assert not ask(page, "bare", "el.querySelector('.okc-notes, .okc-note-marks')")


def test_notes_hold_at_a_larger_text_size(browser, dist):
    with opened(browser, dist) as page:
        page.evaluate("() => { localStorage.setItem('oku-text-scale', '1.25'); }")
        page.reload()
        page.wait_for_function("() => window.__okuRendered && !window.__okuBusy()")
        for name in ("line", "bar", "column"):
            assert ask(page, name, OVERLAPS) == [], name


def test_notes_hold_on_a_sheet_of_paper(browser, dist):
    with opened(browser, dist) as page:
        page.emulate_media(media="print")
        page.set_viewport_size({"width": 720, "height": 1000})
        page.wait_for_function("() => !window.__okuBusy()")
        for name in ("line", "bar", "column"):
            assert ask(page, name, OVERLAPS) == [], name
        at = ask(
            page,
            "bar",
            """const tall = [...el.querySelectorAll('.bar-fill')][3].getBoundingClientRect();
            return (el.querySelector('.okc-bar-level').getBoundingClientRect().left - tall.left) / tall.width;""",
        )
        assert at == pytest.approx(60 / 73, abs=0.015)


@pytest.mark.parametrize("screen,paper", [(DESK, 300), (PHONE, 600)], ids=["narrower", "wider"])
def test_paper_of_another_width_keeps_a_note_on_its_row(browser, dist, screen, paper):
    """Printing lays the page out again with no script in between, so this
    measures in the same turn as it sets the width."""
    with opened(browser, dist, **screen) as page:
        page.emulate_media(media="print")
        off = ask(
            page,
            "bar",
            """const mid = (e) => { const b = e.getBoundingClientRect(); return b.top + b.height / 2; };
            const note = [...el.querySelectorAll('.okc-bar-note, .okc-bar-no')].find(n => ['2', 'Campaign day'].includes(n.textContent.replace('\\n', ' ')));
            el.style.width = arg + 'px';
            return Math.abs(mid(note) - mid(el.querySelectorAll('.bar-track')[3]));""",
            paper,
        )
        assert off < 2


def test_a_zoom_keeps_the_notes_with_their_points(browser, dist):
    with opened(browser, dist) as page:
        svg = page.locator("#line svg.okc-svg").first
        svg.scroll_into_view_if_needed()
        box = svg.bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.45, box["y"] + box["height"] * 0.4)
        for _ in range(4):
            page.mouse.wheel(0, -120)
        off = ask(
            page,
            "line",
            """const d = el.querySelector('.okc-dot[data-point-key="0-10"]'), r = el.querySelector('.okc-note-ring');
            return Math.hypot(d.getAttribute('cx') - r.getAttribute('cx'), d.getAttribute('cy') - r.getAttribute('cy'));""",
        )
        assert off < 0.3


def test_the_picture_carries_the_words(browser, dist):
    """The PNG of a phone's figure is taller than the drawing by its title
    and by the list its numbers point into."""
    with opened(browser, dist, **{**PHONE, "accept_downloads": True}) as page:
        heights = {}
        for name in ("line", "bare"):
            with page.expect_download() as got:
                ask(page, name, "el.querySelectorAll('.okt-bar button')[2].click()")
            data = got.value.path().read_bytes()
            drawing = ask(page, name, "el.querySelector('svg.okc-svg').getBoundingClientRect().height")
            scale = page.evaluate("() => Math.max(devicePixelRatio, 2)")
            heights[name] = int.from_bytes(data[20:24], "big") / scale - drawing
        assert heights["line"] - heights["bare"] > 4 * 20


# ---- names on a crowded plot ----

NAMES = ["Ankara", "Izmir", "Bursa", "Adana", "Konya", "Antalya", "Gaziantep", "Mersin", "Kayseri", "Samsun", "Trabzon", "Denizli"]  # fmt: skip


def _crowd(kind="scatter", **more) -> dict:
    # A knot of eleven in one corner and one far off, which sets the scale.
    data = [{"x": i * 5 % 11, "y": i * 3 % 7, "label": n} for i, n in enumerate(NAMES)]
    data[-1] |= {"x": 45, "y": 30}
    return {"type": kind, "title": "T", "series": [{"label": "city", "data": data}], **more}


@pytest.fixture(scope="module")
def names(tmp_path_factory):
    charts = {"plain": _crowd(), "noted": _crowd(annotate=[{"y": 55, "text": "Pass mark"}])}
    return build(tmp_path_factory.mktemp("names"), charts)


@pytest.mark.parametrize("name", ["plain", "noted"])
def test_a_name_with_no_room_is_a_number_with_a_key(browser, names, name):
    with opened(browser, names, **PHONE) as page:
        got = ask(
            page,
            name,
            """const no = [...el.querySelectorAll('.okc-name-no')].map(g => [+g.textContent, g.dataset.pointKey]);
            const key = [...el.querySelectorAll('.okc-notes li')].map(l => l.lastChild.textContent);
            const shown = [...el.querySelectorAll('.okc-point-label:not(.okc-label-hidden)')].map(l => (l.querySelector('title') || l).textContent);
            const boxes = [...el.querySelectorAll('.okc-name-no, .okc-dot, .okc-point-label:not(.okc-label-hidden), .okc-note-no')].map(e => e.getBoundingClientRect());
            let hits = 0;
            el.querySelectorAll('.okc-name-no').forEach(g => { const a = g.getBoundingClientRect(); boxes.forEach(b => {
              if (a.left !== b.left && a.left < b.right - 1.5 && b.left < a.right - 1.5 && a.top < b.bottom - 1.5 && b.top < a.bottom - 1.5) hits++; }); });
            return { no, key, shown, hits };""",
        )
        start = 1 if name == "noted" else 0
        assert got["no"], "every name found room; the case shows nothing"
        assert got["hits"] == 0
        assert [n for n, _ in got["no"]] == list(range(start + 1, start + 1 + len(got["no"])))
        for number, key in got["no"]:
            assert got["key"][number - 1] == NAMES[int(key.split("-")[1])]
        assert not set(got["shown"]) & set(got["key"][start:])


def test_a_wide_plot_numbers_no_name(browser, names):
    with opened(browser, names) as page:
        assert not ask(page, "plain", "el.querySelector('.okc-name-no, .okc-notes')")
