"""An italic line under a figure's fence is drawn as its caption.

The markdown is read twice: by the build for a page, and by the renderer for
a file opened in the viewer. Both take the line, and both number the figure.
"""

from __future__ import annotations

import json

import pytest

from ._trees import built, tree_url
from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

FIGURES = (
    "```oku-chart\n"
    + json.dumps({"type": "bar", "rows": [{"label": "a", "value": 1}]})
    + "\n```\n*Bars of it.* {#fig-a}\n\n```oku-chart-grid\n"
    + json.dumps({"panels": [{"label": "a", "values": [1, 2]}]})
    + "\n```\n\n*Panels of it.*\n\n```oku-table\n"
    + json.dumps({"headers": ["a"], "rows": [["1"]]})
    + "\n```\n*Rows of it.*\n\nAfter.\n"
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    root = tmp_path_factory.mktemp("t")
    (root / "kit.json").write_text('{"skip_dirs": ["notes"]}')
    (root / "notes").mkdir()
    (root / "notes" / "n.md").write_text("# Note\n\n" + FIGURES)
    return built(root, "## A\n\nSee [](#fig-a) and [note](#f/notes/n.md).\n\n" + FIGURES)


CAPTIONS = """(root) => [...document.querySelectorAll(root + ' :is(figcaption, caption, .okt-table-caption)')].map((c) => c.textContent)"""
EXPECTED = ["Figure 1. Bars of it.", "Figure 2. Panels of it.", "Table 1. Rows of it."]


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_the_line_is_drawn_as_the_caption(browser, dist, mode):
    page = browser.new_page()
    with tree_url(dist, mode) as url:
        page.goto(url.format("p"))
        page_quiet(page)
        assert page.evaluate(CAPTIONS, "main") == EXPECTED
        assert (
            page.evaluate("() => document.querySelector('main a[href=\"#fig-a\"]').textContent") == "Figure 1"
        )
        page.locator("oku-filepath .okt-fp-label").first.click()
        until(page, "() => !!document.querySelector('.okt-mdview-body .bar-chart')", what="the file drawn")
        assert page.evaluate(CAPTIONS, ".okt-mdview-body") == EXPECTED
    page.close()
