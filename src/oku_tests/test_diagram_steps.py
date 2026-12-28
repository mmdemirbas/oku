"""`steps` on a diagram: what `oku check` reads off the Mermaid source.

The names a path may use are read in two places, here from the source and
in the browser from the drawing; `browser/test_diagram_steps.py` holds the
two together on the same samples."""

from __future__ import annotations

import json

import pytest

from oku import cli, pack
from oku import diagram_steps as steps

from ._step_samples import SAMPLES, SEQUENCE


def _codes(src: str, *paths: list) -> list[tuple[str, str]]:
    return [
        (code, said) for _, code, said in steps.step_issues(src, [{"path": p, "text": "t"} for p in paths])
    ]


@pytest.mark.parametrize("name", SAMPLES)
def test_every_sample_is_read_whole(name) -> None:
    g = steps.read(SAMPLES[name])
    assert g is not None and g.complete, g
    assert g.nodes and g.edges
    named = [e for e in g.edges if e.start in g.nodes and e.end in g.nodes]
    assert _codes(SAMPLES[name], *[[n] for n in g.nodes], *[[e.start, e.end] for e in named]) == []


def test_what_each_reader_finds() -> None:
    def pairs(name: str) -> list[tuple[str, str]]:
        g = steps.read(SAMPLES[name])
        assert g is not None
        return [(e.start, e.end) for e in g.edges]

    assert pairs("flowchart") == [
        ("A", "B"), ("A", "B"), ("B", "A"), ("B", "B"), ("C_1", "d-2"), ("B", "SG"), ("B", "C_1"),
        ("A", "E"), ("B", "E"), ("E", "d-2"),
    ]  # fmt: skip
    assert pairs("nested") == [("k", "l"), ("m", "k"), ("inner", "z"), ("z", "m")]
    assert pairs("state")[:3] == [("[*]", "Idle"), ("Idle", "Run"), ("Run", "Idle")]
    assert len(pairs("state")) == 8
    assert pairs("class") == [
        ("Animal", "Duck"),
        ("Animal", "Leg"),
        ("Duck", "Box"),
        ("Duck", "Leg"),
        ("Duck", "Leg"),
    ]
    assert pairs("er")[-1] == ("p", "ORDER")
    assert pairs("requirement") == [("e1", "r1")]
    assert pairs("architecture") == [("db", "srv"), ("srv", "disk")]
    assert pairs("block") == [("a", "b"), ("b", "d")]
    assert pairs("c4") == [("u", "s"), ("s", "t"), ("u", "t")]
    assert ("b", "m") in pairs("git") and ("c", "m") in pairs("git")
    g = steps.read(SEQUENCE)
    assert g is not None and (g.messages, g.complete) == (6, True)


def test_a_wrong_box_is_named_with_the_nearest() -> None:
    [(code, said)] = _codes("flowchart LR\n  Client --> Server", ["Client", "Sever"])
    assert code == "diagram-step-path"
    assert "`Sever`" in said and "Did you mean `Server`?" in said and said.startswith("step 1 ")


def test_a_missing_arrow_says_where_the_box_does_lead() -> None:
    [(code, said)] = _codes("flowchart LR\n  A --> B --> C", ["A", "C"])
    assert code == "diagram-step-path" and "no arrow joins them" in said and "`A` is joined to `B`" in said


def test_an_arrow_is_walked_either_way_and_a_route_may_repeat() -> None:
    src = "flowchart LR\n  A --> B\n  B --> C"
    assert _codes(src, ["B", "A"], ["A", "B", "A", "B"], ["C"], ["A", "B", "C"]) == []


def test_one_of_two_arrows_is_named_by_its_words_or_its_id() -> None:
    src = "flowchart LR\n  A -->|yes| B\n  A e1@-->|no| B"
    assert _codes(src, ["A", "yes", "B"], ["A", "e1", "B"]) == []
    [(_, said)] = _codes(src, ["A", "yess", "B"])
    assert "between `A` and `B`" in said and "Did you mean `yes`?" in said


def test_a_sequence_diagram_is_walked_by_message_number() -> None:
    assert _codes(SEQUENCE, [1], [2, 3], [6]) == []
    [(_, said)] = _codes(SEQUENCE, [7])
    assert "message 7" in said and "has 6" in said
    [(_, said)] = _codes(SEQUENCE, ["A"])
    assert "message numbers" in said and "1 to 6" in said


@pytest.mark.parametrize(
    "src", ['pie\n  "a" : 1', "gantt\n  title x", "mindmap\n  root", "timeline\n  2024 : a"]
)
def test_a_type_with_no_route_is_said_by_name(src) -> None:
    [(code, said)] = _codes(src, ["a"])
    assert code == "diagram-steps-type" and f"`{src.split()[0]}`" in said and "sequence diagram" in said


def test_a_source_it_cannot_read_whole_accuses_nothing_it_is_unsure_of() -> None:
    src = "flowchart LR\n  A --> B\n  ??? something new {{ C"
    assert _codes(src, ["A", "C"], ["B", "A"]) == []
    assert [c for c, _ in _codes(src, ["Zebra"])] == ["diagram-step-path"]


def test_comments_directives_and_front_matter_are_not_the_diagram() -> None:
    src = '---\ntitle: x\n---\n%%{init: {"theme": "base"}}%%\nflowchart LR\n  %% Z --> Y\n  A --> B'
    g = steps.read(src)
    assert g is not None and g.nodes == ["A", "B"]


PAGE = """---
title: T
---

## S {#s}

```oku-diagram
%s
```

*Order flow* {#fig}
"""
DIAGRAM = {
    "src": "flowchart LR\n  A[Cart] --> B[Bank]",
    "steps": [
        {"path": ["A", "B"], "text": "The **Quillwort** pays."},
        {"path": ["A", "X"], "text": "Second."},
    ],
}


def test_the_check_reports_it_on_the_page(tmp_path, monkeypatch) -> None:
    (tmp_path / "p.md").write_text(PAGE % json.dumps(DIAGRAM), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    issues = cli.check_pages([(tmp_path / "p.md", cli.md_to_v2_page(PAGE % json.dumps(DIAGRAM)))], tmp_path)
    [issue] = [i for i in issues if i["code"].startswith("diagram-step")]
    assert issue["severity"] == "warning" and "step 2" in issue["message"] and "`X`" in issue["message"]
    assert not [i for i in issues if i["severity"] == "error"]


def test_steps_survive_the_round_trip_and_are_searchable() -> None:
    page = cli.md_to_v2_page(PAGE % json.dumps(DIAGRAM))
    [block] = [b for b in page["b"] if isinstance(b, dict)]
    assert block["steps"] == DIAGRAM["steps"] and block["caption"] == "Order flow" and block["id"] == "fig"
    assert [b for b in cli.md_to_v2_page(cli.page_to_md(page))["b"] if isinstance(b, dict)] == [block]
    assert "Quillwort" in cli.extract_page_text(page)
    lines = [line for sec in pack.page_search_sections(page) for line in sec.lines]
    assert "The Quillwort pays." in lines and "A" not in lines
