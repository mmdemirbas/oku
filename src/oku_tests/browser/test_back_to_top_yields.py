"""Back-to-top never stands on something the reader can press.

On a phone a figure's toolbar is a row at the right of its card, and the
button covered its last icon, expand, wherever a scroll stopped with both
in the corner. It gives way there, and is back once the corner is clear.
"""

from __future__ import annotations

import json

import pytest

from ._trees import built
from ._wait import page_quiet

pytestmark = pytest.mark.browser


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n\n"


CHART = _fence(
    "oku-chart", {"type": "line", "title": "T", "series": [{"data": [{"x": 0, "y": 1}, {"x": 1, "y": 3}]}]}
)
FILL = "Filler prose that gives the page its length. " * 30 + "\n\n"
BODY = "## A\n\n" + FILL * 3 + (CHART + FILL) * 3 + "```\nplain code\n```\n\n" + FILL * 3


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("t"), BODY)


STATE = """() => {
  const b = document.querySelector('.back-to-top'), r = b.getBoundingClientRect();
  const under = [...document.querySelectorAll('main button, main summary')].filter((e) => {
    const q = e.getBoundingClientRect();
    return q.width && q.left < r.right - 2 && q.right > r.left + 2 && q.top < r.bottom - 2 && q.bottom > r.top + 2; });
  return { shown: b.classList.contains('visible'), under: under.length, y: scrollY }; }"""


def test_at_no_scroll_position_does_it_cover_a_control(browser, dist):
    context = browser.new_context(viewport={"width": 390, "height": 664}, has_touch=True, is_mobile=True)
    page = context.new_page()
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    end = page.evaluate("document.documentElement.scrollHeight - innerHeight")
    seen = []
    for y in range(620, end, 22):
        page.evaluate("(y) => scrollTo({ top: y, behavior: 'instant' })", y)
        page.evaluate(
            "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(r))))"
        )
        seen.append(page.evaluate(STATE))
    context.close()
    covered = [s for s in seen if s["under"]]
    assert covered, "no position put a control in the corner, so this asks nothing"
    assert not [s for s in covered if s["shown"]], covered
    clear = [s for s in seen if not s["under"]]
    assert all(s["shown"] for s in clear), "it is there wherever the corner is clear"
    assert len(clear) > len(covered)
