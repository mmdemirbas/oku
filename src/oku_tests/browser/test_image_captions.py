"""An italic line under an image is its caption.

`oku spec image` prints exactly that pair, and `docs/reference.md` calls
the line under a figure its caption. The rule ran for a mermaid fence
only: under an image the line was an ordinary paragraph, with no figure
around the two and no number.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from oku import cli

from ._trees import tree_url
from ._wait import page_quiet

pytestmark = pytest.mark.browser


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n"


BODY = """
## Shots {#shots}

As [](#second) shows, it holds.

![A box](box.svg)

*The pipeline, `drawn` once.*

Prose after the first.

[![A box](box.svg "a title")](https://example.org/a)
*Right under it.* {#second}

- a list item

  ![A box](box.svg)

  *In a list.*

## Not captions {#not}

![A box](box.svg)

*This line* goes on as a sentence.

A sentence with ![A box](box.svg) in it.

*Emphasis alone.*

![A box](box.svg)

*An italic line
that a second line continues.*
"""


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("captions")
    (root / "p.md").write_text("---\ntitle: T\nlazy_figures: false\n---\n\n" + BODY, encoding="utf-8")
    (root / "box.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="60" height="30"><rect width="60" height="30"/></svg>',
        encoding="utf-8",
    )
    cwd = os.getcwd()
    os.chdir(root)
    try:
        assert cli.cmd_init(argparse.Namespace()) in (0, None)
        assert cli.cmd_build(argparse.Namespace(clean=False, allow_errors=False)) == 0
    finally:
        os.chdir(cwd)
    return root / "dist"


@pytest.fixture(scope="module", params=["standalone", "site"])
def page(request, browser, dist):
    with tree_url(dist, request.param) as url:
        page = browser.new_page()
        page.goto(url.format("p"))
        page_quiet(page)
        yield page
        page.close()


FIGURES = """(id) => [...document.getElementById(id).querySelectorAll('figure.okt-figure')].map((f) => ({
  img: f.querySelectorAll('img').length, words: f.querySelector('figcaption').textContent.trim(), id: f.id,
  linked: !!f.querySelector('a img'), wide: f.querySelector('img').naturalWidth }))"""


def test_the_italic_line_is_the_figures_caption(page):
    figures = page.evaluate(FIGURES, "shots")
    assert [f["words"] for f in figures] == [
        "Figure 1. The pipeline, drawn once.",
        "Figure 2. Right under it.",
        "Figure 3. In a list.",
    ]
    assert all(f["img"] == 1 and f["wide"] for f in figures), figures
    assert figures[1]["linked"]


def test_the_caption_is_drawn_once_and_the_prose_after_it_stays(page):
    text = page.evaluate("document.getElementById('shots').textContent")
    assert text.count("Right under it.") == 1
    assert "Prose after the first." in text
    assert "{#" not in text


def test_an_id_on_the_caption_is_what_a_reference_names(page):
    assert page.evaluate(FIGURES, "shots")[1]["id"] == "second"
    assert page.evaluate("document.querySelector('a.okt-xref').textContent") == "Figure 2"


def test_an_italic_line_that_is_prose_stays_prose(page):
    assert page.evaluate(FIGURES, "not") == []


def test_the_check_knows_the_captions_id(tmp_path, capsys):
    (tmp_path / "p.md").write_text(
        "---\ntitle: T\n---\n\n## S\n\nSee [](#shot).\n\n![a](https://example.org/a.png)\n\n*Cap.* {#shot}\n",
        encoding="utf-8",
    )
    codes = [i["code"] for i in cli.check_pages(list(cli.find_json_pages(tmp_path)), tmp_path)]
    assert "xref-dangling" not in codes
    (tmp_path / "p.md").write_text(
        "---\ntitle: T\n---\n\n## S {#shot}\n\nWords.\n\n![a](https://example.org/a.png)\n\n*Cap.* {#shot}\n",
        encoding="utf-8",
    )
    codes = [i["code"] for i in cli.check_pages(list(cli.find_json_pages(tmp_path)), tmp_path)]
    assert "duplicate-anchor" in codes
