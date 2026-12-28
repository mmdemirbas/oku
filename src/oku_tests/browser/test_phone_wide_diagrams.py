"""On a phone, any wide diagram is read by scrolling its own box.

Only a sequence diagram was drawn at a readable size there. A class, ER,
timeline, journey or gitGraph drawing was fitted to the column with its
words under 7px, and so was a flowchart still too wide once turned. The
drawing fades at an edge it runs past, because a phone shows no scrollbar.
"""

from __future__ import annotations

import pytest

from ._trees import built
from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

SOURCES = {
    "class": "classDiagram\n"
    + "".join(f"  class Part{i} {{\n    +String name\n    +open(path) bool\n  }}\n" for i in range(6))
    + "".join(f"  Hub <|-- Part{i}\n" for i in range(6)),
    "er": "erDiagram\n"
    + "".join(
        f"  ORDER ||--o{{ TABLE{i} : holds\n  TABLE{i} {{\n    int id\n    string label\n  }}\n"
        for i in range(6)
    ),
    "timeline": "timeline\n  title Releases\n"
    + "".join(f"  20{i} : First thing : Second thing\n" for i in range(10, 19)),
    "journey": "journey\n  title One day\n"
    + "".join(
        f"  section Part {i}\n    Walk to work: 3: Ann\n    Read the post: 4: Ann, Bo\n" for i in range(5)
    ),
    "git": "gitGraph\n" + "".join(f'  commit id: "change number {i}"\n' for i in range(16)),
    "flow": "flowchart LR\n  A[Start here] --> "
    + " & ".join(f"N{i}[Handler number {i}]" for i in range(8))
    + "\n"
    + "".join(f"  N{i} --> Z[Everything ends]\n" for i in range(8)),
}
# Taller than the 70vh a drawing is held to, and still read at that size.
TALL = "flowchart TB\n" + "".join(f"  A{i}[Step {i}] --> A{i + 1}[Step {i + 1}]\n" for i in range(6))
SMALL = "classDiagram\n  A <|-- B\n"
BODY = "".join(
    f"## {k} {{#{k}}}\n\nWords.\n\n```mermaid\n{src}```\n\n"
    for k, src in {**SOURCES, "small": SMALL, "tall": TALL}.items()
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("t"), BODY)


SEEN = """(id) => { const d = document.getElementById(id).closest('section').querySelector('oku-diagram');
  const box = d.querySelector('.okd-render'), svg = box.querySelector('svg'), vb = svg.viewBox.baseVal;
  const r = svg.getBoundingClientRect(), scale = Math.min(r.width / vb.width, r.height / vb.height), sizes = [];
  svg.querySelectorAll('foreignObject *, text, tspan').forEach((e) => {
    if ([...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) sizes.push(parseFloat(getComputedStyle(e).fontSize) * scale); });
  sizes.sort((a, b) => a - b);
  const mask = () => getComputedStyle(box).maskImage;
  return { px: sizes[sizes.length >> 1], past: box.scrollWidth - box.clientWidth, more: box.getAttribute('data-okd-more'),
    mask: mask(), sideways: document.documentElement.scrollWidth - innerWidth }; }"""


def _open(browser, dist, width):
    page = browser.new_page(viewport={"width": width, "height": 664})
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    n = len(SOURCES) + 2
    until(
        page,
        f"() => document.querySelectorAll('.okd-render > svg').length === {n}",
        what="the diagrams drawn",
    )
    return page


@pytest.fixture(scope="module")
def phone(browser, dist):
    page = _open(browser, dist, 390)
    yield page
    page.close()


@pytest.mark.parametrize("kind", list(SOURCES))
def test_its_words_can_be_read_and_the_page_stays(phone, kind):
    got = phone.evaluate(SEEN, kind)
    assert got["px"] >= 10 and got["past"] > 40 and got["sideways"] <= 0, got


@pytest.mark.parametrize("kind", list(SOURCES))
def test_it_says_on_which_side_there_is_more(phone, kind):
    box = f"document.getElementById('{kind}').closest('section').querySelector('.okd-render')"
    for at, sides in (("0", "right"), ("30", "left right"), ("1e6", "left")):
        phone.evaluate(f"() => {{ {box}.scrollLeft = {at}; }}")
        until(
            phone,
            f"() => {box}.getAttribute('data-okd-more') === '{sides}'",
            what=f"{kind}: more to the {sides}",
        )
        assert "gradient" in phone.evaluate(SEEN, kind)["mask"]


def test_one_that_fits_is_left_alone(phone):
    got = phone.evaluate(SEEN, "small")
    assert got["past"] <= 1 and got["more"] is None and got["mask"] == "none", got


def test_a_tall_one_keeps_the_height_limit_while_it_can_be_read(phone):
    got = phone.evaluate(SEEN, "tall")
    high = phone.evaluate(
        "() => document.getElementById('tall').closest('section').querySelector('.okd-render svg').getBoundingClientRect().height"
    )
    assert 7 <= got["px"] < 12.5 and high <= 0.7 * 664 + 1, (got, high)


def test_a_wide_screen_fits_every_drawing(browser, dist):
    page = _open(browser, dist, 1280)
    for kind in SOURCES:
        got = page.evaluate(SEEN, kind)
        assert got["past"] <= 1 and got["more"] is None, (kind, got)
    page.close()
