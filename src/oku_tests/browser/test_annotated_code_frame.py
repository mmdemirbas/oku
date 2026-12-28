"""Annotated code stands in one frame.

The code row arrived in a host with a border, a radius and margins of its
own, inside the element's frame: a box in a box, with a white band above
the code and another below it.
"""

from __future__ import annotations

import json

import pytest

from ._trees import built
from ._wait import page_quiet

pytestmark = pytest.mark.browser


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n\n"


BODY = "## A\n\nWords.\n\n" + _fence(
    "oku-annotated-code",
    {
        "lang": "python",
        "src": "with lock(key):  # (1)\n    write(key)",
        "annotations": [{"id": 1, "content": "Held."}],
    },
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("t"), BODY)


def _open(browser, dist, width: int, **more):
    page = browser.new_page(viewport={"width": width, "height": 800}, **more)
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    return page


FRAME = """() => {
  const el = document.querySelector('oku-annotated-code'), host = el.querySelector('.okt-pre-host');
  const a = el.getBoundingClientRect(), b = host.getBoundingClientRect(), s = getComputedStyle(host), next = host.nextElementSibling;
  return { over: b.top - a.top, side: b.left - a.left, border: s.borderTopWidth, radius: s.borderTopLeftRadius,
    under: next ? next.getBoundingClientRect().top - b.bottom : 0 }; }"""


@pytest.mark.parametrize("width", [390, 1280])
def test_the_code_reaches_the_frame_on_every_side(browser, dist, width):
    page = _open(browser, dist, width)
    got = page.evaluate(FRAME)
    page.close()
    assert got["over"] <= 1.5 and got["side"] <= 1.5 and got["under"] <= 1, got
    assert got["border"] == "0px" and got["radius"] == "0px", got
