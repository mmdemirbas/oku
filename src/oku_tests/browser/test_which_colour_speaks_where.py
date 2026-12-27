"""The accent is the page and a hue is one section.

A page with an accent once showed three colours in its sidebar: the page
being read in the accent, the section being read in its hue, and that
section's own subsections in the accent again. The rule is in chrome.css
beside the tokens; these read it off the rendered page.
"""

from __future__ import annotations

import http.server
import threading

import pytest

from oku import cli

from ._wait import box_stable, page_quiet, until

pytestmark = pytest.mark.browser

PAGE = f"""---
title: Colours
eyebrow: Fixture
accent: teal
---

> [!TLDR]
> One line.

## First {{#first}}

Text with a [link](#second).

### Part one {{#part-one}}

{"Text. " * 200}

### Part two {{#part-two}}

{"Text. " * 200}

## Second {{#second}}

```oku-kpi-grid
{{"tiles":[{{"num":"1","label":"a"}},{{"num":"2","label":"b"}},{{"num":"3","label":"c"}},{{"num":"4","label":"d"}}]}}
```

{"Text. " * 800}
"""


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    docs = tmp_path_factory.mktemp("colours") / "docs"
    docs.mkdir()
    for name in ("colours", "other"):
        (docs / f"{name}.md").write_text(PAGE, encoding="utf-8")
        (docs / f"{name}.html").write_text(cli._stub_for("Colours"), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _open(browser, base, *, width=1440, height=900, theme="light", touch=False):
    ctx = browser.new_context(
        viewport={"width": width, "height": height}, color_scheme=theme, has_touch=touch
    )
    page = ctx.new_page()
    page.goto(f"{base}/colours.html", wait_until="load")
    page_quiet(page)
    return ctx, page


# A colour as numbers, whatever notation the browser hands back, over
# white: a neutral fill is the ink at 8% and carries the ink's own hue.
RGB = """const rgb = (c) => { const x = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  for (const f of ['#fff', c]) { x.fillStyle = f; x.fillRect(0, 0, 1, 1); } return [...x.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const v = (el, name) => rgb(getComputedStyle(el).getPropertyValue(name).trim());"""


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_accent_is_the_page_and_a_hue_is_a_section(browser, base, theme):
    ctx, page = _open(browser, base, theme=theme)
    try:
        page.evaluate(
            """() => { document.documentElement.style.scrollBehavior = 'auto';
              scrollTo(0, document.querySelector('#part-two').getBoundingClientRect().top + scrollY - 60); }"""
        )
        until(page, "() => document.querySelector('.toc-sub a.active')")
        got = page.evaluate(
            "() => {"
            + RGB
            + """
            const q = (s) => document.querySelector(s), css = (el, p) => rgb(getComputedStyle(el)[p]);
            const sec = q('main > section#first'), row = q('.toc-h2.active');
            return {
              accent: v(document.documentElement, '--accent'),
              cover: v(q('header.cover'), '--hue'),
              link: css(q('main > section#first > p a'), 'color'),
              section: v(sec, '--hue'), marker: rgb(getComputedStyle(sec.querySelector('h2'), '::before').backgroundColor),
              row: v(row, '--hue'), rowIs: row.dataset.target,
              sub: css(q('.toc-sub a.active'), 'borderLeftColor'),
              page: css(q('.page-nav-item.active > a'), 'backgroundColor'),
              kpi: v(q('.kpi'), '--hue'), second: v(q('main > section#second'), '--hue'),
              ramp: [1,2,3,4,5,6,7,8].map(i => v(document.documentElement, '--hue-' + i).join()),
            }; }"""
        )
        assert got["cover"] == got["accent"] == got["link"], got
        assert got["rowIs"] == "first", got
        # One section, one colour: its marker, its row, its subsections' mark.
        assert got["section"] == got["marker"] == got["row"] == got["sub"], got
        assert got["section"] != got["accent"], got
        assert got["kpi"] == got["second"] != got["section"], got
        # The page being read is a neutral row: no tint of the accent.
        r, g, b = got["page"]
        assert max(r, g, b) - min(r, g, b) <= 24, f"the current page's row is coloured: {got['page']}"
        # The accent took a step of the ramp; no other step still wears it.
        assert len(set(got["ramp"])) == 8, got["ramp"]
    finally:
        ctx.close()


def test_the_top_band_leaves_the_sidebar_to_the_sidebar(browser, base):
    """The band behind the corner row spans the window. It stood over the
    panel, so the filter in the panel's first row was painted over at
    every desk width and only its keyboard focus showed it was there."""
    ctx, page = _open(browser, base)
    try:
        until(page, "() => document.body.classList.contains('drawer-pinned')")
        box_stable(page, "page-nav")
        got = page.evaluate(
            """() => { const f = document.querySelector('.page-nav-filter-input').getBoundingClientRect();
              const z = (s) => +getComputedStyle(document.querySelector(s)).zIndex;
              const btn = getComputedStyle(document.querySelector('.drawer-toggle'));
              return { y: f.y, h: f.height, nav: z('page-nav'), band: z('.okt-top-veil'),
                       button: btn.backgroundColor, ring: btn.boxShadow }; }"""
        )
        assert got["nav"] > got["band"], got
        assert got["y"] < 68 and got["h"] >= 28, got
        # Pinned is the layout, not something the button holds open.
        assert got["button"] == "rgba(0, 0, 0, 0)" and got["ring"] == "none", got
    finally:
        ctx.close()
