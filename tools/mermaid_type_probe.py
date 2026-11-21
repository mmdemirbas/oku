#!/usr/bin/env python3
"""Which Mermaid diagram types does the kit actually draw?

Builds one page holding a minimal diagram of every type in CLAIMED through
`oku preview` (the build's own path), opens it in headless Chromium and
prints one row per type: drawn, or the parse error the kit showed instead.

CLAIMED is the list docs/diagrams.md names as "Tested in this kit". The
sentence is prose, so nothing fails when the vendored Mermaid stops (or
never started) drawing one of them; this script is the measurement behind
it, and the one to re-run before and after a Mermaid upgrade.

Run from the repo root:

    uv run python tools/mermaid_type_probe.py

Exits 1 when any claimed type does not draw.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent

CLAIMED: dict[str, str] = {
    "flowchart": "flowchart LR\n  A --> B",
    "sequence": "sequenceDiagram\n  A->>B: hello",
    "class": "classDiagram\n  class Animal\n  Animal <|-- Dog",
    "state": "stateDiagram-v2\n  [*] --> Idle\n  Idle --> Busy",
    "ER": "erDiagram\n  CUSTOMER ||--o{ ORDER : places",
    "journey": "journey\n  title A day\n  section Morning\n    Wake up: 3: Me",
    "gantt": (
        "gantt\n  title Plan\n  dateFormat YYYY-MM-DD\n  section One\n"
        "  Task A :a1, 2026-01-01, 3d\n  Task B :after a1, 4d\n  section Two\n"
        "  Task C :2026-01-03, 5d"
    ),
    "pie": 'pie title Share\n  "a" : 3\n  "b" : 5',
    "requirement": (
        "requirementDiagram\n  requirement r1 {\n    id: 1\n    text: works\n"
        "    risk: high\n    verifymethod: test\n  }\n  element e1 {\n"
        "    type: simulation\n  }\n  e1 - satisfies -> r1"
    ),
    "gitGraph": "gitGraph\n  commit\n  branch dev\n  commit\n  checkout main\n  merge dev",
    "c4": (
        'C4Context\n  title System\n  Person(a, "User", "reads")\n'
        '  System(b, "Kit", "renders")\n  Rel(a, b, "uses")'
    ),
    "mindmap": "mindmap\n  root((kit))\n    charts\n    tables",
    "timeline": "timeline\n  title History\n  2024 : start\n  2025 : grow",
    "quadrantChart": (
        "quadrantChart\n  title Reach\n  x-axis Low --> High\n  y-axis Low --> High\n"
        "  quadrant-1 A\n  quadrant-2 B\n  quadrant-3 C\n  quadrant-4 D\n"
        "  Point: [0.3, 0.6]"
    ),
    "sankey-beta": "sankey-beta\n\nA,B,10\nA,C,5",
    "xychart-beta": (
        'xychart-beta\n  title "Sales"\n  x-axis [a, b, c]\n  y-axis "v" 0 --> 10\n  bar [1, 5, 9]'
    ),
    "block-beta": "block-beta\n  columns 2\n  a b",
    "packet-beta": 'packet-beta\n0-15: "Source Port"\n16-31: "Destination Port"',
    "architecture-beta": (
        "architecture-beta\n  group api(cloud)[API]\n"
        "  service db(database)[Database] in api\n"
        "  service server(server)[Server] in api\n  db:L -- R:server"
    ),
}

SETTLED = "(el) => el._rendered === true || !!el.querySelector('.okd-error-card')"

READ = """(el) => {
  const err = el.querySelector('.okd-error-msg');
  if (err) return {ok: false, detail: err.textContent.trim()};
  let best = null;
  for (const svg of el.querySelectorAll('svg')) {
    const r = svg.getBoundingClientRect();
    if (!best || r.width * r.height > best.w * best.h) {
      best = {w: Math.round(r.width), h: Math.round(r.height),
              n: svg.querySelectorAll('*').length};
    }
  }
  if (!best || best.n < 3) return {ok: false, detail: 'no drawing'};
  const size = best.w + 'x' + best.h + ', ' + best.n + ' nodes';
  if (best.w < MIN_SIDE || best.h < MIN_SIDE) {
    return {ok: false, detail: 'drawn too small to read: ' + size};
  }
  return {ok: true, detail: size};
}""".replace("MIN_SIDE", "8")


def build_page(workdir: Path) -> Path:
    parts = ["---", "title: Mermaid type probe", "summary: One diagram per type.", "---", ""]
    for name, src in CLAIMED.items():
        parts += [f"## {name}", "", "```mermaid", src, "```", ""]
    page = workdir / "probe.md"
    page.write_text("\n".join(parts), encoding="utf-8")
    out = workdir / "out"
    run = subprocess.run(
        [sys.executable, "-m", "oku.cli", "preview", "--out", str(out), str(page)],
        capture_output=True,
        text=True,
        cwd=REPO,
        check=False,
    )
    if run.returncode != 0:
        sys.exit(f"oku preview failed:\n{run.stderr}")
    reply = json.loads(run.stdout.strip().splitlines()[-1])
    html = reply.get("html")
    if not html:
        sys.exit(f"oku preview named no html; reply keys: {sorted(reply)}")
    return Path(html)


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        html = build_page(Path(tmp))
        requests: list[str] = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.on("request", lambda r: requests.append(r.url))
            page.goto(html.as_uri())
            page.wait_for_function("window.__okuRendered === true", timeout=30_000)
            hosts = page.locator("oku-diagram")
            names = list(CLAIMED)
            if hosts.count() != len(names):
                sys.exit(f"expected {len(names)} diagrams, the page holds {hosts.count()}")
            rows = []
            for i, name in enumerate(names):
                handle = hosts.nth(i).element_handle()
                handle.scroll_into_view_if_needed()
                page.wait_for_function(SETTLED, arg=handle, timeout=30_000)
                rows.append((name, handle.evaluate(READ)))
            browser.close()

    source = next((u for u in requests if "mermaid" in u and u.endswith(".js")), "?")
    origin = "CDN" if source.startswith("http") else "local vendor copy"
    print(f"mermaid loaded from the {origin}: {source.rsplit('/', 1)[-1]}")
    failed = 0
    for name, result in rows:
        mark = "drawn " if result["ok"] else "FAILED"
        failed += not result["ok"]
        print(f"  {mark}  {name:<18} {result['detail'][:110]}")
    print(f"{len(rows) - failed}/{len(rows)} claimed types draw")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
