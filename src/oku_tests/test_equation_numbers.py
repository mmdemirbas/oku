"""Equation numbers: the authoring half.

A display formula written ```math {#eq-x} carries an id; the renderer
numbers it "(N)" and a `[](#eq-x)` says that number
(browser/test_equation_numbers.py reads both off the built trees). Held
here: the info string's id reaches the block, survives a migration, is
an anchor `oku check` resolves a cross-reference against, and clashes
with a heading the way a figure id does.
"""

from __future__ import annotations

from pathlib import Path

from oku import cli

EQ = "```math {#eq-energy}\nE = mc^2\n```\n"


def test_the_info_string_names_the_equation() -> None:
    page = cli.md_to_v2_page("---\ntitle: T\n---\n\n" + EQ)
    assert page["b"] == [{"k": "math", "tex": "E = mc^2", "id": "eq-energy"}]


def test_a_formula_with_no_id_has_none() -> None:
    page = cli.md_to_v2_page("---\ntitle: T\n---\n\n```math\nE = mc^2\n```\n")
    assert page["b"] == [{"k": "math", "tex": "E = mc^2"}]


def test_the_id_survives_migration() -> None:
    page = cli.md_to_v2_page("---\ntitle: T\n---\n\n" + EQ)
    md = cli.page_to_md(page)
    assert "```math {#eq-energy}\n" in md
    assert cli.md_to_v2_page(md) == page


def _check(tmp_path: Path, body: str) -> list[dict]:
    (tmp_path / ".git").mkdir(exist_ok=True)
    (tmp_path / "kit.json").write_text('{"name": "t"}', encoding="utf-8")
    (tmp_path / "a.md").write_text(f"---\ntitle: A\nsummary: a\n---\n\n{body}", encoding="utf-8")
    return cli.check_pages(cli.find_json_pages(tmp_path), tmp_path)


def test_a_reference_to_an_equation_is_clean(tmp_path: Path) -> None:
    issues = _check(tmp_path, "Mass and energy, as [](#eq-energy) says.\n\n" + EQ)
    assert [i for i in issues if i["code"] in ("xref-dangling", "duplicate-anchor", "schema")] == []


def test_a_misspelt_equation_reference_names_the_real_one(tmp_path: Path) -> None:
    issues = _check(tmp_path, "As [](#eq-enrgy) says.\n\n" + EQ)
    hits = [i for i in issues if i["code"] == "xref-dangling"]
    assert len(hits) == 1 and "eq-energy" in hits[0]["message"]


def test_an_equation_id_may_not_clash_with_a_heading(tmp_path: Path) -> None:
    issues = _check(tmp_path, "## Energy {#eq-energy}\n\nText.\n\n" + EQ)
    assert [i["code"] for i in issues if i["code"] == "duplicate-anchor"] == ["duplicate-anchor"]


def test_a_formula_the_browser_lifts_is_a_target_too(tmp_path: Path) -> None:
    """An `example` block's output is markdown the renderer lifts, so a
    ```math {#id} in it is an anchor the check must know, or a reference
    to it reads as dangling while the page shows "(1)"."""
    payload = '{"code":{"k":"code","src":"x","lang":"text"},"output":"See [](#eq-in).\\n\\n```math {#eq-in}\\nx^2\\n```"}'
    issues = _check(tmp_path, "```oku-example\n" + payload + "\n```\n")
    assert [i for i in issues if i["code"] == "xref-dangling"] == []
