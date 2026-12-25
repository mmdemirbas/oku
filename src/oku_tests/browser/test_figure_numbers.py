"""Figures and tables are numbered, and `[](#id)` says the number.

Read off the built page in both trees, because the number is decided by
the renderer's walk and a page's two delivery modes must agree about it.
A forward reference is in the page on purpose: the reference comes
before the figure it names. The Turkish page holds the words to the
page's language; the rail holds the number to the figure it marks.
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

# Prose between the figures, so the page is long enough to scroll a
# reference's target to the top and the rail gives each figure a mark.
FILL = "\n\n".join(["Filler prose that gives the page its length. " * 12] * 6)

BODY = """
## Results {#results}

As [](#costs) shows, and [](#flow) draws, the [](#results) hold. A labelled [link](#costs) keeps its words.

```oku-chart
{"type":"bar","caption":"Throughput by stage.","rows":[{"label":"read","value":60},{"label":"write","value":80}]}
```

FILL

```oku-table
{"id":"costs","caption":"Cost per run.","headers":["run","cost"],"rows":[["a","1"],["b","2"]]}
```

FILL

```mermaid
flowchart LR
  A["write"] --> B["read"]
```

*The pipeline.* {#flow}

FILL

```mermaid
flowchart LR
  C["plain"] --> D["unnumbered"]
```

FILL
""".replace("FILL", FILL)

EN = "---\ntitle: Numbers\nsummary: Numbered figures.\n---\n" + BODY
TR = "---\ntitle: Sayılar\nsummary: Numaralı şekiller.\nlang: tr\n---\n" + BODY


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("numbers") / "docs"
    docs.mkdir(parents=True)
    for stem, md in (("en", EN), ("tr", TR)):
        (docs / f"{stem}.md").write_text(md, encoding="utf-8")
        (docs / f"{stem}.html").write_text(cli._stub_for(stem), encoding="utf-8")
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
        yield context.new_page(), url
    context.close()


READ = """() => ({
  labels: [...document.querySelectorAll('main .okt-fignum')].map((e) => e.textContent),
  ids: [...document.querySelectorAll('main [data-oku-num]')].map((e) => e.id || '-'),
  xrefs: [...document.querySelectorAll('main a.okt-xref')].map((a) => a.textContent),
  missing: document.querySelectorAll('main a.okt-xref-missing').length,
  labelled: [...document.querySelectorAll('main a:not(.okt-xref)')].filter((a) => a.getAttribute('href') === '#costs')
              .map((a) => a.textContent),
  tableCaptionFirst: (() => { const f = document.getElementById('costs');
                              return !!f && f.firstElementChild.tagName === 'FIGCAPTION'; })(),
})"""


def _open(page, url: str) -> dict:
    page.goto(url, wait_until="load")
    page_quiet(page)
    page.wait_for_function("() => document.querySelectorAll('oku-diagram .okd-caption').length >= 1")
    return page.evaluate(READ)


def test_figures_and_tables_are_numbered_and_referenced(opened):
    page, url = opened
    got = _open(page, url.format("en"))
    assert got == {
        "labels": ["Figure 1", "Table 1", "Figure 2"],
        "ids": ["-", "costs", "flow"],
        "xrefs": ["Table 1", "Figure 2", "Results"],
        "missing": 0,
        "labelled": ["link"],
        "tableCaptionFirst": True,
    }, got


def test_the_words_follow_the_page_language(opened):
    page, url = opened
    got = _open(page, url.format("tr"))
    assert got["labels"] == ["Şekil 1", "Tablo 1", "Şekil 2"], got
    assert got["xrefs"][:2] == ["Tablo 1", "Şekil 2"], got


def test_a_reference_lands_on_its_figure(opened):
    page, url = opened
    _open(page, url.format("en"))
    page.click("main a.okt-xref >> nth=0")
    page.wait_for_function("() => location.hash === '#costs'")
    # The scroll may be smooth, so wait for it to arrive rather than read
    # it once.
    page.wait_for_function(
        "() => { const t = document.getElementById('costs').getBoundingClientRect().top;"
        "        return t >= 0 && t <= 200; }",
        timeout=5000,
    )


def test_the_rail_names_a_numbered_figure_by_its_number(opened):
    page, url = opened
    _open(page, url.format("en"))
    names = page.evaluate(
        "() => [...document.querySelectorAll('[aria-label]')].map((e) => e.getAttribute('aria-label'))"
        "  .filter((l) => /^Jump to/.test(l))"
    )
    assert any("Table 1" in n for n in names), names
    assert any("Figure 2" in n for n in names), names
