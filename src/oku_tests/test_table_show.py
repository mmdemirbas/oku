"""What `oku check` says about a table column the kit cannot draw, and
where a line cell's numbers go outside the page."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from oku import cli, pack


def _page(tmp_path: Path, body: str) -> list[dict]:
    (tmp_path / "p.md").write_text(f"---\ntitle: T\nsummary: S\n---\n\n## Data\n\n{body}\n", encoding="utf-8")
    cli._PAGE_SOURCE_OF.clear()
    cli._PAGE_BLOCK_LINES.clear()
    return cli.check_pages(cli.find_json_pages(tmp_path), tmp_path)


def _found(tmp_path: Path, table: dict, kind: str = "oku-table") -> list[tuple[str, str]]:
    issues = _page(tmp_path, f"```{kind}\n{json.dumps(table, ensure_ascii=False)}\n```")
    return [(i["code"], i["message"]) for i in issues if i["severity"] in ("error", "warning")]


BAR = {"label": "Sold", "show": "bar"}
LINE = {"label": "Weeks", "show": "line"}


def test_columns_the_kit_can_draw_pass(tmp_path) -> None:
    rows = [["a", "**12 kg**", [1, 2.5]], ["b", "—", ""], ["c", 7.5, [3]]]
    rows[2][1] = "7.5 kg"
    assert _found(tmp_path, {"headers": ["N", BAR, LINE], "rows": rows}) == []
    assert _found(tmp_path, {"headers": ["N", BAR, LINE], "groups": [{"t": "g", "rows": rows}]}) == []


@pytest.mark.parametrize(
    ("head", "cells", "says"),
    [
        (BAR, ["12", "many"], "'many'"),
        (BAR, ["12 kg", "3 g"], "different units"),
        (LINE, [[1, 2], "up"], "'up'"),
        ("Weeks", [[1, 2], [3, 4]], '"show": "line"'),
        (BAR, [[1, 2], "3"], '"show": "line"'),
    ],
)
def test_a_column_that_cannot_be_drawn_is_named(tmp_path, head, cells, says: str) -> None:
    table = {"headers": ["N", head], "rows": [["a", c] for c in cells]}
    ((code, message),) = _found(tmp_path, table)
    assert code == "table-show" and says in message
    # A table inside an example is a table.
    pair = {"code": {"k": "code", "src": "x", "lang": "text"}, "output": {"k": "table", **table}}
    assert [c for c, _ in _found(tmp_path, pair, "oku-example")] == ["table-show"]


@pytest.mark.parametrize("head", [{"label": "S", "show": "bars"}, {"label": "S", "align": "end"}])
def test_an_unknown_word_is_refused(tmp_path, head) -> None:
    assert "schema" in [c for c, _ in _found(tmp_path, {"headers": [head], "rows": [["1"]]})]


TABLE = "| a | b |\n|---|---|\n| 1 | 2 |"


@pytest.mark.parametrize(
    ("body", "ok"),
    [
        (f"<!-- oku-table: plain -->\n\n{TABLE}", True),
        (f"<!-- oku-table: plain -->\n{TABLE}", True),
        ("Write `<!-- oku-table: x -->` above it.", True),
        (f"<!-- oku-table: plane -->\n\n{TABLE}", False),
        (f"<!-- oku-table: plain -->\n\nText first.\n\n{TABLE}", False),
    ],
)
def test_a_marker_that_does_nothing_is_reported(tmp_path, body: str, ok: bool) -> None:
    assert ("table-marker" in [i["code"] for i in _page(tmp_path, body)]) is not ok


def test_a_line_cells_numbers_are_text_in_the_index_and_the_round_trip(tmp_path) -> None:
    body = '```oku-table\n{"headers":["N",{"label":"W","show":"line"}],"rows":[["a",[352,361.5]]]}\n```'
    md = f"---\ntitle: T\nsummary: S\n---\n\n## Data\n\n{body}\n"
    page = cli.md_to_v2_page(md)
    assert "352 361.5" in pack.page_plain_text(page)
    assert any("352 361.5" in line for s in pack.page_search_sections(page) for line in s.lines)
    assert cli.md_to_v2_page(cli.page_to_md(page))["b"] == page["b"]


def test_a_v1_page_keeps_its_line_cells() -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [{"kind": "table", "headers": ["N", LINE], "rows": [["a", [1, 2]]]}],
    }
    assert cli._v1_to_v2(page)["b"][0]["rows"] == [["a", [1, 2]]]


def test_a_grouped_table_and_its_chip_cells_are_searched(tmp_path) -> None:
    blk = {
        "k": "table",
        "headers": ["N"],
        "groups": [{"t": "Group", "rows": [[{"value": "shown", "values": ["x"]}]]}],
    }
    assert {"Group", "shown"} <= set(cli.extract_page_text({"b": [blk]}).split())
