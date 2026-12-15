"""A diagram is drawn from a measurement taken with a layout, and `oku
verify` fails one the reader cannot read.

Reported 2026-12-15 from a built report opened in a board's file viewer:
a flowchart with a subgraph drew as a tall empty card with the whole
graph squeezed into one corner, its text unreadable, on a page `oku
verify` had called clean.

Two defects, one test each half:

- The kit waited for a layout before LOADING Mermaid, then rendered
  after the load's await. A frame hidden in that window (measured: 0 to
  90 ms after DOMContentLoaded) was measured blind. Mermaid 12 does not
  throw on that: every label box comes back 0 x 0 and the viewBox is
  its padding alone, `-8 -8 16 16`. Nothing drew it again.
- `oku verify` asked whether a diagram drew an svg, not whether the svg
  could be read.

The page is synthetic: the same shape as the reported diagram (LR, a
three-node subgraph feeding one node that fans out), with other words.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pytest

from oku import cli

from ._wait import until

pytestmark = pytest.mark.browser

SHAPE = """flowchart LR
  subgraph Gates[Three gates]
    W[Web app<br/>phone and laptop]
    V[Voice client<br/>spoken or typed]
    P[In-app helper<br/>with its own key]
  end
  W --> L
  V --> L
  P --> L
  L[Function layer<br/>rules · data guard · history] --> S[(Store<br/>and file cache)]
  L --> O[Observer<br/>events · errors · rates]
  O --> Q[Status page]
  O --> R[Daily report<br/>outage · feedback · anomaly]"""

DRAWN = "() => [...document.querySelectorAll('oku-diagram')].every((d) => d._rendered || d.querySelector('.okd-error'))"

BLIND = """() => [...document.querySelectorAll('oku-diagram .okd-render svg')].map((svg) => ({
  viewBox: svg.getAttribute('viewBox'),
  labels: [...svg.querySelectorAll('foreignObject')].filter((f) => +f.getAttribute('width') > 0).length,
}))"""


def _build(root: Path, pages: dict[str, str]) -> Path:
    docs = root / "docs"
    docs.mkdir(parents=True)
    (root / ".git").mkdir()
    for name, src in pages.items():
        (docs / f"{name}.md").write_text(
            f"---\ntitle: {name}\nsummary: A diagram.\n---\n\n## The diagram {{#d}}\n\n```mermaid\n{src}\n```\n",
            encoding="utf-8",
        )
    (docs / "kit.json").write_text('{"rebuild_command": false}', encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=False)) == 0
    finally:
        os.chdir(cwd)
    return docs


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return _build(tmp_path_factory.mktemp("legible") / "proj", {"index": SHAPE})


def test_a_frame_hidden_while_mermaid_loads_still_gets_a_measured_diagram(built, page):
    """Hidden the moment the framed page's DOM is ready, shown 1.5 s
    later: the diagram is drawn from a measurement with a layout."""
    host = built / "dist" / "host.html"
    host.write_text(
        '<!doctype html><body style="margin:0">'
        f'<iframe id="f" src="{(built / "dist" / "standalone" / "index.html").as_uri()}"'
        ' style="width:900px;height:900px;border:0"></iframe>'
        "<script>addEventListener('message', (e) => { if (e.data === 'dcl') {"
        " const f = document.getElementById('f'); f.style.display = 'none';"
        " setTimeout(() => { f.style.display = ''; }, 1500); } });</script>",
        encoding="utf-8",
    )
    # In every frame; the framed page tells the host the instant its DOM
    # is ready, which is inside the window the kit used to leave open.
    page.add_init_script(
        "if (window.parent !== window) document.addEventListener('DOMContentLoaded',"
        " () => parent.postMessage('dcl', '*'));"
    )
    page.set_viewport_size({"width": 1000, "height": 950})
    page.goto(host.as_uri())
    frame = page.wait_for_selector("#f", state="attached").content_frame()
    until(page, "() => document.getElementById('f').style.display === 'none'", what="the host hid the frame")
    page.wait_for_timeout(1700)
    assert page.evaluate("() => document.getElementById('f').style.display") == ""
    until(frame, DRAWN, timeout=30000, what="the diagram drew after the frame was shown")

    got = frame.evaluate(BLIND)
    assert got and all(d["labels"] >= 8 for d in got), got
    assert all(d["viewBox"] != "-8 -8 16 16" for d in got), got
    assert frame.evaluate(cli._VERIFY_PROBE) == []
