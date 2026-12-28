"""In the calm style, a figure brings its own sheet.

The style draws no section cards: prose sits on the field, and its own
description says a table, a chart, a diagram, a code block and a card are
each a white sheet. A chart had none, so its lines were drawn on the field
beside a table that stood on a sheet. Asked of every kind of figure.
"""

from __future__ import annotations

import json

import pytest

from ._trees import built
from ._wait import page_quiet

pytestmark = pytest.mark.browser


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n\n"


ROWS = [{"label": "a", "value": 3}, {"label": "b", "value": 5}]
LINE = {
    "type": "line",
    "title": "L",
    "series": [{"label": "s", "data": [{"x": 1, "y": 3}, {"x": 2, "y": 5}]}],
}
BODY = (
    "## A\n\nWords.\n\n"
    + _fence("oku-chart", {"type": "bar", "title": "B", "rows": ROWS})
    + _fence("oku-chart", LINE)
    + _fence("oku-chart-grid", {"title": "G", "panels": [LINE, LINE]})
    + "```mermaid\nflowchart LR\n  A --> B\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n```bash\nmake build\n```\n\n"
    + _fence("oku-compare-grid", {"cards": [{"t": "A", "b": "x"}, {"t": "B", "b": "y"}]})
)

KINDS = [".bar-chart", "oku-chart", "oku-diagram", ".okt-table-wrap", ".okt-pre-host", ".compare-card"]
SHEETS = """(kinds) => { const probe = document.createElement('i'); probe.style.color = 'var(--surface)';
  document.querySelector('main').append(probe); const white = getComputedStyle(probe).color; probe.remove();
  return kinds.map((k) => { const all = [...document.querySelectorAll('main ' + k)].map((e) => {
    const s = getComputedStyle(e);
    return { white: s.backgroundColor === white, edge: s.borderTopWidth, round: parseFloat(s.borderTopLeftRadius) }; });
    return [k, all]; }); }"""


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_every_figure_stands_on_a_sheet(browser, tmp_path_factory, theme):
    dist = built(tmp_path_factory.mktemp("t"), BODY, front="style: calm\n")
    page = browser.new_page(color_scheme=theme)
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    got = dict(page.evaluate(SHEETS, KINDS))
    page.close()
    assert len(got["oku-chart"]) == 3, "the chart and both panels"
    for kind, sheets in got.items():
        assert sheets, f"no {kind} on the page"
        for sheet in sheets:
            assert sheet["white"] and sheet["edge"] == "1px" and sheet["round"] >= 10, (kind, sheet)
