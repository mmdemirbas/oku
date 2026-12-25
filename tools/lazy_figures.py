#!/usr/bin/env python3
"""Measure lazy figure drawing against eager on one built page.

Answers whether `lazy_figures` is safe as the default: for one page load
it reports how far a deep-link target moved after the reader landed on
it (the largest move during the load and the move at the end, once every
figure is drawn), layout shift, blocked main-thread time, LCP and the
time until every figure is drawn, with the load average beside it.

    uv run python tools/lazy_figures.py <page.html> --anchor <id> \
        --engine webkit --width 390 --mode lazy --runs 3 --out results.jsonl

`--mode manual` is lazy with the browser's own scroll anchoring switched
off and the kit's manual anchoring forced on, which is how a browser
without `overflow-anchor` (iPhone Safari) runs; on Chromium that is the
only way to watch the manual path.

Two engine limits shape what is reported. WebKit has no layout-shift,
long-task or LCP entries, so `cls`, `tbt` and `lcp` are null there;
`blocked` (the sum over animation frames of whatever each gap exceeded
50 ms by) is measured the same way on both, so it is the number to
compare across engines. And the target's position is sampled once per
frame, so a move that is undone inside one frame is not seen — which is
also what a reader sees.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PROBE = """
(() => {
  const w = window;
  w.__m = { cls: 0, lt: [], lcp: null, fcp: null, frames: [], tops: [] };
  const po = (type, fn) => { try { new PerformanceObserver(l => l.getEntries().forEach(fn)).observe({ type, buffered: true }); } catch (e) {} };
  po('layout-shift', e => { if (!e.hadRecentInput) w.__m.cls += e.value; });
  po('longtask', e => w.__m.lt.push([e.startTime, e.duration]));
  po('largest-contentful-paint', e => { w.__m.lcp = e.startTime; });
  po('paint', e => { if (e.name === 'first-contentful-paint') w.__m.fcp = e.startTime; });
  const id = __ANCHOR__;
  const tick = (t) => {
    w.__m.frames.push(t);
    const el = id && document.getElementById(id);
    // After the frame, so the sample is what it painted (see the test).
    if (el) setTimeout(() => w.__m.tops.push([performance.now(), el.getBoundingClientRect().top, w.scrollY]), 0);
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  // The painted position: a ResizeObserver created after the kit's runs
  // after it in the same frame, once scroll anchoring has adjusted and
  // before the paint. A read from a task can land between a figure's
  // draw and the next frame, which is a layout nobody sees.
  w.__m.painted = [];
  window.addEventListener('oku:rendered', () => {
    const el = id && document.getElementById(id);
    if (!el || w.__m.ro) return;
    w.__m.ro = new ResizeObserver(() => w.__m.painted.push([performance.now(), el.getBoundingClientRect().top, w.scrollY]));
    w.__m.ro.observe(document.body);
    document.querySelectorAll('oku-chart, oku-diagram').forEach((f) => w.__m.ro.observe(f));
  });
})();
"""

DONE = """() => window.__okuRendered === true && window.__okuFigures
  && window.__okuFigures.pending() === 0 && window.__okuBusy() === 0
  && !Array.from(document.querySelectorAll('.okd-render')).some(e => /Rendering/.test(e.textContent))"""


def one(pw, a: argparse.Namespace) -> dict:
    browser = getattr(pw, a.engine).launch()
    try:
        ctx = browser.new_context(
            viewport={"width": a.width, "height": 664 if a.width < 600 else 900},
            has_touch=a.width < 600,
        )
        lazy = a.mode in ("lazy", "manual")
        ctx.add_init_script(f"window.__okuLazyFigures = {'true' if lazy else 'false'};")
        if a.mode == "manual":
            ctx.add_init_script(
                "window.__okuManualAnchor = true; document.addEventListener('DOMContentLoaded', () => "
                "document.documentElement.style.overflowAnchor = 'none');"
            )
        ctx.add_init_script(PROBE.replace("__ANCHOR__", json.dumps(a.anchor or "")))
        page = ctx.new_page()
        load = os.getloadavg()[0]
        url = Path(a.page).resolve().as_uri() + (f"#{a.anchor}" if a.anchor else "")
        t0 = time.monotonic()
        page.goto(url, wait_until="load", timeout=90_000)
        page.wait_for_function(DONE, timeout=90_000, polling=50)
        done_s = time.monotonic() - t0
        page.wait_for_timeout(600)
        m = page.evaluate(
            """() => { const m = window.__m, vh = innerHeight;
              const gaps = []; for (let i = 1; i < m.frames.length; i++) gaps.push(m.frames[i] - m.frames[i-1]);
              const blocked = gaps.reduce((s, g) => s + Math.max(0, g - 50), 0);
              const tbt = m.lt.length ? m.lt.reduce((s, x) => s + Math.max(0, x[1] - 50), 0) : null;
              let landed = null, maxDrift = 0;
              for (let i = 1; i < m.tops.length; i++) {
                const [, a] = m.tops[i - 1], [, top, sy] = m.tops[i];
                if (landed === null) { if (sy > 0 && top >= 0 && top < vh && Math.abs(a - top) < 1) landed = top; continue; }
                maxDrift = Math.max(maxDrift, Math.abs(top - landed));
              }
              let paintedMax = 0;
              if (landed !== null) { const tl = m.tops.find(([, top, sy], i) => i > 0 && sy > 0 && top === landed);
                for (const [t, top] of m.painted) if (tl && t >= tl[0]) paintedMax = Math.max(paintedMax, Math.abs(top - landed)); }
              const last = m.tops.length ? m.tops[m.tops.length - 1][1] : null;
              return { landed, final: last, maxDrift, paintedMax, finalDrift: landed === null ? null : Math.abs(last - landed),
                blocked: Math.round(blocked), tbt: tbt === null ? null : Math.round(tbt), cls: m.lt.length || m.cls ? +m.cls.toFixed(4) : null,
                lcp: m.lcp && Math.round(m.lcp), fcp: m.fcp && Math.round(m.fcp),
                manual: window.__okuFigures.manualAnchor(), lazy: window.__okuFigures.lazy(),
                figures: document.querySelectorAll('oku-chart:not([data-oku-preview-shell]), oku-diagram').length,
                previews: document.querySelectorAll('.okt-compare-preview').length }; }"""
        )
        m.update(
            page=Path(a.page).name,
            anchor=a.anchor,
            engine=a.engine,
            width=a.width,
            mode=a.mode,
            load=round(load, 1),
            done_s=round(done_s, 2),
        )
        return m
    finally:
        browser.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("page")
    ap.add_argument("--anchor", default="")
    ap.add_argument("--engine", choices=["chromium", "webkit"], default="chromium")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--mode", choices=["eager", "lazy", "manual"], default="lazy")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    with sync_playwright() as pw:
        for _ in range(a.runs):
            row = one(pw, a)
            line = json.dumps(row)
            print(line, flush=True)
            if a.out:
                with open(a.out, "a", encoding="utf-8") as f:
                    f.write(line + "\n")


if __name__ == "__main__":
    main()
