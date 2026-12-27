"""At the end of the page, the section the reader sees is the one named.

The contents panel's scroll-spy, and the rail's section name beside it,
mark the last heading that has reached a line 150px down the window. At
the end of the scroll nothing below can rise to that line any more, so a
last section shorter than the window was never marked: measured on a
40-section page scrolled to the bottom, Section 40's heading sat at
531px and the panel marked Section 37. A click on one of those last
entries scrolled to the end and left another entry marked.

The rule now, written once (`__okuReadingIndex`) and asked by both: at
the end of the scroll the entry the reader jumped to wins while it is on
screen, else the last heading on screen. Away from the end nothing
changes. Measured at text scale 1 and 1.25, at the desk and at 390.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pytest

from oku import cli

from ._wait import measured, page_quiet, scroll_stable, until

pytestmark = pytest.mark.browser

SECTIONS = 40

PAGE_MD = (
    "---\ntitle: The end\nsummary: A page whose last sections are short.\n---\n\n"
    + "\n\n".join(f"## Section {i} {{#s{i}}}\n\nA paragraph for section {i}." for i in range(1, SECTIONS + 1))
    + "\n"
)

NOANIM = (
    "*,*::before,*::after{transition:none!important;animation:none!important;scroll-behavior:auto!important}"
)

CASES = pytest.mark.parametrize(
    ("width", "scale"),
    [(1440, 1), (1440, 1.25), (390, 1), (390, 1.25)],
    ids=["desk-1", "desk-1.25", "390-1", "390-1.25"],
)

# What the panel marks, what the rail says, and where the headings are.
STATE = """() => {
  const doc = document.documentElement;
  const active = document.querySelector('page-toc .toc-list li.toc-h2.active');
  const where = document.querySelector('.okt-rail-where');
  const tops = {};
  for (const id of ['s37', 's38', 's39', 's40'])
    tops[id] = Math.round(document.getElementById(id).getBoundingClientRect().top);
  return { active: active ? active.dataset.target : null,
           where: where ? where.textContent.trim() : null,
           atEnd: scrollY >= doc.scrollHeight - doc.clientHeight - 2,
           view: doc.clientHeight, tops };
}"""


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("end") / "docs"
    docs.mkdir(parents=True)
    (docs / "kit.json").write_text('{"rebuild_command": false}', encoding="utf-8")
    (docs / "page.md").write_text(PAGE_MD, encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist" / "standalone" / "page.html"


def _open(browser, built, width: int, scale: float):
    context = browser.new_context(viewport={"width": width, "height": 800}, has_touch=width < 600)
    context.add_init_script(f"localStorage.setItem('oku-text-scale', '{scale}')")
    page = context.new_page()
    page.goto(built.as_uri(), wait_until="load")
    page_quiet(page)
    page.add_style_tag(content=NOANIM)
    assert measured(page, "() => getComputedStyle(document.querySelector('main')).zoom") == str(scale)
    return context, page


@CASES
def test_scrolled_to_the_bottom_the_last_section_is_named(browser, built, width, scale) -> None:
    context, page = _open(browser, built, width, scale)
    try:
        page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
        scroll_stable(page)
        until(
            page,
            "() => (document.querySelector('.okt-rail-where') || {}).textContent === 'Section 40'",
            what="the rail names the last section",
        )
        got = measured(page, STATE)
        assert got["atEnd"], got
        # The guard: under the old rule the last heading stops below the
        # line, so this case would pass on a page that never needed it.
        assert got["tops"]["s40"] > 150, f"precondition: Section 40 reaches the line at the end: {got}"
        assert got["active"] == "s40", got
        assert got["where"] == "Section 40", got
    finally:
        context.close()


@CASES
def test_a_click_on_a_last_entry_marks_that_entry(browser, built, width, scale) -> None:
    context, page = _open(browser, built, width, scale)
    try:
        if not page.evaluate("() => document.body.classList.contains('drawer-open')"):
            page.click(".drawer-toggle")
        until(page, "() => document.body.classList.contains('drawer-open')")
        # The last entry but one: Section 38 rises to the line at a text
        # scale of 1.25, where a section is about 200px tall.
        link = page.locator('page-toc .toc-list li.toc-h2[data-target="s39"] .toc-head > a')
        link.scroll_into_view_if_needed()
        link.click()
        scroll_stable(page)
        until(
            page,
            "() => (document.querySelector('.okt-rail-where') || {}).textContent === 'Section 39'",
            what="the rail names the section clicked",
        )
        got = measured(page, STATE)
        # The guard: the click could not bring s39 to the line, and it is
        # not the last heading on screen, so only the jump can name it.
        assert got["atEnd"], got
        assert 150 < got["tops"]["s39"] < got["tops"]["s40"] < got["view"], got
        assert got["active"] == "s39", got
        assert got["where"] == "Section 39", got

        # The reader's own scroll ends the jump: back up the page and down
        # again, and the end is the last heading on screen once more.
        # Over the reading column, not the panel, which scrolls itself.
        page.mouse.move(width - 60, 400)
        page.mouse.wheel(0, -400)
        scroll_stable(page)
        page.mouse.wheel(0, 4000)
        scroll_stable(page)
        until(
            page,
            "() => (document.querySelector('.okt-rail-where') || {}).textContent === 'Section 40'",
            what="a scroll by hand ends the jump",
        )
        assert measured(page, STATE)["active"] == "s40"
    finally:
        context.close()
