#!/usr/bin/env python3
"""Build the chart + mermaid fixture tree for the rendering audit.

One page per figure (one figure per page, one load per figure — the rule
tools/text_fit_audit.py and tools/chart_capabilities.py learned). Every
chart example in kit/schema/examples.json is written in eight variants;
every mermaid type twice (minimal, stress). Synthetic data only.

    uv run python tools/figure_sweep/build.py

Writes tmp/figure-sweep/site/*.md, runs `oku check --json` to drop pages
the check refuses (recorded in site/_refused.json — a refused payload is
the author's to fix, not the renderer's), then `oku build` inside site/.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import statistics
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from oku import cli  # noqa: E402
from oku_tests._examples import WORDY, _ids, examples, longify  # noqa: E402
from mermaid_src import MERMAID  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "tmp" / "figure-sweep"  # gitignored; fixtures and results live here
SITE = OUT / "site"
NO_SCALE = {"year", "radius", "bands"}
NO_NEG = NO_SCALE | {"count", "size", "r"}


def mapnum(obj, fn, key=None):
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, (int, float)):
        return fn(obj, key)
    if isinstance(obj, list):
        return [mapnum(v, fn, key) for v in obj]
    if isinstance(obj, dict):
        return {k: mapnum(v, fn, k) for k, v in obj.items()}
    return obj


def nums(obj, key=None, out=None):
    out = [] if out is None else out
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)) and key not in NO_NEG:
        out.append(obj)
    elif isinstance(obj, list):
        for v in obj:
            nums(v, key, out)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            nums(v, k, out)
    return out


def first_only(obj):
    if isinstance(obj, list):
        return [first_only(obj[0])] if obj else []
    if isinstance(obj, dict):
        return {k: first_only(v) for k, v in obj.items()}
    return obj


def emptied(obj):
    if isinstance(obj, list):
        return []
    if isinstance(obj, dict):
        return {k: emptied(v) if isinstance(v, (list, dict)) else v for k, v in obj.items()}
    return obj


FACTOR = 4


def many(obj, ids, key=None, depth=0):
    """Every list grown FACTOR times, uniformly, so parallel lists stay parallel.

    Strings are suffixed (except ids, colours, dates, enum-ish keys); numbers
    cycled with a drift so the series differ. Lists of dicts carrying `id` or
    `key` are left alone, since links and records point at those.
    """
    if isinstance(obj, list):
        if obj and isinstance(obj[0], dict) and ("id" in obj[0] or "key" in obj[0]):
            return [many(v, ids, key, depth + 1) for v in obj]
        n = min(len(obj) * FACTOR, max(len(obj), 48))
        out = []
        for i in range(n):
            src = obj[i % len(obj)] if obj else None
            k = i // len(obj) if obj else 0
            out.append(_variant(many(src, ids, key, depth + 1), k, ids, key))
        return out
    if isinstance(obj, dict):
        return {k: many(v, ids, k, depth + 1) for k, v in obj.items()}
    return obj


def _variant(v, k, ids, key):
    if k == 0:
        return v
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        if key in NO_SCALE:
            return v
        return round(v * (1 + 0.17 * k) + k, 2) if isinstance(v, float) else int(v * (1 + 0.17 * k) + k)
    if isinstance(v, str):
        if v in ids or v.startswith("#") or key in {"color", "date", "tone", "kind", "mode", "variant"}:
            return v
        return f"{v} {k + 1}"
    if isinstance(v, dict):
        return {kk: _variant(vv, k, ids, kk) for kk, vv in v.items()}
    return v


def variants(payload: dict) -> dict[str, dict]:
    ids = _ids(payload)
    ns = nums(payload)
    med = statistics.median(ns) if ns else 0
    out = {
        "base": payload,
        "wordy": longify(payload, WORDY),
        "many": many(payload, ids),
        "manywordy": longify(many(payload, ids), WORDY),
        "neg": mapnum(payload, lambda n, k: n if k in NO_NEG else (round(n - med * 1.4, 3))),
        "huge": mapnum(payload, lambda n, k: n if k in NO_SCALE else n * 10_000_000),
        "single": first_only(payload),
        "empty": emptied(payload),
    }
    return out


def page(name: str, fence: str, body: str) -> str:
    return (
        f"---\ntitle: {name}\nsummary: Audit fixture {name}.\n---\n\n## figure " + "{#c}" + "\n\n"
        f"```{fence}\n{body}\n```\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--site", default="site")
    a = ap.parse_args()
    global SITE
    SITE = OUT / a.site
    # emptied below: an absolute path, `..` or an empty name would empty another folder
    if SITE.resolve().parent != OUT.resolve():
        ap.error(f"--site is the name of one folder in {OUT}, not {a.site!r}")
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir(parents=True)
    index: dict[str, dict] = {}
    for kind, payload in sorted(examples()["charts"].items()):
        for vname, p in variants(payload).items():
            name = f"chart-{kind}--{vname}"
            body = json.dumps(p, separators=(",", ":"), ensure_ascii=False)
            (SITE / f"{name}.md").write_text(page(name, "oku-chart", body), encoding="utf-8")
            index[name] = {"family": "chart", "kind": kind, "variant": vname, "payload": p}
    for kind, (simple, stress) in MERMAID.items():
        for vname, src in (("base", simple), ("stress", stress)):
            if not src:
                continue
            name = f"mermaid-{kind}--{vname}"
            (SITE / f"{name}.md").write_text(page(name, "mermaid", src), encoding="utf-8")
            index[name] = {"family": "mermaid", "kind": kind, "variant": vname, "source": src}

    run = subprocess.run(
        [sys.executable, "-m", "oku.cli", "check", "--json"],
        cwd=SITE,
        capture_output=True,
        text=True,
        check=False,
    )
    refused: dict[str, list[str]] = {}
    try:
        doc = json.loads(run.stdout)
    except json.JSONDecodeError:
        doc = {"issues": []}
        print("oku check --json unreadable:", run.stdout[:300], run.stderr[:300])
    for iss in doc.get("issues", []):
        if iss.get("severity") != "error":
            continue
        f = pathlib.Path(str(iss.get("path") or "")).stem
        refused.setdefault(f, []).append(f"{iss.get('code')}: {str(iss.get('message'))[:200]}")
    for stem in refused:
        p = SITE / f"{stem}.md"
        if p.exists():
            p.unlink()
        index.pop(stem, None)
    (SITE / "_refused.json").write_text(json.dumps(refused, indent=1, ensure_ascii=False), encoding="utf-8")
    (SITE / "index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    print(f"{len(index)} pages written, {len(refused)} refused by oku check")
    if a.no_build:
        return 0
    cwd = pathlib.Path.cwd()
    os.chdir(SITE)
    try:
        rc = cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=False))
    finally:
        os.chdir(cwd)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
