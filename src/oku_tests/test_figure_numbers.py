"""Figure and table numbers, and the `[](#id)` that says them.

The numbers themselves are the renderer's (browser/test_figure_numbers.py
reads them off both built trees). What is held here is the authoring half
the check and the converter own: a mermaid caption line can carry the
id, the id survives a migration, the schema takes `id` and `caption` on
every numbered kind, a reference to nothing is an error at its line, and
a figure id is an anchor that may not clash with a heading's.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from oku import cli

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "kit" / "schema" / "page.schema.json").read_text(encoding="utf-8"))


def test_a_caption_line_carries_the_id_and_survives_migration() -> None:
    src = "---\ntitle: T\n---\n\n```mermaid\nflowchart LR\n  A --> B\n```\n\n*The pipeline.* {#pipe}\n"
    page = cli.md_to_v2_page(src)
    assert page["b"] == [
        {"k": "diagram", "src": "flowchart LR\n  A --> B", "caption": "The pipeline.", "id": "pipe"}
    ]
    assert cli.md_to_v2_page(cli.page_to_md(page)) == page


def test_an_id_with_no_caption_still_migrates() -> None:
    page = {"k": "page", "t": "T", "b": [{"k": "diagram", "src": "flowchart LR\n  A --> B", "id": "pipe"}]}
    assert cli.md_to_v2_page(cli.page_to_md(page))["b"] == page["b"]


@pytest.mark.parametrize("kind", sorted(cli._NUMBERED_KINDS - {"math"}))
def test_every_numbered_kind_takes_an_id_and_a_caption(kind: str) -> None:
    props = SCHEMA["$defs"][kind]["properties"]
    assert "id" in props and "caption" in props


def test_an_equation_takes_an_id_and_no_caption() -> None:
    """A formula is numbered by its id alone (test_equation_numbers.py)."""
    props = SCHEMA["$defs"]["math"]["properties"]
    assert "id" in props and "caption" not in props


def _check(tmp_path: Path, body: str) -> list[dict]:
    (tmp_path / ".git").mkdir(exist_ok=True)
    (tmp_path / "kit.json").write_text('{"name": "t"}', encoding="utf-8")
    (tmp_path / "a.md").write_text(f"---\ntitle: A\nsummary: a\n---\n\n{body}", encoding="utf-8")
    return cli.check_pages(cli.find_json_pages(tmp_path), tmp_path)


TABLE = '```oku-table\n{"id":"costs","caption":"Costs.","headers":["a"],"rows":[["1"]]}\n```\n'


def test_a_reference_to_a_figure_heading_or_table_is_clean(tmp_path: Path) -> None:
    body = (
        "## Intro {#intro}\n\nAs [](#costs) and [](#pipe) show, and [](#intro) says.\n\n"
        + TABLE
        + "\n```mermaid\nflowchart LR\n  A --> B\n```\n\n*Flow.* {#pipe}\n"
    )
    bad = [
        i
        for i in _check(tmp_path, body)
        if i["code"] in ("xref-dangling", "unresolved-anchor", "duplicate-anchor")
    ]
    assert bad == []


def test_a_reference_to_nothing_is_an_error_at_its_line(tmp_path: Path) -> None:
    issues = _check(tmp_path, "## Intro {#intro}\n\nText.\n\nSee [](#nowhere) and [](#costz).\n\n" + TABLE)
    got = [
        (i["code"], i["severity"], i.get("line"))
        for i in issues
        if i["code"] in ("xref-dangling", "unresolved-anchor")
    ]
    assert got == [("xref-dangling", "error", 10), ("xref-dangling", "error", 10)], issues
    assert "costs" in [i for i in issues if "costz" in i["where"]][0]["message"]


def test_a_reference_inside_a_payload_is_checked(tmp_path: Path) -> None:
    body = '```oku-insight\n{"b":["See [](#gone)."]}\n```\n'
    assert [i["code"] for i in _check(tmp_path, body) if i["code"] == "xref-dangling"] == ["xref-dangling"]


def test_a_figure_id_may_not_clash_with_a_heading(tmp_path: Path) -> None:
    issues = _check(tmp_path, "## Costs {#costs}\n\nText.\n\n" + TABLE)
    assert [i["code"] for i in issues if i["code"] == "duplicate-anchor"] == ["duplicate-anchor"]


def test_a_labelled_link_is_not_a_cross_reference(tmp_path: Path) -> None:
    """A link with words is an ordinary link, and an ordinary dead link is
    the warning it always was."""
    issues = _check(tmp_path, "Text with [the costs](#nowhere).\n")
    assert [i["code"] for i in issues if i["code"] in ("xref-dangling", "unresolved-anchor")] == [
        "unresolved-anchor"
    ]
