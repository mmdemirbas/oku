"""On a phone, a wide left-to-right flowchart is drawn top-down.

Fitted to a 390px screen, an LR chart of seven boxes set its words at about
3 px. It is measured as written, and drawn top-down only where its words
fall under the floor `oku verify` uses and the turn makes them larger.
Nothing changes at desk width, for a chart that already reads, or in what
the source view and the copy hand over.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pytest

from oku import cli

from ._wait import after_rerender, box_stable, page_quiet, until

pytestmark = pytest.mark.browser

PHONE = {"width": 390, "height": 664}
SIDEWAYS = {"width": 844, "height": 390}
DESK = {"width": 1440, "height": 900}
FLOOR = 7

BREAD = "\n".join(
    [
        "  A[Weigh the flour] --> B[Mix with water] --> C{Dough smooth?}",
        "  C -->|yes| D[First rise] --> E[Shape the loaves] --> F[Second rise] --> G[Bake]",
        "  C -->|no| H[Knead again] --> C",
    ]
)

CHARTS = {
    "wide": "flowchart LR\n" + BREAD,
    "small": "flowchart LR\n  A[Seed] --> B[Plant]",
    # Every form of header the turn has to read past.
    "comment": "%% the bakery\n\ngraph LR;\n" + BREAD,
    "init": '%%{init: {"flowchart": {"nodeSpacing": 30}}}%%\nflowchart RL\n' + BREAD,
    "matter": "---\ntitle: Bakery\n---\nflowchart LR\n" + BREAD,
    "elk": "flowchart-elk LR\n" + BREAD,
    "arrow": "graph >\n" + BREAD,
    # A row inside the row: it turns too, or the chart stays wide.
    "inner": "flowchart LR\n  subgraph S[The bakery]\n    direction LR\n"
    + BREAD
    + "\n  end\n  S --> Z[Shop]",
    # No direction and no edge across the border: Mermaid lays this one
    # out across its parent, a stack under LR and a row under TB.
    "island": "flowchart LR\n  subgraph S[The bakery]\n"
    + BREAD
    + "\n  end\n  S --> X[Pack every loaf in paper] --> Y[Load the morning van] --> Z[Sell at the market]",
    # Written top-down, and still wide: a subgraph with no direction and no
    # edge from inside it is laid out across the chart, and one may say so.
    "chains": "flowchart TB\n  subgraph S[At night]\n"
    "    A[Weigh the flour] --- B[Mix with water] --- C[Leave to rise] --- D[Shape the loaves] --- E[Rest]\n"
    "  end\n  subgraph H[In the morning]\n"
    "    F[Heat the oven] --- G[Score the crust] --- I[Bake until brown] --- J[Cool on a rack]\n"
    "  end\n  S ==> H",
    "rows": "graph TD\n  subgraph S[The bakery]\n    direction LR\n" + BREAD + "\n  end\n  S --> Z[Shop]",
    # Written top-down with a subgraph and merely tall: it reads, so it stays.
    "tall": "flowchart TB\n  subgraph S[The bakery]\n    direction TB\n"
    + "\n".join(f"    {a} --> {b}" for a, b in zip("ABCDEFGIJ", "BCDEFGIJK"))
    + "\n  end\n  S --> Z[Shop]",
    "tb": "flowchart TB\n  A[Root] --> B[One branch of it] & C[Another branch] & D[A third branch] & E[A fourth one] & F[A fifth one]",
    # Turned, its eight leaves stand side by side: no better, so it stays.
    "fan": "flowchart LR\n  A[A very long name for the one thing they all come from] --> B0[Leaf] --> C0[Leaf] --> D0[Leaf] --> E0[Leaf]\n"
    + "\n".join(f"  A --> L{i}[A leaf with a long name {i}]" for i in range(9)),
}
TURNED = ["wide", "comment", "init", "matter", "elk", "arrow", "inner", "island", "chains", "rows"]
KEPT = ["small", "tb", "fan", "tall"]

# How a diagram reads: its text's median size on the screen, which way the
# first two linked nodes run, and the drawing's own box.
READ = """(id) => {
  const d = document.getElementById(id).closest('section').querySelector('oku-diagram');
  const svg = d.querySelector('.okd-render svg');
  const sizes = [...svg.querySelectorAll('foreignObject *, text, tspan')]
    .filter((e) => [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()))
    .map((e) => { const m = (e.getScreenCTM ? e : e.closest('foreignObject')).getScreenCTM();
                  return parseFloat(getComputedStyle(e).fontSize) * Math.hypot(m.a, m.b); })
    .sort((a, b) => a - b);
  const mid = (n) => { const r = svg.querySelector(`g.node[data-id="${n}"]`).getBoundingClientRect();
                       return [r.x + r.width / 2, r.y + r.height / 2]; };
  const [a, b] = [mid('A'), mid('B' + (svg.querySelector('g.node[data-id="B"]') ? '' : '0'))];
  const box = svg.getBoundingClientRect(), host = d.querySelector('.okd-render').getBoundingClientRect();
  return { px: sizes[sizes.length >> 1], down: Math.abs(b[1] - a[1]) > Math.abs(b[0] - a[0]),
           turned: d.hasAttribute('data-okd-turned'), w: box.width, h: box.height, room: host.width };
}"""

# Counts the hand-offs to Mermaid, whoever loads it.
COUNT_RENDERS = """(() => { let real; window.__renders = 0;
  Object.defineProperty(window, 'mermaid', { configurable: true, get: () => real, set: (m) => {
    real = m; const r = m.render; m.render = function () { window.__renders++; return r.apply(this, arguments); }; } });
})()"""


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("phone") / "proj"
    docs = root / "docs"
    docs.mkdir(parents=True)
    (root / ".git").mkdir()
    (docs / "kit.json").write_text('{"rebuild_command": false}', encoding="utf-8")
    fences = "".join(f"## {n} {{#{n}}}\n\n```mermaid\n{src}\n```\n\n" for n, src in CHARTS.items())
    head = "---\ntitle: {}\nsummary: Flowcharts.\n---\n\n"
    (docs / "index.md").write_text(head.format("Charts") + fences, encoding="utf-8")
    prose = "\n\n".join(f"Paragraph {i}. " + "The oven warms while the dough rests. " * 8 for i in range(12))
    (docs / "one.md").write_text(
        head.format("One")
        + f"## wide {{#wide}}\n\n```mermaid\n{CHARTS['wide']}\n```\n\n## After {{#after}}\n\n{prose}\n\n"
        + f"## Closed {{#closed}}\n\n<details id='shut'>\n<summary>More</summary>\n\n```mermaid\n{CHARTS['wide']}\n```\n\n</details>\n",
        encoding="utf-8",
    )
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=False)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist" / "standalone"


def _open(page, built: Path, name: str, size: dict[str, int]) -> None:
    page.set_viewport_size(size)
    page.goto((built / f"{name}.html").as_uri())
    page_quiet(page, timeout=60000)


def _press(page, title: str) -> None:
    """The first diagram's own button. Pressed in the page: a runner with a
    mouse hides the row until the figure is hovered."""
    page.evaluate('(t) => document.querySelector(`oku-diagram button[title="${t}"]`).click()', title)


def _resize(page, size: dict[str, int], down: bool) -> dict:
    page.set_viewport_size(size)
    until(
        page,
        f"() => ({READ})('wide').down === {str(down).lower()} && window.__okuBusy() === 0",
        what=f"the chart runs {'down' if down else 'across'} at {size['width']}px",
    )
    return page.evaluate(READ, "wide")


def test_a_wide_chart_turns_on_a_phone_and_the_rest_stay(built, page):
    _open(page, built, "index", PHONE)
    read = {n: page.evaluate(READ, n) for n in CHARTS}
    for n in TURNED:
        assert read[n]["turned"] and read[n]["down"], (n, read[n])
        assert read[n]["px"] >= FLOOR, (n, read[n])
        assert read[n]["w"] <= read[n]["room"] + 1, (n, read[n])
    for n in KEPT:
        assert not read[n]["turned"], (n, read[n])
    assert not read["small"]["down"], read["small"]
    assert read["small"]["px"] >= FLOOR, read["small"]
    # Held to 70vh, this one's words came out under the floor.
    assert read["tall"]["px"] >= FLOOR and read["tall"]["h"] > 0.7 * PHONE["height"], read["tall"]
    assert page.evaluate("() => document.documentElement.scrollWidth") <= PHONE["width"]
    assert page.evaluate(cli._VERIFY_PROBE) == []


def test_a_desk_width_page_draws_every_chart_as_written(built, page):
    page.add_init_script(COUNT_RENDERS)
    _open(page, built, "index", DESK)
    for n in CHARTS:
        assert not page.evaluate(READ, n)["turned"], n
    assert not page.evaluate(READ, "wide")["down"]
    assert page.evaluate("() => window.__renders") == len(CHARTS), "one hand-off a chart, as ever"


def test_the_source_and_the_copy_keep_the_authors_direction(built, page):
    page.add_init_script(
        "Object.defineProperty(navigator, 'clipboard', { value: { writeText: (t) => { window.__copied = t; return Promise.resolve(); } } });"
    )
    _open(page, built, "one", PHONE)
    assert page.evaluate(READ, "wide")["turned"]
    host = page.locator("oku-diagram").first
    _press(page, "Copy diagram source")
    until(page, "() => !!window.__copied", what="the source was copied")
    assert page.evaluate("() => window.__copied") == CHARTS["wide"]
    _press(page, "Toggle source / render")
    shown = host.locator(".okd-source").inner_text()
    assert "flowchart LR" in shown and "TB" not in shown


def test_turning_the_phone_there_and_back(built, page):
    page.add_init_script(COUNT_RENDERS)
    _open(page, built, "one", PHONE)
    first = page.evaluate(READ, "wide")
    assert first["down"]
    across = _resize(page, SIDEWAYS, False)
    assert not across["turned"]
    back = _resize(page, PHONE, True)
    assert back["px"] == pytest.approx(first["px"], abs=0.2)

    # A width that changes nothing about the direction draws nothing.
    before = page.evaluate("() => window.__renders")
    page.set_viewport_size({"width": 375, "height": 664})
    box_stable(page, "oku-diagram")
    page_quiet(page)
    assert page.evaluate("() => window.__renders") == before


def test_a_chart_drawn_wide_turns_when_the_window_narrows(built, page):
    _open(page, built, "one", DESK)
    assert _resize(page, PHONE, True)["px"] >= FLOOR
    assert not _resize(page, DESK, False)["turned"]


def test_a_theme_switch_keeps_the_direction(built, page):
    page.add_init_script(COUNT_RENDERS)
    _open(page, built, "one", PHONE)
    before = page.evaluate("() => window.__renders")
    after_rerender(page, lambda: page.evaluate("() => { applyTheme('dark', true); announceTheme(); }"))
    page_quiet(page)
    assert page.evaluate("() => document.documentElement.getAttribute('data-theme')") == "dark"
    got = page.evaluate(READ, "wide")
    assert got["turned"] and got["down"] and got["px"] >= FLOOR, got
    drawn = page.evaluate("() => window.__renders") - before
    assert drawn == page.locator("oku-diagram").count(), "the direction is known: one drawing each"


def test_a_larger_text_size_keeps_the_chart_in_its_column(built, page):
    page.add_init_script("localStorage.setItem('oku-text-scale', '1.25')")
    _open(page, built, "one", PHONE)
    got = page.evaluate(READ, "wide")
    assert got["turned"] and got["px"] >= FLOOR and got["w"] <= got["room"] + 1, got


def test_the_reader_keeps_their_place_when_a_chart_above_them_turns(built, page):
    """On a browser with no scroll anchoring, as on an iPhone: the redraw's
    new height is answered like any late figure's."""
    page.add_init_script(
        "window.__okuManualAnchor = true; document.addEventListener('DOMContentLoaded', () =>"
        " { document.documentElement.style.overflowAnchor = 'none'; });"
    )
    _open(page, built, "one", PHONE)
    page.evaluate(
        "() => document.getElementById('after').scrollIntoView({ block: 'start', behavior: 'instant' })"
    )
    top = "() => document.getElementById('after').getBoundingClientRect().top"
    before = page.evaluate(top)
    grew = page.evaluate(
        """async () => {
          const d = document.querySelector('oku-diagram'), h = d.offsetHeight;
          d._sizesKept.down = { width: 1e9, font: 0 };
          d._checkDirection();
          while (d._drawing) await new Promise((r) => setTimeout(r, 20));
          const grew = d.offsetHeight - h;
          await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
          return grew; }"""
    )
    assert abs(grew) > 100, "the drawing did not change height, so nothing was tested"
    assert page.evaluate(top) == pytest.approx(before, abs=1.5)


def test_a_chart_in_a_closed_disclosure_is_turned_when_it_opens(built, page):
    _open(page, built, "one", PHONE)
    page.evaluate("() => { document.getElementById('shut').open = true; }")
    page_quiet(page)
    got = page.evaluate(READ, "closed")
    assert got["turned"] and got["px"] >= FLOOR, got


def test_the_fullscreen_view_shows_the_same_drawing_and_gives_it_back(built, page):
    page.add_init_script(COUNT_RENDERS)
    _open(page, built, "one", PHONE)
    before = page.evaluate(READ, "wide")
    drawn = page.evaluate("() => window.__renders")
    _press(page, "Expand to fullscreen")
    page.wait_for_selector(".okt-lightbox oku-diagram[data-okd-turned] svg")
    box_stable(page, ".okt-lightbox oku-diagram .okd-render svg")
    fits = page.evaluate(
        "() => { const r = document.querySelector('.okt-lightbox oku-diagram .okd-render svg').getBoundingClientRect();"
        " return r.width > 0 && r.bottom <= innerHeight + 1 && r.right <= innerWidth + 1; }"
    )
    assert fits, "the turned chart fits the stage"
    page.keyboard.press("Escape")
    until(page, "() => !document.querySelector('.okt-lightbox.open')", what="the lightbox closed")
    page_quiet(page)
    assert page.evaluate(READ, "wide") == pytest.approx(before, abs=1)
    assert page.evaluate("() => window.__renders") == drawn, "opening and closing draws nothing"


def test_a_finger_opens_a_turned_chart_fullscreen(built, browser):
    """A real tap on a touch phone, where the row of buttons is drawn at
    rest: nothing over the button may take it."""
    phone = browser.new_page(viewport=PHONE, has_touch=True, is_mobile=True, device_scale_factor=2)
    try:
        phone.goto((built / "one.html").as_uri())
        page_quiet(phone, timeout=60000)
        assert phone.evaluate(READ, "wide")["turned"]
        phone.locator('oku-diagram button[title="Expand to fullscreen"]').first.tap(timeout=5000)
        phone.wait_for_selector(".okt-lightbox.open oku-diagram[data-okd-turned] svg")
    finally:
        phone.close()
