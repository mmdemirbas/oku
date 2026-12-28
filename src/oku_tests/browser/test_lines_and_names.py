"""No line of the kit's own runs through a number: a level or a moment stops
at a bar's value."""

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


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return build(tmp_path_factory.mktemp("lines"), _bars())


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
