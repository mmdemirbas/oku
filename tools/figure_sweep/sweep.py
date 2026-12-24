#!/usr/bin/env python3
"""Load every figure fixture in Chromium and measure what it draws.

What it adds to the browser suite: every chart example (8 payload
variants) and every Mermaid type (minimal and stress), at any width,
theme and text scale, measured for label contrast against the shapes
actually painted under it, marks outside the figure, blank or blind
drawings, NaN in attributes, and tools/text_fit_audit.py's clip and
overlap findings. The browser tests pin the defects it found; this is
how the next ones are found.

    uv run python tools/figure_sweep/build.py            # fixtures -> tmp/figure-sweep/site
    heavy-run --label "oku browser" -- uv run python tools/figure_sweep/sweep.py \
        --pass custom --suffix=-A --family chart --variants base --widths 1440 --themes light,dark --budget 100
    uv run python tools/figure_sweep/analyze.py --passes custom-A --detail

`--suffix=` takes an `=`: its values start with a dash. One browser, at
most two pages, one context per load (so two themes cannot race on
localStorage). Results append to tmp/figure-sweep/results/<pass><suffix>.jsonl
and a re-run resumes; `--budget` stops taking loads after N seconds, so
slices stay short enough for the heavy-run fast lane. Flagged figures
get an element screenshot in tmp/figure-sweep/shots/.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import pathlib
import re
import sys

from playwright.async_api import async_playwright

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))
from text_fit_audit import AUDIT  # noqa: E402

STANDALONE = ROOT / "tmp" / "figure-sweep" / "site" / "dist" / "standalone"
MEASURE = (HERE / "measure.js").read_text(encoding="utf-8")
CHROME = (ROOT / "kit" / "chrome.js").read_text(encoding="utf-8")
MARK_SEL = ", ".join(
    sorted(set(re.findall(r"\brich\('([^']+)'", CHROME)) | {".okc-dot", "[data-hover-payload]"})
)
OUT = ROOT / "tmp" / "figure-sweep"
RESULTS = OUT / "results"
SHOTS = OUT / "shots"
SHOT_CLASSES = {
    "error-card",
    "blank",
    "blind",
    "tiny",
    "bad-attr",
    "bad-text",
    "neg-size",
    "mark-outside-svg",
    "no-marks",
    "low-contrast",
    "low-contrast-aa",
    "text-overflows-shape",
    "svg-past-host",
    "page-hscroll",
    "mark-near-bg",
    "tf:clipped-svg",
    "tf:spill-svg",
    "tf:clipped-clip",
    "tf:overlap",
    "tf:clipped-html",
    "tf:plot-starved",
    "console",
    "tip-missing",
    "tip-bad-text",
    "tip-offscreen",
    "zoom-broke",
}
CARTESIAN = {
    "line",
    "area",
    "scatter",
    "bubble",
    "connected-scatter",
    "plot",
    "quadrant",
    "bar",
    "histogram",
    "candlestick",
    "box-plot",
    "grouped-bar",
    "stacked-bar",
    "waterfall",
    "pareto",
    "lollipop",
    "dot-plot",
}

INIT = """([theme, scale]) => {
  try {
    if (theme === 'light' || theme === 'dark') localStorage.setItem('theme-pref', theme);
    else localStorage.removeItem('theme-pref');
    localStorage.setItem('oku-text-scale', String(scale));
    localStorage.removeItem('oku-content-width');
  } catch (e) {}
}"""

SETTLED = """() => {
  const d = document.querySelector('oku-diagram');
  if (!d) return true;
  return d._rendered === true || !!d.querySelector('.okd-error-card');
}"""

TIP = """(sel) => {
  const tips = [...document.querySelectorAll('.okc-tooltip')].filter((t) => {
    const cs = getComputedStyle(t);
    return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0.05 && t.textContent.trim();
  });
  if (!tips.length) return null;
  const t = tips[tips.length - 1];
  const r = t.getBoundingClientRect();
  return { text: t.textContent.replace(/\\s+/g, ' ').trim().slice(0, 200), l: r.left, r: r.right, t: r.top, b: r.bottom,
           vw: innerWidth, vh: innerHeight };
}"""

MARKS = """(sel) => {
  const host = document.querySelector('#c oku-chart');
  if (!host) return [];
  const els = [...host.querySelectorAll(sel)].filter((e) => {
    const r = e.getBoundingClientRect(); return r.width > 0.5 && r.height > 0.5;
  });
  const pick = els.length <= 3 ? els : [els[0], els[Math.floor(els.length / 2)], els[els.length - 1]];
  return pick.map((e) => { e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2, cls: (e.getAttribute('class') || e.tagName) + '' }; });
}"""


WIDTHS: list[int] = [1440]
THEMES: list[str] = ["light"]
SCALES: list[float] = [1.0]
MODE = "plain"
EXACT = False
VARIANTS: set[str] = set()
FAMILY = ""


def jobs_for(pass_name: str, index: dict, only: set[str]) -> list[dict]:
    names = sorted(n for n in index if not only or n in only or any(n.startswith(o) for o in only))
    if EXACT:
        names = sorted(n for n in index if n in only)
    if VARIANTS:
        names = [n for n in names if index[n]["variant"] in VARIANTS]
    if FAMILY:
        names = [n for n in names if index[n]["family"] == FAMILY]
    J: list[dict] = []

    def add(n, w, theme="light", scale=1.0, mode="plain"):
        J.append({"name": n, "w": w, "theme": theme, "scale": scale, "mode": mode})

    for n in names:
        meta = index[n]
        v, fam, kind = meta["variant"], meta["family"], meta["kind"]
        if pass_name == "broad":
            for w in (1440, 390):
                add(n, w)
        elif pass_name == "matrix":
            if v not in ("base", "stress"):
                continue
            for w in (1440, 768, 390, 320):
                for th in ("light", "dark"):
                    if th == "light" and w in (1440, 390):
                        continue  # broad has these
                    add(n, w, th)
            for w in (1440, 390):
                for th in ("light", "dark"):
                    add(n, w, th, 1.25)
        elif pass_name == "darkstress":
            if fam == "chart" and v in ("wordy", "many", "manywordy", "neg", "huge"):
                add(n, 1440, "dark")
        elif pass_name == "switch":
            if v in ("base", "stress", "many"):
                add(n, 1440, "light", 1.0, "switch")
        elif pass_name == "hover":
            if fam == "chart" and v in ("base", "wordy", "many", "huge", "neg"):
                add(n, 1440, mode="hover")
                add(n, 390, mode="hover")
        elif pass_name == "custom":
            for w in WIDTHS:
                for th in THEMES:
                    for sc in SCALES:
                        add(n, w, th, sc, MODE)
        elif pass_name == "zoom":
            if fam == "chart" and kind in CARTESIAN and v in ("base", "many", "huge"):
                add(n, 1440, mode="zoom")
                add(n, 390, mode="zoom")
    return J


async def settle(pg) -> None:
    await pg.wait_for_function("() => window.__okuRendered === true", timeout=30000)
    await pg.wait_for_function(SETTLED, timeout=30000)
    await pg.evaluate("() => document.fonts.ready.then(() => true)")
    await pg.wait_for_timeout(700)


async def run_job(ctx, job: dict) -> dict:
    url = (STANDALONE / f"{job['name']}.html").as_uri()
    # One context per load: localStorage is per origin, and two pages of one
    # context seeding different themes would race on the same key.
    jctx = await ctx.new_context(viewport={"width": job["w"], "height": 900})
    pg = await jctx.new_page()
    console: list[str] = []
    pg.on(
        "console",
        lambda m: console.append(f"{m.type}: {m.text[:300]}") if m.type in ("error", "warning") else None,
    )
    pg.on("pageerror", lambda e: console.append(f"pageerror: {str(e)[:300]}"))
    pg.on("requestfailed", lambda r: console.append(f"requestfailed: {r.url[-120:]} {r.failure}"))
    await pg.add_init_script(f"({INIT})({json.dumps([job['theme'], job['scale']])})")
    row = dict(job)
    try:
        await pg.goto(url, wait_until="load")
        await settle(pg)
        await pg.evaluate(
            "() => { const h = document.querySelector('#c'); if (h) h.scrollIntoView({block: 'start'}); }"
        )
        await pg.wait_for_timeout(150)
        extra: list[dict] = []
        if job["mode"] == "switch":
            row["before"] = await pg.evaluate(MEASURE, "#c")
            await pg.evaluate("() => { applyTheme('dark', false); announceTheme(); }")
            await pg.wait_for_timeout(400)
            await pg.wait_for_function(SETTLED, timeout=30000)
            await pg.wait_for_timeout(1500)
            row["themeAttr"] = await pg.evaluate("() => document.documentElement.getAttribute('data-theme')")
        elif job["mode"] == "hover":
            pts = await pg.evaluate(MARKS, MARK_SEL)
            row["hovered"] = len(pts)
            for pt in pts:
                pts2 = await pg.evaluate(MARKS, MARK_SEL)  # positions after scrollIntoView
                await pg.mouse.move(4, 4)
                await pg.wait_for_timeout(80)
                p = next((q for q in pts2 if q["cls"] == pt["cls"]), pt)
                await pg.mouse.move(p["x"] - 12, p["y"] - 12)
                await pg.mouse.move(p["x"], p["y"], steps=5)
                await pg.wait_for_timeout(300)
                tip = await pg.evaluate(TIP, "")
                if not tip:
                    extra.append(
                        {"cls": "tip-missing", "mark": pt["cls"][:60], "at": [round(p["x"]), round(p["y"])]}
                    )
                    continue
                if re.search(r"(^|\W)(NaN|Infinity|undefined|null)(\W|$)|\[object", tip["text"]):
                    extra.append({"cls": "tip-bad-text", "text": tip["text"]})
                off = max(-tip["l"], tip["r"] - tip["vw"], -tip["t"], tip["b"] - tip["vh"])
                if off > 2:
                    extra.append(
                        {
                            "cls": "tip-offscreen",
                            "px": round(off, 1),
                            "box": [round(tip[k]) for k in ("l", "t", "r", "b")],
                            "text": tip["text"][:80],
                        }
                    )
                row.setdefault("tips", []).append(tip["text"][:120])
            await pg.mouse.move(4, 4)
        elif job["mode"] == "zoom":
            box = await pg.evaluate(
                "() => { const s = document.querySelector('#c svg.okc-svg'); if (!s) return null; s.scrollIntoView({block:'center'}); const r = s.getBoundingClientRect(); return {x: r.left + r.width/2, y: r.top + r.height/2, w: r.width}; }"
            )
            if box:
                sig0 = await pg.evaluate(
                    "() => [...document.querySelectorAll('#c svg.okc-svg .okc-dot, #c svg.okc-svg path, #c svg.okc-svg rect')].slice(0,40).map(e => (e.getAttribute('cx')||'')+(e.getAttribute('d')||'').slice(0,30)+(e.getAttribute('x')||'')+(e.getAttribute('transform')||'')).join('|')"
                )
                await pg.mouse.move(box["x"], box["y"])
                for _ in range(4):
                    await pg.mouse.wheel(0, -240)
                    await pg.wait_for_timeout(60)
                await pg.mouse.down()
                await pg.mouse.move(box["x"] + box["w"] * 0.2, box["y"] + 20, steps=8)
                await pg.mouse.up()
                await pg.wait_for_timeout(500)
                sig1 = await pg.evaluate(
                    "() => [...document.querySelectorAll('#c svg.okc-svg .okc-dot, #c svg.okc-svg path, #c svg.okc-svg rect')].slice(0,40).map(e => (e.getAttribute('cx')||'')+(e.getAttribute('d')||'').slice(0,30)+(e.getAttribute('x')||'')+(e.getAttribute('transform')||'')).join('|')"
                )
                row["zoomed"] = sig0 != sig1
                row["scrollY"] = await pg.evaluate("() => scrollY")
                await pg.mouse.move(4, 4)
        m = await pg.evaluate(MEASURE, "#c")
        tf = await pg.evaluate(AUDIT, "#c")
        F = list(m.get("findings", [])) + extra
        for f in tf.get("findings", []):
            if f.get("cls") == "ellipsis" and f.get("kept", 1) >= 0.5:
                continue
            F.append({**f, "cls": "tf:" + f["cls"]})
        cons = [c for c in console if "favicon" not in c]
        if cons:
            F.append({"cls": "console", "n": len(cons), "ex": cons[:4]})
        row.update(
            {
                "kind": m.get("kind"),
                "type": m.get("type"),
                "stats": m.get("stats"),
                "findings": F,
                "error": m.get("error"),
            }
        )
        if any(f["cls"] in SHOT_CLASSES for f in F):
            shot = SHOTS / f"{job['name']}__{job['w']}_{job['theme']}_{job['scale']}_{job['mode']}.png"
            try:
                host = pg.locator("#c oku-chart, #c oku-diagram").first
                await host.screenshot(path=str(shot), timeout=8000)
                row["shot"] = str(shot.relative_to(ROOT))
            except Exception as e:  # noqa: BLE001 — a failed screenshot must not lose the row
                row["shot_error"] = str(e)[:120]
    except Exception as e:  # noqa: BLE001 — record and move on; the row names the failure
        row["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        row["findings"] = [{"cls": "load-failed", "text": row["error"]}] + (
            [{"cls": "console", "n": len(console), "ex": console[:4]}] if console else []
        )
    finally:
        await jctx.close()
    return row


async def main_async(a) -> int:
    global STANDALONE
    STANDALONE = OUT / a.site / "dist" / "standalone"
    index = json.loads((OUT / a.site / "index.json").read_text(encoding="utf-8"))
    only = {o for o in a.only.split(",") if o}
    jobs = jobs_for(a.pass_name, index, only)
    RESULTS.mkdir(parents=True, exist_ok=True)
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"{a.pass_name}{a.suffix}.jsonl"
    print("site", STANDALONE, flush=True)
    done = set()
    if out.exists() and not a.fresh:
        for line in out.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["name"], r["w"], r["theme"], r["scale"], r["mode"]))
    jobs = [j for j in jobs if (j["name"], j["w"], j["theme"], j["scale"], j["mode"]) not in done]
    print(f"{a.pass_name}: {len(jobs)} loads to run", flush=True)
    q: asyncio.Queue = asyncio.Queue()
    for j in jobs:
        q.put_nowait(j)
    n_done = 0
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = b
        with out.open("a" if not a.fresh else "w", encoding="utf-8") as fh:
            import time

            deadline = time.monotonic() + a.budget

            async def worker():
                nonlocal n_done
                while not q.empty() and time.monotonic() < deadline:
                    j = q.get_nowait()
                    r = await run_job(ctx, j)
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                    fh.flush()
                    n_done += 1
                    if n_done % 25 == 0:
                        print(f"  {n_done}/{len(jobs)}", flush=True)

            await asyncio.gather(*(worker() for _ in range(2)))
        await b.close()
    print(f"wrote {out}: {n_done} loads this run, {q.qsize()} left (rerun to resume)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pass", dest="pass_name", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--site", default="site")
    ap.add_argument("--suffix", default="")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--budget", type=float, default=95.0, help="seconds; stop taking new loads after this")
    ap.add_argument("--widths", default="1440")
    ap.add_argument("--themes", default="light")
    ap.add_argument("--scales", default="1")
    ap.add_argument("--mode", default="plain")
    ap.add_argument("--exact", action="store_true")
    ap.add_argument(
        "--variants", default="", help="comma list: base,wordy,many,manywordy,neg,huge,single,empty,stress"
    )
    ap.add_argument("--family", default="", help="chart or mermaid")
    a = ap.parse_args()
    global WIDTHS, THEMES, SCALES, MODE, EXACT, VARIANTS, FAMILY
    VARIANTS = {v for v in a.variants.split(",") if v}
    FAMILY = a.family
    WIDTHS = [int(w) for w in a.widths.split(",")]
    THEMES = a.themes.split(",")
    SCALES = [float(x) for x in a.scales.split(",")]
    MODE = a.mode
    EXACT = a.exact
    return asyncio.run(main_async(a))


if __name__ == "__main__":
    raise SystemExit(main())
