"""A formula with an id is numbered "(N)", and `[](#id)` says the number.

Read off the built page in both trees: the number is decided by the
renderer's walk, so the two delivery modes must agree about it. The
reference comes before the formula it names, and a formula with no id
stays unnumbered and takes no count. The number sits at the formula's
right, on its line, and never over it.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pytest

from oku import cli

from ._trees import tree_url
from ._wait import page_quiet

pytestmark = pytest.mark.browser

FILL = "\n\n".join(["Filler prose that gives the page its length. " * 12] * 4)

BODY = """
## Energy {#energy}

As [](#eq-energy) says, and [](#eq-sum) sums, a labelled [link](#eq-sum) keeps its words; [](#fig) is a figure.

```math {#eq-sum}
\\sum_{i=1}^{n} i = \\frac{n(n+1)}{2}
```

FILL

```math
a^2 + b^2 = c^2
```

```oku-table
{"id":"fig","caption":"A table.","headers":["a"],"rows":[["1"]]}
```

FILL

```math {#eq-energy}
E = mc^2
```

FILL
""".replace("FILL", FILL)

MD = "---\ntitle: Equations\nsummary: Numbered formulas.\n---\n" + BODY


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("equations") / "docs"
    docs.mkdir(parents=True)
    (docs / "eq.md").write_text(MD, encoding="utf-8")
    (docs / "eq.html").write_text(cli._stub_for("eq"), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist"


@pytest.fixture(params=["standalone", "site"])
def opened(request, built, browser):
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    with tree_url(built, request.param) as url:
        page = context.new_page()
        page.goto(url.format("eq"), wait_until="load")
        page_quiet(page)
        yield page
    context.close()


READ = """() => ({
  numbers: [...document.querySelectorAll('main .okt-eqnum')].map((e) => e.textContent),
  ids: [...document.querySelectorAll('main .okt-equation')].map((e) => e.id),
  formulas: document.querySelectorAll('main oku-math[display]').length,
  xrefs: [...document.querySelectorAll('main a.okt-xref')].map((a) => a.textContent),
  missing: document.querySelectorAll('main a.okt-xref-missing').length,
  labelled: [...document.querySelectorAll('main a:not(.okt-xref)')]
              .filter((a) => a.getAttribute('href') === '#eq-sum').map((a) => a.textContent),
  tables: [...document.querySelectorAll('main .okt-fignum')].map((e) => e.textContent),
})"""


def test_formulas_with_an_id_are_numbered_and_referenced(opened):
    got = opened.evaluate(READ)
    assert got == {
        "numbers": ["(1)", "(2)"],
        "ids": ["eq-sum", "eq-energy"],
        "formulas": 3,
        "xrefs": ["(2)", "(1)", "Table 1"],
        "missing": 0,
        "labelled": ["link"],
        "tables": ["Table 1"],
    }, got


def test_the_number_sits_at_the_formula_right_on_its_line(opened):
    boxes = opened.evaluate(
        """() => [...document.querySelectorAll('main .okt-equation')].map((eq) => {
          const m = eq.querySelector('oku-math').getBoundingClientRect();
          const n = eq.querySelector('.okt-eqnum').getBoundingClientRect();
          const col = eq.getBoundingClientRect();
          return { mRight: m.right, nLeft: n.left, nRight: n.right, colRight: col.right,
                   mMid: (m.top + m.bottom) / 2, nMid: (n.top + n.bottom) / 2 };
        })"""
    )
    assert len(boxes) == 2
    for b in boxes:
        assert b["nLeft"] >= b["mRight"] - 0.5, b  # beside the formula, not over it
        assert abs(b["nRight"] - b["colRight"]) <= 1, b  # at the column's right edge
        assert abs(b["nMid"] - b["mMid"]) <= 4, b  # on the formula's line


def test_a_reference_lands_on_its_equation(opened):
    opened.click("main a.okt-xref >> nth=0")
    opened.wait_for_function("() => location.hash === '#eq-energy'")
    opened.wait_for_function(
        "() => { const t = document.getElementById('eq-energy').getBoundingClientRect().top;"
        "        return t >= 0 && t <= 240; }",
        timeout=5000,
    )
