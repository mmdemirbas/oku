"""A quote has a mark, and who said it is on a line of its own.

A quote was an indent and nothing else, and its last line, "— name", ran
on at the end of the words.
"""

from __future__ import annotations

import pytest

from ._trees import built
from ._wait import page_quiet

pytestmark = pytest.mark.browser


BODY = """
## A

Words.

> The work of a page is to make the next decision easier.
> It is **short**.
> — A. Reader, *Notes*

> Only words, on
> two lines.

> — Are you coming?
> — I am.

> Signed after a gap.

> One.
>
> — B. Reader
"""


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("t"), BODY)


def _open(browser, dist, width: int, **more):
    page = browser.new_page(viewport={"width": width, "height": 800}, **more)
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    return page


QUOTES = """() => [...document.querySelectorAll('main blockquote')].map((q) => {
  const by = q.querySelector('.okt-quote-by'), p = q.querySelector('p'), s = getComputedStyle(q);
  const words = document.createRange(); words.selectNodeContents(p);
  return { text: p.textContent, by: by && by.textContent, line: by && getComputedStyle(by).borderTopWidth, rule: parseFloat(s.borderLeftWidth), ink: s.borderLeftColor,
    under: by && by.getBoundingClientRect().top - Math.max(...[...words.getClientRects()].map((r) => r.bottom)),
    right: q.parentElement.querySelector('p').getBoundingClientRect().right - q.getBoundingClientRect().right }; })"""


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("width", [390, 1280])
def test_a_quote_is_marked_and_signed(browser, dist, width, theme):
    page = _open(browser, dist, width, color_scheme=theme)
    quotes = page.evaluate(QUOTES)
    accent = page.evaluate(
        "getComputedStyle(document.querySelector('main a, body')).getPropertyValue('--accent')"
    )
    page.close()
    assert [q["by"] for q in quotes] == ["— A. Reader, Notes", None, None, None, "— B. Reader"]
    assert "Reader" not in quotes[0]["text"] and quotes[0]["text"].endswith("It is short.")
    assert quotes[0]["under"] >= 0 and quotes[4]["under"] >= 0
    assert quotes[0]["line"] == "0px", "the page footer's line is not drawn over a name"
    assert quotes[2]["text"] == "— Are you coming? — I am.", "speech is not a signature"
    for q in quotes:
        assert q["rule"] >= 2 and abs(q["right"]) <= 1, q
        r, g, b = [int(v) for v in q["ink"][4:-1].split(",")[:3]]
        assert max(r, g, b) - min(r, g, b) < 60, (q["ink"], accent)
