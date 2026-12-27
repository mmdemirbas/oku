"""Collected references: the authoring half.

A page lists its sources in an ```oku-references fence and cites them
with `[@id]`; the renderer numbers the citations "[N]" and draws the list
in citation order (browser/test_references.py reads that off both built
trees). Held here: the fence lifts and validates, `oku spec` prints it,
and `oku check` reports a citation to nothing, a source nobody cites and
an id given twice, at the citation's line, while leaving code, escapes,
links and full references alone.
"""

from __future__ import annotations

from pathlib import Path

from oku import cli

REFS = (
    "```oku-references\n"
    '{"items":[{"id":"lamport78","name":"Time, Clocks","author":"L. Lamport","published":"1978"},'
    '{"id":"rfc9457","name":"Problem Details","link":"https://www.rfc-editor.org/rfc/rfc9457"}]}\n'
    "```\n"
)


def _check(tmp_path: Path, body: str) -> list[dict]:
    (tmp_path / ".git").mkdir(exist_ok=True)
    (tmp_path / "kit.json").write_text('{"name": "t"}', encoding="utf-8")
    (tmp_path / "a.md").write_text(f"---\ntitle: A\nsummary: a\n---\n\n{body}", encoding="utf-8")
    return cli.check_pages(cli.find_json_pages(tmp_path), tmp_path)


def _codes(issues: list[dict]) -> list[tuple[str, int | None]]:
    keep = {"citation-dangling", "reference-unused", "reference-duplicate", "schema", "unknown-kind"}
    return sorted((i["code"], i.get("line")) for i in issues if i["code"] in keep)


def test_the_fence_lifts_to_a_block() -> None:
    page = cli.md_to_v2_page("---\ntitle: T\n---\n\n" + REFS)
    assert page["b"][0]["k"] == "references"
    assert [it["id"] for it in page["b"][0]["items"]] == ["lamport78", "rfc9457"]


def test_every_source_cited_is_clean(tmp_path: Path) -> None:
    body = "Clocks order events [@lamport78], and errors have a shape [@rfc9457; @lamport78].\n\n" + REFS
    assert _codes(_check(tmp_path, body)) == []


def test_a_citation_to_nothing_and_an_unused_source(tmp_path: Path) -> None:
    body = "Text.\n\nClocks [@lamport87].\n\n" + REFS
    issues = _check(tmp_path, body)
    got = _codes(issues)
    # The citation at its own line; both sources unused, at the fence's.
    assert ("citation-dangling", 8) in got, issues
    assert [c for c, _ in got].count("reference-unused") == 2, got
    dangling = next(i for i in issues if i["code"] == "citation-dangling")
    assert "lamport78" in dangling["message"]


def test_code_escapes_links_and_full_references_are_not_citations(tmp_path: Path) -> None:
    body = (
        "Code `[@nope]`, escaped \\[@nope], a link [@nope](https://example.org) and "
        "a reference [@nope][r].\n\n[r]: https://example.org\n\n```text\n[@nope]\n```\n"
    )
    assert [i for i in _check(tmp_path, body) if i["code"] == "citation-dangling"] == []


def test_a_citation_in_a_payload_counts(tmp_path: Path) -> None:
    body = '```oku-insight\n{"b":"As shown [@lamport78] and [@rfc9457]."}\n```\n\n' + REFS
    assert _codes(_check(tmp_path, body)) == []


def test_an_id_given_twice_is_reported(tmp_path: Path) -> None:
    body = (
        'Cited [@a].\n\n```oku-references\n{"items":[{"id":"a","name":"One"},{"id":"a","name":"Two"}]}\n```\n'
    )
    assert [c for c, _ in _codes(_check(tmp_path, body))] == ["reference-duplicate"]


def test_a_source_needs_an_id_and_a_name(tmp_path: Path) -> None:
    body = 'Cited [@a].\n\n```oku-references\n{"items":[{"id":"a"}]}\n```\n'
    assert "schema" in [c for c, _ in _codes(_check(tmp_path, body))]


def test_spec_prints_the_fence() -> None:
    examples = cli._load_examples()
    assert "references" in examples["blocks"]
    assert "references" in cli._FENCE_KINDS


def test_a_mention_with_a_link_definition_is_a_link(tmp_path: Path) -> None:
    """`[@octocat]` with `[@octocat]: url` is a GFM reference link, the way
    changelogs credit people, and the renderer draws it as one."""
    body = "Thanks to [@octocat].\n\n[@octocat]: https://github.com/octocat\n"
    assert [i for i in _check(tmp_path, body) if i["code"] == "citation-dangling"] == []


def test_a_readme_owes_the_kit_no_sources(tmp_path: Path) -> None:
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n- Moved to [@types/node].\n", encoding="utf-8")
    assert [i for i in _check(tmp_path, "Text.\n") if i["code"] == "citation-dangling"] == []
