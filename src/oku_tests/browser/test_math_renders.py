"""A formula draws through the vendored KaTeX, offline, and only where one is.

Four claims, each in both delivery modes:

- every `<oku-math>` becomes KaTeX markup, drawn in KaTeX's own faces,
  with every non-local origin refused — and the refusal is counted, so
  the test cannot pass on a page that quietly reached the CDN;
- money stays prose and a `$` in a code span stays code, on the page as
  in the check;
- a formula KaTeX refuses shows its source in place and raises a
  warning, rather than vanishing;
- a page with no formula asks for no KaTeX file at all.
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

MATH_MD = r"""---
title: Formulas
summary: Display, inline, money and one formula KaTeX refuses.
---

## Formulas {#formulas}

Lead paragraph.

```math
\int_0^1 x^2\,dx = \frac{1}{3}
```

The energy is $E = mc^2$ and the sum is $$\sum_{k=1}^{n} k$$ here.

It costs $5 and $10, between $10-$20, and `$x$` is code.

A refused one: $\Q + 1$ stays readable.
"""

PLAIN_MD = """---
title: Plain
summary: No formula anywhere.
---

## Words {#words}

It costs $5 and $10.
"""


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    if not all(cli._vendored_ok(f"katex/{n}", cli.vendor_dir() / "katex" / n) for n in cli._KATEX_FILES):
        pytest.skip("KaTeX not vendored — run `oku vendor`")
    docs = tmp_path_factory.mktemp("math") / "docs"
    docs.mkdir(parents=True)
    for stem, md, title in (("math", MATH_MD, "Formulas"), ("plain", PLAIN_MD, "Plain")):
        (docs / f"{stem}.md").write_text(md, encoding="utf-8")
        (docs / f"{stem}.html").write_text(cli._stub_for(title), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        # `\Q` is a warning to the check (a command outside KaTeX's
        # catalog), so the build ships it — which is how a refused formula
        # reaches a reader, and what this page shows.
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist"


@pytest.fixture(params=["standalone", "site"])
def opened(request, built, browser):
    context = browser.new_context()
    with tree_url(built, request.param) as url:
        yield context.new_page(), url
    context.close()


def _load(page, url: str) -> tuple[list[str], list[str], int]:
    """Open with every non-local origin refused. Returns (asked, reached,
    interceptions)."""
    asked: list[str] = []
    reached: list[str] = []
    calls = [0]

    def refuse(route, request):
        calls[0] += 1
        asked.append(request.url)
        if request.url.startswith(("http://127.0.0.1", "file:")):
            route.continue_()
        else:
            reached.append(request.url)
            route.abort()

    page.route("**/*", refuse)
    page.add_init_script("window.__w = []; addEventListener('oku:warnings', (e) => __w.push(...e.detail));")
    page.goto(url, wait_until="load")
    page_quiet(page)
    return asked, reached, calls[0]


def test_formulas_draw_offline_in_katex_faces(opened):
    page, url = opened
    asked, reached, calls = _load(page, url.format("math"))
    assert calls > 0, "the route never fired, so nothing was refused"
    page.wait_for_function(
        "() => [...document.querySelectorAll('oku-math')].every("
        "  (m) => m.querySelector('.katex') || m.classList.contains('okt-math-error'))",
        timeout=20000,
    )
    state = page.evaluate(
        """async () => {
          await document.fonts.ready;
          const all = [...document.querySelectorAll('oku-math')];
          return {
            total: all.length,
            drawn: all.filter((m) => m.querySelector('.katex')).length,
            display: all.filter((m) => m.querySelector('.katex-display')).length,
            face: document.fonts.check('20px KaTeX_Main') && [...document.fonts].some(
              (f) => f.family.replace(/"/g, '') === 'KaTeX_Main' && f.status === 'loaded'),
          };
        }"""
    )
    assert state == {"total": 4, "drawn": 3, "display": 2, "face": True}, state
    assert reached == [], f"the page reached the network: {reached}"
    assert any(a.endswith("katex/katex.min.js") for a in asked)


def test_money_and_code_stay_text(opened):
    page, url = opened
    _load(page, url.format("math"))
    para = page.evaluate(
        "() => [...document.querySelectorAll('main p')].find((p) => p.textContent.includes('It costs'))"
        "  .innerHTML"
    )
    assert "$5 and $10, between $10-$20" in para
    assert "<code>$x$</code>" in para
    assert "oku-math" not in para


def test_a_refused_formula_shows_its_source_and_warns(opened):
    page, url = opened
    _load(page, url.format("math"))
    page.wait_for_selector("oku-math.okt-math-error", timeout=20000)
    shown = page.evaluate("() => document.querySelector('oku-math.okt-math-error').textContent")
    assert shown == "\\Q + 1"
    codes = page.evaluate("() => window.__w.map((w) => w.code)")
    assert "math-render-failed" in codes, codes


def test_a_page_with_no_formula_asks_for_no_katex(opened):
    page, url = opened
    asked, _reached, _calls = _load(page, url.format("plain"))
    assert [a for a in asked if "katex" in a] == []
    assert page.evaluate("() => document.querySelectorAll('oku-math').length") == 0
