"""Pointing at a mark brings it forward and quietens the rest.

Every chart type that draws marks takes part in one mechanism,
`_wireMarkHighlight` in chrome.js: the mark under the pointer, or the one
Tab reached, gets `.okc-hl` along with every mark of its series, and the
stylesheet fades every other unit (a series group, a mark's own group, a
bare mark) by opacity. Before it, 32 of 53 chart types answered the
pointer with a reading and left the picture as it was.

The sweep is derived from `kit/schema/examples.json`, so a chart type
added tomorrow is held on the day it lands. A type with no mark at all
(one curve, read off its cursor) has nothing to bring forward, and is
skipped by measurement rather than by name. What each case asks:

- the hover lands, the host says so, and something ELSE fades: a class
  that changes while nothing on screen does is not a highlight;
- nothing moves, because opacity is the only thing that changes;
- leaving the chart takes the highlight away;
- Tab highlights, and a mouse click's focus alone does not;
- a tap never highlights, since a tap has no "leave" to undo it.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from oku import cli

from ._wait import frames, page_quiet, transitions_done

pytestmark = pytest.mark.browser

KIT = Path(__file__).resolve().parents[3] / "kit"
EXAMPLES = json.loads((KIT / "schema" / "examples.json").read_text(encoding="utf-8"))["charts"]
_JS = (KIT / "chrome.js").read_text(encoding="utf-8")
MARKS = _JS.split("var OKU_HL_MARKS = '", 1)[1].split("'", 1)[0]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("highlight") / "docs"
    docs.mkdir()
    body = ["---", "title: Highlight", "summary: One of every chart type.", "---", ""]
    for name in sorted(EXAMPLES):
        body += [
            f"## {name} " + "{#" + name + "}",
            "",
            "```oku-chart",
            json.dumps(EXAMPLES[name], separators=(",", ":")),
            "```",
            "",
        ]
    (docs / "page.md").write_text("\n".join(body), encoding="utf-8")
    (docs / "page.html").write_text(cli._stub_for("Highlight"), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist" / "standalone" / "page.html"


@pytest.fixture(scope="module")
def page(built, browser):
    pg = browser.new_page(viewport={"width": 1280, "height": 900})
    pg.goto(built.as_uri(), wait_until="load")
    page_quiet(pg)
    yield pg
    pg.close()


def _faded(page) -> None:
    """The quietening is a fade (`--dur-1`): read once it is over, however
    long a busy machine takes to draw it."""
    frames(page)
    transitions_done(page)


# A point on a mark of chart `id` that the pointer really reaches there
# (elementFromPoint names the mark or something inside it), after the
# section is scrolled into view. `marks` counts every mark the chart drew.
FIND = """([id, sel]) => {
  const sec = document.getElementById(id);
  // `instant`: the page scrolls smoothly by default, and a point read
  // while it is still moving names whatever is passing.
  const host = sec.querySelector('oku-chart');
  (host || sec).scrollIntoView({ block: 'center', behavior: 'instant' });
  const els = host ? [...host.querySelectorAll(sel)] : [];
  for (const [i, e] of els.slice(0, 16).entries()) {
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    for (let fy = 0.3; fy < 1; fy += 0.2) for (let fx = 0.3; fx < 1; fx += 0.2) {
      const x = r.left + r.width * fx, y = r.top + r.height * fy;
      if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) continue;
      const hit = document.elementFromPoint(x, y);
      if (hit === e || e.contains(hit)) return { x, y, i, marks: els.length };
    }
  }
  return { marks: els.length };
}"""

# The state the highlight leaves: the host flag, how many marks carry
# `.okc-hl`, the lowest opacity among units that do not hold the target,
# and the boxes of those units (to see that nothing moved).
STATE = """([id, sel, i]) => {
  const host = document.getElementById(id).querySelector('oku-chart');
  const target = host.querySelectorAll(sel)[i];
  const units = [...host.querySelectorAll(
    '.okc-series[data-series-idx], .okc-hl-group, ' + sel)]
    .filter((u) => !u.contains(target) && !target.contains(u));
  const rest = units.filter((u) => !u.classList.contains('okc-hl'));
  const op = (e) => { let o = 1; for (let n = e; n && n !== host; n = n.parentElement)
    o *= +getComputedStyle(n).opacity; return o; };
  return {
    on: host.classList.contains('okc-hl-on') || host.classList.contains('okc-hl-one'),
    hl: host.querySelectorAll('.okc-hl').length,
    targetHl: target.classList.contains('okc-hl'),
    targetOpacity: op(target),
    // Units of the target's own series are highlighted with it; only
    // the rest are expected to fade.
    faded: rest.length ? Math.min(...rest.map(op)) : null,
    units: rest.length,
    boxes: units.slice(0, 40).map((u) => { const r = u.getBoundingClientRect();
      return [r.x, r.y, r.width, r.height].map((v) => Math.round(v * 2) / 2).join(','); }),
  };
}"""


def _reachable(page) -> dict[str, dict]:
    got = {}
    for name in sorted(EXAMPLES):
        pt = page.evaluate(FIND, [name, MARKS])
        if pt.get("x") is not None:
            got[name] = pt
    return got


@pytest.fixture(scope="module")
def reachable(page):
    got = _reachable(page)
    # Vacuity guard: a page whose marks the pointer could not reach would
    # pass every case below by checking nothing.
    assert len(got) >= 45, sorted(set(EXAMPLES) - set(got))
    return got


def test_every_chart_with_marks_offers_one_the_pointer_reaches(page, reachable):
    # A chart that draws marks and has none under the pointer has marks
    # nothing can highlight. Only a chart with NO mark may sit out.
    unreached = {n: page.evaluate(FIND, [n, MARKS])["marks"] for n in EXAMPLES if n not in reachable}
    assert all(count == 0 for count in unreached.values()), unreached


@pytest.mark.parametrize("chart", sorted(EXAMPLES))
def test_hovering_a_mark_brings_it_forward_and_quietens_the_rest(page, reachable, chart):
    if chart not in reachable:
        pytest.skip(f"{chart} draws no mark; it is read off its cursor")
    page.mouse.move(2, 2)
    pt = page.evaluate(FIND, [chart, MARKS])
    before = page.evaluate(STATE, [chart, MARKS, pt["i"]])
    assert not before["on"], "a highlight was left on before the pointer arrived"
    page.mouse.move(pt["x"] - 12, pt["y"] - 12)
    page.mouse.move(pt["x"], pt["y"], steps=4)
    _faded(page)
    after = page.evaluate(STATE, [chart, MARKS, pt["i"]])
    assert after["targetOpacity"] > 0.9, after
    if after["units"]:
        # Something else really faded: another series, or, in a chart of
        # one series, the series' other marks.
        assert after["on"] and after["targetHl"], after
        assert after["faded"] is not None and after["faded"] < 0.6, after
    else:
        # A gauge's one value has nothing to stand out from, so the chart
        # does not say it is highlighting.
        assert not after["on"] and after["hl"] == 0, after
    assert after["boxes"] == before["boxes"], "the highlight moved something"
    page.mouse.move(2, 2)
    gone = page.evaluate(STATE, [chart, MARKS, pt["i"]])
    assert not gone["on"] and gone["hl"] == 0, gone


def test_a_chart_of_one_series_quietens_its_other_marks(page):
    # The shape that claimed a highlight and showed nothing: one series is
    # one group, so lighting the mark's group lit every mark.
    pt = page.evaluate(FIND, ["plot", MARKS])
    assert page.evaluate("() => document.getElementById('plot').querySelectorAll('.okc-series').length") == 1
    page.mouse.move(2, 2)
    page.mouse.move(pt["x"], pt["y"], steps=4)
    _faded(page)
    after = page.evaluate(STATE, ["plot", MARKS, pt["i"]])
    assert after["units"] > 0 and after["faded"] < 0.6, after
    page.mouse.move(2, 2)


FOCUSABLE = """([id, sel]) => {
  const host = document.getElementById(id).querySelector('oku-chart');
  if (!host) return -1;
  const m = [...host.querySelectorAll(sel)].find((e) => e.tabIndex >= 0);
  return m ? [...host.querySelectorAll(sel)].indexOf(m) : -1;
}"""


@pytest.mark.parametrize("chart", sorted(EXAMPLES))
def test_tab_highlights_and_a_mouse_focus_does_not(page, chart):
    i = page.evaluate(FOCUSABLE, [chart, MARKS])
    if i < 0:
        pytest.skip(f"{chart} has no focusable mark")
    page.mouse.move(2, 2)
    # Keyboard modality first, so the programmatic focus is :focus-visible
    # the way Tab's would be; the precondition is asserted, not assumed.
    page.keyboard.press("Shift")
    visible = page.evaluate(
        """([id, sel, i]) => { const m = document.getElementById(id)
             .querySelector('oku-chart').querySelectorAll(sel)[i];
           m.focus(); return m.matches(':focus-visible'); }""",
        [chart, MARKS, i],
    )
    assert visible, "the focus under test is not :focus-visible"
    state = page.evaluate(STATE, [chart, MARKS, i])
    assert (state["on"] and state["targetHl"]) if state["units"] else not state["on"], state
    page.evaluate("() => document.activeElement.blur()")
    assert not page.evaluate(STATE, [chart, MARKS, i])["on"]
    # A press focuses the mark too; once the pointer has left, that focus
    # alone must not highlight. A real press, because a script's focus()
    # is :focus-visible or not by the browser's own memory of the last key.
    pt = page.evaluate(FIND, [chart, MARKS])
    if pt.get("x") is not None:
        page.mouse.move(pt["x"], pt["y"])
        page.mouse.down()
        page.mouse.move(2, 2, steps=2)
        page.mouse.up()
        page.wait_for_timeout(50)
        assert not page.evaluate(
            "() => !!document.activeElement.closest('svg') && document.activeElement.matches(':focus-visible')"
        )
        assert not page.evaluate(STATE, [chart, MARKS, pt["i"]])["on"]
    page.evaluate("() => document.activeElement.blur()")


@pytest.fixture(scope="module")
def touch_page(built, browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    pg = ctx.new_page()
    pg.goto(built.as_uri(), wait_until="load")
    page_quiet(pg)
    yield pg
    ctx.close()


@pytest.mark.parametrize("chart", ["heatmap", "waffle", "beeswarm", "stream", "scatter"])
def test_a_tap_never_highlights(touch_page, chart):
    pt = touch_page.evaluate(FIND, [chart, MARKS])
    assert pt.get("x") is not None, pt
    touch_page.touchscreen.tap(pt["x"], pt["y"])
    touch_page.wait_for_timeout(50)
    state = touch_page.evaluate(STATE, [chart, MARKS, pt["i"]])
    # Precondition: the tap reached the chart (it opened the reading).
    opened = touch_page.evaluate(
        "(id) => !!document.getElementById(id).querySelector('.okc-tooltip.visible')", chart
    )
    assert opened, "the tap did not reach the mark"
    assert not state["on"] and state["hl"] == 0, state
