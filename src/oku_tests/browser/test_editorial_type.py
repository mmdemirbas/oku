"""The editorial redesign, as numbers.

The owner called the kit dated, and the audit named what made it so:
serif headings over a serif body with italic serif labels, prose links
in the browser's own #0000EE, justified lines stretched around code
spans, inline code as a bordered accent pill, line numbers on a
two-line command, text visible between the phone's corner buttons, and
rows already scrolled past showing above a pinned table header. Each
case below pins one of those as a computed value or a box, because a
screenshot of the fix is evidence and not the rule.
"""

from __future__ import annotations

import http.server
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import measured, page_quiet

pytestmark = pytest.mark.browser

KIT = Path(__file__).resolve().parents[3] / "kit"

PARA = (
    "Every checkpoint flushes whatever the writer has buffered, and a five-second "
    "checkpoint interval on a modestly sized topic produces twelve files per minute "
    "per bucket, none of them anywhere near the target size. The table stays correct "
    "throughout; what degrades is planning, because the planner has to open every "
    "footer before it can prune anything at all."
)
CODE_PARA = (
    'The stub loads the kit through `<script src="_oku/chrome.js" defer>` and the '
    "renderer through a second tag, so a page that never calls `OkuRenderer.render()` "
    "still gets the chrome; the runtime reads `window.__okuManifest` before it asks "
    "the server for anything, which is what makes a standalone file work offline."
)
ROWS = "\n".join(f"| step {i} | done | {i}d |" for i in range(40))

PAGE_MD = f"""---
title: Compaction on primary-key tables
summary: Why small files pile up and what the compaction job does about them.
---

> [!TLDR]
> Streaming writes leave thousands of small files.

## Why small files appear {{#why}}

{PARA}

{CODE_PARA}

See [the compaction guide](https://example.org/guide) for the long version.

### A short command {{#short}}

```bash
oku build
oku verify
```

### A longer program {{#long}}

```python
def plan(files):
    groups = []
    for f in files:
        if f.size < TARGET:
            groups.append(f)
    return groups


print(plan([]))
```

## The plan, step by step {{#steps}}

| Step | State | Took |
|---|---|---|
{ROWS}

## After {{#after}}

{PARA}

{PARA}
"""


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    d = tmp_path_factory.mktemp("editorial")
    (d / "_oku").symlink_to(KIT, target_is_directory=True)
    manifest = {
        "schema_version": 1,
        "root": ".",
        "pages": [{"path": "page.html", "source": "page.md", "title": "Compaction", "parent": None}],
    }
    (d / "page.md").write_text(PAGE_MD, encoding="utf-8")
    (d / "page.html").write_text(cli._stub_for("Compaction", inline_manifest=manifest), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(d))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/page.html"
    httpd.shutdown()


def _open(browser, url, width, height, theme="light"):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.add_init_script(f"localStorage.setItem('theme-pref', '{theme}')")
    page.goto(url)
    page_quiet(page)
    return page


@pytest.fixture(scope="module")
def desk(site, browser):
    page = _open(browser, site, 1440, 900)
    yield page
    page.close()


FACE = """sel => { const e = document.querySelector(sel); if (!e) return null;
  const c = getComputedStyle(e);
  return { family: c.fontFamily.split(',')[0].replace(/["']/g, '').trim(),
           weight: +c.fontWeight, style: c.fontStyle, size: parseFloat(c.fontSize) }; }"""


def test_headings_are_the_tools_voice_and_prose_the_documents(desk) -> None:
    got = {
        k: desk.evaluate(f"({FACE})('{sel}')")
        for k, sel in {
            "h1": "header.cover h1",
            "h2": "#why > h2",
            "h3": "#short",
            "p": "#why > p",
            "subtitle": "header.cover .subtitle",
            "tldr": ".tldr .tldr-label",
        }.items()
    }
    assert all(got.values()), got
    for k in ("h1", "h2", "h3"):
        assert got[k]["family"] == "Inter" and got[k]["weight"] >= 600, got
    assert got["p"]["family"] == "Literata", got
    assert got["h1"]["size"] > got["h2"]["size"] > got["h3"]["size"] > got["p"]["size"], got
    for k in ("subtitle", "tldr"):
        assert got[k]["family"] == "Inter" and got[k]["style"] == "normal", got


def _link(page):
    return page.evaluate(
        """() => { const a = document.querySelector('main p a[href^="https"]');
        const c = getComputedStyle(a);
        const accent = getComputedStyle(document.body).getPropertyValue('--accent').trim();
        const probe = document.createElement('i'); probe.style.color = accent;
        document.body.appendChild(probe); const want = getComputedStyle(probe).color; probe.remove();
        return { color: c.color, want, line: c.textDecorationLine,
                 deco: c.textDecorationColor, offset: c.textUnderlineOffset,
                 text: getComputedStyle(a.closest('p')).color }; }"""
    )


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_a_prose_link_is_the_accent_with_a_soft_underline(site, browser, theme) -> None:
    """It was the browser's #0000EE (rgb 158,158,255 in dark), turning
    violet once visited."""
    page = _open(browser, site, 1440, 900, theme)
    got = _link(page)
    page.close()
    assert got["color"] == got["want"], got
    assert got["color"] not in ("rgb(0, 0, 238)", "rgb(158, 158, 255)", "rgb(85, 26, 139)"), got
    assert got["color"] != got["text"], f"a link must not read as body text: {got}"
    assert "underline" in got["line"], got
    assert got["deco"].startswith(("rgba(", "color(")) and got["deco"] != got["color"], (
        f"the underline is a softer tone than the link: {got}"
    )
    assert got["offset"] not in ("auto", "0px"), got


ALIGN = """sel => getComputedStyle(document.querySelector(sel)).textAlign"""


def test_a_line_holding_code_is_not_justified(desk) -> None:
    hyph = desk.evaluate("() => document.documentElement.getAttribute('data-oku-hyphens')")
    plain = desk.evaluate(f"({ALIGN})('#why > p')")
    coded = desk.evaluate(
        "() => getComputedStyle([...document.querySelectorAll('#why > p')].find(p => p.querySelector('code'))).textAlign"
    )
    assert coded in ("start", "left"), coded
    if hyph == "on":
        assert plain == "justify", plain


def test_a_phone_sets_prose_ragged_right(site, browser) -> None:
    page = _open(browser, site, 390, 664)
    got = page.evaluate(f"({ALIGN})('#why > p')")
    page.close()
    assert got in ("start", "left"), got


def test_inline_code_is_a_quiet_fill_in_the_text_colour(desk) -> None:
    got = desk.evaluate(
        """() => { const c = document.querySelector('main p code');
        const s = getComputedStyle(c), p = getComputedStyle(c.closest('p'));
        return { border: s.borderTopWidth, borderStyle: s.borderTopStyle, color: s.color,
                 text: p.color, bg: s.backgroundColor }; }"""
    )
    assert got["border"] == "0px" or got["borderStyle"] == "none", got
    assert got["color"] == got["text"], got
    assert got["bg"] not in ("rgba(0, 0, 0, 0)", "transparent"), got


def test_a_short_block_has_no_line_number_column(desk) -> None:
    got = desk.evaluate(
        """() => { const col = id => {
            const n = document.getElementById(id).nextElementSibling;
            const pre = n && (n.matches('pre') ? n : n.querySelector('pre'));
            const ln = pre && pre.querySelector('.okt-code-ln');
            if (!ln) return null;
            return { w: ln.getBoundingClientRect().width, vis: getComputedStyle(ln).visibility };
        };
        return { short: col('short'), long: col('long') }; }"""
    )
    assert got["long"] and got["long"]["w"] > 10 and got["long"]["vis"] == "visible", got
    assert got["short"] is None or got["short"]["w"] < 1 or got["short"]["vis"] == "hidden", got


def test_the_language_label_is_readable(desk) -> None:
    got = desk.evaluate(
        """() => { const l = document.querySelector('.okt-code-bar > .okt-code-lang');
        const s = getComputedStyle(l);
        return { color: s.color, size: parseFloat(s.fontSize), opacity: +s.opacity }; }"""
    )
    assert got["size"] >= 12 and got["opacity"] >= 0.5, got


def test_a_phone_has_a_strip_behind_its_corner_row(site, browser) -> None:
    """At 390 the row spans the width, and the line scrolling under it
    showed between and behind the buttons."""
    page = _open(browser, site, 390, 664)
    page.evaluate("() => window.scrollTo(0, 600)")
    got = measured(
        page,
        """() => { const v = document.querySelector('.okt-top-veil');
        const r = v.getBoundingClientRect();
        const bottoms = [...document.querySelectorAll('.ctrl-btn, .okt-rail')]
          .filter(e => getComputedStyle(e).display !== 'none' && e.getBoundingClientRect().height > 0 && e.getBoundingClientRect().top < 100)
          .map(e => e.getBoundingClientRect().bottom);
        const bg = getComputedStyle(v).backgroundColor;
        const a = (bg.match(/[\\d.]+(?=\\)$)/) || ['1'])[0];
        return { top: r.top, bottom: r.bottom, width: r.width, chrome: Math.max(...bottoms),
                 alpha: bg.startsWith('rgba') || bg.includes('/') ? parseFloat(a) : 1 }; }""",
    )
    page.close()
    assert got["top"] <= 0 and got["width"] >= 389, got
    assert got["bottom"] >= got["chrome"], f"the strip stops above the buttons: {got}"
    assert got["bottom"] <= got["chrome"] + 8, f"the strip reaches down into the page: {got}"
    assert got["alpha"] >= 0.8, got


def test_a_pinned_header_masks_the_rows_above_it(desk) -> None:
    """Rows already scrolled past showed between the viewport's top and a
    header parked under the corner row. The mask is drawn in the page
    colour and has to reach from the header to the top edge: a shadow on
    the ghost, a sticky block on the scroller of a table that fits (a
    cell's box-shadow does nothing under border-collapse)."""
    desk.evaluate(
        """() => { document.documentElement.style.scrollBehavior = 'auto';
        const t = document.querySelector('#steps').parentElement.querySelector('table');
        window.scrollTo(0, t.getBoundingClientRect().top + scrollY + 400); }"""
    )
    got = measured(
        desk,
        """() => { const wrap = document.querySelector('#steps').parentElement.querySelector('.okt-table-wrap');
        if (wrap.getAttribute('data-stuck') !== '1') return { stuck: false };
        const ghost = wrap.querySelector('.okt-table-ghost[data-stuck="1"]');
        const th = wrap.querySelector('thead th');
        const bg = getComputedStyle(document.body).backgroundColor;
        if (ghost) {
          const s = getComputedStyle(ghost);
          return { stuck: true, ghost: true, top: ghost.getBoundingClientRect().top,
                   reach: 2 * parseFloat(s.getPropertyValue('--okt-mask')), paint: s.boxShadow, bg };
        }
        const m = getComputedStyle(wrap.querySelector('.okt-table-scroll'), '::before');
        return { stuck: true, ghost: false, top: th.getBoundingClientRect().top,
                 reach: parseFloat(m.height), paint: m.backgroundColor + ' ' + m.position, bg }; }""",
    )
    desk.evaluate("() => window.scrollTo(0, 0)")
    assert got["stuck"], got
    assert abs(got["reach"] - got["top"]) <= 1.5, f"the mask does not reach the top edge: {got}"
    assert got["bg"] in got["paint"], got
