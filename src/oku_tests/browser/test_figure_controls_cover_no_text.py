"""A chart's or a diagram's controls never cover what the figure draws.

> "Mobilde code block köşelerindeki butonlar altındaki yazıyı kapatıyor
> okunmuyor. Desktopta da böyle olabilir bu problem" (the owner, 2026-12-08)

Code blocks were the case he saw; charts and diagrams were the rest of the
class. Their toolbar (reset, copy, PNG, configure, expand) was laid over the
figure's top-right corner, 30px buttons from 8px down, and that corner is
where a chart draws its title, its legend row and the top of its plot, and a
Mermaid diagram its first nodes. Measured on the kit's own docs: 92 buttons
over text at 1440 and 166 at 390, "Reset zoom" over the title "Chart sample
— cost vs. impact" among them.

The toolbar is a row of its own now, the figure's first child, above
whatever it draws, there whether its buttons are drawn or not.

Every case measures each toolbar button's box against every box of text the
figure draws (Range client rects of each text node, SVG and HTML alike,
clipped to the figure), for every chart type the schema has, the HTML bar
charts and a chart grid, and every Mermaid diagram type the docs show.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from oku import cli

from ._wait import measured, page_quiet, until

pytestmark = pytest.mark.browser

KIT = Path(__file__).resolve().parents[3] / "kit"
EXAMPLES = json.loads((KIT / "schema" / "examples.json").read_text(encoding="utf-8"))
CHART_TYPES = json.loads((KIT / "schema" / "page.schema.json").read_text(encoding="utf-8"))["$defs"]["chart"][
    "properties"
]["type"]["enum"]

# A title long enough to run into the corner the toolbar used to take, on
# every chart, so a chart whose example carries no title, or a short one,
# still has text up there.
TITLE = "Chart sample — cost vs. impact across every region"

DIAGRAMS = {
    "flowchart": EXAMPLES["blocks"]["diagram"]["src"],
    "sequence": "sequenceDiagram\n  participant Reader\n  participant Renderer\n"
    "  Reader->>Renderer: open page\n  Renderer-->>Reader: hydrated DOM",
    "state": "stateDiagram-v2\n  [*] --> Draft\n  Draft --> Review : submit\n  Review --> Draft : reject\n"
    "  Review --> Published : approve\n  Published --> [*]",
    "er": "erDiagram\n  PAGE ||--o{ BLOCK : contains\n  BLOCK ||--o{ INLINE : holds",
    "class": "classDiagram\n  class OkuRenderer {\n    +render(json)\n    -_renderBlock(b)\n  }\n"
    "  class OkuChart\n  OkuRenderer --> OkuChart",
    # The docs' own: a shorter one lays out 18,922 units wide at 1440 and
    # its text is drawn under a pixel high.
    "gantt": "gantt\n  title Q3 launch — content + ship\n  dateFormat YYYY-MM-DD\n  axisFormat %b %d\n  excludes weekends\n\n  section Discovery\n  Audit existing pages       :done,    a1, 2026-05-04, 5d\n  Customer interviews        :done,    a2, after a1, 6d\n  Define content pillars     :done,    a3, after a2, 3d\n\n  section Writing\n  Outline & approval         :active,  w1, after a3, 4d\n  Draft pillar pages         :         w2, after w1, 8d\n  Editorial review           :         w3, after w2, 4d\n\n  section Design & build\n  Page templates             :crit,    d1, after a3, 6d\n  Hero illustrations         :         d2, after d1, 5d\n  Build pages                :         d3, after w3, 7d\n\n  section Ship\n  QA across breakpoints      :crit,    s1, after d3, 3d\n  Soft launch                :milestone, s2, after s1, 0d\n  Public announcement        :milestone, s3, after s2, 1d",
    "pie": 'pie title Where time goes\n  "chrome.js" : 40\n  "chrome.css" : 25\n  "renderer.js" : 15\n'
    '  "cli.py" : 12\n  "docs" : 8',
    "journey": "journey\n  title Adopt the kit\n  section Setup\n    Discover repo : 4 : Author\n"
    "    Run init : 5 : Author\n  section Author\n    Add a page : 4 : Author",
    "mindmap": "mindmap\n  root((oku))\n    Authoring\n      JSON\n      Markdown\n    Runtime\n"
    "      chrome.js\n      renderer.js",
    "timeline": "timeline\n  title oku roadmap\n  section Foundations\n    2026-05-24 : P0 cleanup\n"
    "    2026-05-24 : P1 components\n  section Charts\n    2026-05-24 : P2 interactivity",
    "sankey": "sankey-beta\n\nVisitors,Signups,40\nVisitors,Bounced,60\nSignups,Activated,25\nSignups,Dropped,15",
}

FIGURES = [f"chart-{t}" for t in CHART_TYPES] + ["chart-grid"] + [f"diagram-{d}" for d in DIAGRAMS]


def _page_md() -> str:
    parts = ["---\ntitle: Figure controls\nsummary: A figure's controls never cover what it draws.\n---\n"]
    for t in CHART_TYPES:
        payload = {**EXAMPLES["charts"][t], "title": TITLE}
        parts.append(
            f"## {t} {{#chart-{t}}}\n\n```oku-chart\n{json.dumps(payload, ensure_ascii=False)}\n```\n"
        )
    grid = json.dumps(EXAMPLES["blocks"]["chart-grid"], ensure_ascii=False)
    parts.append(f"## grid {{#chart-grid}}\n\n```oku-chart-grid\n{grid}\n```\n")
    for name, src in DIAGRAMS.items():
        parts.append(f"## {name} {{#diagram-{name}}}\n\n```mermaid\n{src}\n```\n")
    return "\n".join(parts)


# (width, scheme, touch)
VIEWS = [
    (1440, "light", False),
    (1440, "dark", False),
    (390, "light", True),
    (390, "dark", True),
]

HOSTS = "oku-chart, oku-diagram, .bar-chart"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("figure-controls") / "docs"
    docs.mkdir()
    (docs / "kit.json").write_text('{"rebuild_command": false}', encoding="utf-8")
    (docs / "page.md").write_text(_page_md(), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist" / "standalone" / "page.html"


def _section(fig: str) -> str:
    return f"document.getElementById({fig!r}).closest('section')"


@pytest.fixture(scope="module", params=VIEWS, ids=lambda v: f"{v[0]}-{v[1]}-{'touch' if v[2] else 'desk'}")
def view(request, built, browser):
    width, scheme, touch = request.param
    context = browser.new_context(
        viewport={"width": width, "height": 900}, color_scheme=scheme, has_touch=touch
    )
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    page = context.new_page()
    if touch:
        # Headless chromium reports a mouse whatever the context says; the
        # kit's touch rules key off these media features.
        context.new_cdp_session(page).send(
            "Emulation.setEmulatedMedia",
            {
                "features": [
                    {"name": "hover", "value": "none"},
                    {"name": "any-hover", "value": "none"},
                    {"name": "pointer", "value": "coarse"},
                    {"name": "any-pointer", "value": "coarse"},
                ]
            },
        )
    page.goto(built.as_uri(), wait_until="load")
    page_quiet(page)
    if touch:
        assert page.evaluate("() => matchMedia('(hover: none) and (pointer: coarse)').matches"), (
            "the touch emulation did not take; this view would assert nothing about a phone"
        )
    # Every figure drawn and carrying its toolbar; Mermaid draws last.
    figures = json.dumps(FIGURES)
    until(
        page,
        f"""() => {figures}.every((id) => {{
          const hosts = [...document.getElementById(id).closest('section').querySelectorAll({json.dumps(HOSTS)})];
          return hosts.length > 0 && hosts.every((h) => h.querySelector(':scope > .okt-bar button')
            && (h.tagName !== 'OKU-DIAGRAM' || h.querySelector('.okd-render svg')));
        }})""",
        timeout=60000,
        what="every figure drawn with its toolbar",
    )
    yield page, touch
    context.close()


# Every toolbar button of every figure in a section against every box of
# text that figure draws, clipped to the figure.
MEASURE = """(section) => {
  const shown = (e) => {
    const s = getComputedStyle(e), r = e.getBoundingClientRect();
    return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0;
  };
  const hosts = [...section.querySelectorAll(%s)].filter((h) => !h.parentElement.closest('oku-chart, oku-diagram, .bar-chart'));
  const out = { hosts: hosts.length, controls: [], texts: 0, overlaps: [], barText: [] };
  for (const host of hosts) {
    const bar = host.querySelector(':scope > .okt-bar');
    const controls = bar ? [...bar.querySelectorAll('button')].filter(shown) : [];
    out.barText.push(bar ? bar.textContent : null);
    const hb = host.getBoundingClientRect();
    const texts = [];
    const walk = document.createTreeWalker(host, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!/\\S/.test(n.data)) continue;
      const el = n.parentElement;
      if (!el || (bar && bar.contains(el))) continue;
      if (el.closest('script, style, title, desc, defs, [hidden], .okd-source')) continue;
      if (!shown(el)) continue;
      let op = 1;
      for (let a = el; a && a !== host.parentElement; a = a.parentElement) op *= +getComputedStyle(a).opacity;
      if (op < 0.05) continue;
      const range = document.createRange();
      range.selectNodeContents(n);
      let rects = [...range.getClientRects()];
      if (!rects.length) rects = [el.getBoundingClientRect()];
      for (const r of rects) {
        const c = { l: Math.max(r.left, hb.left), t: Math.max(r.top, hb.top),
                    r: Math.min(r.right, hb.right), b: Math.min(r.bottom, hb.bottom) };
        if (c.r - c.l > 0.5 && c.b - c.t > 0.5) texts.push({ ...c, text: n.data.trim().slice(0, 30) });
      }
    }
    out.texts += texts.length;
    const hit = (a, b) => a.l < b.r - 0.5 && b.l < a.r - 0.5 && a.t < b.b - 0.5 && b.t < a.b - 0.5;
    for (const e of controls) {
      const r = e.getBoundingClientRect();
      const c = { l: r.left, t: r.top, r: r.right, b: r.bottom };
      out.controls.push({ label: e.getAttribute('aria-label'), w: r.width, h: r.height,
                          op: +getComputedStyle(bar).opacity });
      for (const x of texts) if (hit(c, x)) out.overlaps.push({ control: e.getAttribute('aria-label'), over: x.text });
    }
  }
  return out;
}""" % json.dumps(HOSTS)


def _show(page, touch: bool, fig: str) -> None:
    """At the desk the toolbar comes with the pointer, so put it on the figure."""
    host = page.locator(f"#{fig}").locator("xpath=ancestor-or-self::section").locator(HOSTS).first
    # Clear of the band across the top, and in one step. A corner under the
    # band is one `hover` scrolls out itself, and the page scrolls smoothly:
    # the pointer was put down on an edge still moving, and on a busy
    # machine the figure had left it before the toolbar came.
    host.evaluate(
        "(h) => scrollTo({ top: scrollY + h.getBoundingClientRect().top - 120, behavior: 'instant' })"
    )
    if not touch:
        # Where a reader reaching for the toolbar puts the pointer: the
        # figure's top corner, not a mark whose reading would cover it.
        host.hover(position={"x": 4, "y": 4})
        until(
            page,
            f"() => [...{_section(fig)}.querySelectorAll('.okt-bar')].slice(0, 1)"
            ".every((b) => +getComputedStyle(b).opacity > 0.99)",
            what=f"{fig}: the toolbar shown on hover",
        )


@pytest.mark.parametrize("fig", ["chart-chord", "chart-sankey", "chart-line", "chart-radar"])
def test_the_pointer_is_put_down_on_a_figure_that_stands_still(view, fig):
    """What failed now and then on CI, made to happen: the figure's corner
    under the band, on a slow machine."""
    page, touch = view
    if touch:
        pytest.skip("no pointer")
    host = page.locator(f"#{fig}").locator("xpath=ancestor-or-self::section").locator(HOSTS).first
    cdp = page.context.new_cdp_session(page)
    try:
        for under in (20, 40):
            page.mouse.move(1, 1)
            host.evaluate(
                "(h, y) => scrollTo({ top: scrollY + h.getBoundingClientRect().top - y, behavior: 'instant' })",
                under,
            )
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 6})
            _show(page, touch, fig)
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
            assert host.evaluate("(h) => h.matches(':hover')"), under
    finally:
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})


@pytest.mark.parametrize("fig", FIGURES)
def test_no_control_covers_what_the_figure_draws(view, fig):
    page, touch = view
    _show(page, touch, fig)
    got = measured(page, f"() => ({MEASURE})({_section(fig)})")
    assert got["hosts"], f"{fig}: no figure found"
    assert got["texts"], f"{fig}: the figure drew no text to cover; this case would assert nothing"
    assert got["controls"], f"{fig}: no toolbar button drawn"
    assert not got["overlaps"], f"{fig}: {len(got['overlaps'])} controls over text: {got['overlaps'][:4]}"


@pytest.mark.parametrize("fig", ["chart-line", "chart-bar", "diagram-flowchart"])
def test_the_toolbar_adds_no_text(view, fig):
    """Its buttons are drawn icons with a name, and nothing in it is the
    document's words: find and a copy of the page read the figure only."""
    page, _ = view
    got = measured(page, f"() => ({MEASURE})({_section(fig)})")
    assert got["barText"] and all(t == "" for t in got["barText"]), got["barText"]


def test_touch_targets_take_a_finger(view):
    page, touch = view
    if not touch:
        pytest.skip("a desk view")
    small = []
    for fig in ["chart-line", "chart-donut", "chart-bar", "chart-grid", "diagram-flowchart"]:
        got = measured(page, f"() => ({MEASURE})({_section(fig)})")
        small += [
            (fig, c["label"], round(c["w"]), round(c["h"]))
            for c in got["controls"]
            if c["w"] < 44 or c["h"] < 44
        ]
        # On a phone there is no pointer to bring them, so they are drawn.
        assert all(c["op"] > 0.99 for c in got["controls"]), (fig, got["controls"])
    assert not small, f"touch targets under 44px: {small}"


@pytest.mark.parametrize("fig", ["chart-line", "chart-bar", "diagram-flowchart"])
def test_the_pointer_bringing_the_toolbar_moves_nothing(view, fig):
    page, touch = view
    if touch:
        pytest.skip("no pointer on a phone")
    boxes = f"""() => [...{_section(fig)}.querySelectorAll({json.dumps(HOSTS + ", svg")})].map((e) => {{
        const r = e.getBoundingClientRect(); return [r.left, r.top + scrollY, r.width, r.height].map(Math.round); }})"""
    page.locator(f"#{fig}").scroll_into_view_if_needed()
    page.mouse.move(2, 2)
    before = measured(page, boxes)
    _show(page, touch, fig)
    after = measured(page, boxes)
    assert before == after, f"{fig}: hover moved the figure: {before} -> {after}"


def test_the_toolbar_works_from_the_keyboard(view):
    page, _ = view
    page.mouse.move(2, 2)
    chart = f"{_section('chart-line')}.querySelector('oku-chart')"
    page.evaluate(f"() => {chart}.querySelector(\"[aria-label='Copy data (TSV)']\").focus()")
    until(
        page,
        f"() => +getComputedStyle({chart}.querySelector('.okt-bar')).opacity > 0.99",
        what="focus brought the toolbar",
    )
    page.keyboard.press("Enter")
    until(
        page,
        "() => navigator.clipboard.readText().then((t) => t.startsWith('series\\t'))",
        what="Enter copied the chart's data",
    )
    diagram = f"{_section('diagram-flowchart')}.querySelector('oku-diagram')"
    page.evaluate(f"() => {diagram}.querySelector(\"[aria-label='Toggle source / render']\").focus()")
    page.keyboard.press("Space")
    until(page, f"() => {diagram}.classList.contains('okd-source-mode')", what="Space showed the source")
    page.keyboard.press("Space")
    until(page, f"() => !{diagram}.classList.contains('okd-source-mode')", what="Space drew it again")
