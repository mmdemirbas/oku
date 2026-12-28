"""Collected references: `[@id]` draws "[N]", the list is in citation order.

Read off the built page in both trees, because the numbers are decided by
the renderer's walk and the two delivery modes must agree. The fence lists
its sources in another order than the text cites them, one source is
cited nowhere (it stays listed, after the cited ones), a citation comes
after the list as well as before it, one sits in a table cell, and one
names nothing and stays literal text.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pytest

from oku import cli

from ._trees import tree_url
from ._wait import page_quiet, scroll_stable, until

pytestmark = pytest.mark.browser

FILL = "\n\n".join(["Filler prose that gives the page its length. " * 12] * 3)

MD = (
    "---\ntitle: Sources\nsummary: Cited sources.\n---\n\n"
    "## Claims\n\nClocks order events [@lamport78]. Errors have a body [@rfc9457; @lamport78]. "
    "A missing one [@nobody] stays as written.\n\n"
    "| claim | source |\n|---|---|\n| ordering | [@lamport78] |\n\n" + FILL + "\n\n"
    "## References\n\n"
    "```oku-references\n"
    '{"items":['
    '{"id":"unused","name":"Never cited"},'
    '{"id":"rfc9457","name":"Problem Details for HTTP APIs","link":"https://www.rfc-editor.org/rfc/rfc9457"},'
    '{"id":"lamport78","name":"Time, Clocks, and the Ordering of Events","author":"Leslie Lamport",'
    '"published":"1978","summary":"Logical clocks."}]}\n'
    "```\n\nAfter the list, cited again [@rfc9457].\n"
)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("references") / "docs"
    docs.mkdir(parents=True)
    (docs / "refs.md").write_text(MD, encoding="utf-8")
    (docs / "refs.html").write_text(cli._stub_for("refs"), encoding="utf-8")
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
        page.goto(url.format("refs"), wait_until="load")
        page_quiet(page)
        yield page
    context.close()


READ = """() => {
  const lis = [...document.querySelectorAll('main ol.okt-references > li')];
  return {
    // What is on screen: a table's card and board views hold hidden
    // copies of its cells.
    cites: [...document.querySelectorAll('main .okt-cite-ref')].filter((e) => e.offsetParent !== null)
             .map((e) => e.textContent),
    order: lis.map((li) => li.getAttribute('data-oku-ref')),
    ids: lis.map((li) => li.id),
    values: lis.map((li) => li.value),
    backs: lis.map((li) => { const b = li.querySelector('a.okt-fn-back'); return b ? b.getAttribute('href') : null; }),
    backTargets: lis.map((li) => { const b = li.querySelector('a.okt-fn-back');
                                   const t = b && document.getElementById(b.getAttribute('href').slice(1));
                                   return t ? t.textContent : null; }),
    literal: document.querySelector('main').textContent.includes('[@nobody]'),
    titleLink: lis[1] && lis[1].querySelector('a.okt-ref-title') ? lis[1].querySelector('a.okt-ref-title').href : null,
    first: lis[0] ? lis[0].textContent : '',
    nums: lis.map((li) => li.querySelector('.okt-ref-num').textContent),
    textX: lis.map((li) => { const r = document.createRange(); const t = li.querySelector('.okt-ref-num').nextSibling;
                             r.setStart(t.firstChild || t, 0); r.setEnd(t.firstChild || t, 1);
                             return Math.round(r.getBoundingClientRect().left); }),
  };
}"""


def test_citations_are_numbered_and_the_list_follows_them(opened):
    got = opened.evaluate(READ)
    assert got["cites"] == ["[1]", "[2, 1]", "[1]", "[2]"], got
    assert got["order"] == ["lamport78", "rfc9457", "unused"], got
    assert got["ids"] == ["ref-1", "ref-2", ""], got
    assert got["values"] == [1, 2, 3], got
    assert got["backs"] == ["#cite-1", "#cite-2", None], got
    assert got["backTargets"][:2] == ["1", "2"], got
    assert got["literal"] is True, got
    assert got["titleLink"] == "https://www.rfc-editor.org/rfc/rfc9457", got
    assert got["first"].startswith("[1]Leslie Lamport. 1978. Time, Clocks"), got
    assert got["nums"] == ["[1]", "[2]", "[3]"], got
    # The text of every line starts at one x, whatever its number's width.
    assert len(set(got["textX"])) == 1, got


def test_a_number_goes_to_its_line_and_shows_the_source(opened):
    link = opened.locator("main .okt-cite-ref a").nth(1)  # the "2" in "[2, 1]"
    link.hover()
    opened.mouse.move(5, 5)
    link.hover()
    opened.wait_for_selector(".oku-tooltip .okt-cite-title", timeout=3000)
    assert (
        opened.locator(".oku-tooltip .okt-cite-title").first.text_content() == "Problem Details for HTTP APIs"
    )
    link.click()
    # And the address keeps the source: the scroll-spy wrote the section's
    # id over it as soon as the page began to move.
    in_view = "document.getElementById('ref-2').getBoundingClientRect().top"
    until(opened, f"() => {in_view} >= 0 && {in_view} < innerHeight", what="the page is at the source")
    scroll_stable(opened)
    assert opened.evaluate("location.hash") == "#ref-2"
    # The reader's own scroll hands the address back to the sections.
    opened.mouse.move(700, 450)
    opened.mouse.wheel(0, -3000)
    until(opened, "() => location.hash !== '#ref-2'", what="the address follows the reader again")


def test_two_lists_share_one_count(browser, tmp_path):
    """Each list numbered the sources nobody cites on from the last cited
    one, so two lists on a page both had a [2]."""
    (tmp_path / "two.md").write_text(
        "---\ntitle: Two lists\nsummary: s\n---\n\n## Claims\n\nSaid [@a].\n\n"
        '```oku-references\n{"items":[{"id":"a","name":"A"},{"id":"b","name":"B"}]}\n```\n\n'
        '## More\n\nAlso read:\n\n```oku-references\n{"items":[{"id":"c","name":"C"}]}\n```\n',
        encoding="utf-8",
    )
    (tmp_path / "two.html").write_text(cli._stub_for("two"), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(tmp_path)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    page = browser.new_page()
    try:
        with tree_url(tmp_path / "dist", "standalone") as url:
            page.goto(url.format("two"), wait_until="load")
            page_quiet(page)
            got = page.evaluate(
                "() => [...document.querySelectorAll('.okt-ref-num')].map((n) => n.textContent)"
            )
            assert got == ["[1]", "[2]", "[3]"], got
    finally:
        page.close()
