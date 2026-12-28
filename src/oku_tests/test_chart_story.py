"""What an author can say about a chart beside its data, as the tool sees it.

Dates as `x`, `y_scale`, `forecast_from`, `highlight`, `annotate`,
`subtitle` and `source` are each read in two places: chrome.js draws them
and cli.py checks them. The tables and the rules the two share are held
against each other here; what is drawn is held in the browser suite.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
from pathlib import Path

import pytest

from oku import cli, pack

KIT = Path(__file__).resolve().parents[2] / "kit"
CHROME = (KIT / "chrome.js").read_text(encoding="utf-8")
RENDERER = (KIT / "renderer.js").read_text(encoding="utf-8")
CHART = cli._load_schema()["$defs"]["chart"]["properties"]


def _codes(payload: dict, tmp_path: Path, tag: str = "chart") -> dict[str, str]:
    """code -> severity of every finding on a page holding this one chart."""
    (tmp_path / "p.md").write_text(
        f"---\ntitle: P\n---\n\n## S\n\nWords.\n\n```oku-{tag}\n{json.dumps(payload)}\n```\n",
        encoding="utf-8",
    )
    return {i["code"]: i["severity"] for i in cli.check_pages(cli.find_json_pages(tmp_path), root=tmp_path)}


def _line(xs, ys=None, **more) -> dict:
    ys = ys or range(1, len(xs) + 1)
    data = [{"x": x, "y": y} for x, y in zip(xs, ys, strict=True)]
    return {"type": "line", "title": "T", "series": [{"label": "a", "data": data}], **more}


MONTHS = ["2025-01", "2025-02", "2025-03", "2025-04"]


# ---- the two readers agree ----


def test_a_date_is_the_same_pattern_on_both_sides():
    js = re.search(r"var OKU_DATE_RE = /(.+)/;", CHROME).group(1)
    assert js == cli._CHART_DATE_RE.pattern


@pytest.mark.parametrize(
    "text, iso",
    [
        ("2025-09", "2025-09-01T00:00"),
        ("2024-02-29", "2024-02-29T00:00"),
        ("2025-09-03T14:30", "2025-09-03T14:30"),
        ("2025-09-03 14:30:00Z", "2025-09-03T14:30"),
        ("2025-09-03T14:30+03:00", "2025-09-03T11:30"),
        ("2025-09-03T22:30-0500", "2025-09-04T03:30"),
    ],
)
def test_a_date_is_read_in_utc(text, iso):
    want = (datetime.datetime.fromisoformat(iso) - datetime.datetime(1970, 1, 1)).total_seconds() * 1000
    assert cli._chart_date(text) == want


@pytest.mark.parametrize("text", ["2025", "2025-13", "2025-02-30", "v2025-01", "2025-01-01T25:00", "Q1", ""])
def test_what_is_no_date(text):
    assert cli._chart_date(text) is None


def test_the_highlight_table_is_the_runtimes():
    body = re.search(r"var OKU_ITEM_FIELDS = \{(.+?)\};", CHROME, re.S).group(1)
    js = {k.strip("'"): v for k, v in re.findall(r"('?[\w-]+'?):\s*'(\w+)'", body)}
    assert js == cli._HIGHLIGHT_FIELDS


def test_every_story_field_the_renderer_hands_on_is_in_the_schema():
    fields = re.findall(r"'(\w+)'", re.search(r"const STORY_FIELDS = \[(.+?)\]", RENDERER).group(1))
    assert fields and set(fields) <= set(CHART)
    assert all(CHART[f].get("description") for f in [*fields, "subtitle", "source", "y_scale"])


def test_every_type_a_field_is_said_to_work_on_is_a_type():
    known = set(cli._known_chart_types())
    assert {t for types in cli._STORY_TYPES.values() for t in types} | set(cli._HIGHLIGHT_FIELDS) <= known


# ---- what the check says ----


def test_a_clean_chart_with_everything_on_it_is_clean(tmp_path):
    payload = _line(
        MONTHS,
        subtitle="Per month",
        source="[Log](https://example.org)",
        highlight="a",
        y_scale="log",
        forecast_from="2025-03",
        annotate=[
            {"x": "2025-02", "y": 2, "text": "point"},
            {"y": 3, "text": "level"},
            {"x": ["2025-01", "2025-02"], "text": "period"},
            {"y": [1, 2], "text": "band"},
            {"x": "2025-03", "text": "moment"},
        ],
    )
    assert not [c for c in _codes(payload, tmp_path) if c.startswith(("chart", "schema"))]


@pytest.mark.parametrize(
    "payload, code, severity",
    [
        (_line(["2025-01", "2025-02-31"]), "chart-date-invalid", "error"),
        (_line(["2025-01", 7]), "chart-date-invalid", "error"),
        (_line(["Q1", "Q2"]), "chart-date-invalid", "error"),
        (_line([1, 2, 3], [5, 0, 9], y_scale="log"), "chart-log-nonpositive", "error"),
        (_line(MONTHS, forecast_from="soon"), "chart-forecast-invalid", "error"),
        (_line(MONTHS, forecast_from="2025-04"), "chart-forecast-invalid", "error"),
        (_line([1, 2, 3], forecast_from="2025-04"), "chart-forecast-invalid", "error"),
        (_line(MONTHS, highlight=["b"]), "chart-highlight-unknown", "error"),
        (_line(MONTHS, annotate=[{"x": 4, "text": "n"}]), "chart-note-unplaced", "error"),
        (_line(MONTHS, annotate=[{"text": "n"}]), "chart-note-unplaced", "error"),
        (
            {"type": "bar", "rows": [{"label": "May", "value": 1}], "annotate": [{"x": "Mai", "text": "n"}]},
            "chart-note-unplaced",
            "error",
        ),
        (
            {"type": "bar", "rows": [{"label": "May", "value": 1}], "y_scale": "log"},
            "chart-field-unused",
            "warning",
        ),
        ({"type": "heatmap", "cells": [[1, 2]], "highlight": "x"}, "chart-field-unused", "warning"),
        (
            {"type": "donut", "slices": [{"label": "a", "value": 1}, {"label": "b", "value": 2}]}
            | {"annotate": [{"y": 1, "text": "n"}]},
            "chart-field-unused",
            "warning",
        ),
    ],
)
def test_a_wrong_value_is_named(payload, code, severity, tmp_path):
    assert _codes(payload, tmp_path).get(code) == severity


def test_a_range_needs_both_ends_in_order(tmp_path):
    one = _line(MONTHS)
    one["series"][0]["data"][3]["lo"] = 1
    assert "chart-forecast-invalid" in _codes(one, tmp_path)
    one["series"][0]["data"][3]["hi"] = 0
    assert "chart-inverted-range" in _codes(one, tmp_path)


def test_a_panel_of_a_grid_is_checked_too(tmp_path):
    grid = {"child_type": "line", "panels": [{"label": "p", **_line(MONTHS)}, {**_line(["x", "y"])}]}
    assert _codes(grid, tmp_path, "chart-grid").get("chart-date-invalid") == "error"


def test_iso_looking_labels_of_bars_are_names(tmp_path):
    rows = [{"label": m, "value": i} for i, m in enumerate([*MONTHS, "total"], 1)]
    assert not [c for c in _codes({"type": "bar", "rows": rows}, tmp_path) if c.startswith("chart")]


def test_records_may_stand_without_a_series(tmp_path):
    records = [{"x": m, "y": i} for i, m in enumerate(MONTHS)]
    codes = _codes({"type": "line", "data": records}, tmp_path)
    assert not {"schema", "chart-cartesian-missing-series", "chart-date-invalid"} & set(codes)


# ---- the words reach search ----


def test_the_words_round_a_figure_are_searchable():
    block = {
        "k": "chart",
        **_line([1, 2], subtitle="per month", source="The [harbour](https://e.org) log"),
        "annotate": [{"x": 1, "text": "storm"}],
    }
    page = {"m": {"title": "P"}, "b": [block]}
    words = " ".join(line for sec in pack.page_search_sections(page) for line in sec.lines)
    assert "per month" in words and "harbour" in words and "storm" in words
    assert "storm" in cli.extract_page_text(page) and "per month" in cli.extract_page_text(page)


def test_a_link_in_a_source_is_checked_like_any_other(tmp_path):
    assert "unresolved-link" in _codes(_line([1, 2], source="[log](nowhere.md)"), tmp_path)


def test_oku_spec_prints_the_fields(capsys):
    assert cli.cmd_spec(argparse.Namespace(name="chart-fields", json=False)) == 0
    out = capsys.readouterr().out
    assert all(
        f"{f}: " in out for f in ("subtitle", "source", "highlight", "annotate", "y_scale", "forecast_from")
    )
