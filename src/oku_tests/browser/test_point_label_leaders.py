"""A point label the deconflict pass moved still names its dot, and is legible.

On a 40-point labelled scatter the stagger moved labels up to three lines
off their dots with nothing joining them, so a name floated where no
point was; the moved ones were also drawn in --text-faint (3.85:1), and at
390px every label was 10.5 viewBox units drawn at about 5 screen px. Now a
moved label gets a leader from its dot to the nearest edge of its box, a
label is never under 8 screen px, and what cannot be placed at that size
is hidden at rest (its dot's hover and reading still name it).

The scatter is synthetic and dense on purpose: forty points packed into a
band, with labels of mixed length, so the stagger has to move and hide.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from oku import cli

from ._paint import LABELS
from ._wait import page_quiet, scroll_stable

pytestmark = pytest.mark.browser

NAMES = [
    "Akasya",
    "Ardıç",
    "Begonya",
    "Çiğdem",
    "Defne",
    "Ebegümeci",
    "Fesleğen",
    "Gelincik",
    "Hanımeli",
    "Ihlamur",
    "Japon gülü",
    "Kekik",
    "Lavanta",
    "Manolya",
    "Nergis",
    "Orkide",
    "Papatya",
    "Reyhan",
    "Sardunya",
    "Şebboy",
    "Tarçın",
    "Üvez",
    "Vişne",
    "Yasemin",
    "Zakkum",
    "Adaçayı",
    "Biberiye",
    "Civanperçemi",
    "Dağ çayı",
    "Erguvan",
    "Funda",
    "Gül",
    "Hatmi",
    "Isırgan",
    "Karanfil",
    "Lale",
    "Mimoza",
    "Nane",
    "Ortanca",
    "Yarrow",
]


def _points() -> list[dict]:
    seed, out = 7, []
    for name in NAMES:
        seed = (seed * 1103515245 + 12345) % 2**31
        x = 10 + (seed % 800) / 10
        seed = (seed * 1103515245 + 12345) % 2**31
        y = 40 + (seed % 200) / 10
        out.append({"x": round(x, 1), "y": round(y, 1), "label": name})
    return out


PAYLOAD = {
    "type": "scatter",
    "title": "Kırk nokta",
    "series": [{"label": "Bitkiler", "color": "accent", "data": _points()}],
}
PAGE_MD = (
    "---\ntitle: Point labels\nsummary: Fixture.\n---\n\n## scatter {#s}\n\n"
    f"```oku-chart\n{json.dumps(PAYLOAD, ensure_ascii=False)}\n```\n"
)

STATE = """(c) => {
  const svg = c.querySelector('svg.okc-svg');
  const vb = svg.viewBox.baseVal, scale = svg.getBoundingClientRect().width / vb.width;
  const shown = [...svg.querySelectorAll('.okc-point-label')].filter((l) => getComputedStyle(l).opacity !== '0');
  const leaders = [...svg.querySelectorAll('.okc-label-leader')];
  const boxes = shown.map((l) => l.getBoundingClientRect());
  const overlaps = [];
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const a = boxes[i], b = boxes[j];
    if (a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5)
      overlaps.push(shown[i].textContent + ' / ' + shown[j].textContent);
  }
  const orphans = shown.filter((l) => {
    const dot = svg.querySelector(`.okc-dot[data-point-key="${l.dataset.pointKey}"]`);
    const bb = l.getBBox(), dx = +dot.getAttribute('cx'), dy = +dot.getAttribute('cy'), off = +l.dataset.dotOff;
    const nx = Math.max(bb.x, Math.min(dx, bb.x + bb.width)), ny = Math.max(bb.y, Math.min(dy, bb.y + bb.height));
    if (Math.hypot(nx - dx, ny - dy) <= off + 6) return false;
    const lead = leaders.find((d) => d.dataset.pointKey === l.dataset.pointKey);
    if (!lead) return true;
    const end = Math.hypot(+lead.getAttribute('x2') - nx, +lead.getAttribute('y2') - ny);
    const start = Math.hypot(+lead.getAttribute('x1') - dx, +lead.getAttribute('y1') - dy);
    return end > 1.5 || start > off;
  }).map((l) => l.textContent);
  return {
    shown: shown.length, all: svg.querySelectorAll('.okc-point-label').length, leaders: leaders.length,
    minPx: Math.min(...shown.map((l) => parseFloat(getComputedStyle(l).fontSize) * scale)),
    overlaps, orphans, texts: shown.map((l) => l.textContent),
  };
}"""


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("point-labels") / "docs"
    docs.mkdir(parents=True)
    (docs / "page.md").write_text(PAGE_MD, encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist" / "standalone" / "page.html"


@pytest.fixture(scope="module", params=[1440, 390])
def state(request, built, browser):
    context = browser.new_context(viewport={"width": request.param, "height": 900})
    page = context.new_page()
    page.goto(built.as_uri(), wait_until="load")
    page_quiet(page)
    chart = page.evaluate_handle(
        "() => document.querySelector('#s').closest('section').querySelector('oku-chart')"
    )
    chart.evaluate("(c) => c.scrollIntoView({ block: 'center' })")
    scroll_stable(page)
    page_quiet(page)
    got = page.evaluate(STATE, chart)
    got["contrast"] = [r for r in page.evaluate(LABELS, chart) if r["text"] in set(got["texts"])]
    yield request.param, got
    context.close()


def test_the_fixture_makes_the_stagger_work(state):
    width, got = state
    assert got["all"] == 40, got["all"]
    assert got["shown"] >= 8, f"at {width}px only {got['shown']} labels are drawn"
    assert got["shown"] < 40 or got["leaders"] > 0, "nothing was moved or hidden, so nothing was tested"


def test_every_moved_label_has_a_leader_to_its_dot(state):
    width, got = state
    assert got["orphans"] == [], f"at {width}px, labels away from their dot with no leader: {got['orphans']}"


def test_every_drawn_label_is_legible(state):
    width, got = state
    assert got["minPx"] >= 7.9, f"at {width}px a label is drawn at {got['minPx']:.1f}px"
    assert got["overlaps"] == [], f"at {width}px, labels drawn over each other: {got['overlaps'][:5]}"
    worst = sorted(got["contrast"], key=lambda r: r["ratio"])[:3]
    assert worst and worst[0]["ratio"] >= 4.5, f"at {width}px: {worst}"
