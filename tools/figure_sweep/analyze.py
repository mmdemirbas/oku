#!/usr/bin/env python3
"""Aggregate sweep results: finding class x figure, with the configs it occurs at.

uv run python tools/figure_sweep/analyze.py [--cls low-contrast] [--kind line] [--detail]
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parents[2] / "tmp" / "figure-sweep"


def rows(passes: list[str] | None = None):
    for f in sorted((HERE / "results").glob("*.jsonl")):
        if "smoke" in f.name:
            continue
        if passes and f.stem not in passes:
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            r["_pass"] = f.stem
            yield r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cls", default="")
    ap.add_argument("--kind", default="")
    ap.add_argument("--variant", default="")
    ap.add_argument("--passes", default="")
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--limit", type=int, default=60)
    a = ap.parse_args()
    passes = [p for p in a.passes.split(",") if p] or None
    by_cls: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    loads = collections.Counter()
    detail = []
    for r in rows(passes):
        name = r["name"]
        _, rest = name.split("-", 1)
        kind, variant = rest.rsplit("--", 1)
        loads[r["_pass"]] += 1
        if a.kind and kind != a.kind:
            continue
        if a.variant and variant != a.variant:
            continue
        for f in r.get("findings", []):
            c = f["cls"]
            if a.cls and c != a.cls:
                continue
            by_cls[c][name] += 1
            if a.detail:
                detail.append((name, r["w"], r["theme"], r["scale"], r["mode"], f, r.get("shot")))
    print("loads:", dict(loads))
    for c, cnt in sorted(by_cls.items(), key=lambda kv: -len(kv[1])):
        figs = collections.Counter()
        for n in cnt:
            figs[n.split("--")[0]] += 1
        print(f"\n## {c}: {len(cnt)} pages, {sum(cnt.values())} loads; kinds: {len(figs)}")
        print(
            "   "
            + ", ".join(
                f"{k.replace('chart-', '').replace('mermaid-', 'm:')}({v})" for k, v in figs.most_common(40)
            )
        )
    if a.detail:
        print()
        for d in detail[: a.limit]:
            name, w, th, sc, mode, f, shot = d
            ff = {k: v for k, v in f.items() if k != "cls"}
            print(
                f"{name} {w} {th} {sc} {mode} {f['cls']} {json.dumps(ff, ensure_ascii=False)[:400]} {shot or ''}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
