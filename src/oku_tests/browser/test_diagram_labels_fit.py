"""A diagram's words are whole, and its dates are not printed through each other.

Two ways a Mermaid label lost its end. The kit set edge labels at 12px in
the theme Mermaid measures with and at 13px in the page that shows them,
so `approve` was drawn as `approv` in a box cut for the smaller size. And
a gantt gets a date for every tick d3 picks, whatever the width: at 390px
fifteen of them were one grey bar.
"""

from __future__ import annotations

import http.server
import json
import threading

import pytest

from oku import cli

from ._dense import KIT, open_page

pytestmark = pytest.mark.browser

PAGE = """---
title: Labels
summary: Diagrams whose words have to survive.
---

## State {#state}

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Review: submit
  Review --> Draft: changes asked
  Review --> Published: approve
```

## Entities {#er}

```mermaid
erDiagram
  AUTHOR ||--o{ PAGE : writes
  PAGE ||--|{ BLOCK : contains
```

## Plan {#plan}

```mermaid
gantt
  title Release plan
  dateFormat YYYY-MM-DD
  section Design
  Tokens :done, 2026-01-05, 7d
  Charts :active, 2026-01-12, 12d
  section Build
  Diagrams :2026-01-15, 8d
  Accessibility :crit, 2026-01-23, 6d
```

## Context {#c4}

```mermaid
C4Context
  Person(a, "Author", "Writes")
  Person_Ext(b, "Reader", "Reads")
  System(c, "oku", "Builds")
  Rel(a, c, "Runs")
```
"""


@pytest.fixture(scope="module", params=[390, 1440])
def pg(request, browser, tmp_path_factory):
    d = tmp_path_factory.mktemp("diagramlabels").resolve()
    (d / "_oku").symlink_to(KIT, target_is_directory=True)
    (d / "kit.json").write_text(json.dumps({"name": "probe"}), encoding="utf-8")
    (d / "p.md").write_text(PAGE, encoding="utf-8")
    stub = cli._stub_for("p", inline_manifest={"schema_version": 1, "root": ".", "pages": []})
    (d / "p.html").write_text(stub, encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(d))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    page = open_page(browser, f"http://127.0.0.1:{httpd.server_address[1]}/p.html", request.param)
    drawn = page.evaluate("() => document.querySelectorAll('.okd-render svg').length")
    assert drawn == 4, f"{drawn} of 4 diagrams drew"
    yield page
    page.close()
    httpd.shutdown()


def test_no_label_is_wider_than_the_box_it_was_given(pg):
    got = pg.evaluate(
        """() => [...document.querySelectorAll('.okd-render foreignObject')].map((f) => {
          const words = document.createRange(); words.selectNodeContents(f);
          return { text: f.textContent.trim(), over: words.getBoundingClientRect().width - f.getBoundingClientRect().width };
        }).filter((r) => r.text)"""
    )
    assert any(r["text"] == "approve" for r in got), got
    cut = [r for r in got if r["over"] > 1]
    assert not cut, f"labels cut by their own box: {cut}"


def test_the_dates_of_a_plan_stand_apart(pg):
    boxes = pg.evaluate(
        """() => [...document.querySelectorAll('#plan')].map((h) => h.closest('section'))[0]
          .querySelectorAll('.grid .tick text').length && [...document.querySelector('#plan').closest('section')
          .querySelectorAll('.grid .tick text')].map((t) => { const r = t.getBoundingClientRect(); return [r.left, r.right, t.textContent]; })"""
    )
    assert boxes and len(boxes) >= 2, f"the axis says no scale: {boxes}"
    close = [(a[2], b[2]) for a, b in zip(boxes, boxes[1:]) if b[0] < a[1] + 2]
    assert not close, f"dates printed through each other: {close}"


def test_a_c4_relation_is_read_against_the_card(pg):
    """Its name is laid wherever the line runs, over a box included."""
    halo = pg.evaluate(
        """() => { const t = [...document.querySelector('#c4').closest('section').querySelectorAll('text')]
          .find((e) => e.textContent.trim() === 'Runs'); const cs = getComputedStyle(t);
          return [cs.paintOrder, cs.stroke, parseFloat(cs.strokeWidth), getComputedStyle(document.querySelector('oku-diagram')).backgroundColor]; }"""
    )
    assert halo[0].startswith("stroke") and halo[1] == halo[3] and halo[2] >= 3, halo
