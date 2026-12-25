"""A build asked for change marks draws them on the changed blocks only.

Built from a real git history in a temporary repository: one commit, an
edit, `oku build --changes-since HEAD`. The edit reflows one paragraph
(not a change), rewrites one, and adds one; the marks must sit on exactly
the rewritten and the added paragraph, in both trees, as a rule outside
the text column that moves no line. The presentation menu offers to hide
them on that page and on no other.
"""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

import pytest

from oku import cli

from ._menu import MENU, close_menu, open_menu
from ._trees import tree_url
from ._wait import page_quiet

pytestmark = pytest.mark.browser

OLD = """---
title: Changes
summary: Before.
---

## One {#one}

First paragraph stays as it was.

Second paragraph is
reflowed only.

Third paragraph will change.

## Two {#two}

Fourth paragraph stays.
"""

NEW = """---
title: Changes
summary: After.
---

## One {#one}

First paragraph stays as it was.

Second paragraph is reflowed only.

Third paragraph has changed.

A paragraph that is new.

## Two {#two}

Fourth paragraph stays.
"""


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.email=a@b.c", "-c", "user.name=t", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("changes")
    docs = root / "docs"
    docs.mkdir()
    _git(root, "init", "-q")
    for stem, md in (("c", OLD), ("plain", OLD.replace("Changes", "Plain"))):
        (docs / f"{stem}.md").write_text(md, encoding="utf-8")
        (docs / f"{stem}.html").write_text(cli._stub_for(stem), encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "one")
    (docs / "c.md").write_text(NEW, encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True, changes_since="HEAD")) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist"


@pytest.fixture(params=["standalone", "site"])
def opened(request, built, browser):
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    with tree_url(built, request.param) as url:
        yield context.new_page(), url
    context.close()


MARKS = """() => [...document.querySelectorAll('main [data-oku-changed]')].map((el) => {
  const bar = getComputedStyle(el, '::before');
  const box = el.getBoundingClientRect();
  return { text: el.textContent.trim(), content: bar.content, width: bar.width, left: bar.left,
           textLeft: box.left };
})"""


def test_only_the_changed_blocks_are_marked(opened):
    page, url = opened
    page.goto(url.format("c"), wait_until="load")
    page_quiet(page)
    marks = page.evaluate(MARKS)
    assert [m["text"] for m in marks] == ["Third paragraph has changed.", "A paragraph that is new."], marks
    for m in marks:
        assert m["content"] != "none" and m["width"] == "3px" and m["left"] == "-14px", m
    # The rule is outside the text: every marked paragraph starts where
    # an unmarked one does.
    lefts = page.evaluate(
        "() => [...document.querySelectorAll('main section p')].map((p) => p.getBoundingClientRect().left)"
    )
    assert max(lefts) - min(lefts) < 0.5, lefts


def test_the_reader_can_hide_them(opened):
    page, url = opened
    page.goto(url.format("c"), wait_until="load")
    page_quiet(page)
    menu = open_menu(page)
    assert menu.locator('[data-row="changes"]').count() == 1
    page.click(f'{MENU} [data-changes="hidden"]')
    close_menu(page)
    assert {m["content"] for m in page.evaluate(MARKS)} == {"none"}
    open_menu(page)
    page.click(f'{MENU} [data-changes="shown"]')
    assert "none" not in {m["content"] for m in page.evaluate(MARKS)}


def test_a_page_with_no_changes_offers_nothing(opened):
    page, url = opened
    page.goto(url.format("plain"), wait_until="load")
    page_quiet(page)
    assert page.evaluate("() => document.querySelectorAll('[data-oku-changed]').length") == 0
    assert open_menu(page).locator('[data-row="changes"]').count() == 0
