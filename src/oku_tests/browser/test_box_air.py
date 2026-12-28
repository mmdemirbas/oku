"""A card and an insight have the same air under their words as over them.

The last paragraph kept its own margin inside the box: 18px over the text
of an insight and 36 under it.
"""

from __future__ import annotations

import json

import pytest

from ._trees import built
from ._wait import page_quiet

pytestmark = pytest.mark.browser


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n\n"


BODY = (
    "## A\n\nWords.\n\n"
    + _fence("oku-insight", {"b": "One thing to keep."})
    + _fence("oku-insight", {"b": "First.\n\n- a\n- b"})
    + _fence(
        "oku-compare-grid", {"cards": [{"t": "One", "b": "Text."}, {"t": "Two", "b": "Text.\n\n- a\n- b"}]}
    )
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("t"), BODY)


def _open(browser, dist, width: int, **more):
    page = browser.new_page(viewport={"width": width, "height": 800}, **more)
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    return page


# A card is stretched to its row's tallest, so only the tallest shows its own
# air: the one with the least room left under its words.
AIR = """() => {
  const air = [...document.querySelectorAll('.insight, .compare-card')].map((box) => {
    const r = document.createRange(); r.selectNodeContents(box);
    const q = [...r.getClientRects()].filter((c) => c.width && c.height), b = box.getBoundingClientRect(), s = getComputedStyle(box);
    return { row: box.parentElement, over: parseFloat(s.paddingTop),
      under: b.bottom - parseFloat(s.borderBottomWidth) - Math.max(...q.map((c) => c.bottom)) }; });
  return air.filter((x) => !x.row.matches('.okt-compare-grid, .compare-grid')
      || air.every((y) => y.row !== x.row || y.under >= x.under))
    .map(({ over, under }) => ({ over, under })); }"""


@pytest.mark.parametrize("style", ["spectrum", "calm", "cards"])
def test_as_much_under_the_words_as_over_them(browser, dist, style):
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.add_init_script(f"try {{ localStorage.setItem('oku-style', '{style}'); }} catch (e) {{}}")
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    boxes = page.evaluate(AIR)
    page.close()
    assert len(boxes) >= 3
    for box in boxes:
        assert abs(box["under"] - box["over"]) <= 7, (style, box)
