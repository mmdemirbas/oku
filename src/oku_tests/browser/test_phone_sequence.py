"""A sequence diagram can be read on a phone.

Its columns are its people, so it cannot turn top-down as a flowchart does.
Fitted to a 390px screen, five people set their words at 3.6px. It keeps a
readable size there and scrolls sideways inside its own box; the page does
not move.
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


def _sequence(people: int) -> str:
    names = "".join(f"  participant P{i} as Service {i}\n" for i in range(people))
    calls = "".join(f"  P{i}->>P{i + 1}: hand the order on\n" for i in range(people - 1))
    return f"```mermaid\nsequenceDiagram\n{names}{calls}```\n"


BODY = (
    "## Two {#two}\n\nWords.\n\n"
    + _sequence(2)
    + "\n## Six {#six}\n\nWords.\n\n"
    + _sequence(6)
    + "\n## Flow {#flow}\n\n```mermaid\nflowchart TB\n  A[one] --> B[two]\n```\n"
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("sequence")
    (root / "p.md").write_text("---\ntitle: T\nlazy_figures: false\n---\n\n" + BODY, encoding="utf-8")
    cwd = os.getcwd()
    os.chdir(root)
    try:
        assert cli.cmd_init(argparse.Namespace()) in (0, None)
        assert cli.cmd_build(argparse.Namespace(clean=False, allow_errors=False)) == 0
    finally:
        os.chdir(cwd)
    return root / "dist"


READ = """(id) => {
  const box = document.getElementById(id).querySelector('.okd-render'), svg = box.querySelector('svg');
  const words = [...svg.querySelectorAll('text')].filter((t) => t.textContent.trim());
  const px = words.map((t) => parseFloat(getComputedStyle(t).fontSize) * t.getScreenCTM().a).sort((a, b) => a - b);
  box.scrollLeft = 1e6;
  return { px: px[px.length >> 1], room: box.clientWidth, run: box.scrollWidth, left: box.scrollLeft,
    seen: !words.length || words.at(-1).getBoundingClientRect().right <= box.getBoundingClientRect().right + 1,
    page: document.documentElement.scrollWidth - document.documentElement.clientWidth };
}"""


def _read(browser, dist, width: int, mode: str = "standalone", ids=("two", "six", "flow")) -> dict:
    with tree_url(dist, mode) as url:
        page = browser.new_page(viewport={"width": width, "height": 664})
        page.goto(url.format("p"))
        page_quiet(page)
        out = {i: page.evaluate(READ, i) for i in ids}
        page.close()
    return out


@pytest.mark.parametrize("mode", ["standalone", "site"])
@pytest.mark.parametrize("width", [360, 390])
def test_its_words_are_readable_and_only_its_own_box_scrolls(browser, dist, width, mode):
    got = _read(browser, dist, width, mode)
    assert got["six"]["px"] >= 10.5, got["six"]
    assert got["six"]["run"] > got["six"]["room"] * 1.5
    assert got["six"]["seen"], "the last words are reached at the end of the scroll"
    assert all(g["page"] <= 0 for g in got.values()), got


def test_one_that_fits_is_left_as_it_was(browser, dist):
    got = _read(browser, dist, 390)
    assert got["two"]["run"] == got["two"]["room"], got["two"]
    assert got["two"]["px"] >= 7
    assert got["flow"]["run"] == got["flow"]["room"]


def test_on_a_desk_it_is_fitted_to_the_column(browser, dist):
    six = _read(browser, dist, 1440)["six"]
    assert six["run"] == six["room"], six
