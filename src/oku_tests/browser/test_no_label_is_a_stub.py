"""A chart label shortened past reading is hidden, never drawn as a stub.

Reported from a phone: chart labels reading `E…`. The post-paint fit
(`__okuFitSvgTextToViewBox`) shortened a label to the longest prefix that
fit and, when nothing did, still drew one letter and an ellipsis. One
letter names nothing — a reader cannot tell which of a dozen categories
it was. The rule now matches what `okuFitAxisTicks` does before paint:
under `OKU_MIN_LABEL_CHARS` the label is hidden, and two labels of one
row that would both be cut that short become one label and a gap.

Derived from `kit/schema/examples.json`, as authored and with every
string lengthened (`_examples.longify`), so a chart type added tomorrow
is measured on the day it lands. Phone width, because that is where the
room runs out; desktop once, so a rule that only bites at 360 px cannot
hide labels a wide screen has room for.
"""

from __future__ import annotations

import http.server
import json
import threading
from pathlib import Path

import pytest

from oku import cli
from oku_tests._examples import WORDY, examples, longify

from ._wait import page_quiet

pytestmark = pytest.mark.browser

KIT = Path(__file__).resolve().parents[3] / "kit"
CHARTS = examples()["charts"]


def _page(payloads: dict) -> str:
    body = "\n\n".join(
        f"## {name} {{#{name.replace('-', '')}}}\n\nLead.\n\n```oku-chart\n{json.dumps(payload)}\n```"
        for name, payload in payloads.items()
    )
    return f"---\ntitle: Label stubs\nsummary: Every chart type at phone width.\n---\n\n{body}\n"


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    d = tmp_path_factory.mktemp("labelstubs").resolve()
    (d / "_oku").symlink_to(KIT, target_is_directory=True)
    (d / "kit.json").write_text(json.dumps({"name": "probe", "accent": "teal"}), encoding="utf-8")
    variants = {"plain": CHARTS, "wordy": {k: longify(v, WORDY) for k, v in CHARTS.items()}}
    for variant, payloads in variants.items():
        (d / f"{variant}.md").write_text(_page(payloads), encoding="utf-8")
        (d / f"{variant}.html").write_text(
            cli._stub_for(variant, inline_manifest={"schema_version": 1, "root": ".", "pages": []}),
            encoding="utf-8",
        )
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(d))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


# Every SVG label: what it shows, whether the fit hid it, and — for a
# hidden one — whether its words are still somewhere a reader reaches:
# a mark's reading, an accessible name, a <title> on something visible,
# or text drawn elsewhere in the same figure.
MEASURE = r"""() => {
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const out = [];
  document.querySelectorAll('svg.okc-svg').forEach((svg) => {
    const sec = svg.closest('section, .okd-section');
    const h = sec && sec.querySelector('h2');
    const chart = h ? h.textContent.replace('#', '').trim() : '?';
    const host = svg.closest('oku-chart') || svg;
    const reach = [];
    host.querySelectorAll('[data-hover-payload]').forEach((e) => reach.push(e.getAttribute('data-hover-payload')));
    host.querySelectorAll('[aria-label]').forEach((e) => reach.push(e.getAttribute('aria-label')));
    host.querySelectorAll('title').forEach((t) => {
      const owner = t.parentElement;
      if (owner && !owner.hasAttribute('data-oku-fit-hidden')) reach.push(t.textContent);
    });
    host.querySelectorAll('text').forEach((t) => {
      if (!t.hasAttribute('data-oku-fit-hidden') && t.checkVisibility({ visibilityProperty: true })) {
        reach.push(t.textContent);
      }
    });
    const pool = norm(reach.join(' \u0001 '));
    svg.querySelectorAll('text').forEach((t) => {
      if (t.closest('defs, clipPath')) return;
      const run = [...t.childNodes].filter((n) => n.nodeType === 3).map((n) => n.nodeValue).join('');
      const hidden = t.hasAttribute('data-oku-fit-hidden');
      const visible = t.checkVisibility({ visibilityProperty: true, opacityProperty: true });
      const full = norm((t.querySelector('title') || {}).textContent || run);
      out.push({ chart, cls: t.getAttribute('class') || '', shown: run, hidden, visible,
                 full, reached: hidden ? pool.includes(full) : true });
    });
  });
  return out;
}"""


def _measure(browser, served, variant, width):
    pg = browser.new_page(viewport={"width": width, "height": 900})
    try:
        pg.goto(f"{served}/{variant}.html")
        pg.wait_for_function("() => window.__okuRendered === true", timeout=60000)
        pg.evaluate("() => document.fonts.ready")
        page_quiet(pg)
        return pg.evaluate(MEASURE)
    finally:
        pg.close()


@pytest.fixture(scope="module")
def phone_wordy(browser, served):
    return _measure(browser, served, "wordy", 360)


def _stubs(rows):
    # A label the reader sees that keeps fewer than three characters in
    # front of its ellipsis: `E…`, `Ku…`.
    return [
        r for r in rows if r["visible"] and r["shown"].endswith("…") and len(r["shown"][:-1].rstrip()) < 3
    ]


@pytest.mark.parametrize("variant", ["plain", "wordy"])
def test_no_visible_label_is_a_one_letter_stub_on_a_phone(browser, served, variant):
    rows = _measure(browser, served, variant, 360)
    assert rows, "no SVG label was measured — the page stopped drawing charts"
    stubs = _stubs(rows)
    assert not stubs, f"{len(stubs)} labels drawn as stubs at 360px: " + "; ".join(
        f"{r['chart']}/{r['cls']} {r['shown']!r} of {r['full'][:40]!r}" for r in stubs[:12]
    )


# A drawing with room for two letters of a word, put on the page as is: the
# kit's own charts now leave room for every name, so none of them can be
# relied on to need the rule.
NO_ROOM = """() => {
  const main = document.querySelector('main');
  main.insertAdjacentHTML('beforeend', '<div><svg class="okc-svg" id="no-room" width="60" height="20"'
    + ' viewBox="0 0 60 20" style="overflow:hidden;width:60px"><text x="40" y="14" font-size="12">Throughput</text></svg></div>');
  const svg = document.getElementById('no-room');
  __okuFitSvgTextToViewBox(svg);
  const t = svg.querySelector('text');
  return {hidden: t.hasAttribute('data-oku-fit-hidden'), visibility: getComputedStyle(t).visibility,
          title: (t.querySelector('title') || {}).textContent};
}"""


def test_a_label_with_no_room_is_hidden_and_keeps_its_word(browser, served):
    """Without this the stub test passes on a fit that never runs."""
    pg = browser.new_page(viewport={"width": 360, "height": 900})
    try:
        pg.goto(f"{served}/plain.html")
        page_quiet(pg)
        got = pg.evaluate(NO_ROOM)
    finally:
        pg.close()
    assert got == {"hidden": True, "visibility": "hidden", "title": "Throughput"}


def test_a_hidden_label_is_still_on_its_marks_reading(phone_wordy):
    """Hiding is only acceptable because the words stay reachable."""
    lost = [r for r in phone_wordy if r["hidden"] and not r["reached"]]
    assert not lost, f"{len(lost)} hidden labels whose words are nowhere else in the figure: " + "; ".join(
        f"{r['chart']}/{r['cls']} {r['full'][:50]!r}" for r in lost[:12]
    )


def test_a_desktop_reference_page_hides_no_label(browser, served):
    """The shipped payloads at 1440px have room for every label; the rule
    must not take one there."""
    rows = _measure(browser, served, "plain", 1440)
    hidden = [r for r in rows if r["hidden"]]
    assert not hidden, "labels hidden at 1440px: " + "; ".join(
        f"{r['chart']}/{r['cls']} {r['full']!r}" for r in hidden[:12]
    )
