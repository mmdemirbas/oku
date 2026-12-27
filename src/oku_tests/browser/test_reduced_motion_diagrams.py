"""A reader with Reduce Motion on gets the same diagram as everyone else.

Mermaid sizes a label by setting a style and measuring in the same breath.
The kit's reduced-motion rule gives every element a very short transition,
and a value in transition is measured at its start.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from oku import pdf as okupdf

DIAGRAMS = {
    "flowchart": "flowchart LR\n  A[Sensor] --> B{Valid?}\n  B -->|yes| C[Record]\n  B -->|no| D[Warning]",
    "state": "stateDiagram-v2\n  [*] --> Idle\n  Idle --> Running: start\n  Running --> [*]",
    "class": "classDiagram\n  class Reader {\n    +String name\n    +open()\n  }\n  Reader --> Page",
    "sequence": "sequenceDiagram\n  Reader->>Page: open\n  Page-->>Reader: drawn",
}

SIZES = """() => [...document.querySelectorAll('oku-diagram .okd-render > svg')].map((s) => {
  const v = s.viewBox.baseVal; return [Math.round(v.width), Math.round(v.height)]; })"""


@pytest.fixture(scope="module")
def drawn(browser, tmp_path_factory) -> dict[str, list]:
    tmp: Path = tmp_path_factory.mktemp("motion")
    md = tmp / "p.md"
    fences = "".join(f"```mermaid\n{src}\n```\n\n" for src in DIAGRAMS.values())
    text = f"---\ntitle: P\nsummary: s\n---\n\n## A\n\n{fences}"
    md.write_text(text, encoding="utf-8")
    html = okupdf.build_page(md, text, tmp / "build")
    out = {}
    for motion in ("no-preference", "reduce"):
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, reduced_motion=motion)
        try:
            page = ctx.new_page()
            page.goto(html.as_uri())
            page.wait_for_function(okupdf._WALKED)
            page.evaluate(okupdf._DRAW_ALL)
            page.wait_for_function(okupdf._SETTLED)
            assert page.evaluate("() => matchMedia('(prefers-reduced-motion: reduce)').matches") == (
                motion == "reduce"
            )
            out[motion] = page.evaluate(SIZES)
        finally:
            ctx.close()
    return out


@pytest.mark.parametrize("kind", list(DIAGRAMS))
def test_a_diagram_is_laid_out_the_same_with_reduced_motion(drawn, kind: str) -> None:
    i = list(DIAGRAMS).index(kind)
    assert len(drawn["no-preference"]) == len(drawn["reduce"]) == len(DIAGRAMS), drawn
    usual, reduced = drawn["no-preference"][i], drawn["reduce"][i]
    assert all(abs(a - b) <= 2 for a, b in zip(usual, reduced, strict=True)), (kind, usual, reduced)
