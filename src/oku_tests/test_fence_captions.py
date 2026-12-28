"""An italic line under a figure's fence is its caption, for each kind that
takes one, and a caption in the payload wins."""

from __future__ import annotations

import json

import pytest

from oku import cli

FENCES = {
    "chart": {"type": "bar", "rows": [{"label": "a", "value": 1}]},
    "chart-grid": {"panels": [{"label": "a", "values": [1, 2]}]},
    "table": {"headers": ["a"], "rows": [["1"]]},
    "diagram": {"src": "flowchart LR\n  A --> B"},
}


def _blocks(kind: str, payload: dict, under: str) -> list:
    return cli.md_to_v2_page(
        f"---\ntitle: T\n---\n\n```oku-{kind}\n{json.dumps(payload)}\n```\n{under}\n\nAfter.\n"
    )["b"]


@pytest.mark.parametrize("kind", list(FENCES))
@pytest.mark.parametrize("gap", ["", "\n"])
def test_the_line_under_a_fence_is_its_caption(kind, gap):
    figure, after = _blocks(kind, FENCES[kind], gap + "*What it shows.* {#fig-a}")
    assert (figure["k"], figure["caption"], figure["id"], after) == (
        kind,
        "What it shows.",
        "fig-a",
        "After.",
    )


@pytest.mark.parametrize("kind", list(FENCES))
def test_a_caption_in_the_payload_wins(kind):
    figure, after = _blocks(kind, {**FENCES[kind], "caption": "Mine.", "id": "x"}, "*Not this.* {#y}")
    assert figure["caption"] == "Mine." and figure["id"] == "x" and after.startswith("*Not this.*")


def test_an_id_in_the_payload_stays():
    figure, _ = _blocks("chart", {**FENCES["chart"], "id": "x"}, "*Words.* {#y}")
    assert (figure["caption"], figure["id"]) == ("Words.", "x")


def test_a_fence_that_takes_no_caption_leaves_the_line_alone():
    figure, after = _blocks("insight", {"b": "One."}, "*A sentence.*")
    assert "caption" not in figure and after.startswith("*A sentence.*")
