"""A page of charts, built, opened and asked. Shared by the chart tests
that need a payload of their own rather than a shipped example."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
from pathlib import Path

from oku import cli

from ._trees import tree_url
from ._wait import page_quiet

PHONE = {"viewport": {"width": 390, "height": 844}, "has_touch": True, "is_mobile": True}
DESK = {"viewport": {"width": 1280, "height": 900}}


def fence(tag: str, payload: dict) -> str:
    return f"```oku-{tag}\n{json.dumps(payload, ensure_ascii=False)}\n```\n"


def build(root: Path, charts: dict[str, dict], lang: str = "en") -> Path:
    """One page, a section per chart, both trees. A payload with `panels`
    is a grid."""
    body = "\n".join(
        f"## {name} {{#{name}}}\n\nWords.\n\n" + fence("chart-grid" if "panels" in p else "chart", p)
        for name, p in charts.items()
    )
    (root / "p.md").write_text(
        f"---\ntitle: T\nlang: {lang}\nlazy_figures: false\n---\n\n" + body, encoding="utf-8"
    )
    cwd = os.getcwd()
    os.chdir(root)
    try:
        assert cli.cmd_init(argparse.Namespace()) in (0, None)
        assert cli.cmd_build(argparse.Namespace(clean=False, allow_errors=True)) == 0
    finally:
        os.chdir(cwd)
    return root / "dist"


@contextlib.contextmanager
def opened(browser, dist: Path, served: bool = False, **options):
    """The built page, quiet: from the file, or from `dist/site` over HTTP."""
    context = browser.new_context(**{**DESK, "reduced_motion": "reduce", **options})
    try:
        with tree_url(dist, "site" if served else "standalone") as url:
            page = context.new_page()
            page.goto(url.format("p"))
            page_quiet(page)
            yield page
    finally:
        context.close()


def ask(page, name: str, js: str, arg=None):
    """`js` over `el`, the chart in section `name`."""
    return page.evaluate(
        """([name, js, arg]) => {
          const el = document.getElementById(name).querySelector('oku-chart, .bar-chart');
          return new Function('el', 'arg', js)(el, arg);
        }""",
        [name, js if re.match(r"\s*(return|const)\b", js) else f"return {js}", arg],
    )


# Boxes of the drawn notes against everything they may not cover, in px of
# the page. A line is sampled along its own path.
OVERLAPS = """
const R = (e) => e.getBoundingClientRect(), out = [];
const marks = [...el.querySelectorAll('.okc-note, .okc-note-no, .okc-bar-note, .okc-bar-no')];
const name = (m) => m.textContent.slice(0, 24);
const hit = (a, b, g = 0) => a.left < b.right + g && b.left < a.right + g && a.top < b.bottom + g && b.top < a.bottom + g;
marks.forEach((m, i) => {
  const a = R(m);
  marks.slice(i + 1).forEach((n) => { if (hit(a, R(n))) out.push(`${name(m)} over ${name(n)}`); });
  el.querySelectorAll('.okc-tick, .okc-axis-label, .okc-legend, .okc-end-label, .okc-point-label:not(.okc-label-hidden), .bar-value, .bar-label').forEach((t) => {
    if (R(t).width > 1 && hit(a, R(t))) out.push(`${name(m)} over the word ${name(t)}`);
  });
  el.querySelectorAll('.okc-line').forEach((p) => {
    const k = p.getScreenCTM(), all = p.getTotalLength();
    for (let s = 0; s <= all; s += 3) {
      const q = p.getPointAtLength(s).matrixTransform(k);
      if (q.x > a.left + 1 && q.x < a.right - 1 && q.y > a.top + 2 && q.y < a.bottom - 2) { out.push(`${name(m)} over a line`); break; }
    }
  });
  if (!m.matches('.okc-bar-no')) el.querySelectorAll('.okc-dot:not(.okc-dot-quiet), .bar-fill').forEach((d) => { if (hit(a, R(d), -2)) out.push(`${name(m)} over a mark`); });
  const box = R(el);
  if (a.left < box.left - 1 || a.right > box.right + 1 || a.top < box.top - 1) out.push(`${name(m)} outside the card`);
});
return out;
"""
