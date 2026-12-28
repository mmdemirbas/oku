"""No line of the kit's own runs through a number or a name: a level or a
moment stops at a bar's value, and a leader goes round what is not its own."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from ._charts import DESK, PHONE, ask, build, opened

pytestmark = pytest.mark.browser

EXAMPLES = json.loads(
    (Path(__file__).resolve().parents[3] / "kit" / "schema" / "examples.json").read_text(encoding="utf-8")
)["charts"]
MONTHS = {
    "type": "bar",
    "title": "T",
    "rows": [{"label": m, "value": v} for m, v in zip("JFMAYU", [42, 55, 38, 71, 64, 50], strict=True)],
}
TOWNS = [(40.6, 65.6, "Ankara"), (33.5, 64.2, "Izmir"), (53, 64.9, "Bursa"), (61.9, 49.4, "Adana"), (40.9, 51.5, "Konya"), (29, 57.8, "Antalya"), (43.1, 65, "Gaziantep"), (47.1, 86.8, "Mersin"), (52.1, 40.9, "Kayseri"), (42.9, 52.5, "Eskisehir"), (32.8, 75.7, "Samsun"), (36.9, 36.6, "Trabzon"), (44.3, 56.5, "Denizli"), (23.6, 48.9, "Malatya"), (31.2, 59.7, "Erzurum"), (34, 60.9, "Van")]  # fmt: skip


def _bars() -> dict[str, dict]:
    """Every shipped chart of bars and the lab's months, both ways up, with
    a level at nine heights and a shaded category."""
    out = {}
    sources = {k: EXAMPLES[k] for k in ("bar", "grouped-bar", "stacked-bar")} | {"months": MONTHS}
    for name, payload in sources.items():
        if "rows" in payload:
            names, top = [r["label"] for r in payload["rows"]], max(r["value"] for r in payload["rows"])
        else:
            names, by = payload["categories"], [s["values"] for s in payload["series"]]
            stacked = payload["type"] == "stacked-bar"
            top = max(map(sum, zip(*by, strict=True))) if stacked else max(map(max, by))
        for way in ("horizontal", "vertical"):
            notes = [{"y": round(top * k / 10, 2), "text": f"L{k}"} for k in range(2, 11)]
            out[f"{name}-{way}"] = {
                **copy.deepcopy(payload),
                "orientation": way,
                "annotate": [*notes, {"x": [names[0], names[1]], "text": "Old"}],
            }
    return out


def _named() -> dict[str, dict]:
    """Every shipped chart whose points have names, and the lab's towns."""
    kinds = ("scatter", "bubble", "quadrant", "connected-scatter")
    data = [{"x": x, "y": y, "label": n} for x, y, n in TOWNS]
    towns = {"type": "scatter", "title": "T", "series": [{"label": "t", "data": data}]}
    return {k: EXAMPLES[k] for k in kinds} | {
        "towns": towns,
        "front": {**towns, "highlight": ["Bursa"]},
        "level": {
            **towns,
            "annotate": [{"y": 70, "text": "Pass"}, {"x": [55, 80], "y": [20, 45], "text": "Gap"}],
        },
    }


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return build(tmp_path_factory.mktemp("lines"), _bars() | _named())


@pytest.fixture(scope="module", params=["desk", "narrow", "phone"])
def page(request, browser, dist):
    sizes = {"desk": DESK, "narrow": {"viewport": {"width": 760, "height": 900}}, "phone": PHONE}
    with opened(browser, dist, **sizes[request.param]) as page:
        yield page


@pytest.mark.parametrize("name", list(_bars()))
def test_no_line_runs_through_a_bars_number(page, name):
    got = ask(
        page,
        name,
        """const up = el.matches('.bar-chart-vertical'), boxes = [];
        if (!el.matches('.bar-values-each')) el.querySelectorAll('.bar-value').forEach(v => { const r = document.createRange(); r.selectNodeContents(v); const b = r.getBoundingClientRect(); if (b.width) boxes.push([v.textContent, b]); });
        if (el.matches('.bar-values-each')) el.querySelectorAll('.bar-fill').forEach(f => {
          const b = f.getBoundingClientRect(), w = okuTextW(f.dataset.value, 'value') * 0.9, m = up ? (b.left + b.right) / 2 : b.right + 7 + w / 2, y = up ? b.top - 4 - 7 : (b.top + b.bottom) / 2;
          boxes.push([f.dataset.value, { left: m - w / 2, right: m + w / 2, top: y - 5, bottom: y + 5 }]);
        });
        const lines = [...el.querySelectorAll('.okc-bar-level')].map(l => l.getBoundingClientRect());
        return { boxes: boxes.length, lines: lines.length, over: boxes.filter(([, b]) => lines.some(l => l.left < b.right && l.right > b.left && l.top < b.bottom - 1 && l.bottom > b.top + 1)).map(([t]) => t) };""",
    )
    assert got["boxes"] and got["lines"] >= 9
    assert got["over"] == []


@pytest.mark.parametrize("name", ["bar-vertical", "grouped-bar-vertical", "stacked-bar-horizontal"])
def test_a_number_has_the_cards_colour_round_it(page, name):
    """Paper lays the bars out at another width with no script to place the
    line's gaps again, so the number itself holds a line off."""
    each = "grouped" in name
    halo = ask(
        page,
        name,
        """const s = getComputedStyle(el.querySelector(arg ? '.bar-fill' : '.bar-value'), arg ? '::after' : null);
        const card = document.createElement('i'); card.style.color = 'var(--surface)'; el.appendChild(card);
        const want = getComputedStyle(card).color; card.remove();
        return [parseFloat(s.webkitTextStrokeWidth), s.webkitTextStrokeColor === want, s.paintOrder.startsWith('stroke')];""",
        each,
    )
    assert halo[0] >= 4 and halo[1] and halo[2], halo


@pytest.mark.parametrize("name", list(_named()))
def test_a_leader_passes_no_other_name_and_no_other_dot(page, name):
    got = ask(
        page,
        name,
        """const out = [], key = (e) => e.dataset.pointKey;
        const box = (e) => { const b = e.getBBox(); return [b.x, b.y, b.x + b.width, b.y + b.height]; };
        const names = [...el.querySelectorAll('.okc-point-label:not(.okc-label-hidden), .okc-name-no')].filter(e => getComputedStyle(e).visibility !== 'hidden');
        const dots = [...el.querySelectorAll('.okc-dot, .okc-conn-dot')];
        const leads = [...el.querySelectorAll('.okc-label-leader')];
        leads.forEach(l => {
          const [x1, y1, x2, y2] = ['x1', 'y1', 'x2', 'y2'].map(a => +l.getAttribute(a));
          const own = names.find(n => key(n) === key(l)), dx = +own.dataset.dotX, dy = +own.dataset.dotY;
          [...names.filter(n => n !== own), ...dots.filter(d => { const b = box(d); return !(dx > b[0] && dx < b[2] && dy > b[1] && dy < b[3]); })].forEach(e => {
            const b = box(e);
            for (let k = 0; k <= 60; k++) { const x = x1 + (x2 - x1) * k / 60, y = y1 + (y2 - y1) * k / 60; if (x > b[0] && x < b[2] && y > b[1] && y < b[3]) { out.push(own.textContent + ' through ' + (e.textContent || 'a dot')); break; } }
          });
        });
        const ends = leads.map(l => ['x1', 'y1', 'x2', 'y2'].map(a => +l.getAttribute(a)));
        const side = (l, x, y) => (l[2] - l[0]) * (y - l[1]) - (l[3] - l[1]) * (x - l[0]);
        ends.forEach((a, i) => ends.slice(i + 1).forEach(b => { if (side(a, b[0], b[1]) * side(a, b[2], b[3]) < 0 && side(b, a[0], a[1]) * side(b, a[2], a[3]) < 0) out.push('two leaders cross'); }));
        names.forEach((n, i) => names.slice(i + 1).forEach(m => { const a = box(n), b = box(m); if (a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]) out.push(n.textContent + ' over ' + m.textContent); }));
        return { out, shown: names.length };""",
    )
    assert got["out"] == []
    # A phone reads nearly every town off the figure, by name or number; a
    # desk has no key, so there a name without room waits for its dot.
    assert got["shown"] >= (12 if name in ("towns", "front", "level") else 2), got
