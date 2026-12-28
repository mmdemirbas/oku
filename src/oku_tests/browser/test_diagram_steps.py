"""A diagram followed step by step, as the reader meets it.

The first half holds `oku.diagram_steps`, which reads a path's names from
the Mermaid source for `oku check`, against the drawing: every box and
arrow it reads in the samples is one the page can light, and it reads
every arrow that is drawn. The second half is the control itself.
"""

from __future__ import annotations

import argparse
import http.server
import json
import os
import re
import subprocess
import sys
import threading
from collections import Counter
from pathlib import Path

import pytest

from oku import cli
from oku import diagram_steps as steps

from .._step_samples import SAMPLES, SEQUENCE
from ._menu import open_menu
from ._trees import tree_url
from ._wait import page_quiet, until
from .test_pdf import _on, _sheets, _squash, pdf_pages_runs

pytestmark = pytest.mark.browser

SENTENCES = ["Müşteri sepeti onaylar.", "Site tutarı bildirir, **sonra** bekler.", "Paket yola çıkar."]
FLOW = {
    "src": "flowchart LR\n" + "".join(f"  N{i}[Durak {i}] --> N{i + 1}[Durak {i + 1}]\n" for i in range(5)),
    "steps": [
        {"path": ["N0", "N1"], "text": SENTENCES[0]},
        {"path": ["N1", "N2", "N3"], "text": SENTENCES[1]},
        {"path": ["N5"], "text": SENTENCES[2]},
    ],
}
WIDE = {
    "src": "sequenceDiagram\n"
    + "".join(f"  participant P{i} as Service {i}\n" for i in range(7))
    + "".join(f"  P{i}->>P{i + 1}: hand the order on\n" for i in range(6)),
    "steps": [{"path": [1], "text": "First."}, {"path": [6], "text": "Last."}],
}


def _fence(payload: dict) -> str:
    return "```oku-diagram\n" + json.dumps(payload, ensure_ascii=False) + "\n```\n"


def _steps_of(src: str) -> tuple[list[dict], list[tuple[str, str]]]:
    """A step for every box the source names, then for every joined pair."""
    g = steps.read(src)
    assert g is not None
    pairs = list(dict.fromkeys((e.start, e.end) for e in g.edges if e.start in g.nodes and e.end in g.nodes))
    paths = [[n] for n in g.nodes] + [list(p) for p in pairs]
    return [{"path": p, "text": "s"} for p in paths], pairs


def _build(root: Path, pages: dict[str, tuple[str, str]]) -> Path:
    for name, (front, body) in pages.items():
        (root / f"{name}.md").write_text(
            f"---\nlazy_figures: false\n{front}\n---\n\n{body}", encoding="utf-8"
        )
    cwd = os.getcwd()
    os.chdir(root)
    try:
        assert cli.cmd_init(argparse.Namespace()) in (0, None)
        assert cli.cmd_build(argparse.Namespace(clean=False, allow_errors=False)) == 0
    finally:
        os.chdir(cwd)
    return root / "dist"


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    kinds = "".join(
        f"## {name} {{#k-{name}}}\n\nWords.\n\n" + _fence({"src": src, "steps": _steps_of(src)[0]}) + "\n"
        for name, src in SAMPLES.items()
    )
    kinds += "## sequence {#k-sequence}\n\nWords.\n\n" + _fence(
        {"src": SEQUENCE, "steps": [{"path": [n], "text": "s"} for n in range(1, 7)]}
    )
    kinds += "\n## none {#k-none}\n\nWords.\n\n" + _fence(
        {"src": 'pie\n  "a" : 1\n  "b" : 2', "steps": [{"path": ["a"], "text": "Only a sentence."}]}
    )
    kinds += "\n## picks {#k-picks}\n\nWords.\n\n" + _fence(
        {
            "src": "flowchart LR\n  A -->|yes| B\n  A e1@-->|no| B\n  B --> C",
            "steps": [
                {"path": p, "text": "s"}
                for p in (["A", "B"], ["A", "yes", "B"], ["A", "e1", "B"], ["C", "B"], ["B", "C", "B"], ["Q"])
            ],
        }
    )
    page = (
        "## Yol {#yol}\n\nSözler.\n\n"
        + _fence(FLOW)
        + "\n*Sipariş yolu* {#sekil}\n\n## Uzun {#uzun}\n\nSözler.\n\n"
        + _fence(WIDE)
        + "\n## Son {#son}\n\n"
        + "Bir paragraf.\n\n" * 30
    )
    return _build(
        tmp_path_factory.mktemp("steps"),
        {"p": ("title: T\nlang: tr", page), "k": ("title: K\nlang: en", kinds)},
    )


LIT = """([id, n]) => {
  const d = document.querySelector('#' + id + ' oku-diagram'), svg = d.querySelector('.okd-render svg');
  d._steps.step(n);
  const of = (v) => [...svg.querySelectorAll('[data-okd-step="' + v + '"]')];
  return { lit: of('lit').filter((e) => e.matches('.node, .cluster, .statediagram-cluster, .architecture-service, .architecture-groups > *, circle.commit')).length,
    lines: of('line').length, off: of('off').length, words: of('lit').map((e) => e.textContent.trim()).filter(Boolean) };
}"""


@pytest.fixture(scope="module")
def kinds(browser, dist):
    with tree_url(dist, "standalone") as url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(url.format("k"))
        page_quiet(page)
        yield page
        page.close()


@pytest.mark.parametrize("name", SAMPLES)
def test_the_source_and_the_drawing_name_the_same_things(kinds, name) -> None:
    all_steps, pairs = _steps_of(SAMPLES[name])
    g = steps.read(SAMPLES[name])
    many = Counter((e.start, e.end) for e in g.edges)
    boxes = len(all_steps) - len(pairs)
    for n, step in enumerate(all_steps, 1):
        got = kinds.evaluate(LIT, [f"k-{name}", n])
        path = step["path"]
        if n <= boxes:
            # A C4 boundary has no element of its own to light.
            if not (name == "c4" and path == ["sb"]):
                assert got["lit"] >= 1, f"{name}: nothing is drawn for the box {path}"
            assert got["lines"] == 0
        elif "[*]" not in path:
            assert got["lines"] == many[tuple(path)], f"{name}: {path} lit {got['lines']} arrows"
        else:
            assert got["lines"] >= 1
    # And the source reader missed no arrow that is drawn (a note's
    # tether is the one that is not an arrow).
    drawn = kinds.evaluate(
        """(id) => document.querySelectorAll('#' + id + ' .okd-render svg :is(path[data-edge]:not(.note-edge), .architecture-edges > g, .commit-arrows > path)').length""",
        f"k-{name}",
    )
    if name != "c4":
        assert drawn == len(g.edges)


def test_the_words_on_a_lit_arrow_are_read(kinds) -> None:
    """Asked of every ancestor too: a part inside a part stepped back
    under a label that was itself lit."""
    faint = """([id, n]) => {
      const d = document.querySelector('#' + id + ' oku-diagram');
      d._steps.step(n);
      const seen = (e) => { for (; e && e.tagName !== 'svg'; e = e.parentElement) if (e.getAttribute('data-okd-step') === 'off') return false; return true; };
      return [...d.querySelectorAll('.okd-render [data-okd-step="lit"] *')]
        .filter((e) => !e.children.length && e.textContent.trim() && !seen(e)).map((e) => e.textContent);
    }"""
    for name, src in SAMPLES.items():
        for n in range(1, len(_steps_of(src)[0]) + 1):
            assert kinds.evaluate(faint, [f"k-{name}", n]) == [], f"{name}, step {n}"
    n = 1 + next(i for i, s in enumerate(_steps_of(SAMPLES["class"])[0]) if s["path"] == ["Animal", "Leg"])
    assert {"1", "n", "has"} <= set(kinds.evaluate(LIT, ["k-class", n])["words"])


def test_a_message_brings_its_words_its_number_and_its_two_ends(kinds) -> None:
    got = kinds.evaluate(LIT, ["k-sequence", 4])
    assert got["lines"] == 1
    assert {"four", "lines", "4", "Ali", "C"} <= set(got["words"]), got
    assert "B" not in got["words"] and "five" not in got["words"]
    # The loop the second message stands in does not step back; its number does show.
    kinds.evaluate(LIT, ["k-sequence", 2])
    assert (
        kinds.locator('#k-sequence [data-et="control-structure"]').get_attribute("data-okd-step") == "around"
    )
    kinds.evaluate(LIT, ["k-sequence", 6])
    assert kinds.locator('#k-sequence [data-et="control-structure"]').get_attribute("data-okd-step") == "off"


def test_two_arrows_between_one_pair_one_of_them_and_an_arrow_back(kinds) -> None:
    got = [kinds.evaluate(LIT, ["k-picks", n]) for n in range(1, 7)]
    assert [g["lines"] for g in got] == [2, 1, 1, 1, 1, 0]
    assert "yes" in got[1]["words"] and "no" not in got[1]["words"]
    assert "no" in got[2]["words"] and "yes" not in got[2]["words"]
    # A path that names nothing dims nothing.
    assert got[5]["off"] == 0


def test_a_lit_box_brings_what_is_in_it(kinds) -> None:
    g = steps.read(SAMPLES["flowchart"])
    kinds.evaluate(LIT, ["k-flowchart", g.nodes.index("SG") + 1])
    states = kinds.evaluate(
        """() => Object.fromEntries([...document.querySelectorAll('#k-flowchart g.node')].map((n) => [n.textContent.trim(), n.getAttribute('data-okd-step')]))"""
    )
    assert states["C_1"] == states["d-2"] == "around" and states["Bir"] == "off"
    kinds.evaluate(LIT, ["k-flowchart", g.nodes.index("C_1") + 1])
    assert kinds.locator("#k-flowchart g.cluster").get_attribute("data-okd-step") == "around"


def test_a_type_with_no_route_shows_its_sentences_as_a_list(kinds) -> None:
    bar = kinds.locator("#k-none .okd-steps")
    assert bar.locator("ol li").inner_text() == "Only a sentence." and bar.locator("ol").is_visible()
    assert bar.locator("button:visible").count() == 0


def _open(browser, dist, mode="standalone", **context):
    cm = tree_url(dist, mode)
    url = cm.__enter__()
    ctx = browser.new_context(**{"viewport": {"width": 1280, "height": 900}, **context})
    page = ctx.new_page()
    page.goto(url.format("p"))
    page_quiet(page)
    return page, lambda: (ctx.close(), cm.__exit__(None, None, None))


STATE = """() => {
  const d = document.querySelector('#yol oku-diagram') || document.querySelector('.okt-lightbox oku-diagram');
  const bar = d._steps.bar, svg = d.querySelector('.okd-render svg');
  const r = bar.querySelector('.okd-steps-next').getBoundingClientRect();
  return { say: bar.querySelector('p').textContent, at: d._steps.step(), stepping: svg.hasAttribute('data-okd-stepping'),
    lit: [...svg.querySelectorAll('.node[data-okd-step="lit"]')].map((n) => n.textContent.trim()).sort(),
    lines: svg.querySelectorAll('[data-okd-step="line"]').length, next: bar.querySelector('.okd-steps-next').textContent,
    x: Math.round(r.left), y: Math.round(r.top + scrollY), h: Math.round(bar.getBoundingClientRect().height),
    focus: document.activeElement.className, scroll: Math.round(scrollY),
    page: document.documentElement.scrollWidth - document.documentElement.clientWidth };
}"""


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_the_reader_walks_the_route_and_leaves_it(browser, dist, mode) -> None:
    page, close = _open(browser, dist, mode)
    try:
        rest = page.evaluate(STATE)
        assert (rest["at"], rest["stepping"], rest["say"], rest["next"]) == (
            0,
            False,
            "Adım adım izle",
            "Başlat",
        )
        bar = page.locator("#yol .okd-steps")
        assert (
            bar.locator(".okd-steps-back").is_disabled() and not bar.locator(".okd-steps-whole").is_visible()
        )
        go = bar.locator(".okd-steps-next")
        go.click()
        one = page.evaluate(STATE)
        assert (
            one["say"] == f"1 / 3 {SENTENCES[0]}"
            and one["lit"] == ["Durak 0", "Durak 1"]
            and one["lines"] == 1
        )
        go.click()
        two = page.evaluate(STATE)
        assert (
            two["say"] == "2 / 3 Site tutarı bildirir, sonra bekler."
            and two["lines"] == 2
            and len(two["lit"]) == 3
        )
        assert bar.locator("p strong").inner_text() == "sonra"
        go.click()
        three = page.evaluate(STATE)
        assert three["lit"] == ["Durak 5"] and three["next"] == "Tamamı"
        # Nothing the reader presses moves while they press it.
        assert {(s["x"], s["y"], s["h"], s["scroll"]) for s in (rest, one, two, three)} == {
            (rest["x"], rest["y"], rest["h"], rest["scroll"])
        }
        bar.locator(".okd-steps-back").click()
        bar.locator(".okd-steps-whole").click()
        end = page.evaluate(STATE)
        assert (end["at"], end["stepping"], end["lit"]) == (0, False, [])
        assert page.locator("#yol .okd-render [data-okd-step]").count() == 0
        assert "okd-steps-next" in end["focus"]
    finally:
        close()


def test_the_rest_steps_back_and_the_lit_takes_the_accent(browser, dist) -> None:
    page, close = _open(browser, dist)
    try:
        page.locator("#yol .okd-steps-next").click()
        until(
            page,
            """() => { const o = (s) => +getComputedStyle(document.querySelector('#yol .okd-render [data-okd-step="' + s + '"]')).opacity;
              return o('off') < 0.3 && o('lit') === 1 && o('line') === 1; }""",
            what="the rest stepped back",
        )
        got = page.evaluate(
            """() => { const svg = document.querySelector('#yol .okd-render svg'), line = svg.querySelector('[data-okd-step="line"]');
              const probe = document.createElement('i'); probe.style.color = 'var(--accent)'; document.body.append(probe);
              const head = svg.querySelector('[id="' + line.getAttribute('marker-end').slice(5, -1) + '"] > *');
              return { accent: getComputedStyle(probe).color, line: getComputedStyle(line).stroke, head: getComputedStyle(head).fill,
                box: getComputedStyle(svg.querySelector('.node[data-okd-step="lit"] > rect')).stroke }; }"""
        )
        assert got["line"] == got["head"] == got["box"] == got["accent"]
    finally:
        close()


def test_the_arrow_keys_walk_it_and_the_focus_stays(browser, dist) -> None:
    page, close = _open(browser, dist)
    try:
        page.locator("#yol .okd-steps-next").focus()
        for _ in range(5):
            page.keyboard.press("ArrowRight")
        got = page.evaluate(STATE)
        assert got["at"] == 3 and "okd-steps-next" in got["focus"]
        for _ in range(3):
            page.keyboard.press("ArrowLeft")
        got = page.evaluate(STATE)
        assert got["at"] == 0 and "okd-steps-next" in got["focus"]
        page.keyboard.press("Enter")
        page.keyboard.press("Shift+Tab")
        page.keyboard.press(
            "Shift+Tab" if "whole" not in page.evaluate("document.activeElement.className") else "Tab"
        )
        page.locator("#yol .okd-steps-back").focus()
        page.keyboard.press("Enter")
        got = page.evaluate(STATE)
        assert got["at"] == 0 and "okd-steps-next" in got["focus"], "a dead button kept the focus"
        assert page.locator("#yol .okd-steps p").get_attribute("aria-live") == "polite"
    finally:
        close()


def test_the_step_survives_a_new_drawing(browser, dist) -> None:
    page, close = _open(browser, dist)
    try:
        page.locator("#yol .okd-steps-next").click()
        page.locator("#yol .okd-steps-next").click()
        before = page.locator("#yol .okd-render svg").get_attribute("id")
        page.evaluate("() => { applyTheme('dark', false); announceTheme(); }")
        until(
            page,
            "() => { const s = document.querySelector('#yol .okd-render svg'); return s && s.id !== %s && s.hasAttribute('data-okd-stepping'); }"
            % json.dumps(before),
            what="the new drawing shows the step",
        )
        got = page.evaluate(STATE)
        assert got["at"] == 2 and got["lines"] == 2 and got["say"].startswith("2 / 3")
    finally:
        close()


def test_it_turns_on_a_phone_with_the_step_lit(browser, dist) -> None:
    page, close = _open(browser, dist, has_touch=True, is_mobile=True)
    try:
        page.locator("#yol .okd-steps-next").click()
        page.set_viewport_size({"width": 390, "height": 664})
        until(
            page,
            "() => document.querySelector('#yol oku-diagram').hasAttribute('data-okd-turned') && document.querySelector('#yol .okd-render svg[data-okd-stepping]')",
            what="turned, and still on its step",
        )
        got = page.evaluate(STATE)
        assert got["lit"] == ["Durak 0", "Durak 1"] and got["page"] <= 0
        sizes = page.evaluate(
            "() => [...document.querySelectorAll('#yol .okd-steps button')].map((b) => { const r = b.getBoundingClientRect(); return [r.width, r.height]; })"
        )
        assert all(w >= 44 and h >= 44 for w, h in sizes), sizes
    finally:
        close()


@pytest.mark.parametrize("scale", [1, 1.25])
def test_a_wide_one_scrolls_in_its_own_box_to_the_lit_part(browser, dist, scale) -> None:
    page, close = _open(browser, dist, viewport={"width": 390, "height": 664}, has_touch=True, is_mobile=True)
    try:
        page.evaluate(f"() => localStorage.setItem('oku-text-scale', '{scale}')")
        page.reload()
        page_quiet(page)
        page.locator("#uzun .okd-steps").scroll_into_view_if_needed()
        at = page.evaluate("() => scrollY")
        page.evaluate(
            "() => { for (let i = 0; i < 2; i++) document.querySelector('#uzun .okd-steps-next').click(); }"
        )
        until(
            page,
            """() => { const b = document.querySelector('#uzun .okd-render').getBoundingClientRect(), l = document.querySelector('#uzun [data-okd-step="line"]').getBoundingClientRect();
              return l.left >= b.left && l.right <= b.right; }""",
            what="the lit message is in view",
        )
        assert page.evaluate("() => scrollY") == at
        assert (
            page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            <= 0
        )
    finally:
        close()


def test_it_is_walked_in_fullscreen_and_comes_back_with_its_step(browser, dist) -> None:
    page, close = _open(browser, dist)
    try:
        page.locator("#yol .okd-steps-next").click()
        page.locator("#yol oku-diagram").hover()
        page.locator("#yol .okt-bar button").last.click()
        box = page.locator(".okt-lightbox.open")
        go = box.locator(".okd-steps-next")
        go.click()
        got = page.evaluate(STATE)
        assert got["at"] == 2 and got["lines"] == 2
        r = go.bounding_box()
        assert r["y"] + r["height"] <= 900 and r["y"] > 600, "the buttons are under the stage"
        # The keys walk the steps here too; on the stage they pan.
        page.keyboard.press("ArrowRight")
        assert page.evaluate(STATE)["at"] == 3
        page.keyboard.press("Escape")
        assert page.locator("#yol .okd-steps").count() == 1
        got = page.evaluate(STATE)
        assert got["at"] == 3 and got["lit"] == ["Durak 5"]
        order = page.evaluate(
            "() => [...document.querySelector('#yol oku-diagram').children].map((c) => c.className)"
        )
        assert order.index("okd-steps") < next(i for i, c in enumerate(order) if c.startswith("okt-bar"))
    finally:
        close()


def test_the_caption_and_its_number_are_the_figure_s(browser, dist) -> None:
    page, close = _open(browser, dist)
    try:
        assert page.locator("#yol .okd-caption").inner_text() == "Şekil 1. Sipariş yolu"
        assert page.locator("#sekil").evaluate("(e) => e.tagName") == "OKU-DIAGRAM"
    finally:
        close()


def test_an_editor_s_update_keeps_the_step(browser, dist) -> None:
    page, close = _open(browser, dist)
    try:
        for _ in range(2):
            page.locator("#yol .okd-steps-next").click()
        edited = json.loads(json.dumps(FLOW, ensure_ascii=False))
        edited["steps"][1]["text"] = "Site bekliyor."
        body = "## Yol {#yol}\n\nSözler.\n\n" + _fence(edited)
        model = cli.md_to_v2_page("---\ntitle: T\nlang: tr\nlazy_figures: false\n---\n\n" + body)
        page.evaluate("(p) => { new OkuRenderer({}).update(p); }", model)
        until(
            page,
            "() => document.querySelector('#yol .okd-render svg[data-okd-stepping]')",
            what="drawn again",
        )
        got = page.evaluate(STATE)
        assert got["at"] == 2 and got["say"] == "2 / 3 Site bekliyor."
    finally:
        close()


def test_the_picture_is_of_the_step_on_screen(browser, dist) -> None:
    """The PNG button's own copy: the colours are written out, not named."""
    page, close = _open(browser, dist)
    try:
        page.locator("#yol .okd-steps-next").click()
        until(
            page,
            """() => +getComputedStyle(document.querySelector('#yol .okd-render [data-okd-step="off"]')).opacity < 0.23""",
            what="the rest stepped back",
        )
        page.evaluate(
            """() => { const real = XMLSerializer.prototype.serializeToString; window.__xml = '';
              XMLSerializer.prototype.serializeToString = function (n) { return (window.__xml = real.call(this, n)); }; }"""
        )
        page.locator("#yol oku-diagram").hover()
        with page.expect_download() as got:
            page.locator("#yol .okt-bar button").nth(2).click()
        assert got.value.suggested_filename.endswith(".png")
        xml = page.evaluate("() => window.__xml")
        lit = re.search(r"<marker[^>]*-lit\".*?</marker>", xml, re.S)
        assert lit and "var(" not in lit.group(0)
        assert re.search(r"opacity: ?0\.22", xml)
    finally:
        close()


def test_paper_gets_the_whole_diagram_and_a_numbered_list(browser, dist) -> None:
    page, close = _open(browser, dist)
    try:
        page.locator("#yol .okd-steps-next").click()
        page.emulate_media(media="print")
        got = page.evaluate(
            """() => { const d = document.querySelector('#yol oku-diagram'), ol = d.querySelector('ol');
              return { ops: [...d.querySelectorAll('.okd-render [data-okd-step]')].map((e) => getComputedStyle(e).opacity),
                buttons: [...d.querySelectorAll('.okd-steps button, .okd-steps p')].filter((b) => b.getClientRects().length).length,
                tops: [...ol.children].map((l) => Math.round(l.getBoundingClientRect().top)), seen: getComputedStyle(ol).visibility,
                mark: getComputedStyle(ol.firstElementChild).listStyleType,
                under: ol.getBoundingClientRect().top >= d.querySelector('.okd-render').getBoundingClientRect().bottom }; }"""
        )
        assert set(got["ops"]) == {"1"} and got["buttons"] == 0 and got["seen"] == "visible" and got["under"]
        assert got["mark"] == "decimal" and got["tops"] == sorted(set(got["tops"])) and len(got["tops"]) == 3
    finally:
        close()


def test_reduced_motion_steps_without_a_transition(browser, dist) -> None:
    page, close = _open(browser, dist, reduced_motion="reduce")
    try:
        page.locator("#yol .okd-steps-next").click()
        assert (
            page.evaluate(
                """() => parseFloat(getComputedStyle(document.querySelector('#yol .okd-render [data-okd-step="off"]')).transitionDuration)"""
            )
            <= 0.001
        )
    finally:
        close()


# Every frame of a redraw: was there a drawing of a step that showed none?
WATCH = """() => { const d = document.querySelector('#yol oku-diagram'); window.__bare = 0; window.__frames = 0;
  const look = () => { const svg = d.querySelector('.okd-render svg'); window.__frames++;
    if (svg) { const off = svg.querySelector('[data-okd-step="off"]');
      if (!svg.hasAttribute('data-okd-stepping') || !off || +getComputedStyle(off).opacity > 0.5) window.__bare++; }
    requestAnimationFrame(look); };
  requestAnimationFrame(look); }"""


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_a_style_chosen_from_the_menu_keeps_the_step(browser, dist, mode) -> None:
    page, close = _open(browser, dist, mode)
    try:
        for _ in range(2):
            page.locator("#yol .okd-steps-next").click()
        until(
            page,
            """() => +getComputedStyle(document.querySelector('#yol .okd-render [data-okd-step="off"]')).opacity < 0.23""",
            what="the step settled",
        )
        page.evaluate(WATCH)
        seen = set()
        for style in ("calm", "cards", "spectrum"):
            before = page.locator("#yol .okd-render svg").get_attribute("id")
            open_menu(page)
            page.locator(f'[data-style-choice="{style}"]').click()
            page.keyboard.press("Escape")
            until(
                page,
                "() => document.querySelector('#yol .okd-render svg').id !== %s && __okuBusy() === 0"
                % json.dumps(before),
                what=f"drawn again in {style}",
            )
            got = page.evaluate(STATE)
            assert (got["at"], got["lines"], got["next"]) == (2, 2, "İleri"), style
            assert got["lit"] == ["Durak 1", "Durak 2", "Durak 3"] and got["say"].startswith("2 / 3"), style
            look = page.evaluate(
                """() => { const svg = document.querySelector('#yol .okd-render svg'), line = svg.querySelector('[data-okd-step="line"]');
                  const probe = document.createElement('i'); probe.style.color = 'var(--accent)'; document.body.append(probe);
                  const head = svg.querySelector('[id="' + line.getAttribute('marker-end').slice(5, -1) + '"] > *');
                  return { colours: [probe, line, head, svg.querySelector('.node[data-okd-step="lit"] > rect')].map((e, i) => getComputedStyle(e)[['color', 'stroke', 'fill', 'stroke'][i]]),
                    blind: __okuDrewBlind(svg), style: document.documentElement.dataset.okuStyle,
                    bar: document.querySelector('#yol .okd-steps').getBoundingClientRect().height }; }"""
            )
            assert len(set(look["colours"])) == 1, (style, look)
            assert look["style"] == style and not look["blind"] and look["bar"] >= 44
            seen.add(look["colours"][0])
        assert len(seen) > 1, "the styles share one accent: this test compares nothing"
        frames, bare = page.evaluate("() => [window.__frames, window.__bare]")
        assert frames > 10 and bare == 0, f"{bare} of {frames} frames showed the drawing without its step"
        page.locator("#yol .okd-steps-next").click()
        assert page.evaluate(STATE)["lit"] == ["Durak 5"]
    finally:
        close()


def test_it_is_served_and_an_edit_reaches_it(browser, tmp_path, monkeypatch) -> None:
    """The dev server's own handler and watcher, as `oku serve` starts them."""
    front = "---\ntitle: T\nlang: tr\nlazy_figures: false\n---\n\n## Yol {#yol}\n\nSözler.\n\n"
    md = tmp_path / "p.md"
    md.write_text(front + _fence(FLOW), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert cli.cmd_init(argparse.Namespace()) in (0, None)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(tmp_path))
    httpd.daemon_threads = True
    stop = threading.Event()
    threads = [
        threading.Thread(target=httpd.serve_forever, daemon=True),
        threading.Thread(target=cli._watcher_loop, args=(tmp_path, stop), daemon=True),
    ]
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        for t in threads:
            t.start()
        page.goto(f"http://127.0.0.1:{httpd.server_address[1]}/p.html")
        page_quiet(page)
        page.locator("#yol .okd-steps-next").click()
        got = page.evaluate(STATE)
        assert got["say"] == f"1 / 3 {SENTENCES[0]}" and got["lines"] == 1 and got["next"] == "İleri"
        edited = json.loads(json.dumps(FLOW, ensure_ascii=False))
        edited["steps"] = [{"path": ["N4", "N5"], "text": "Yeni cümle."}]
        page.evaluate("() => { window.__old = true; }")
        md.write_text(front + _fence(edited), encoding="utf-8")
        until(page, "() => !window.__old && window.__okuRendered === true", what="the page reloaded")
        page_quiet(page)
        page.locator("#yol .okd-steps-next").click()
        got = page.evaluate(STATE)
        assert (
            got["say"] == "1 / 1 Yeni cümle."
            and got["lit"] == ["Durak 4", "Durak 5"]
            and got["next"] == "Tamamı"
        )
        assert errors == []
    finally:
        page.close()
        stop.set()
        httpd.shutdown()
        httpd.server_close()


def test_the_pdf_command_prints_the_drawing_and_its_list(tmp_path) -> None:
    md = tmp_path / "p.md"
    md.write_text("---\ntitle: T\n---\n\n## Yol\n\n" + _fence(FLOW), encoding="utf-8")
    run = subprocess.run(
        [sys.executable, "-c", "from oku.cli import main; raise SystemExit(main())", "pdf", "p.md", "-o", "o.pdf"],
        cwd=tmp_path, capture_output=True, text=True, timeout=120,
    )  # fmt: skip
    assert run.returncode == 0, run.stdout + run.stderr
    data = (tmp_path / "o.pdf").read_bytes()
    [sheet] = ["".join(t for t, _ in runs) for runs in pdf_pages_runs(data)]
    words = _squash(sheet)
    for i in range(6):
        assert f"Durak{i}" in words
    items = ["1.Müşterisepetionaylar.", "2.Sitetutarıbildirir,sonrabekler.", "3.Paketyolaçıkar."]
    at = [words.find(item) for item in items]
    assert -1 not in at and at == sorted(at), words
    assert at[0] > words.find("Durak5"), "the list stands over the drawing"
    # Nothing on the sheet is faded, and no button is on it.
    assert not re.search(rb"/ca\s+0?\.2", data)
    assert "Start" not in words and "Followit" not in words


def test_the_list_stays_on_the_sheet_of_its_drawing(tmp_path, browser) -> None:
    runs = _sheets(tmp_path, browser, _fence(FLOW), range(420, 940, 40))
    on = [[_on(sheets, w) for w in ("Durak0", "Durak5", "Müşterisepeti", "Paketyola")] for sheets in runs]
    assert {row[0] for row in on} == {0, 1}, f"the sweep never reached the foot of the sheet: {on}"
    assert all(len(set(row)) == 1 for row in on), on


def test_a_list_longer_than_a_sheet_runs_on_from_its_drawing(tmp_path, browser) -> None:
    long = {"src": FLOW["src"], "steps": [{"path": ["N0"], "text": f"Fox{i:03d} words."} for i in range(80)]}
    for sheets in _sheets(tmp_path, browser, _fence(long), range(0, 900, 300)):
        assert _on(sheets, "Durak5") == _on(sheets, "Fox000") == _on(sheets, "Fox001")
        assert _on(sheets, "Fox078") == _on(sheets, "Fox079") > _on(sheets, "Fox000")
