"""Since you last read: a return visit marks the blocks that changed.

The page is built, visited, rebuilt with one paragraph edited, one added
and one moved, and visited again in a new tab — the same file or URL, as
a reader would. Only the edited and the added block are marked; the
moved one kept its words and is not. A reload in the same tab still
shows the marks (it compares with the visit before it), the menu hides
them, what the browser keeps holds no word of the page, a first visit
marks nothing, and neither does a short page. Both trees.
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

PARAS = [f"Paragraph {i} says something particular about topic number {i}. " * 6 for i in range(12)]


def _md(paras: list[str]) -> str:
    body = "\n\n".join(paras[:6]) + "\n\n## Second part {#second}\n\n" + "\n\n".join(paras[6:])
    return "---\ntitle: Visits\nsummary: A page read twice.\n---\n\n## First part {#first}\n\n" + body + "\n"


def _build(docs: Path, md: str, short: str) -> None:
    (docs / "visits.md").write_text(md, encoding="utf-8")
    (docs / "short.md").write_text(short, encoding="utf-8")
    for stem in ("visits", "short"):
        (docs / f"{stem}.html").write_text(cli._stub_for(stem), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)


SHORT_V1 = "---\ntitle: Short\nsummary: s\n---\n\nOne line.\n\nTwo lines.\n"
SHORT_V2 = "---\ntitle: Short\nsummary: s\n---\n\nOne line, edited.\n\nTwo lines.\n"

MARKED = """() => [...document.querySelectorAll('main [data-oku-unread]')]
  .map((e) => (e.textContent || '').trim().slice(0, 12))"""


def _open(page, url: str) -> None:
    page.goto(url, wait_until="load")
    page_quiet(page)


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_a_return_visit_marks_what_changed_and_only_that(tmp_path, browser, mode):
    docs = tmp_path / "docs"
    docs.mkdir()
    _build(docs, _md(PARAS), SHORT_V1)
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    try:
        with tree_url(docs / "dist", mode) as url:
            first = context.new_page()
            _open(first, url.format("visits"))
            assert first.evaluate(MARKED) == [], "a first visit marks nothing"
            _open(first, url.format("short"))
            stored = first.evaluate("() => localStorage.getItem('oku-seen')")
            assert "Paragraph" not in stored and "topic" not in stored, stored
            entries = json.loads(stored)
            assert not any(k.endswith("short.html") for k in entries), "a short page keeps nothing"
            first.close()

            edited = list(PARAS)
            edited[2] = "Paragraph 2 now says something else entirely. " * 6
            edited.insert(8, "A paragraph added since the last visit. " * 6)
            edited.append(edited.pop(4))  # moved to the end, words unchanged
            _build(docs, _md(edited), SHORT_V2)

            again = context.new_page()
            _open(again, url.format("visits"))
            marked = again.evaluate(MARKED)
            assert marked == ["Paragraph 2 ", "A paragraph "], marked
            rule = again.evaluate(
                "() => getComputedStyle(document.querySelector('main [data-oku-unread]'), '::before').content"
            )
            assert rule not in ("none", "normal"), rule

            again.reload(wait_until="load")
            page_quiet(again)
            assert again.evaluate(MARKED) == marked, "a reload keeps comparing with the last visit"

            again.click(".ctrl-btn.menu-toggle")
            again.click('[data-row="since-read"] [data-unread="hidden"]')
            hidden = again.evaluate(
                "() => getComputedStyle(document.querySelector('main [data-oku-unread]'), '::before').content"
            )
            assert hidden == "none", hidden

            _open(again, url.format("short"))
            assert again.evaluate(MARKED) == [], "a short page is never marked"
            again.close()

            third = context.new_page()
            _open(third, url.format("visits"))
            assert third.evaluate(MARKED) == [], "the next visit has nothing new"
    finally:
        context.close()


SOURCES = (
    "\n\n## Sources {#sources}\n\n```oku-references\n"
    '{"items":[{"id":"a","name":"First source"},{"id":"b","name":"Second source"}]}\n```\n\n'
    "[^n]: A note.\n\n[^m]: Another note.\n"
)


def test_a_number_the_page_counts_does_not_mark_the_block_that_shows_it(tmp_path, browser):
    """A source, a footnote and an equation added near the top renumber
    every later one. The blocks showing the later numbers were marked as
    changed though no word of theirs was; the one whose citation names
    another source now was changed by its author, and is."""
    docs = tmp_path / "docs"
    docs.mkdir()
    old = list(PARAS)
    old[5] += " As said before [@b]."
    old[6] += " See the note[^n]."
    old[7] += " By [](#eq-late) it holds."
    old[8] += " As shown [@b]."
    old[9] = "```math {#eq-late}\ne = 2\n```"
    _build(docs, _md(old) + SOURCES, SHORT_V1)
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    try:
        with tree_url(docs / "dist", "standalone") as url:
            first = context.new_page()
            _open(first, url.format("visits"))
            first.close()
            new = list(old)
            new[0] += " It cites [@a] and a note[^m]."
            new[1] = "```math {#eq-early}\ne = 1\n```"
            new[8] = new[8].replace("[@b]", "[@a]")
            _build(docs, _md(new) + SOURCES, SHORT_V1)
            again = context.new_page()
            _open(again, url.format("visits"))
            numbers = again.evaluate(
                "() => [...document.querySelectorAll('.okt-cite-num')].map((a) => a.textContent)"
            )
            assert numbers == ["1", "2", "1"], f"nothing was renumbered, so this tested nothing: {numbers}"
            marked = again.evaluate(MARKED)
            assert [m for m in marked if m.startswith("Paragraph")] == ["Paragraph 0 ", "Paragraph 8 "], (
                marked
            )
    finally:
        context.close()
