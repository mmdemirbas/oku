"""A table or chart reads its rows from a file beside the page.

`{"src": "data/sales.csv"}` in an `oku-table` or `oku-chart` payload. A
300-row table as one JSON line in a fence costs tokens, is unreadable in
a diff and breaks on one stray quote; a CSV is none of those. The page
dict is given the rows as it is made, so every consumer — check, serve,
preview, both build trees — sees the same rows, and the delivered page
fetches nothing.

What goes wrong is a check finding, never a quietly empty figure: a
missing file, one outside the project, one that does not parse, one over
the cap, and a payload that writes the rows inline AND names a file.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from oku import cli


def _tree(tmp_path: Path, fences: str, files: dict[str, str]) -> Path:
    root = tmp_path / "proj"
    docs = root / "docs"
    (docs / "data").mkdir(parents=True)
    (root / ".git").mkdir()
    (docs / "kit.json").write_text('{"name":"probe"}', encoding="utf-8")
    for rel, text in files.items():
        target = docs / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    (docs / "p.md").write_text(
        f"---\ntitle: Data\nsummary: Rows from a file.\n---\n\n## One {{#one}}\n\nLead.\n\n{fences}\n",
        encoding="utf-8",
    )
    (docs / "p.html").write_text(cli._stub_for("Data"), encoding="utf-8")
    return docs


def _fence(kind: str, payload: dict) -> str:
    return f"```oku-{kind}\n{json.dumps(payload)}\n```\n"


def _blocks(docs: Path) -> list[dict]:
    page = cli._page_from_source_file(docs / "p.md")
    return [b for b in page["b"] if isinstance(b, dict)]


def _issues(docs: Path) -> list[dict]:
    pages = cli.find_json_pages(docs)
    return cli.check_pages(pages, docs)


def _codes(docs: Path) -> list[str]:
    return [i["code"] for i in _issues(docs)]


SALES = "region,quarter,amount\nNorth,2026-Q1,120\nSouth,2026-Q1,95\n"


def test_a_table_takes_its_headers_and_rows_from_a_csv(tmp_path: Path) -> None:
    docs = _tree(tmp_path, _fence("table", {"src": "data/sales.csv"}), {"data/sales.csv": SALES})
    (table,) = _blocks(docs)
    assert table["headers"] == ["region", "quarter", "amount"]
    # Cells stay strings, as typed: a table shows what the file says.
    assert table["rows"] == [["North", "2026-Q1", "120"], ["South", "2026-Q1", "95"]]
    assert _codes(docs) == []


def test_a_tsv_and_quoted_commas_read_as_the_format_says(tmp_path: Path) -> None:
    docs = _tree(
        tmp_path,
        _fence("table", {"src": "data/a.tsv"}) + "\n" + _fence("table", {"src": "data/b.csv"}),
        {"data/a.tsv": "name\tnote\nAda\tone, two\n", "data/b.csv": 'name,note\nBo,"three, four"\n'},
    )
    a, b = _blocks(docs)
    assert a["rows"] == [["Ada", "one, two"]]
    assert b["rows"] == [["Bo", "three, four"]]


def test_the_payloads_headers_win_over_the_files_header_row(tmp_path: Path) -> None:
    """Chip filters and status maps live on a header object, which a CSV
    cannot say, so a payload may give the headers and take only the rows."""
    headers = ["Region", {"label": "Quarter", "wrap": True}, "Amount"]
    docs = _tree(
        tmp_path, _fence("table", {"src": "data/sales.csv", "headers": headers}), {"data/sales.csv": SALES}
    )
    (table,) = _blocks(docs)
    assert table["headers"] == headers
    assert len(table["rows"]) == 2
    assert _codes(docs) == []


def test_a_bar_chart_gets_numbers_and_keeps_a_label_of_years_as_text(tmp_path: Path) -> None:
    """A column of numbers becomes numbers, except where the schema says
    the field is a string: a bar's `label` of years is still a label."""
    docs = _tree(
        tmp_path,
        _fence("chart", {"type": "bar", "src": "data/y.csv"}),
        {"data/y.csv": "label,value\n2024,10\n2025,12.5\n"},
    )
    (chart,) = _blocks(docs)
    assert chart["rows"] == [{"label": "2024", "value": 10}, {"label": "2025", "value": 12.5}]
    assert _codes(docs) == []


def test_a_grammar_chart_fills_data_and_src_field_names_another_field(tmp_path: Path) -> None:
    docs = _tree(
        tmp_path,
        _fence(
            "chart",
            {"type": "scatter", "marks": ["dots"], "encoding": {"x": "a", "y": "b"}, "src": "data/p.csv"},
        )
        + "\n"
        + _fence(
            "chart",
            {
                "type": "parallel-coordinates",
                "variables": [{"key": "a"}, {"key": "b"}],
                "src": "data/p.json",
                "src_field": "records",
            },
        ),
        {"data/p.csv": "a,b\n1,2\n3,4\n", "data/p.json": '[{"a":1,"b":2},{"a":3,"b":4}]'},
    )
    grammar, parcoords = _blocks(docs)
    assert grammar["data"] == [{"a": 1, "b": 2}, {"a": 3, "b": 4}]
    assert parcoords["records"] == [{"a": 1, "b": 2}, {"a": 3, "b": 4}]


def test_a_missing_file_is_one_error_and_not_four(tmp_path: Path) -> None:
    """The empty block would also fail the schema, the bar-shape rule
    and chart-no-data; each restates the one finding that matters."""
    docs = _tree(tmp_path, _fence("chart", {"type": "bar", "src": "data/none.csv"}), {})
    issues = _issues(docs)
    assert [i["code"] for i in issues] == ["data-missing"], issues
    assert issues[0]["severity"] == "error"
    assert issues[0]["line"] == 10, issues[0]


def test_a_file_outside_the_project_is_refused_and_not_inlined(tmp_path: Path) -> None:
    docs = _tree(tmp_path, _fence("table", {"src": "../../secret.csv"}), {})
    (tmp_path / "secret.csv").write_text("a\nprivate\n", encoding="utf-8")
    (table,) = _blocks(docs)
    assert "rows" not in table, "an outside file's contents were inlined into the page"
    assert _codes(docs) == ["data-outside"]


@pytest.mark.parametrize(
    ("name", "text", "said"),
    [
        ("data/x.xlsx", "binary", "not a .csv, .tsv or .json"),
        ("data/x.json", "{broken", "not JSON"),
        ("data/x.csv", "", "empty"),
    ],
)
def test_a_file_that_does_not_read_says_why(tmp_path: Path, name: str, text: str, said: str) -> None:
    docs = _tree(tmp_path, _fence("table", {"src": name}), {name: text})
    issues = _issues(docs)
    assert [i["code"] for i in issues] == ["data-unreadable"], issues
    assert said in issues[0]["message"]


def test_a_file_over_the_cap_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "MAX_INLINE_ASSET_BYTES", 20)
    docs = _tree(tmp_path, _fence("table", {"src": "data/sales.csv"}), {"data/sales.csv": SALES})
    assert "rows" not in _blocks(docs)[0]
    assert _codes(docs) == ["data-over-cap"]


def test_ragged_rows_and_a_header_count_that_disagrees_are_warnings(tmp_path: Path) -> None:
    docs = _tree(
        tmp_path,
        _fence("table", {"src": "data/r.csv", "headers": ["One", "Two"]}),
        {"data/r.csv": "a,b,c\n1,2,3\n4,5\n"},
    )
    issues = _issues(docs)
    assert [i["code"] for i in issues] == ["data-shape", "data-shape"], issues
    assert {i["severity"] for i in issues} == {"warning"}
    (table,) = _blocks(docs)
    assert table["rows"] == [["1", "2"], ["4", "5"]]


def test_rows_written_inline_and_named_in_a_file_is_an_error(tmp_path: Path) -> None:
    docs = _tree(
        tmp_path,
        _fence("table", {"src": "data/sales.csv", "headers": ["a"], "rows": [["inline"]]}),
        {"data/sales.csv": SALES},
    )
    (table,) = _blocks(docs)
    assert table["rows"] == [["inline"]], "the authored rows were overwritten"
    assert "data-twice" in _codes(docs)


def test_both_build_trees_carry_the_rows(tmp_path: Path) -> None:
    docs = _tree(tmp_path, _fence("table", {"src": "data/sales.csv"}), {"data/sales.csv": SALES})
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    standalone = (docs / "dist" / "standalone" / "p.html").read_text(encoding="utf-8")
    assert "South" in standalone and "2026-Q1" in standalone
    site_json = docs / "dist" / "site" / "p.json"
    assert "South" in site_json.read_text(encoding="utf-8")


def test_the_schema_documents_src_on_both_primitives() -> None:
    defs = cli._load_schema()["$defs"]
    assert "src" in defs["table"]["properties"]
    assert {"src", "src_field"} <= set(defs["chart"]["properties"])


def test_oku_spec_data_prints_both_forms(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.cmd_spec(argparse.Namespace(name="data", json=False)) == 0
    out = capsys.readouterr().out
    assert '```oku-table\n{"src":' in out
    assert '```oku-chart\n{"type":"bar","src":' in out
    assert "src_field" in out


# ---- a value JSON has no spelling for ----------------------------------
# Python's json reads `NaN`, `Infinity` and 1e999 and writes them back out;
# a browser's JSON.parse refuses all three, so ONE such value anywhere left
# the whole page blank past a clean check.


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("d.csv", "label,value\nA,1e999\nB,2\n"),
        ("d.json", '[{"label":"A","value":NaN},{"label":"B","value":2}]'),
        ("d.json", '[{"label":"A","value":-Infinity},{"label":"B","value":2}]'),
        ("d.json", '[{"label":"A","value":1e999},{"label":"B","value":2}]'),
    ],
)
def test_a_number_a_browser_cannot_read_never_reaches_the_page(tmp_path: Path, name: str, text: str) -> None:
    docs = _tree(tmp_path, _fence("chart", {"type": "bar", "src": name}), {name: text})
    page = cli._page_from_source_file(docs / "p.md")
    json.dumps(page, allow_nan=False)  # raises on NaN / Infinity
    assert [i for i in _issues(docs) if i["severity"] == "error"], "the check said nothing"


@pytest.mark.parametrize("value", ["NaN", "Infinity", "1e999"])
def test_nor_one_written_in_the_fence_itself(tmp_path: Path, value: str) -> None:
    fence = '```oku-chart\n{"type":"bar","rows":[{"label":"a","value":%s}]}\n```\n' % value
    docs = _tree(tmp_path, fence, {})
    json.dumps(cli._page_from_source_file(docs / "p.md"), allow_nan=False)
    said = [i["message"] for i in _issues(docs) if i["code"] == "fence-not-lifted"]
    assert said and value in said[0]


# ---- the shapes a real file has ----------------------------------------


def test_a_semicolon_csv_is_read_as_its_columns(tmp_path: Path) -> None:
    """What a spreadsheet saves as CSV where the comma is the decimal mark."""
    text = "\ufeffAy;Tutar\r\nOcak;1.234,50\r\nŞubat;2,5\r\n"
    docs = _tree(tmp_path, _fence("table", {"src": "d.csv"}), {"d.csv": text})
    table = _blocks(docs)[0]
    assert table["headers"] == ["Ay", "Tutar"]
    assert table["rows"] == [["Ocak", "1.234,50"], ["Şubat", "2,5"]]
    assert "data-shape" not in _codes(docs)


def test_a_semicolon_inside_a_comma_header_changes_nothing(tmp_path: Path) -> None:
    docs = _tree(tmp_path, _fence("table", {"src": "d.csv"}), {"d.csv": 'a,"b; c"\n1,2;3\n'})
    table = _blocks(docs)[0]
    assert (table["headers"], table["rows"]) == (["a", "b; c"], [["1", "2;3"]])


def test_json_objects_give_every_key_a_column_and_null_an_empty_cell(tmp_path: Path) -> None:
    text = '[{"a":null,"b":true,"c":{"x":1}},{"a":1.5,"b":false,"d":"late"}]'
    docs = _tree(tmp_path, _fence("table", {"src": "d.json"}), {"d.json": text})
    table = _blocks(docs)[0]
    assert table["headers"] == ["a", "b", "c", "d"]
    assert table["rows"] == [["", "true", '{"x": 1}', ""], ["1.5", "false", "", "late"]]


def test_a_ragged_row_is_named_by_its_line_in_the_file(tmp_path: Path) -> None:
    """Blank lines and quoted line breaks are lines of the file too."""
    text = 'a,b\n"x\ny",1\n\nshort\n'
    docs = _tree(tmp_path, _fence("table", {"src": "d.csv"}), {"d.csv": text})
    said = [i["message"] for i in _issues(docs) if i["code"] == "data-shape"]
    assert said and "line 5" in said[0]


# ---- every place a page is read ----------------------------------------


def _json_page(tmp_path: Path) -> Path:
    docs = _tree(tmp_path, "", {"d.csv": "Ay,Tutar\nOcak,12\n"})
    page = {"k": "page", "t": "J", "m": {"summary": "s"}, "b": ["## H\n\nx", {"k": "table", "src": "d.csv"}]}
    (docs / "j.json").write_text(json.dumps(page), encoding="utf-8")
    return docs


def test_a_json_pages_rows_reach_dist_site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    docs = _json_page(tmp_path)
    monkeypatch.chdir(docs)
    monkeypatch.setattr(cli, "pagefind_index", lambda site: False)
    assert cli.cmd_build(argparse.Namespace(no_vendor=True, allow_errors=False)) == 0
    built = json.loads((docs / "dist" / "site" / "j.json").read_text(encoding="utf-8"))
    assert built["b"][1]["rows"] == [["Ocak", "12"]]


def test_a_json_pages_rows_reach_oku_serve(tmp_path: Path) -> None:
    import threading
    import urllib.request
    from http.server import ThreadingHTTPServer

    handler = cli._make_serve_handler(_json_page(tmp_path))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{httpd.server_address[1]}/j.json"
        with urllib.request.urlopen(url, timeout=10) as r:  # noqa: S310 - loopback
            served = json.loads(r.read())
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert served["b"][1]["rows"] == [["Ocak", "12"]]


def test_an_edit_to_the_data_file_is_a_change_the_watcher_sees(tmp_path: Path) -> None:
    docs = _tree(tmp_path, "", {"d.csv": "a\n1\n", "e.TSV": "a\n1\n"})
    seen = {Path(p).name for p in cli._snapshot_tree(docs)}
    assert {"d.csv", "e.TSV"} <= seen
