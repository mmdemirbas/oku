"""A sortable column header is still a column header.

The wiring gave every `thead th` `role="button"`. That replaced the
columnheader role, so a screen reader in table mode named no column for
any cell, and the `aria-sort` set on the same cell is not allowed on a
button. The cell keeps its role now, carries `aria-sort`, and the sort
control is a `<button>` inside it. The cell is still the pointer target
and the keyboard still sorts, Shift included.
"""

from __future__ import annotations

import http.server
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

PAGE = """---
title: Headers
---

## Table {#table}

| Name | Score | Note |
|---|---|---|
| beta | 2 | b |
| alpha | 3 | a |
| gamma | 1 | c |

## Squeezed {#squeezed}

| Name | Score | Note | Owner | State | Team |
|---|---|---|---|---|---|
| a b c d e f g h i j k l m n | a b c d e f g h i j k l m n | a b c d e f g h i j k l m n | a b c d e f g h i j k l m n | a b c d e f g h i j k l m n | a b c d e f g h i j k l m n |
"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs: Path = tmp_path_factory.mktemp("headers") / "docs"
    docs.mkdir()
    (docs / "headers.md").write_text(PAGE, encoding="utf-8")
    (docs / "headers.html").write_text(cli._stub_for("Headers"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture
def opened(page, base):
    page.goto(f"{base}/headers.html", wait_until="load")
    page_quiet(page)
    until(page, "() => !!document.querySelector('main table thead th.okt-sortable')")
    return page


FIRST_COLUMN = "() => [...document.querySelector('main table').querySelectorAll('tbody tr')].map(r => r.cells[0].textContent.trim())"


def test_every_header_keeps_the_columnheader_role(opened):
    table = opened.locator("main table").first
    assert table.get_by_role("columnheader").count() == 3
    roles = opened.evaluate(
        "() => [...document.querySelector('main table').querySelectorAll('thead th')].map(th => th.getAttribute('role'))"
    )
    assert roles == [None, None, None], roles
    assert table.get_by_role("columnheader", name="Name").count() == 1


def test_the_sort_control_is_a_button_inside_the_header(opened):
    got = opened.evaluate(
        """() => [...document.querySelector('main table').querySelectorAll('thead th')].map(th => {
             const b = th.querySelector(':scope > button.okt-sort-btn');
             return { button: !!b, text: b ? b.textContent.trim() : null, tab: th.getAttribute('tabindex') };
           })"""
    )
    assert [g["text"] for g in got] == ["Name", "Score", "Note"], got
    assert all(g["button"] and g["tab"] is None for g in got), got


def test_aria_sort_sits_on_the_header_and_the_keyboard_sorts(opened):
    opened.focus("main table thead th:nth-child(1) .okt-sort-btn")
    opened.keyboard.press("Enter")
    assert (
        opened.evaluate("() => document.querySelector('main table thead th').getAttribute('aria-sort')")
        == "ascending"
    )
    assert opened.evaluate(FIRST_COLUMN) == ["alpha", "beta", "gamma"]
    opened.keyboard.press("Enter")
    assert (
        opened.evaluate("() => document.querySelector('main table thead th').getAttribute('aria-sort')")
        == "descending"
    )
    # Shift adds a secondary sort, from the keyboard as from the pointer.
    opened.focus("main table thead th:nth-child(2) .okt-sort-btn")
    opened.keyboard.press("Shift+Enter")
    rank = opened.evaluate(
        "() => document.querySelector('main table thead th:nth-child(2)').getAttribute('data-sort-rank')"
    )
    assert rank == "2", rank


def test_a_click_anywhere_in_the_cell_sorts(opened):
    th = opened.locator("main table thead th").nth(1)
    box = th.bounding_box()
    # Beside the label: the whole cell is the target, not only the
    # button. A column of numbers has its label on the right, so the
    # empty part of the cell is on the left.
    label = th.locator(".okt-sort-btn").bounding_box()
    x = box["x"] + 8
    assert x < label["x"], (box, label)
    opened.mouse.click(x, box["y"] + box["height"] / 2)
    assert th.get_attribute("aria-sort") == "ascending"


def test_the_list_view_repeats_the_label_and_not_the_control(opened):
    opened.evaluate("() => document.querySelector('main .okt-table-wrap').setAttribute('data-view', 'list')")
    got = opened.evaluate(
        """() => [...document.querySelectorAll('.okt-list-card th')].slice(0, 3).map(th => ({
             text: th.textContent.trim(), button: !!th.querySelector('button') }))"""
    )
    assert got and all(not g["button"] for g in got), got
    assert [g["text"] for g in got] == ["Name", "Score", "Note"], got


def test_a_one_word_header_keeps_its_arrow_on_its_line(page, base):
    """A button is an atomic inline box, so a sort arrow drawn on the cell
    AFTER it could take a line of its own once the columns are squeezed:
    measured on the repo's tables page at 360px, every header went from
    41 to 60px tall and the table from 303 to 265px wide. The arrow is
    drawn inside the button, after the label, and stays on its line."""
    page.set_viewport_size({"width": 360, "height": 740})
    page.goto(f"{base}/headers.html", wait_until="load")
    page_quiet(page)
    until(page, "() => document.querySelectorAll('main table thead th.okt-sortable').length >= 9")
    got = page.evaluate(
        """() => {
          const tables = [...document.querySelectorAll('main table:not(.okt-list-card)')];
          return [...tables[tables.length - 1].querySelectorAll('thead th')].map(th => {
            const cs = getComputedStyle(th);
            const lines = (th.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom))
              / parseFloat(cs.lineHeight);
            return { label: th.textContent.trim(), lines: Math.round(lines * 10) / 10,
                     arrow: getComputedStyle(th.querySelector('.okt-sort-btn'), '::after').content };
          });
        }"""
    )
    assert len(got) == 6, got
    assert all(g["arrow"] not in ("none", "normal") for g in got), got
    assert all(g["lines"] < 1.5 for g in got), got
