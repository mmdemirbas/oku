"""An `oku-table` cell written as a JSON number is the same cell as its string.

Measured: an author pasting a 40-row dataset wrote `["Aldmoor", "North",
412, 8.1]` and got one schema error per row, then a round of edits for a
spelling the reader never sees. The lift turns plain numbers into their
text; booleans and nulls are left for the schema to refuse, because in a
cell they are likelier a mistake than a value.
"""

from __future__ import annotations

from pathlib import Path

from oku import cli


def _issues(tmp_path: Path, fence_body: str) -> list[dict]:
    (tmp_path / "p.md").write_text(
        f"---\ntitle: T\nsummary: S\n---\n\n## Data\n\n```oku-table\n{fence_body}\n```\n", encoding="utf-8"
    )
    cli._PAGE_SOURCE_OF.clear()
    cli._PAGE_BLOCK_LINES.clear()
    return cli.check_pages(cli.find_json_pages(tmp_path), tmp_path)


def test_number_cells_pass_and_draw_as_their_text(tmp_path) -> None:
    body = '{"headers":["City","Pop (k)","Temp"],"rows":[["Aldmoor",412,8.1],["Brennick",95,-6.4]]}'
    assert [i for i in _issues(tmp_path, body) if i["severity"] == "error"] == []
    block = cli._lift_fence_block("oku-table", body)
    assert block["rows"] == [["Aldmoor", "412", "8.1"], ["Brennick", "95", "-6.4"]]


def test_grouped_rows_and_headers_take_numbers_too(tmp_path) -> None:
    block = cli._lift_fence_block(
        "oku-table", '{"headers":["Year",2026],"groups":[{"t":"g","rows":[["a",1]]}]}'
    )
    assert block["headers"] == ["Year", "2026"]
    assert block["groups"][0]["rows"] == [["a", "1"]]


def test_a_boolean_cell_is_still_refused(tmp_path) -> None:
    errors = [i for i in _issues(tmp_path, '{"headers":["A"],"rows":[[true]]}') if i["severity"] == "error"]
    assert errors and errors[0]["code"] == "schema"
