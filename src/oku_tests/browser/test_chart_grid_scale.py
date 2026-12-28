"""Panels of a chart grid are drawn on one scale.

`docs/charts.md` said so from the start and each panel was scaled alone:
on weekly counts, a series going from 93 to 135 filled its panel exactly
as one going from 200 to 470 did, so the quiet service looked like the one
in trouble. The comparison across panels is what the form is for.

Asked of the drawing: a chart whose data covers half of another's draws
half its height, for every type with a value axis, read off
`examples.json` so a type added tomorrow is asked the same question.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet

pytestmark = pytest.mark.browser


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n"


EXAMPLES = json.loads(
    (Path(__file__).resolve().parents[3] / "kit" / "schema" / "examples.json").read_text(encoding="utf-8")
)["charts"]

# Types whose drawing has no value axis a second panel could share: a share
# of a whole, a rank, a network, or a dial whose ends the author writes.
NO_AXIS = {
    "arc", "arc-diagram", "bullet", "bump", "chord", "donut", "funnel", "gauge", "marimekko",
    "network", "pareto", "pie", "sankey", "sunburst", "treemap", "waffle",
}  # fmt: skip
# Asked below by name: what they share is a shade, or an axis per variable.
SHADED = {"calendar-heatmap", "geo", "heatmap", "hexbin", "tile-map"}

LOW, HIGH = [93, 97, 104, 118, 127, 135], [200, 220, 260, 470, 300, 230]


def _line(values: list[int]) -> dict:
    return {"series": [{"data": [{"x": i, "y": v} for i, v in enumerate(values)]}]}


def _bars(values: list[int], **more) -> dict:
    return {"rows": [{"label": f"w{i}", "value": v} for i, v in enumerate(values)], **more}


def _grid(kind: str, panels: list[dict], **more) -> dict:
    return {"cols": 2, "child_type": kind, "panels": panels, **more}


def _times(value, k: float):
    """The payload with its numbers `k` times as large, names left alone."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value * k
    if isinstance(value, list):
        return [_times(v, k) for v in value]
    if isinstance(value, dict):
        return {key: v if key in ("year", "bands", "radius") else _times(v, k) for key, v in value.items()}
    return value


SWEPT = sorted(set(EXAMPLES) - NO_AXIS - SHADED)


def _open(example: dict) -> dict:
    """The example with no bounds of the author's own, which win."""
    out = {
        k: v for k, v in copy.deepcopy(example).items() if k not in ("type", "title", "min", "max", "domain")
    }
    for axis in out.get("axes") or []:
        axis.pop("max", None)
    for variable in out.get("variables") or []:
        variable.pop("domain", None)
    return out


GRIDS = {
    "line": _grid("line", [_line(LOW), _line(HIGH)]),
    "separate": _grid("line", [_line(LOW), _line(HIGH)], scales="separate"),
    "spark": _grid("sparkline", [{"values": LOW}, {"values": HIGH}]),
    "bar": _grid("bar", [_bars([50]), _bars([100])]),
    "bar-own": _grid("bar", [_bars([50]), _bars([100], max=400), _bars([80])]),
    "lollipop-own": _grid("lollipop", [_bars([50]), _bars([900], max=1000), _bars([100])]),
    "mixed": _grid("line", [_line(LOW), {"type": "bar", **_bars([5000])}, _line(HIGH)]),
    "named": _grid("line", [{**_line(LOW), "y_label": "count"}, _line(HIGH)]),
    "heat": _grid("heatmap", [{"cells": [[1, 5]]}, {"cells": [[5, 9]]}]),
    **{
        f"{how}-{kind}": _grid(kind, [_open(EXAMPLES[kind]), _times(_open(EXAMPLES[kind]), 4)], scales=how)
        for kind in sorted(SWEPT + list(SHADED))
        for how in ("shared", "separate")
    },
}
BODY = "\n".join(
    f"## {name} {{#{name}}}\n\nWords.\n\n" + _fence("oku-chart-grid", grid) for name, grid in GRIDS.items()
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("grid-scale")
    (root / "p.md").write_text("---\ntitle: T\nlazy_figures: false\n---\n\n" + BODY, encoding="utf-8")
    cwd = os.getcwd()
    os.chdir(root)
    try:
        assert cli.cmd_init(argparse.Namespace()) in (0, None)
        assert cli.cmd_build(argparse.Namespace(clean=False, allow_errors=False)) == 0
    finally:
        os.chdir(cwd)
    return root / "dist"


@pytest.fixture(scope="module", params=[1280, 390])
def page(request, browser, dist):
    context = browser.new_context(viewport={"width": request.param, "height": 900})
    page = context.new_page()
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    yield page
    context.close()


def _panels(page, name: str, js: str) -> list:
    return page.evaluate(
        """([name, js]) => {
          const cells = document.getElementById(name).querySelectorAll('.okt-chart-grid-cell');
          const read = new Function('cell', 'return ' + js);
          return [...cells].map(read);
        }""",
        [name, js],
    )


TICKS = "[...cell.querySelectorAll('.okc-tick')].map((t) => t.textContent)"


@pytest.mark.parametrize("name,mark", [("line", ".okc-line"), ("spark", ".okc-sparkline-line")])
def test_a_small_rise_is_drawn_small_beside_a_large_one(page, name, mark):
    low, high = _panels(page, name, f"cell.querySelector('{mark}').getBBox().height")
    want = (max(LOW) - min(LOW)) / (max(HIGH) - min(HIGH))
    assert abs(low / high - want) < 0.02, (low, high, want)


def test_the_panels_print_one_axis(page):
    low, high = _panels(page, "line", TICKS)
    assert low == high
    assert len(low) > 4


def test_separate_scales_are_there_for_the_asking(page):
    low, high = _panels(page, "separate", "cell.querySelector('.okc-line').getBBox().height")
    assert low > high * 0.6, (low, high)
    ticks = _panels(page, "separate", TICKS)
    assert ticks[0] != ticks[1]


BAR = "cell.querySelector('.bar-fill').style.width"
BAR_PX = "cell.querySelector('.bar-fill').getBoundingClientRect().width"


def test_bars_are_measured_against_the_longest_in_the_grid(page):
    assert _panels(page, "bar", BAR) == ["50%", "100%"]
    half, whole = _panels(page, "bar", BAR_PX)
    # The number beside a bar takes the same room in both, so the px agree.
    assert abs(half / whole - 0.5) < 0.01, (half, whole)


def test_a_panels_own_maximum_stands_and_stretches_no_other(page):
    assert _panels(page, "bar-own", BAR) == ["62.5%", "25%", "100%"]
    ends = _panels(page, "lollipop-own", TICKS)
    assert ends[0] == ends[2] != ends[1]
    assert "1k" not in ends[0] and "1000" not in ends[0], ends


def test_a_sparkline_stays_in_its_panel(page):
    """Two to a row on a phone, the line was laid out wider than its card:
    its number broke over two lines and the page scrolled sideways."""
    for over, lines in _panels(
        page,
        "spark",
        """[cell.querySelector('.okc-sparkline-row').getBoundingClientRect().right - cell.getBoundingClientRect().right,
            cell.querySelector('.okc-sparkline-end-label').getClientRects()[0].height]""",
    ):
        assert over <= 0 and lines < 30, (over, lines)
    assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0


def test_only_panels_of_one_type_share(page):
    first, _bar, last = _panels(page, "mixed", TICKS)
    alone = _panels(page, "line", TICKS)[0]
    assert first == last == alone


def test_a_name_on_one_axis_takes_its_line_in_every_panel(page):
    low, high = _panels(page, "named", "cell.querySelector('.okc-cartesian-cursor').getAttribute('y1')")
    assert low == high
    assert _panels(page, "named", TICKS)[0] == _panels(page, "named", TICKS)[1]


def test_a_shade_means_the_same_number_in_every_panel(page):
    fills = _panels(
        page, "heat", "[...cell.querySelectorAll('.okc-heatmap-cell')].map((r) => r.getAttribute('fill'))"
    )
    assert fills[0][1] == fills[1][0], fills  # both are 5
    assert fills[0][0] != fills[1][0], fills


DRAWN = """[...cell.querySelectorAll('.okc-svg path, .okc-svg rect, .okc-svg circle, .okc-svg polygon, .okc-svg line')]
  .filter((e) => !e.closest('defs')).map((e) => ['d', 'points', 'x', 'y', 'width', 'height', 'cx', 'cy', 'r', 'x1', 'x2',
    'y1', 'y2', 'fill'].map((a) => e.getAttribute(a)).join())
  .concat([...cell.querySelectorAll('.bar-fill')].map((b) => b.style.width))"""


@pytest.mark.parametrize("kind", sorted(SWEPT + list(SHADED)))
def test_every_type_with_a_scale_takes_the_grids(page, kind):
    """The second panel's numbers are four times the first's, so the first is
    drawn smaller, or paler, on a scale they share than on one of its own.
    The largest numbers set the scale either way: that panel may not move."""
    shared, _ = _panels(page, f"shared-{kind}", DRAWN)
    own, _ = _panels(page, f"separate-{kind}", DRAWN)
    assert len(shared) > 1 and len(own) > 1, kind
    assert shared != own, f"{kind}: the panel ignores its neighbour"


def test_the_scale_word_is_checked():
    page = {"k": "page", "t": "T", "b": [{"k": "chart-grid", **_grid("line", [_line(LOW)], scales="free")}]}
    schema = json.loads((cli.KIT_DIR / "schema" / "page.schema.json").read_text(encoding="utf-8"))
    import jsonschema

    found = [e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(page)]
    assert found
    page["b"][0]["scales"] = "separate"
    assert not list(jsonschema.Draft202012Validator(schema).iter_errors(page))
