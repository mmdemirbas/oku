"""`facts`: the key facts a page's cover carries, on the build's side."""

from __future__ import annotations

import json

import pytest

from oku import cli
from oku.pack import page_search_sections

PAIRS = [("Status", "Solved"), ("Length", "3 h 40 min")]


def _page(front: str) -> dict:
    return cli.md_to_v2_page(f"---\ntitle: T\n{front}---\n\nBody.\n")


@pytest.mark.parametrize(
    "front",
    [
        "facts: Status=Solved; Length=3 h 40 min\n",
        "facts: Status=Solved;\n  Length=3 h 40 min\n",
        "facts:\n  Status=Solved; Length=3 h 40 min\n",
        "facts:\n  Status: Solved\n  Length: 3 h 40 min\n",
        'facts:\n  "Status": "Solved"\n  # a note\n  Length: 3 h 40 min\nsummary: S\n',
        "facts:\n  - Status=Solved\n  - Length=3 h 40 min\n",
        "facts:\n- Status: Solved\n- Length: 3 h 40 min\nsummary: S\n",
    ],
)
def test_every_spelling_reads_the_same_and_survives_a_round_trip(front):
    page = _page(front)
    assert cli.cover_facts(page["m"]["facts"]) == (PAIRS, [])
    again = cli.md_to_v2_page(cli.page_to_md(page))
    assert again["m"] == page["m"]


def test_a_mapping_holds_what_the_one_line_form_splits_on():
    page = _page('facts:\n  Cause: valve A=open; valve B=shut\n  "a:b": 007\n')
    assert cli.cover_facts(page["m"]["facts"])[0] == [("Cause", "valve A=open; valve B=shut"), ("a:b", "007")]
    assert cli.md_to_v2_page(cli.page_to_md(page))["m"] == page["m"]


def test_other_keys_keep_folding_their_continuation_lines():
    meta = _page("summary: one\n  two: three\n")["m"]
    assert meta["summary"] == "one two: three"


def _codes(tmp_path, front: str) -> list[str]:
    (tmp_path / "p.md").write_text(f"---\ntitle: T\nsummary: S\n{front}---\n\nBody.\n", encoding="utf-8")
    issues = cli.check_pages(cli.find_json_pages(tmp_path), root=tmp_path)
    return [i["code"] for i in issues if i["code"].startswith("facts") or i["code"] == "schema"]


@pytest.mark.parametrize(
    ("front", "want"),
    [
        ("facts: A=1; B=2; C=3; D=4; E=5\n", []),
        ("facts: A=1; B=2; C=3; D=4; E=5; F=6\n", ["facts-too-many"]),
        ("facts: Status=Solved; three hours\n", ["facts-unreadable"]),
        ("read_time: 4 min\nfacts: Reading time=four\n", ["facts-repeat-cover"]),
        ("updated: 2026-03-12\nfacts: As of=2026-03-12\n", ["facts-repeat-cover"]),
        ("updated: 2026-03-12\nfacts: As of=2026-03-11\n", []),
        ("facts:\n  A: 1\n  B: 2\n", []),
    ],
)
def test_the_check_says_what_the_cover_cannot_carry(tmp_path, front, want):
    assert _codes(tmp_path, front) == want


def test_the_manifest_llms_txt_and_the_search_index_carry_them(tmp_path):
    (tmp_path / "p.md").write_text(
        "---\ntitle: T\nsummary: S\nfacts: Status=Solved\n---\n\nBody.\n", encoding="utf-8"
    )
    (tmp_path / "q.md").write_text("---\ntitle: Q\nsummary: S\n---\n\nBody.\n", encoding="utf-8")
    entries = {e["title"]: e for e in cli.compute_manifest(tmp_path)["pages"]}
    assert entries["T"]["facts"] == [["Status", "Solved"]]
    assert "facts" not in entries["Q"]
    llms = cli.compute_llms_txt(tmp_path)
    assert "(p.html): S (Status: Solved)" in llms and "(q.html): S\n" in llms
    page = dict(cli.find_json_pages(tmp_path))[tmp_path / "p.json"]
    assert "Status: Solved" in page_search_sections(page)[0].lines
    assert "Status: Solved" in cli.extract_page_text(page)


def test_an_editor_is_offered_the_key(tmp_path):
    with open(cli.front_matter_schema(tmp_path), encoding="utf-8") as fh:
        assert "facts" in json.load(fh)["properties"]
