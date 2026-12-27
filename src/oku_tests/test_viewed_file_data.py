"""A table or chart in a viewed file reads its `src` rows from the page.

A page's own `{"src": "data/x.csv"}` gets its rows as the page is made.
A markdown file the page carries is rendered in the browser from its
text, where nothing can read a file, so the build carries the rows for
it in `m._file_data`, resolved from THAT file's place and keyed by the
data file's project-relative path and the block's variant. A file that
cannot be carried keeps only its issue code — the message names paths
on the machine that built the page. browser/test_viewed_file_data.py
opens the file in the viewer in all three delivery modes.
"""

from __future__ import annotations

import json
from pathlib import Path

from oku import cli

NOTE = """# Note

```oku-table
{"src":"data/orders.csv"}
```

```oku-chart
{"type":"bar","src":"data/orders.csv"}
```

```oku-table
{"src":"data/gone.csv"}
```
"""


def make_project(tmp: Path) -> Path:
    root = tmp / "proj"
    (root / ".git").mkdir(parents=True)
    docs = root / "docs"
    docs.mkdir()
    # Beside the docs tree, not in it: the note is a file the page
    # carries, not a page the build makes (its missing file would be an
    # error there).
    (root / "notes" / "data").mkdir(parents=True)
    (docs / "kit.json").write_text('{"name": "t"}', encoding="utf-8")
    (root / "notes" / "note.md").write_text(NOTE, encoding="utf-8")
    (root / "notes" / "data" / "orders.csv").write_text("label,value\nnorth,3\nsouth,5\n", encoding="utf-8")
    (docs / "index.md").write_text(
        "---\ntitle: Index\nsummary: s\n---\n\nThe [note](#f/../notes/note.md) holds the rows.\n",
        encoding="utf-8",
    )
    (docs / "index.html").write_text(cli._stub_for("index"), encoding="utf-8")
    return root


def _page(root: Path) -> dict:
    src = root / "docs" / "index.md"
    return cli.page_from_markdown(src, src.read_text(encoding="utf-8"))


def test_the_page_carries_the_rows_a_viewed_file_names(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    page = _page(root)
    data = page["m"]["_file_data"]
    assert data["notes/data/orders.csv"] == {
        "table": {"fill": {"rows": [["north", "3"], ["south", "5"]], "headers": ["label", "value"]}},
        "chart:rows": {"fill": {"rows": [{"label": "north", "value": 3}, {"label": "south", "value": 5}]}},
    }
    assert data["notes/data/gone.csv"] == {"table": {"error": "data-missing"}}
    assert str(tmp_path) not in json.dumps(data)


def test_a_file_outside_the_project_is_named_by_its_code_alone(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    (tmp_path / "secret.csv").write_text("a\n1\n", encoding="utf-8")
    (root / "notes" / "note.md").write_text(
        '```oku-table\n{"src":"../../secret.csv"}\n```\n', encoding="utf-8"
    )
    page = _page(root)
    assert page["m"]["_file_data"] == {"../secret.csv": {"table": {"error": "data-outside"}}}


def test_a_file_with_no_data_block_costs_nothing(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    (root / "notes" / "note.md").write_text("# Note\n\nJust prose.\n", encoding="utf-8")
    assert "_file_data" not in _page(root)["m"]


def test_one_table_naming_its_own_headers_leaves_the_next_one_the_files(tmp_path: Path) -> None:
    """Both take one fill, kept by the file and the kind. Computed for the
    first table, it had no headers when that one wrote its own, and the
    second was drawn without any."""
    root = make_project(tmp_path)
    (root / "notes" / "note.md").write_text(
        '```oku-table\n{"src":"data/orders.csv","headers":["Side","Count"]}\n```\n\n'
        '```oku-table\n{"src":"data/orders.csv"}\n```\n',
        encoding="utf-8",
    )
    fill = _page(root)["m"]["_file_data"]["notes/data/orders.csv"]["table"]["fill"]
    assert fill == {"rows": [["north", "3"], ["south", "5"]], "headers": ["label", "value"]}


def test_rows_past_the_budget_are_said_not_carried(tmp_path: Path, monkeypatch) -> None:
    root = make_project(tmp_path)
    monkeypatch.setattr(cli, "MAX_FILE_ASSET_BYTES", 80)
    data = _page(root)["m"]["_file_data"]["notes/data/orders.csv"]
    assert "fill" in data["table"] and data["chart:rows"] == {"error": "data-over-budget"}
