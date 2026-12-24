"""What a page looks like when the author writes only content.

The kit's job is to make `title` + `summary` + prose render as a
finished page. Each test here pins one default that did not, measured
rather than eyeballed:

  * an untitled `> [!TLDR]` printed the words "TL;DR" twice
  * the TL;DR gradient faded to a violet-leaning neutral, so it read
    teal-to-lavender under any accent that was not the default indigo
  * a cover with nothing but a title sat in a 156px tinted panel
  * a three-row table shipped no filter box, no row counter and no
    gear — hidden outright by a size rule, so unlike every other table
    hovering it brought nothing back

The page below sets exactly two front-matter fields. That is the
point — anything an author has to add to get a decent result is the
formatting work this suite exists to remove.
"""

from __future__ import annotations

from ._wait import page_quiet

import http.server
import threading
from pathlib import Path

import pytest

from oku import cli

pytestmark = pytest.mark.browser

KIT = Path(__file__).resolve().parents[3] / "kit"

# Long enough to wrap several times at every content width, so the
# characters-per-line measurement has lines to average over.
PARA = (
    "Every checkpoint flushes whatever the writer has buffered, and a five-second "
    "checkpoint interval on a modestly sized topic produces twelve files per minute "
    "per bucket, none of them anywhere near the target size. The table stays correct "
    "throughout; what degrades is planning, because the planner has to open every "
    "footer before it can prune anything at all."
)

PAGE_MD = f"""---
title: Compaction on primary-key tables
summary: Why small files pile up and what the compaction job does about them.
---

> [!TLDR]
> Streaming writes leave thousands of small files.

## Why small files appear {{#why}}

{PARA}

{PARA}

## What the job does {{#what}}

| Stage | Input | Output |
|---|---|---|
| Plan | manifest list | rewrite groups |
| Execute | small files | merged files |
| Commit | merged files | new snapshot |

## A table worth filtering {{#big}}

| Stage | Input | Output |
|---|---|---|
| a | 1 | x |
| b | 2 | x |
| c | 3 | x |
| d | 4 | x |
| e | 5 | x |
| f | 6 | x |
| g | 7 | x |
| h | 8 | x |
"""

# A second page carrying only a title — no summary — so the cover has
# nothing but the h1 to hold.
TITLE_ONLY_MD = """---
title: Bare
---

## Body {#body}

Text.
"""

TITLED_TLDR_MD = """---
title: Titled
summary: The TL;DR carries a real title.
---

> [!TLDR] Where we are
> Body line.

## Body {#body}

Text.
"""

SOURCES = {
    "page": ("Compaction on primary-key tables", PAGE_MD),
    "bare": ("Bare", TITLE_ONLY_MD),
    "titled": ("Titled", TITLED_TLDR_MD),
}


@pytest.fixture(scope="module")
def defaults_url(tmp_path_factory):
    d = tmp_path_factory.mktemp("defaults")
    (d / "_oku").symlink_to(KIT, target_is_directory=True)
    manifest = {
        "schema_version": 1,
        "root": ".",
        "pages": [
            {"path": f"{stem}.html", "source": f"{stem}.md", "title": title, "parent": None}
            for stem, (title, _md) in SOURCES.items()
        ],
    }
    for stem, (title, md) in SOURCES.items():
        (d / f"{stem}.md").write_text(md, encoding="utf-8")
        (d / f"{stem}.html").write_text(cli._stub_for(title, inline_manifest=manifest), encoding="utf-8")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(d))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture(scope="module")
def rendered(defaults_url, browser):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(f"{defaults_url}/page.html")
    page_quiet(page)
    yield page
    page.close()


# ---------- TL;DR ----------


def test_untitled_tldr_does_not_print_its_own_name_twice(rendered):
    """`> [!TLDR]` with no title rendered the pill AND an h2 reading
    "TL;DR". The starter template emits exactly that shape, so it was
    the default state of the block that opens most pages."""
    visible = rendered.evaluate(
        """() => {
        const t = document.querySelector('.tldr');
        return [...t.querySelectorAll('*')]
          .filter(e => e.offsetParent !== null || getComputedStyle(e).position === 'static')
          .filter(e => /^tl;dr$/i.test((e.textContent || '').trim()))
          .filter(e => e.getBoundingClientRect().width > 1)
          .map(e => e.tagName + '.' + e.className);
    }"""
    )
    assert len(visible) == 1, f"the words TL;DR are rendered {len(visible)} times: {visible}"
    assert visible[0].startswith("SPAN"), visible


def test_the_tldr_heading_survives_for_the_outline(rendered):
    """buildTOC() skips a section with no h2 and the search index reads
    the section heading, so hiding the duplicate must not delete it."""
    got = rendered.evaluate(
        """() => {
        const h = document.querySelector('.tldr h2');
        if (!h) return null;
        const r = h.getBoundingClientRect();
        return { text: h.textContent.replace('#','').trim(), cls: h.className,
                 w: Math.round(r.width), h: Math.round(r.height) };
    }"""
    )
    assert got is not None, "the TL;DR heading was removed, not hidden"
    assert got["text"] == "TL;DR", got
    assert got["cls"] == "okt-sr-only", got
    assert got["w"] <= 1 and got["h"] <= 1, f"the hidden heading still occupies space: {got}"


def test_a_titled_tldr_still_shows_its_title(defaults_url, browser):
    """The suppression is scoped to the duplicate. A real title has to
    render as a real, visible heading."""
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    try:
        page.goto(f"{defaults_url}/titled.html")
        page_quiet(page)
        got = page.evaluate(
            """() => {
            const h = document.querySelector('.tldr h2');
            const r = h.getBoundingClientRect();
            return { text: h.textContent.replace('#','').trim(), cls: h.className,
                     w: Math.round(r.width), h: Math.round(r.height) };
        }"""
        )
        assert got["text"] == "Where we are", got
        assert got["cls"] == "", got
        assert got["w"] > 50 and got["h"] > 10, f"the titled heading is not visible: {got}"
    finally:
        page.close()


def test_the_summary_is_a_lead_and_not_a_panel(rendered):
    """The TL;DR was a tinted, bordered card with a gradient, and beside
    a callout it made two coloured boxes on the first screen, before a
    word of the document. It is a lead now: no fill, no frame, one rule
    in the accent down its left. (The gradient's far stop was also how a
    violet tint reached pages under every other accent; with no gradient
    there is no stop to get wrong.)"""
    got = rendered.evaluate(
        """() => { const t = getComputedStyle(document.querySelector('.tldr'));
        const accent = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim();
        const probe = document.createElement('i'); probe.style.color = accent; document.body.appendChild(probe);
        const accentRgb = getComputedStyle(probe).color; probe.remove();
        return { image: t.backgroundImage, color: t.backgroundColor, top: t.borderTopWidth,
                 left: t.borderLeftWidth, leftColor: t.borderLeftColor, accentRgb, radius: t.borderTopLeftRadius }; }"""
    )
    assert got["image"] == "none", got
    assert got["color"] in ("rgba(0, 0, 0, 0)", "transparent"), got
    assert got["top"] == "0px" and got["radius"] == "0px", got
    assert got["left"] == "3px" and got["leftColor"] == got["accentRgb"], got


# ---------- cover ----------


def test_the_cover_subtitle_falls_back_to_summary(rendered):
    """`summary` is the line the author always writes. Authors were
    copying it verbatim into `subtitle` to fill the cover."""
    got = rendered.evaluate(
        """() => {
        const s = document.querySelector('header.cover .subtitle');
        return s ? s.textContent.trim() : null;
    }"""
    )
    assert got == "Why small files pile up and what the compaction job does about them.", got


def test_a_title_only_cover_shrinks_to_fit(defaults_url, browser):
    """With no eyebrow, subtitle or meta line the full panel padding
    left the h1 stranded in the top third of an empty rectangle."""
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    try:
        page.goto(f"{defaults_url}/bare.html")
        page_quiet(page)
        got = page.evaluate(
            """() => {
            const c = document.querySelector('header.cover');
            const h = c.querySelector('h1');
            const cb = c.getBoundingClientRect(), hb = h.getBoundingClientRect();
            return { bare: c.classList.contains('cover-bare'),
                     cover: Math.round(cb.height), h1: Math.round(hb.height),
                     slack: Math.round(cb.height - hb.height) };
        }"""
        )
        assert got["bare"] is True, got
        # The panel is padding plus the heading, nothing else. Before the
        # fix the same cover measured 156px around a 48px heading.
        assert got["slack"] <= 70, f"the bare cover still has {got['slack']}px of empty panel: {got}"
    finally:
        page.close()


# ---------- prose measure ----------


# This group used to assert the opposite: that running prose was
# clamped to a 45-75 character measure while visuals filled the column.
# That shipped, and the reader's verdict on it was "the text is still
# narrower than the other elements" — a right edge that steps in and
# out down the page costs more than the shorter line buys. The rule and
# its history live in test_presentation_measure.py; what survives here
# is the one line that belongs with the other defaults.


def test_prose_fills_the_column_like_everything_else(rendered):
    """A paragraph and a table on the same page end at the same x."""
    got = rendered.evaluate(
        """() => {
        const t = document.querySelector('#big .okt-table-wrap');
        const p = document.querySelector('main > section > p');
        return { table: Math.round(t.getBoundingClientRect().right),
                 para: Math.round(p.getBoundingClientRect().right) };
    }"""
    )
    assert abs(got["table"] - got["para"]) <= 1, got


def test_running_prose_is_justified_to_both_edges(rendered):
    """A justified paragraph ends every line except its last at exactly
    the column's right edge — which is the same edge the table, the code
    block and the cover use. Measured as line boxes, not as a computed
    property, because `text-align: justify` without `hyphens: auto` is
    the failure this has to distinguish itself from: it computes the
    same and renders as rivers."""
    got = rendered.evaluate(
        """() => {
        const p = document.querySelector('#why p');
        const r = document.createRange(); r.selectNodeContents(p);
        const lines = [...r.getClientRects()].filter(b => b.width > 1);
        const edge = Math.round(p.getBoundingClientRect().right);
        const cs = getComputedStyle(p);
        return { align: cs.textAlign,
                 hyphens: cs.hyphens || cs.webkitHyphens,
                 count: lines.length,
                 shortfall: lines.slice(0, -1).map(b => edge - Math.round(b.right)) };
    }"""
    )
    assert got["count"] >= 3, f"the fixture paragraph did not wrap: {got}"
    assert got["align"] == "justify", got
    assert got["hyphens"] == "auto", f"justify without hyphenation opens rivers: {got}"
    assert max(got["shortfall"]) <= 1, f"a line stopped short of the column edge: {got}"


def test_prose_is_justified_only_where_the_browser_hyphenates(rendered):
    """Justify needs hyphenation, and hyphenation is a dictionary the
    browser carries per language. Chromium carries none for Turkish, so a
    justified Turkish paragraph could only stretch its word spaces. The
    test asks the browser the same question independently of the kit —
    one long word in a narrow box, set with and without `hyphens: auto` —
    and requires the alignment to follow the answer in both languages."""
    got = rendered.evaluate(
        """() => {
        const breaks = (lang, word) => {
          const b = document.createElement('div');
          b.lang = lang;
          b.style.cssText = 'position:absolute;left:-9999px;width:3em;font:16px/20px serif;hyphens:manual';
          b.textContent = word; document.body.appendChild(b);
          const whole = b.getBoundingClientRect().height;
          b.style.hyphens = 'auto';
          const broken = b.getBoundingClientRect().height; b.remove();
          return broken > whole;
        };
        const html = document.documentElement, was = html.lang;
        const read = lang => {
          html.lang = lang; window.__okuHyphenation.apply();
          return { attr: html.getAttribute('data-oku-hyphens'),
                   align: getComputedStyle(document.querySelector('#why p')).textAlign };
        };
        const out = { en: read('en'), tr: read('tr'),
                      enBreaks: breaks('en', 'internationalization'),
                      trBreaks: breaks('tr', 'kaynaklandırılabilirlik') };
        html.lang = was; window.__okuHyphenation.apply();
        return out;
    }"""
    )
    for lang in ("en", "tr"):
        expect = "justify" if got[f"{lang}Breaks"] else "start"
        assert got[lang]["align"] == expect, got
        assert got[lang]["attr"] == ("on" if got[f"{lang}Breaks"] else "off"), got
    assert got["enBreaks"], f"the test browser hyphenates English, so the English case is exercised: {got}"


def test_short_strings_are_not_stretched_to_a_box_edge(rendered):
    """The scope is running prose, deliberately. A table cell, a chart
    label or a caption justified to its box edge is a fragment pulled
    apart, so nothing outside sentence text is in the selector list."""
    got = rendered.evaluate(
        """() => {
        const al = sel => { const e = document.querySelector(sel);
                            return e ? getComputedStyle(e).textAlign : null; };
        return { cell: al('#what .okt-table-wrap td'),
                 head: al('#what .okt-table-wrap th'),
                 heading: al('main > section > h2') };
    }"""
    )
    assert got["cell"] != "justify", got
    assert got["head"] != "justify", got
    assert got["heading"] != "justify", got


# ---------- table chrome is not conditional ----------


def test_every_table_ships_the_whole_toolbar(rendered):
    """Filter, count, view switcher, both copy buttons, gear, expand —
    on a three-row table and on an eighteen-row one alike.

    A row-count threshold used to strip the first four below seven rows,
    on the reasoning that a reader who can see every row has nothing to
    filter. The toolbar is revealed by hover, so on a small table there
    was nothing to reveal — the reader got a table that answered the
    pointer with nothing while every larger one answered with six
    controls, and read it as the kit having lost them. Sorting and
    column configuration are useful at any size besides — a reader sorts
    three rows as readily as thirty.
    """
    got = rendered.evaluate(
        """() => {
        const read = sel => {
          const w = document.querySelector(sel + ' .okt-table-wrap');
          const vis = s => { const e = w.querySelector(s); if (!e) return false;
                             const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
          // The LIST view renders each row as its own mini table inside
          // the same wrap, so count only the main table's own rows.
          const body = w.querySelector('table');
          return { rows: body.querySelectorAll(':scope > tbody > tr').length,
                   scale: w.dataset.scale || null,
                   filter: vis('.okt-filter'), stats: vis('.okt-stats'),
                   gear: vis('[data-cfg]'),
                   // The view switcher is stashed at rest on every table and
                   // moves into the gear popover on click, so presence is the
                   // question here, not visibility.
                   views: !!w.querySelector('.okt-view-group'),
                   copy: vis('[data-copy="tsv"]'), md: vis('[data-copy="md"]'),
                   expand: vis('[data-expand]') };
        };
        return { small: read('#what'), big: read('#big') };
    }"""
    )
    assert got["small"]["rows"] <= 6 and got["big"]["rows"] > 6, got
    for where, one in got.items():
        assert one["scale"] is None, (where, one)
        for control in ("filter", "stats", "gear", "views", "copy", "md", "expand"):
            assert one[control] is True, (where, control, one)


def test_three_rows_are_still_sortable(rendered):
    """Sorting is not a size question. The column affordance went with
    the rest of the toolbar under the old threshold, so a reader could
    not reorder the one table small enough to want reordering by eye."""
    got = rendered.evaluate(
        """() => {
        const th = document.querySelector('#what .okt-table-wrap th');
        return { sortable: th.classList.contains('okt-sortable'),
                 cursor: getComputedStyle(th).cursor,
                 arrow: getComputedStyle(th.querySelector('.okt-sort-btn'), '::after').content };
    }"""
    )
    assert got["sortable"], got
    assert got["cursor"] == "pointer", got
    assert got["arrow"] not in ("none", "normal"), got


def test_a_three_row_table_shares_the_column_edge(rendered):
    """A three-row table spans the column like every other block. This
    was once the other way round (fit-content, so three short cells were
    not stretched over 970px) and the card then stopped short of every
    block around it, which reads as a rendering fault."""
    got = rendered.evaluate(
        """() => {
        const w = document.querySelector('#what .okt-table-wrap');
        const t = w.querySelector('table');
        const p = document.querySelector('main > section > p');
        return { table: Math.round(t.getBoundingClientRect().right),
                 wrap: Math.round(w.getBoundingClientRect().right),
                 para: Math.round(p.getBoundingClientRect().right) };
    }"""
    )
    assert abs(got["wrap"] - got["para"]) <= 1, got
    # The table fills the card it sits in, minus the card's own padding.
    assert 0 <= got["wrap"] - got["table"] <= 14, got


def test_the_quiet_surface_has_no_hue_of_its_own(rendered):
    """--surface-2 backs 38 rules — table header band, chart tracks, code
    background, TOC hover. At #f5f3ff it carried 12 points of blue over
    red, which reads as intentional beside the default indigo accent and
    as an unrelated lavender everywhere else."""
    rgb = rendered.evaluate(
        """() => {
        const v = getComputedStyle(document.documentElement)
                    .getPropertyValue('--surface-2').trim();
        const d = document.createElement('div');
        d.style.color = v; document.body.appendChild(d);
        const c = getComputedStyle(d).color; d.remove();
        return c.match(/\\d+/g).slice(0, 3).map(Number);
    }"""
    )
    spread = max(rgb) - min(rgb)
    assert spread <= 5, f"--surface-2 is {rgb}, a spread of {spread} — it reads as a hue, not a neutral"
