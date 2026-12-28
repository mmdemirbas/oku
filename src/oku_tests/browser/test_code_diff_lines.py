"""In a diff block, what went and what came are told apart on any page.

A deleted line was painted with the page's accent and an added one with
the green of success, so on a green page both were green. The colours are
the diff's own now: each line has a soft band with an edge in its colour,
and the sign in front is bold, which says the same to a reader who does
not see the colours. The code keeps the ink it is read in.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet

pytestmark = pytest.mark.browser


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n"


BODY = """
## Change {#change}

Words.

```diff
@@ -1,3 +1,3 @@
 kept
-old = one(1)
-gone
+new = two(2)
 kept too
```
"""


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("diff")
    (root / "p.md").write_text(
        "---\ntitle: T\naccent: green\nlazy_figures: false\n---\n\n" + BODY, encoding="utf-8"
    )
    cwd = os.getcwd()
    os.chdir(root)
    try:
        assert cli.cmd_init(argparse.Namespace()) in (0, None)
        assert cli.cmd_build(argparse.Namespace(clean=False, allow_errors=False)) == 0
    finally:
        os.chdir(cwd)
    return root / "dist"


LINES = """() => [...document.querySelectorAll('#change .okt-code-line')].map((l) => {
  const t = l.querySelector('.token.deleted, .token.inserted'), sign = l.querySelector('.token.prefix');
  return { text: l.querySelector('.okt-code-content').textContent.trim(), band: getComputedStyle(l).backgroundColor,
    ink: t && getComputedStyle([...t.querySelectorAll('.token.line')].pop() || t).color, edge: getComputedStyle(l).boxShadow,
    mark: sign && getComputedStyle(sign).color, sign: sign && getComputedStyle(sign).fontWeight };
})"""


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_each_line_says_which_it_is(browser, dist, theme):
    page = browser.new_page(color_scheme=theme)
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    lines = {line["text"]: line for line in page.evaluate(LINES)}
    accent = page.evaluate(
        """() => { const s = document.createElement('i'); s.style.color = 'var(--accent)';
          document.body.append(s); return getComputedStyle(s).color; }"""
    )
    gone, came, kept = lines["-old = one(1)"], lines["+new = two(2)"], lines["kept"]
    assert len({gone["mark"], came["mark"], accent}) == 3, (gone, came, accent)
    text = page.evaluate("() => getComputedStyle(document.body).color")
    page.close()
    assert gone["ink"] == came["ink"] == text, "the code is read in the page's ink"
    for line in (gone, came):
        assert line["mark"] in line["edge"] and "inset" in line["edge"], line
    assert kept["edge"] == "none"
    assert len({gone["band"], came["band"], kept["band"]}) == 3, "each kind has its own band"
    assert int(gone["sign"]) >= 700 and int(came["sign"]) >= 700
    assert lines["-gone"]["mark"] == gone["mark"]
