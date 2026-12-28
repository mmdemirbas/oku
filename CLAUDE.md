# CLAUDE.md — oku

Onboarding notes for a fresh Claude Code session in this repo.
Read this before touching code. Skip nothing — every rule below was
the answer to a real bug the user pointed out.

The project is **oku** (Turkish imperative "read!"). Every layer
reads `oku`: the Python package (src/oku/), the CSS prefixes
(okt- / okc- / okd-), the JS globals (__oku*), the custom-event
names (oku:*), the data-attrs (data-oku-*), and the custom-element
tag names (oku-chart, oku-snippet, oku-diagram, oku-annotated-code,
oku-cite).

The repository was once called `html-doc`; the GitHub repo, the
local clone and every URL now say `oku`. Nothing should mention the
old name except this sentence.

## What this repo is

A shared HTML chrome kit + a Python CLI (`oku`) that authors
single-source **markdown pages** and renders them in the browser via
Custom Elements. No build step for content; the CLI converts each
`.md` source into a v2 page dict (`md_to_v2_page`) on the fly and
`renderer.js` walks it at page load.

Authoring shape: `docs/<page>.md` (source) + `docs/<page>.html` (thin
stub that loads the kit; it fetches `<page>.json`, which `oku serve` /
`oku build` synthesize from the .md).

### Page format (v3 — markdown-first)

A page is a `.md` file: YAML front-matter + a GFM body. The body is
**plain markdown**; kit primitives live in typed fences whose body is
ONE compact JSON object (same payload shapes as the schema `$defs`):

````markdown
---
title: Architecture
accent: teal
date: 2026-06-11
order: 40
summary: Runtime mental model + build pipeline.
---

> [!TLDR]
> Short summary.
>
> - bullet 1
> - bullet 2

## Section title {#anchor-id}

Lead paragraph with *emphasis* and `code`.

```oku-chart
{"type":"bar","rows":[{"label":"a","value":60},{"label":"b","value":80}]}
```

```mermaid
flowchart TB
  A --> B
```

*An italic line right after a mermaid fence becomes the caption.*
````

- Fence tags: `oku-chart`, `oku-table`, `oku-kpi-grid`, `oku-step-flow`,
  `oku-compare-grid`, `oku-example`, `oku-insight`, `oku-live-snippet`,
  `oku-annotated-code`, `oku-chart-grid`, `oku-timeline`, `oku-info-tip`,
  `oku-diagram`, `oku-copy`, `oku-references` — plus plain `mermaid` (GitHub renders it
  natively).
  `oku spec` prints this list from the code, and
  `test_content_regression.py` holds this sentence against it. The list
  named a fence that had been removed and omitted one that exists, which
  is what a hand-copied list does.

### Older pages (v1/v2 JSON)

JSON pages keep rendering indefinitely: v2 (`k/t/m/b`) natively,
v1 (`kind/title/blocks`) via the in-memory shim. Run
`oku migrate [path]` to convert any page-JSON to a v3 `.md` source
(deterministic, round-trips; the .json is removed).

### Two source formats. HTML is the output, not a source.

Worth stating plainly, because the phrase "markdown-first" reads like
a claim about the deliverable and is not one. **Every page ships as
HTML** — that is what `oku build` writes and what a reader opens.
The source format is a separate question: what the author types.

- **`.md`** — what an author writes. Front-matter + strict-GFM body.
- **`.json`** — v1/v2 pages written before the markdown format
  existed. They keep rendering forever; `oku migrate` converts one to
  `.md` when you want it converted.

Three more once existed for a measured comparison — `.src.html`
(authoring the *source* in HTML), `.adoc`, `.dj` — and were deleted
once markdown won. An author who wants raw HTML inside a page uses an
HTML island, which has no restrictions; that is a different thing from
writing the whole page in HTML, and it is the thing people actually
want. `_PAGE_SOURCE_PARSERS` / `_PAGE_SOURCE_EMITTERS` in cli.py stay
as a registry because `.json` is still a second entry.

### Build outputs

`oku build` produces two single-purpose trees under `dist/`:
- `dist/standalone/` — self-contained single files (humans, file://).
  Each HTML inlines kit + page JSON + `window.__okuManifest`.
- `dist/site/` — shared-assets multi-page site with Pagefind search
  (humans, HTTP). Holds the one `site-manifest.json` chrome.js fetches
  + `llms.txt` at the docs root.

There is no `dist/markdown/` tree: the `.md` sources ARE the canonical
AI/LLM surface.

## Top-level files

| File | Owns |
|---|---|
| `chrome.js` | Custom Elements (chart with 53 render modes, diagram, live-snippet, annotated-code, glossary-term, ext-ref, page-chrome / page-nav / page-toc), init-time DOM enhancement (table chrome, code fold, line numbers, sidebar wiring, bar-chart hover/click-pin/legend toggle), Prism + Mermaid lazy loaders, glossary tooltip controller, lightbox with pan/zoom/pinch fullscreen, the top rail (progress + landmark minimap), the presentation menu (text scale, width, theme, language, placeholders), the markdown viewer. ~13k LoC. |
| `chrome.css` | All visual tokens (light/dark, --series-1..--series-10, --prose-width), layout grid (asymmetric bleed, three-mode content width), every primitive's styling. ~6.5k LoC. |
| `styles/` | The styles over chrome.css, one override layer each; the registry is at the top of `chrome-boot.js`. |
| `renderer.js` | page JSON → DOM mapping. Walks `b[]`; strings parsed by the GFM block parser (headings → sections, paragraphs, lists, GFM tables, fences — `oku-*`/`mermaid` fences lift to typed blocks, def-lists, task-lists, HTML islands w/ executing scripts, admonitions); typed objects dispatched to typed renderers. v1→v2 shim keeps older pages rendering. ~2.6k LoC. |
| `kit/schema/page.schema.json` | JSON-schema for page payloads. Every page (converted from .md) validates against it; the optional `jsonschema` dep makes the check active. Chart `type` enum here is the single source of truth for known chart types. |
| `kit/{glossary,extrefs}/<domain>.json` | Central glossary + ext-ref registries by domain; fetched at runtime by chrome.js. |
| `src/oku/cli.py` | `oku init / build / clean / check / spec / done / vendor / verify / pdf / migrate / serve / preview` plus the v3 converter pair (`md_to_v2_page` / `page_to_md`), the strict-GFM + island lint (`_lint_md_string`), and the v1→v2 page shim (`_v1_to_v2`). |
| `src/oku/pack.py` | `oku pack` and `oku kit export`: the closure of chosen pages, laid out as a site tree with only those pages in it, `_pack.json`, and the leak check that runs before anything reaches `--out`. Builds on cli.py's converters and site helpers; cli.py imports it only when the command runs. |
| `src/oku/diagram_steps.py` | What a diagram's `steps` may name, read from the Mermaid source for `oku check`: boxes, arrows and messages of the ten types a step can walk. An incomplete reading accuses nothing it is unsure of. |
| `src/oku/pdf.py` | `oku pdf`: one page built as a standalone file in a temporary directory and printed by the Chromium `oku verify` drives, once the kit says it has drawn everything and with every network request refused. The sheet itself (size, margins, page numbers, breaks) is chrome.css's `@page` and `@media print`, so a browser's own print gives the same. |
| `src/oku/templates/` | `starter.{md,html}` — pair to copy when starting a new page. |
| `bin/oku` | PEP 723 shim — run without install via `uv run bin/oku …`. Points at `oku.cli:main`. |
| `docs/` | The kit's own documentation, authored via the kit. Use these as canonical examples. `docs/roadmap.md` tracks open phases. |

## Installing the tool globally

Other projects reach the kit through a globally installed `oku`, which
carries its OWN COPY of `kit/` inside the wheel. Editing this repo does
not change what those projects build with until the tool is reinstalled:

```bash
./ctl deploy    # the whole procedure, and it verifies itself
```

**Use `./ctl deploy`. Do not hand anyone the raw `uv tool install`
line** — it has a trap in it, and a command with a trap is one nobody
should be retyping from memory. `--force` alone is NOT enough: uv reuses
the cached wheel when the version string in `pyproject.toml` has not
changed, so the tool silently stays on the old kit while reporting a
successful install. `./ctl deploy` passes `--no-cache`, then compares
the repo's kit stamp against the one the installed tool reports and
exits non-zero when they differ. That comparison is the point — a stale
global tool reports success and then builds other projects with the old
kit, so the symptom arrives later, somewhere else, as "the kit
regressed".

`./ctl status` answers the same question without reinstalling.
`oku --version` prints the kit build stamp (`__okuKitBuild` in
chrome.js); standalone HTML files carry it inlined, so when a project
reports a kit bug, check the stamp in the artifact first.

The wheel's copy of `kit/` is assembled from a hand-maintained
`force-include` list in `pyproject.toml`. `test_packaging.py` checks
that list against the directory in both directions, because a kit file
nobody remembered to add ships as a silent absence — this repo renders
it, the tests pass, and every other project builds without it.

**The IntelliJ plugin is installed the same way: `./ctl deploy ide`.**
It brings the global oku up to this checkout first (the plugin needs an
oku that speaks its preview protocol), builds the zip on the target IDE's
own JBR (so a machine needs no JDK, which is why `build.gradle.kts` sets a
Java 21 bytecode target and no toolchain: the 2026.2 JBR is Java 25), and
puts it where each IDE reads plugins from — the IDE's own `PathManager`
rule, held for macOS, Linux and Windows layouts by `test_ide_install.py`.
A copy is found by plugin id and compared by content, not by version
string, which does not move with every code change, the same trap as the wheel.
`all`, a product code, part of a name, or a path; with no argument a
terminal is asked. Never hand someone the zip and "Install Plugin from
Disk".

**The tool's capabilities ship the same way, as extras.** `./ctl
deploy` installs `oku[search,verify]` and fetches the chromium the
tool's own playwright pins, then fails unless both import. It used to
install bare: every session in another project found `oku verify`
"not installed on this machine" and skipped the browser check, and
every `dist/site` it built shipped without a search index. The hint
the verify error printed named a `verify` extra that did not exist.
Held by the last two cases in `test_packaging.py`.

**A project's `_oku` goes through one stable link.** `oku init` from the
installed tool links `_oku` to `~/.local/share/oku/kit` (or
`$XDG_DATA_HOME/oku/kit`), and every run of the installed tool re-points
that link at its own assets. The assets' real path names a Python
version, so a reinstall under another one used to strand every project's
link at once. A checkout (`uv run`, `bin/oku`) never moves the stable
link, or every project on the machine would serve an uncommitted
working copy. Held by `test_stable_kit_link.py`.

## Develop / verify

```bash
uv sync --extra dev           # pulls pytest, ruff, jsonschema
oku check                     # schema + structural lint (the fast verify gate)
oku check --strict            # exit 1 on warnings too
oku build                     # writes dist/{standalone,site}/
oku verify                    # opens BOTH built trees in a browser
oku serve --no-watch          # local server (live-reload on by default)
uv run pytest -q              # 2500+ tests; should all pass
uv run pytest -q -n 8         # the same in parallel, ~5 min against 13-21
uv run ruff check . && uv run ruff format --check .
```

`oku check` is the canonical verify step for any doc-content
change — it runs the schema + a suite of structural checks (deprecated
kinds, duplicate anchors, unresolved glossary terms / ext-refs,
forbidden process language, chart shape sanity per type — including
the Tier 3 chord / geo / sankey / network / scatter-matrix /
parallel-coordinates payload shapes). Run it before calling a doc
change done. `oku build` invokes the same checks internally and
refuses to ship if it errors.

After ANY change to chrome.js / chrome.css: hard-reload the browser
(`location.reload(true)` from the page console, or close the tab and
re-open). The dev server doesn't cache aggressively, but Chrome
itself often holds the prior script in memory and the symptom looks
like "my change didn't take effect" — it did; the runtime is stale.

## Rules the user has set down

Each was the answer to a real bug. The ones whose reasoning runs long
are stated here and explained in full in `PRESENTATION-RULES.md` —
read that entry before changing anything it covers. The rest are short
enough that a pointer would cost what the rule costs, so they stay
whole below.

- **Contents drawer: one button, three states.** Held by `test_a_peek_moves_nothing`. → [why](PRESENTATION-RULES.md#contents-drawer-one-button-three-states)
- **The default has to render finished.** Held by `test_presentation_defaults`. → [why](PRESENTATION-RULES.md#the-default-has-to-render-finished)
- **One column, one right edge.** Held by `test_presentation_measure`. → [why](PRESENTATION-RULES.md#one-column-one-right-edge)
- **The rail does not move — and opening it is not moving.** A capsule
  between the corner buttons: section name, progress track with
  landmark marks, percentage; on a phone, no marks, and a tap on the
  capsule opens the contents. At rest the marks are under half strength
  and the capsule's fill is the canvas with no ring, so the band reads
  as a line; opening the rail brings the marks up and the white capsule
  back. Held by `test_page_rail`. → [why](PRESENTATION-RULES.md#the-rail-does-not-move-and-opening-it-is-not-mov)
- **Shape says what kind of thing it is.** Four rail-mark silhouettes,
  not eleven — bar for a heading, square/circle/diamond for
  table/chart/diagram, hollow square for every other figure. → [why](PRESENTATION-RULES.md#shape-says-what-kind-of-thing-it-is)
- **Panels of a chart grid share their scale.** One value axis per chart
  type, `"scales": "separate"` to opt out, an author's own bound stands.
  Held by `browser/test_chart_grid_scale.py`. → [why](PRESENTATION-RULES.md#panels-of-a-chart-grid-share-their-scale)
- **A wide diagram scrolls in its own box on a phone.** Held by `browser/test_phone_sequence.py`. → [why](PRESENTATION-RULES.md#a-sequence-diagram-scrolls-in-its-own-box-on-a-phone)
- **The top-right corner is one flex row, not five offsets.** Held by `test_invariants`. → [why](PRESENTATION-RULES.md#the-top-right-corner-is-one-flex-row-not-five-of)
- **One button holds every presentation choice.** Text size, column
  width, style, theme, language and placeholders are rows in the menu behind
  `.menu-toggle`; the corner keeps search and the warning indicator.
  Held by `test_chrome_menu.py`. → [why](PRESENTATION-RULES.md#one-button-holds-every-presentation-choice)
- **The reader can make the document bigger, and the document is all of
  it.** `zoom` on the reading column, so charts and diagrams grow with
  the prose. Held by `test_text_scale.py`. → [why](PRESENTATION-RULES.md#the-reader-can-make-the-document-bigger)
- **The width control has three stops, and you can see which one you are in.** Held by `test_reader_can_cycle_content_width`. → [why](PRESENTATION-RULES.md#the-width-control-has-three-stops-and-the-icon-h)
- **The theme control has three stops, and System is the only auto there is.** Held by `test_theme_modes.py`. → [why](PRESENTATION-RULES.md#the-theme-control-has-three-stops-and-system-is-o)
- **A link to a .md file opens the kit's viewer, not the browser's raw text.** Held by `test_a_relative_prose_link_is_not_carried`. → [why](PRESENTATION-RULES.md#a-link-to-a-md-file-opens-the-kit-s-viewer-not-t)
- **The kit's own strings follow the page's language.** Held by `test_i18n_coverage.py`. → [why](PRESENTATION-RULES.md#the-kit-s-own-strings-follow-the-page-s-language)
- **Anything the kit hangs off content must never become content.** → [why](PRESENTATION-RULES.md#anything-the-kit-hangs-off-content-must-never-be)
- **A card answers the pointer with light, never with position.** Held by `test_hovering_a_card_does_not_move_what_is_written_on_it`. → [why](PRESENTATION-RULES.md#a-card-answers-the-pointer-with-light-never-with)
- **A card that promises a picture shows the picture, and the picture is a clone.** Held by `test_compare_previews`. → [why](PRESENTATION-RULES.md#a-card-that-promises-a-picture-shows-the-picture)
- **A wide flowchart turns on a phone.** An LR or RL flowchart whose words
  would fall under `oku verify`'s 7px floor on a screen up to 768px wide
  is drawn top-down at the hand-off to Mermaid, and so are the sideways
  subgraphs of a TB one; the source keeps the author's direction. Held by `browser/test_phone_flowcharts.py`. → [why](PRESENTATION-RULES.md#a-wide-flowchart-turns-on-a-phone)
- **A table column is drawn as what it holds, and a doubt draws
  nothing.** Numbers right, dots on known levels, states and yes/no,
  `show` for bars and lines; only empty, `aria-hidden` elements are added,
  so every reader of a cell's text gets the author's. Held by
  `browser/test_table_columns.py`. → [why](PRESENTATION-RULES.md#a-table-column-is-drawn-as-what-it-holds)
- **A diagram can be followed step by step.** `steps` on an `oku-diagram`:
  at rest the drawing is whole, a step lights its boxes and arrows, and
  one sentence stands under it. What a path names is read twice, off the
  source by `diagram_steps.py` and off the drawing by chrome.js. Held by
  `browser/test_diagram_steps.py`. → [why](PRESENTATION-RULES.md#a-diagram-can-be-followed-step-by-step)
- **A label is fitted to the space it has, and measured after the font
  lands.** A chart's gutter is sized from its own labels, never from a
  constant; anything still too wide is shortened after paint with the
  whole string kept in a `<title>`. Held by `test_chart_label_fit`. → [why](PRESENTATION-RULES.md#a-label-is-fitted-to-the-space-it-has)

**Running prose is ragged-right, with `text-wrap: pretty`.** It was
justified with `hyphens: auto`, which three rules then had to fence in:
never on a line holding code (a code span is one unbreakable run, so
justify stretched the gaps around it to four letters), never on a phone
(too few words per line to spread the slack), and only where the
browser carries the page's hyphenation dictionary (Chromium has none for
Turkish). Each fence was the answer to a real defect, and the owner
still read the result as a printed page from another decade: none of the
free-form pages he compared oku with justifies. A delivered Turkish
report with no `lang:` was hyphenated by the English dictionary
(`arit-metiği`, `doğru-landı`). Ragged-right has no rivers to prevent
and no dictionary to ask; `pretty` keeps a last line from holding one
word, and headings take `text-wrap: balance`. The per-language hyphenation
probe that fed the justify rule went with it. Held by
`test_presentation_defaults.py::test_running_prose_is_ragged_right_and_never_hyphenated`
and `browser/test_editorial_type.py`.

**The page is a canvas, and everything on it is a card.** The owner
compared oku with free-form pages and found every version of the kit
dated, including two redesigns that kept a near-white paper; the look
he chose takes one reference page's visual system whole. A blue-grey
canvas (`--bg` #edf1f6, dark #0c1220) under white cards (`--surface`,
dark #141c2c): the cover is the hero card, each `##` section is a card
(`main > section`, bleeding outward by `--sec-pad` so the text inside
keeps the column's edges). A table, a code block, a compare and a step
card are sheets with one hairline edge (`--border`) at `--r-md` 14px; a
chart and a diagram are drawn straight on the section's card, and only
the `calm` style, which has no section cards, gives them a sheet. Before this every element lay on
one paper and only a line told a figure from the text around it, so a
page's structure could not be seen before its words were read. One
elevation system: the hairline, plus a faint two-layer shadow on the
section cards (`--card-shadow`); overlays keep `--shadow-2/3`. Every
radius, size and shadow in the stylesheet names a step of the scale on
`:root`. The TL;DR is a white card under the hero. A callout is a pastel
card in its type's colour with the icon on a 40px tile; a warning is
amber, and one that can cost the reader something (CAUTION, danger) is
red behind a 2px edge. The corner buttons are bare glyphs, and the one
pointed at or holding its panel open stands on a white tile. The field
step clears every tree accent at 4.5:1 as link text only because the
amber and green accents are a step darker than they were (#ae5008,
#147c3b). Held by `test_invariants.py::test_the_cover_is_the_hero_card`,
`test_presentation_defaults.py::test_the_summary_is_a_tinted_card`,
`test_presentation_measure.py` (the cards keep the column's edges) and
`test_colour_contrast.py`.

**The accent is the page, a hue is one section.** Both were spent on the
same things once, and the sidebar showed three colours at a time: the
page being read in the accent, the section being read in its hue, that
section's subsections in the accent again. ACCENT: links, controls,
focus, selection, progress, the cover. HUE (`--hue-1..8`, in order, by
`nth-of-type`, the same for a section and its row in the contents): the
marker before the h2, the contents row, and the tiles and numerals inside
the section. A link inside a section is still the accent. The ramp starts
with the page's own colour: `_applyAccent` sets `--hue-1` to the accent
and gives the step that wore it `--important`, so no two sections match.
The current page's row in the site tree is neutral. `--hue-ink` is the hue
as text, a step toward the ink. Held by
`browser/test_which_colour_speaks_where.py`.

**A style is one file and one line, and it is an override layer.**
`window.__okuStyles` in chrome-boot.js is the registry; its first entry is
chrome.css itself (`spectrum`), every other is `kit/styles/<name>.css`
(`calm`, `cards`) under `[data-oku-style="<name>"]`. `kit_source`
appends every layer to chrome.css, so one stylesheet holds them all in
every delivery mode (10 KB minified for two) and a reader's change of
mind needs no request; `oku serve` answers `_oku/chrome.css` with the same
text, since the file on disk is the base alone. The author's `style`
(front matter, else the tree's kit.json) is stamped on `<html>` by
`_with_html_style` beside `lang`, in every writer; the reader's choice,
kept as `oku-style`, wins and is applied by chrome-boot.js before the
first paint. Three traps, each held by `test_styles.py`. **Tokens go under
`:root:where([data-oku-style="…"])`**: without `:where()` a light token
ties with `:root[data-theme="dark"]` on weight and, coming later, wins on
a dark page. **A one-accent style repoints the hue ramp on `body`**, not
on `:root`, where renderer.js writes the page's own `--hue-1` later. **The
faces are the stylesheets' to name**: `_kit_fonts` reads the `@font-face`
rules, so a style's fonts are vendored, carried and dropped (a family with
a file missing loses its rules, alone) with no list to edit. A build
carries the faces of every registered style, because the reader can pick
any of them, and none that no style names. The contrast tests and the
no-sideways-scroll sweep run once per registered style. Held by
`test_styles.py`, `browser/test_styles.py` and `test_colour_contrast.py`.

**The page reads in two faces, at a reading measure.** No serif: the
reference page the owner chose sets nothing in one, and a serif body
was what read as a printed page from another decade. Running prose and
everything the kit draws around it (tables, charts, cards, controls)
are Atkinson Hyperlegible Next (`--font-read`, `--font-ui`), prose at
17px with 1.62 leading, 16.5px on a phone; headings, the cover title,
the contents title and a callout's title are Bricolage Grotesque
(`--font-display`), 700-800 with tracking that tightens as the size
grows (-0.025em at h1, -0.015em at h2). Both are vendored, so a page
needs no network (`test_fonts_are_local.py`, Turkish letters in one
face). No label in the chrome is italic. The reading face is a selector
list, not `main`: a component inheriting a face it was not drawn for
is the failure, and a new one opts in. Prose before the first `##` is a
child of `main` (or of the viewer's rendered body) rather than of a
section, and the lists name that too, held by
`browser/test_prose_before_the_first_section.py`. The default column
is 960px and does not grow with the screen — at 1100 → 1240 → 1400 a
paragraph ran 92 characters to the line on a 1440px laptop. It was 800px,
40px from narrow's 760, and the owner found the two indistinguishable on
a laptop ("comfortable da narrow gibi hissettiriyor"), so the stops are
680 / 960 / full and the default is the roomy one by his choice: 82
characters to the line on a Turkish guide, 106 on the English fixture,
with the short measure one press away (see
[the width rule](PRESENTATION-RULES.md#the-width-control-has-three-stops-and-the-icon-h)).
Labels are sentence case: a tracked-out capital label is the one every
template draws, and it spells Turkish with dotted capitals nobody typed.
More exactly, the kit never changes the case of text: most of what
twenty-two capital rules recased was the AUTHOR's — a column named
`createdAt` drew as `CREATEDAT` in the card view, which is not the key a
reader would type — and one rule forced card titles to lower case. The
one exception is a language code, which is a code. Held by
`test_label_case.py` (the stylesheet) and
`browser/test_labels_keep_their_case.py` (every table view and a chart
reading, by computed style). The quiet surface (`--surface-2`) stays
under a 5-point RGB spread, so it never reads as a hue beside an accent
it was not chosen for. Held by
`test_presentation_measure.py::test_the_default_is_a_reading_measure_on_every_screen`,
`test_fonts_are_local.py` (both faces load, Turkish included, in both
trees with no network) and `test_colour_contrast.py`.

**The swell is a transform, and that is the whole safety argument.**
Marks within 46px of the pointer scale on a cosine falloff, like a
dock. A dock that reflows makes you chase the thing you were aiming
at; this one scales the mark's `::before`, so no layout is computed
and no button box moves. It multiplies with the rail's open scale, and
the pair is bounded by the rail's open height (see
[the rail rule](PRESENTATION-RULES.md#the-rail-does-not-move-and-opening-it-is-not-mov)).
Touch pointers are
ignored — there is no hover to respond to, and a swell on tap moves the
target out from under the finger.

**A code block shows the characters that are in the code.** JetBrains
Mono ligates `!=` into `≠`, `->` into `→`, `>=` into `≥`, `===` into a
triple bar. The kit switched that ON deliberately, with a comment
saying ligatures "make code read closer to how it reasons" — true in an
editor, where the author knows what they typed, and wrong in a document
about code, which a reader retypes from what they see. `≠` is not an
operator in any language the kit highlights, and the copy button hands
over the real text, so the page showed one thing and the clipboard held
another; a paragraph explaining the difference between `!=` and `!==`
drew both as one glyph. Measured on two delivered documents: a Kotlin
guide drawing 118 `->`, 14 `!=`, 12 `?:`, 6 `>=` and 3 `===`, and an
Iceberg guide drawing 36 `->` and 3 `=>`.

`font-variant-ligatures: none` AND `font-feature-settings: 'zero'`,
because they are two switches over one feature: a bare feature-settings
list leaves `calt` at its default on, and `font-variant-ligatures` alone
loses to an explicit `'calt'`. `zero` stays — a slashed zero
distinguishes 0 from O without changing which character is on the page.

Held at the PIXEL level by `browser/test_code_shows_the_characters.py`,
because every cheaper assertion is blind to it: the face is monospaced
and its ligatures keep the advance, so the box never changed width, and
`textContent` was always right. The first case in that file forces the
ligatures back on and requires the two drawings to differ — without it
the whole file would pass on a machine that never loaded the face,
asserting nothing.

**A page says which language it is written in, and the browser is
told.** `renderer.js` has always carried
`document.documentElement.lang = meta.lang`, and that line had never
run: nothing set `m.lang`. Every page this kit has built, including this
repo's own Turkish documentation, shipped as `<html lang="en">`. What
the browser decides from that attribute is invisible to a test that only
reads text — which hyphenation dictionary breaks a word at the end of a
justified line, how `text-transform: uppercase` maps a letter (Turkish
`i` is `İ` under `tr` and `I` under anything else), which voice a screen
reader uses, which `:lang()` rules apply. Measured on a delivered 134 KB
Turkish document: English hyphenation breaking Turkish words
mid-syllable, `~61 min read` over Turkish prose, `Last updated`,
`Filter…`.

`_page_language` reads front-matter `lang:` first and the filename
second. The filename answers for a TRANSLATION and only where `kit.json`
declares the codes, so a project with ONE language and no `kit.json` had
no way to say which language that was — the common case for a single
delivered document. The value lands in `m.lang` (derived when the author
does not write it, so `en` is stated rather than assumed) and both build
trees stamp it on `<html>` through `_with_html_lang`. At build time, not
only at runtime: the first layout is the one that hyphenates, and a
language arriving after it re-breaks every paragraph on the page.

Three consequences are decisions. **The schema refuses a value that is
not a language tag** — `lang: Turkish` is an error rather than a silent
revert to English, which is the same rule `kit.json` validation exists
for, and it costs no new code because the schema pattern reports it as
`schema`. **`lang()` in chrome.js reads `<html lang>`** after `data-lang`
and before the filename, because a monolingual page has neither of the
other two. And **the inlined string table is chosen from the page**, not
from the filename: that call asked the filename, so the table was never
inlined for such a page and its chrome stayed English while its reading
estimate came out in Turkish. Held by `browser/test_page_language.py`,
both trees.

**A kit.json governs its whole tree, and the language was the one
thing reading it that asked the page's own directory.** `_tree_defaults`
has always walked up from a page for `accent` and `audience`, and the
runtime says the same thing by fetching `__okuDocsRoot + 'kit.json'`
once per site — but `_page_language` called
`declared_languages(source.parent)`, which looks in two places and
neither of them is up. Measured on a research tree of 73 Turkish pages
with a kit.json at its root: the 17 pages beside it built in the
declared language and the 56 in subfolders were stamped
`<html lang="en">` — English hyphenation breaking Turkish words
mid-syllable, and `i` uppercasing to `I` instead of `İ`, on pages whose
own tree states plainly which language they are in. Nothing failed. The
pages built and only the attribute was wrong, which is this rule's
whole family.

One walk now serves both: `_nearest_kit_data` reads the nearest
kit.json once per directory and `_tree_defaults` and `_tree_languages`
are two readers of it, rather than a second walk that can disagree with
the first. `declared_languages(root)` stays as it is for the MANIFEST,
which is handed the build root and should read the config at it —
`find_kit_json` is deliberately not a walk, because `oku check` is
pointed at a tree and must not report a file above the one it was
given. Held by
`test_languages.py::TestTheLanguageIsTheTreesNotTheDirectorys`, whose
last case reads the attribute off a built page at depth.

**A translation is the same page, not another page.** Authoring is
`<page>.md` + `<page>.<lang>.md` side by side — no new syntax, each file
a complete markdown document that still renders on GitHub. `kit.json`
declares which codes count (`languages`, `defaultLanguage`); without
that key none of it runs and a monolingual site pays nothing. Not a
mirrored `docs/tr/` tree: that duplicates the structure, breaks every
relative link inside a page, and hides the counterpart from anyone
reading a directory listing.

The **manifest** carries the pairing — each base entry gains `lang` and
a `variants` map, and the translations leave the tree. It is the carrier
because it is the one thing that already reaches every page in all three
modes: fetched under `oku serve` and `dist/site`, inlined in a
standalone file. Left in the tree, a ten-page site in two languages
reads as twenty pages. `variants` includes the base itself, so the
switch has no special case for "where do I go back to".

**A manifest path is in URL space, and `source` is not.** Every `path`
becomes an href and is compared against `location.pathname`, which the
browser hands back percent-encoded. Left raw, `notes#1.md` built into
`notes#1.html` and the href pointed at `notes` with the fragment `1`:
the page was written, indexed and listed, and the row that named it went
somewhere else. `?` did the same with a query string, and a space ended
the target of the markdown link in llms.txt so the rest of the filename
became a link title. Nothing failed anywhere.

`_url_path` encodes per SEGMENT, so the separators survive, and it runs
on every path rather than only the awkward ones — a name with no special
character encodes to itself. It runs on `parent` too, because a path and
the parent it groups under are compared as strings, and encoding one of
them loses the row. It runs ONCE: `path_parent` is already in URL space
and an author's own `parent:` is not, and putting both through the
encoder turned `sub#dir` into `sub%2523dir`. `source` stays raw — it is
for a human with an editor, and an encoded path there is one the reader
decodes by hand. Held by `test_url_safe_paths.py` and
`browser/test_awkward_filenames.py`, the second one because the chain
that matters is href → request → the server's `unquote` → the file, and
only a browser walks all of it.

**Match the manifest path by SUFFIX, never by equality.** Manifest paths
are relative to the root the manifest was built from, and that root is
not the same thing in every mode — `reference.html` under `oku serve`,
`docs/reference.html` in `dist/site` and in the standalone inline — while
`location.pathname` is `/docs/reference.html` in the first two and an
absolute filesystem path in the third. Equality against a bare filename
matched under `oku serve` and nowhere else, so the button worked in
development and was missing from both things a reader receives.
Resolving against `__okuDocsRoot` is not the fix either: it doubles the
prefix in the two modes that already carry it. The suffix match also
yields the navigation target — strip it off the pathname and the
remainder is the prefix every variant hangs from.

**Every standalone page inlines the manifest**, not just the entry stub.
`build_standalone` injects a freshly computed one; before that only the
stub `oku init` wrote had any, so every other page opened over file://
with no site tree and no switch. `page-nav`'s standalone branch reads it
for the switch AND for the tree, because a variant and a sibling page are
the same relation: the file sitting next to this one.

**"Standalone" is how the file carries the kit, not how many files there
are.** `oku build` writes one self-contained HTML per page side by side
in `dist/standalone/`, so a reader who opens one does have a tree to
navigate — every row points at a file in the same directory. The branch
used to drop the tree on the reasoning that a single file has no site,
which holds only for a one-page build; for every tree the reader lost the
navigation the served modes give them, with the data to rebuild it
inlined in the same file. It now draws the tree unless the manifest lists
one page, or this file's own path is not in it (no suffix match, so no
root for the rows to hang from). A page forwarded ALONE out of a
multi-page build keeps rows that will not resolve — the same bet the
language switch already makes, against the cost of every reader of a
whole tree losing navigation. Held by `test_standalone_site_tree.py`.

The base is the one part that cannot be shared with the served modes:
`__okuDocsRoot` falls back to the page's OWN directory when the kit is
inlined, which is right at the tree root and wrong by one level in every
subfolder. Both the row hrefs and the active-row marking come from
`__okuLangSwitch.locate` — the suffix match above — so there is one
implementation of that rule rather than two that drift. The SPA click
interceptor sits out standalone entirely: each file is self-contained, so
the browser's own navigation is already right, and SPA-rendering would
fetch a JSON `file://` refuses.

The button appears **only where there is somewhere to go**, so there is
no disabled state to explain. Two letters, never a flag (which names a
country) and never a word (which would have to be written in the
language the reader has not chosen). It carries the `#fragment` across,
which is why **a translation's anchors must be identical to its
original's** — `{#id}` is copied verbatim, and a heading whose title
differs between the two languages needs the id pinned on both sides.
Pinning is no longer forced by the slugifier: it keeps the letters now
(see the slug rule below), so a Turkish heading gets a Turkish id and a
translated page that reuses the original's headings needs nothing.

**No auto-redirect on load.** A reader who opens a URL gets the page at
that URL; sending them elsewhere breaks the back button and makes a
shared link mean different things to different people. Nothing stores
the choice: the switch is a link to the other variant, and the tree
still lists base pages under base titles. That is the honest state, not
a missing step. A move between pages in different languages is a full
load, never an in-place render: the chrome around the page was built
and translated in the first page's language, and the string table only
maps English to a target, so in place it stayed Turkish over an English
page. The front door counts as a page in the tree's language: it is
asked its language (`OkuRenderer.frontDoorLanguage`) before it is drawn
in place, through the same `__okuCrossesLanguage` rule. Held by
`browser/test_language_follows_the_page.py`.

Derived values follow the page's language where they are words:
`read_time` is `~17 dakikalık okuma` on a `.tr` page. A declared
language with no phrase of its own falls back to English rather than
guessing. The kit's own chrome follows the page's language through
the string table, `kit/i18n/<code>.json` (see the rules on the localize
walk and on words built on demand below); a declared language with no
table keeps the English chrome.

**The chrome buttons quiet down when nothing is reaching for them.**
The fixed 44px boxes float over the top of the reading column at every
scroll position. They sit at a 0.32 floor and rise to full on a cosine
falloff over 190px of pointer distance, measured **to the button's box**
(point-to-rect, zero inside) so a button you are about to click is not
still dim. Per button, not per region: approaching the presentation
menu does not light the Contents button. Three things keep it from becoming
a hidden control — the floor is not zero, hover / focus-visible /
`aria-expanded="true"` pin it to full, and the whole mechanism only
arms once a non-touch pointer has actually moved
(`body[data-ctrl-proximity="1"]`), so touch, screen readers and a
no-script page see full opacity. The warning indicator is excluded: an
alert that dims itself is a bug. Opacity only — no box changes.

**A built page says what it was built from.** The sidebar footer carries
`oku v0.6.5 · kit 2026-08-14-r37` / `built 3 days ago` / a Rebuild button
that copies `cd <source> && oku build`. It exists because a delivered
report was opened, a rendering defect was reported against it, and the
defect had been fixed three stamps earlier — nothing on the file said it
was old. The facts ride in the manifest's `build` block, which is the one
thing that already reaches every page in all three modes.

Three things about it that are decisions, not oversights. **The button
copies rather than rebuilds**: a `file://` page has no channel to a
shell, and the one surface with a live server (`oku serve`) symlinks the
kit, so a served page is never the stale one — a real rebuild button
would work only where nothing needs it. **The page never says how far
behind the installed kit it is**: that needs the network, and a document
that calls home when a colleague opens it is worse than the bug it would
report. `oku build` prints `kit <old> → <new>` instead, at the one moment
both numbers are in the same process. **The command is kept out of the
committed stub** — `_init_time_manifest` pops `build` because
`docs/index.html` is a source file and the command holds a path from the
author's machine (collapsed to `~`, so it names a layout and not an
account). Held by `test_build_provenance.py`, both halves.

A layout is still something the page hands to everyone it reaches, so a
project that ships pages off the machine sets `"rebuild_command": false`
in `kit.json` and the command goes, taking the button with it — the
footer already draws nothing when `cmd` is absent, so there is no
disabled state to explain. Everything that is about the ARTIFACT rather
than about where it was made stays: version, kit stamp, build age, drift
warning. On by default, and that is the load-bearing half — the defect
this whole mechanism exists for is a page that could not say how old it
was, and `cmd` is the only field that names a machine.

The footer's `KIT_VERSION` constant is gone with it. It was told to track
`pyproject.toml` "in lockstep" and read `v0.4.0` against a `0.6.5`
package for however long nobody put the two side by side — a second copy
of a fact with no authority rule. The version now comes from the manifest
and the stamp is read out of chrome.js by the build, so neither is
hand-maintained.

**Front-matter is `title` + `summary`.** Plus `order` / `parent` for
tree placement. `accent` and `audience` are tree-wide in `docs/kit.json`;
`read_time` and `updated` are derived at build time (220 wpm; the git
commit date, never the mtime — a fresh clone would stamp the whole tree
as updated today). An authored value always wins and every derived key
is listed in `m._derived`. **`page_to_md` must skip that set** — without
it, one `oku migrate` writes every derived value back into the source
and freezes it stale.

**Presentation rules live in `oku check`, not in prose.** A style rule
written in the skill briefing decays because nothing fails when it is
ignored. `redundant-meta`, `hand-set-derivable`, `prose-only-section`,
`island-hand-styled`, `accent-divergence`, `group-of-one` and
`figure-restates-headings` are the decidable half. Anything needing a
reader's judgement stays out — a check that guesses trains authors to
ignore checks. The repo's own tree must stay clean under
`oku check --strict`; `test_check.py::test_project_docs_pass_check_strict`
enforces it.

**Visuals are ranked, and the ranking is in the briefing.** Prefer the
figure that shows the whole at a glance, encodes values into a small
space, and lands without the reader stopping to work it out: charts
with a real axis, small multiples, mermaid topology, before/after on
one scale. Tables, step flows and compare grids are legitimate with a
lower ceiling — the reader still has to read every cell. KPI tiles,
status pills, coloured callouts and icon rows encode nothing; they are
decoration wearing a chart's clothes. Only two parts of this are
decidable, and those two are checks: `group-of-one` (a primitive whose
job is the relationship between members, used with one member) and
`figure-restates-headings` (a diagram whose boxes are the page's own
section titles). The rest is the author's judgement, and belongs in
`skill/SKILL.md`.

**HTML islands build on the kit.** An island is the escape hatch and
keeps full capability, but its colours come from the kit's CSS
variables (`var(--accent)`, `var(--surface)`, `--series-1..10`) and its
structure from the `.okt-*` classes. Hardcoded hex or an inline
`<style>` earns `island-hand-styled`, because the hand-rolled copy stops
following the accent and breaks in the theme nobody was looking at.

**A tag the kit calls inline is a tag the kit draws.** `INLINE_HTML_TAGS`
answers one question, so it has to answer both halves of it: a tag on
that list never opens an island — a paragraph starting `<kbd>` stays
prose — AND parseInline builds an element for it where it stands. The
pattern is spliced from the list at `__TAGS__` rather than repeating it,
because a repeat is what happened: the island rule listed fourteen tags,
the parser drew nine, and `a` / `code` / `em` / `strong` sat in the gap
as prose nobody drew. A delivered page read
`<code>ilimler→ilimleri</code>` with the angle brackets showing, inside
a compare-grid card, past a clean `oku check --strict`. `b` and `i` were
on neither list, so one tag meant two things — an island at the start of
a paragraph, literal text one word later. The pass-through REBUILDS: the
element is made by name, the body parsed as markdown (CommonMark's rule
between raw tags), and only `title` survives from the attributes, plus
`href` on an `<a>` through renderLink and therefore through `safeUrl`.
Held by `test_inline_html.py`, whose case list is read out of
INLINE_HTML_TAGS at collection time, and by `test_authority_agreement`.

There is no check for a tag OUTSIDE the list, deliberately. Prose here
writes `<name>`, `<rel-path>` and `<docs>` as metavariables, and a check
cannot tell those from a typo'd tag without guessing.

**A link in a payload goes where the same link in prose goes.** A
relative `foo.md` names a page's source and both built trees hold the
rendered page, so `renderLink` rewrote it to `.html` — and a step-flow
card, a compare-grid card and a table row set their payload `href` raw.
Measured on a delivered five-page report whose index was a grid of
step-flow cards: the prose link read `other.html`, every card
`other.md`, a dead link in both trees, while `oku check` resolved
`other.md` and reported `other.html`, so no spelling was both clean and
working. The cards skipped `safeUrl` as well. `linkHref` is the one
answer — the rewrite, then `safeUrl` — and every link the renderer draws
asks it. Held by `browser/test_payload_links_to_pages.py`, both trees.

**A link's words may hold brackets, and a bare address is a link.**
Both are GFM and the inline parser followed neither. The label pattern
refused `]`, so `[AJSLP 2025 **[özet]**](url)` was not a link at all —
on two delivered research pages, 172 of 220 links showed as source. A
label now takes balanced brackets two levels deep, and cli.py's
`_MD_LINK_CONSTRUCT_RE` / `_MD_IMAGE_RE` take the same shape, or a code
span inside such a label is judged as prose and `--fix` writes a link
inside a link. A bare `https://` or `www.` address is GFM's extended
autolink, cut where the spec cuts it: sentence punctuation stays out, a
closing `)` joins only when the URL opened one, the host needs a dot,
the URL must start at a boundary, and never inside another link's
words — `parseLabel` counts that depth, because an element under
construction is not attached to its `<a>` yet and `closest('a')` cannot
answer. An email address is the same rule's other half: GFM's extended
email autolink (local part of letters, digits and `.-_+`, a domain with
at least one dot, never ending in `-` or `_`) becomes a `mailto:` link,
and so does CommonMark's `<kisi@example.org>`. Two refusals go beyond
the spec: a local part glued to a letter the pattern cannot take
(`çağrı.ad@…`) is half a word and stays text, and an address inside a
URL with a user part is not picked out of it. Held by
`browser/test_link_text_and_bare_urls.py`.

**A viewed document is read, not run.** An island in a PAGE keeps full
capability — the author wrote it into their own page and `oku check`
lints it as page content. The markdown viewer renders something else: a
file the page merely LINKS to, into the page's own document. Measured
from a linked `.md`: its `<script>` set a global on the host page,
rewrote `document.title`, and wrote the kit's own `oku-theme-mode` key
in localStorage — a setting the reader cannot see change and would not
think to undo. An `<img onerror>` fired in the same pass. `makeInert`
in renderer.js drops what could run (an executable `<script>`, an `on*`
attribute, a URL `safeUrl` refuses, `iframe` / `frame` / `object` /
`embed` / `link`) and the viewer says how many went, because a silent
removal reads as a rendering bug to the author whose island stopped
working.

**A `<style>` is confined rather than dropped.** It does not run, which
is why it survived the first pass, and it still reaches the whole
document it is inserted into — which is the reader's page. `body {
display: none }` in a linked file blanked the page that opened it, and
the control that would close the viewer went with everything else; the
module's own fixture cannot even reach the viewer without the fix, so
all fifteen of its tests error rather than fail. Dropping the sheet is
the opposite failure, so the sheet is wrapped in ONE CSS nesting block
keyed to a `data-oku-inert` mark on the host — the browser's own parser
takes the comma lists, the `:not()`, the `@media` and the nested rules
that a rule-by-rule CSSOM rewrite would silently drop. A selector naming
`:root`, `html` or `body` becomes a descendant selector matching
nothing, which is the answer and not a limitation: those three ARE the
page that opened the file. `<link>` cannot be confined — a cross-origin
sheet has no readable rules — and every `rel` is a request made on
behalf of a reader who only opened a file, so it goes with the framing
elements.

Two things about it are load-bearing. **Only executable scripts go**: a
typed block carries its payload in a `text/x-mermaid`, `text/x-code`,
`application/json` or `text/plain` holder, so a rule taking every
script would gut every diagram and chart in the document. **It runs
before the rebase**, not after — `safeUrl` refuses `file:`, and
rebasing turns every relative href in a viewed document into a `file:`
URL on a standalone page, so the later placement strips every link on
the one delivery mode with no other way to reach the sibling. Held by
`test_viewed_document_is_inert.py`, whose served and standalone halves
each pin one of those.

**A blank line ends an island's BLOCK, never its element.** That is
CommonMark, and it is the whole reason an author can write markdown
inside a `<div>` — the `<div>` / blank / `**bold**` / blank / `</div>`
idiom GitHub documents. The kit rendered each block as its own fragment
and `createContextualFragment` auto-closed the element, so everything
after the blank line became a sibling of the island instead of a child:
an island holding an 82-line block rendered with 403 characters in it,
the rest on the page styled as though it had never belonged, and
`oku check --strict` clean. `emitMarkdown` carries a stack of what is
still open; an island's source is cut at every tag closing something an
earlier island opened, and whatever it leaves open takes the blocks that
follow. Held by `test_html_island_spans_blank_lines.py`.

The opposite failure is the one this creates, so it is a check. An
island that never closes now takes the rest of the section with it, and
`island-unclosed` names the tag and the line that opened it — at the page
end and at every `##`, because a section boundary ends the run of blocks
the renderer emits in one pass. The lint walks tags the way the renderer
does, and `test_authority_agreement` holds the void and raw-text tag
tables against each other: a tag in one and not the other is a lint
reporting an island the renderer closed, or the reverse.

**A typed fence inside an island splits the island's own block.**
`md_to_v2_page` lifts an `oku-*` fence into its own `b[]` entry, so the
prose around it becomes two strings with a typed object between them —
and both the renderer's stack and the lint's were per-string, so the
`</details>` was scanned in a later block than the `<details>` that
opened it. One cause, two failures, and only one of them was reported.
The lint said `island-unclosed` at error severity and refused every page
in the tree, on a page whose tags are balanced at column 0. The renderer,
measured before the fix, had already put the figure and every paragraph
after it OUTSIDE the island — an island the author wrote a chart into
rendered with the chart beside it, styled as though it had never
belonged, which is the same silent loss the blank-line rule above exists
to prevent. The stacks now outlive one block: the renderer carries
`openIsland` across the page's blocks and appends a typed block into
whatever is open, and `_lint_md_string` takes an `open_els` the caller
owns and reports leftovers at the page end. Both reset at `##`, which is
the boundary the renderer already resets on. Held by
`test_check.py::TestATypedFenceInsideAnIsland` and by the `typed` case in
`test_html_island_spans_blank_lines.py`.

**Multi-line code inside an island is a `<pre>`, never `<br>`.** A `<br>`
renders three lines and copies as one — it carries no newline character,
so a SQL block pasted into another system arrives on one line. A `<pre>`
at column 0 always ran to its own `</pre>`; what was broken was a `<pre>`
nested in a `<div>`, cut at the first blank line, which left `<br>` as
the only spelling. The kit's copy button reaches an island's `<pre>` and
reads the newlines that are there.

**A file the page points at travels with the page.** `![tiny](tiny.png)`
beside its `.md` built clean and shipped broken: the reference survived,
the file was copied nowhere, `oku check` passed and `oku build` printed
nothing. A preview served from the source directory resolves the image,
so only the handed-over artifact is missing it — a delivered page carried
a screenshot with `naturalWidth` 0. `collect_page_assets` finds all three
spellings (markdown `![alt]()`, an island attribute, an `image` block's
`src`), keyed by the href AS AUTHORED. `dist/site` copies the file at the
path the href names; a standalone page inlines it as a `data:` URI up to
`MAX_INLINE_ASSET_BYTES` (2 MB) and past that copies it beside the page
and says so, because the page has stopped being one file. Rewriting skips
code spans and fences — a page documenting figures shows the markdown for
one — and a missing file is left to `unresolved-link` rather than reported
twice. Held by `test_build_carries_assets.py` and
`browser/test_image_delivery.py`.

**And it travels only as far as the project owns it.** "Above the tree
being built" and "outside the project" are two questions, and the build
only ever asked the first — so `![x](../../other-repo/shot.png)` was
base64'd into a standalone page in silence, past a clean `oku check`. A
standalone page carries BYTES, which is what makes an image above the
docs root legitimate (`../shots/x.png` in a repo that keeps screenshots
beside its docs) and what makes one past the project fence a file handed
to whoever the page is sent to. `asset_within_project` is the same fence
`#f/` answers to — nearest `.git`, else `kit.json` — asked through the
same `_asset_hrefs` scanner the build carries with, so the check reports
exactly what the build would publish rather than approximating it with a
second set of regexes. `oku check` says `image-outside`; the build says
so on the line where it declines; and the reference stays in the page,
because losing what the author wrote is never the better failure. Held
by the fence section of `test_build_carries_assets.py`.

**And a code the check emits is a code `docs/cli.md` explains.** The
severity table is the eighth source of the kind
`test_authority_agreement.py` exists for — three copies of one list
(the CLI, `cli.md`, `cli.tr.md`), none able to see the others. Both
directions are held: a code missing from the table is a warning whose
only explanation is the message that fired, and a code in the table that
nothing emits is a reader looking for behaviour that was renamed out
from under them. Four call shapes reach an issue list (`add(...)`, a
`(severity, code, ...)` tuple, the chart rule's local `bad(...)`, and a
dict literal), and the reverse direction is what found the last two —
a scan seeing only the first two reported `chart-*`, `json-parse-failed`
and `shadowed-source` as documented-but-dead.

**A Mermaid diagram gets its colour from the kit too, and the kit has
to do the work.** Mermaid's `classDef` / `style` grammar takes CSS
*values*, not CSS *functions* — there is no production for `(`, so
`classDef fmt fill:var(--surface-2)` dies with `got '(-'` and the whole
diagram becomes a parse-error card. `__okuResolveCssVars` substitutes
the computed value before Mermaid sees the source, at EVERY hand-off
(parse, first render, and the re-render on `oku:theme-changed`) — not in
the source cleaning, because `_src` must keep the token the author
wrote. Resolving at hand-off is what makes the colour track the theme
instead of freezing at first paint. A token that resolves to nothing is
left as written: the parse error then names the token, which is more use
than a silent substitution rendering the wrong colour.

The kit had the substitution and no way to notice its absence:
`island-hand-styled` walked only string blocks, and a mermaid fence lifts
to a typed `diagram` block before the lint gets there — so this repo's
own architecture page carried nine hardcoded `classDef` fills past
`oku check --strict`, pale plates that stayed pale on a dark page under a
label that inverted without them. The lint reads a diagram's `classDef` /
`style` / `linkStyle` lines and its `%%{init}%%` directive, and only
those: a `#3` in a node label is a number, and a check that guesses is
one authors ignore. The vocabulary it names is
`fill:var(--series-N-soft),stroke:var(--series-N),color:var(--text)`.
**The ramp is for marks, and the plates are a second set** — a node is
something with a label written on it, and `--series-3` under `--text` is
dark-on-dark in one theme and light-on-light in the other. Ten
`--series-N-soft` per theme, pale in light and deep in dark; tokens
rather than a `color-mix()` at the call site, because Mermaid's grammar
has no `(`. Held by `test_check_presentation.py::TestMermaidStyling`,
by `test_colour_contrast.py` (the label clears 4.5:1 on every plate in
both themes, the stroke 3:1 on its own fill) and by
`browser/test_diagram_tokens.py`.

**A diagram is drawn in a document that has a layout, and waits for
one.** Mermaid measures every label with `getBBox()` in a scratch
element on `<body>`, so a page loaded in a frame whose box is
`display:none` — innerWidth 0, no box on `<body>`, every label 0 x 0 —
made it throw `svg element not in render tree` / `Could not find a
suitable point for the given distance`, and the kit drew an error card
per diagram that stayed after the frame was shown. Reported from a board
that shows built pages in an iframe: ten of a page's fourteen diagrams,
gone on a reload because the frame was on screen by then, with nothing
wrong in the source. `__okuLaidOut` resolves when `<body>` has a box —
at once on an ordinary page — and both hand-offs to Mermaid (the first
render and the theme re-render) go through `_draw`, which waits on it
AFTER Mermaid's script has loaded, right before the render. Waiting
before the load left the load's await open: a frame hidden 0-90 ms after
DOMContentLoaded was measured blind, and Mermaid 12 does not throw on
that — it returns 0 x 0 label boxes and a `-8 -8 16 16` viewBox, which
drew as a speck or as a graph collapsed into one corner of a tall card
(reported 2026-12-15 from the same board). `__okuDrewBlind` checks the
drawing and `_draw` draws a blind one again, up to three tries.
`oku verify` names a diagram that is blind, drawn under 40x40 px, filling
under half its box both ways, or clipped, and — at desk width only —
one whose median label is under 7 px. Held by
`browser/test_diagram_legibility.py`.
Waiting is not a closed `<details>`: the scratch element is on `<body>`,
so a diagram inside one still draws. Held by
`browser/test_diagram_waits_for_a_layout.py`, which asserts its own
precondition (no layout inside the frame) before it trusts the result.

**What Mermaid measures with is what the page has to show.** Mermaid
sizes every label's box in a scratch element, under its own rules and the
kit's `themeCSS`; the page then draws it under chrome.css, which holds
diagram text at 13px. A size set in one and not the other cuts words:
edge labels at 12px in the theme were drawn at 13 in boxes made for 12,
and `approve` lost its last letter on every state diagram. A gantt's
dates had the same fault the other way round. So a text size for a
diagram goes in `themeCSS`, where both see it. A gantt is also given the
width it will be shown at, and the dates that would reach into each other
are dropped (`__okuThinGanttDates`). Held by
`browser/test_diagram_labels_fit.py`.

**Hand-drawn figures get their colour from the kit.** An author who
draws their own SVG — in an HTML island; there is no `svg` fence, the
`svg` block kind is reachable only from a JSON page — reaches
for `.okt-diag-node` / `-edge` / `-arrow` / `-label` / `-group` (each
with `ok` / `warn` / `fail` / `accent` / `plain` / `soft` / `mono`
modifiers) and `.okt-diag-fill-1..10` for the chart ramp. Every one is
driven by a token, so the figure follows the page accent and both
themes. A hex literal is how a figure ends up invisible in the theme
nobody was looking at; `island-hand-styled` says so and the message
names these classes. Both halves are pinned by
`test_the_kit_gives_a_hand_drawn_svg_somewhere_to_get_colour` — a
vocabulary nothing points at goes unused, and a check that says "use
the classes" without naming them is one authors ignore.

**A heading's id is one rule, computed in three places.** `_md_slug` in
cli.py, `slugify` in renderer.js and `slugify` in chrome.js must give
the same answer, because `oku check` validates a page's `#fragment`
links against the first, the second is the id the reader lands on, and
the third names the h3s under a section. They disagreed for anything not
written in English: Python's `\w` is Unicode-aware, renderer.js stripped
`[^a-z0-9\s-]`, and chrome.js named six Turkish letters explicitly —
which is what patching one language at a time looks like.

What that cost: `## Özet` got the id `zet`; `## 概述` got the empty string
and fell back to a positional `sec-3` that MOVES when a section is
inserted above it; two Chinese h3s under one section got the same id;
`[Özet](#özet)` passed `oku check` and landed nowhere; and in the other
direction the check reported a `duplicate-anchor` between an h2 and an
h3 whose DOM ids differ, refusing to build a page that was fine. The
escape hatch had the same defect one layer up — the renderer's explicit
`\{#([\w-]+)\}` used JavaScript's ASCII `\w`, so `{#a-özet}` missed the
group and rendered as literal text inside the heading.

The rule now: lowercase, **compose to NFC**, drop everything that is not
a letter, number, space, `_` or `-`, whitespace runs to `-`, hyphen runs
to `-`, trim. NFC is what makes one title give one id whichever
normalisation form it was typed in; dropping what survives composition
is what turns a lowercased `İ` — `i` plus a combining dot — into the
plain `i` a Turkish author would type into a link. An empty result is
the caller's to name: `"section"` for the check, a positional id for the
renderer, which cannot collide. Not GitHub's slugger, which keeps runs
of hyphens (`A - B` is `a-b` here, `a---b` there); that predates this and
changing it would move every existing id. Held end to end by
`test_heading_slug.py` — the id Python predicts is read off the rendered
DOM for a heading in nine scripts, and every authored link must land.

**Never do index arithmetic on a case-folded copy.** Neither
`str.lower()` nor `String.prototype.toLowerCase()` preserves length — a
Turkish `İ` lowercases to `i` plus a combining dot — so an index found
in the lowered copy is not an index into the text, and every position
past the first one is off by one. Two sites had it. A test helper
searched `html.lower().find("</script")` and sliced the original, which
had been correct for as long as no kit file contained an `İ` and
presented as the page JSON failing to parse. And the in-page search
found the query in the lowered body, sliced the body for the excerpt,
then searched the excerpt's own lowered copy to place `<mark>` — so the
window drifted one character per expanding character before the match
and the mark drifted with it, reading `ayıt ` for a search of `kayıt`.
`__okuLowerWithMap` builds the lowered text and the map back in one
pass, and only when lowercasing actually changed the length, so the
English path pays nothing. Where the mark sits in the excerpt is now
arithmetic rather than a second search: a second `indexOf` is a second
chance to land on the wrong character. Held by `test_search_excerpt.py`,
which pins the mark's text AND the 40 characters of lead — the drift
stated as a number, because an assertion about what the excerpt contains
cannot see a window that is two characters out.

**Every kit box that holds author text may be narrower than its longest
word.** A grid or flex item defaults to `min-width: auto`, so it refuses
to shrink below the widest unbreakable run inside it — and author text
holds those constantly: a class name, a config key, a path, a URL, a
percent-encoded string. One of them in a card and the whole PAGE scrolls
sideways. The fix is two declarations that go together: `min-width: 0`
on the item so it can track its column, and `overflow-wrap: anywhere` on
the text so the word breaks. `break-word` does not save it — that wraps
a word only once the box is narrow, and the box is sized FROM the word;
only `anywhere` lowers the min-content size the parent measures. An
inline-block is the same defect wearing a different hat: it sizes to
max-content, so it needs `max-width: 100%` beside the wrap. And
`white-space: nowrap` cannot be rescued by either — with wrapping
switched off there is no break opportunity to take, so a chip that must
survive a long label gives up `nowrap` and relies on being `flex: none`
to keep short labels on one line.

Held by `test_narrow_no_sideways_scroll.py`, whose second page is
derived from `kit/schema/examples.json` — every shipped example with the
long token appended to every string it carries — and measured at 1440px
as well as 360px and 320px. Desktop matters: a KPI numeral put the
page's scrollWidth at 1818 against a 1440px viewport, and a suite that
only measured narrow viewports would have stayed green while a desktop
reader scrolled sideways.

**A mark the kit draws never gets a negative extent.** Chrome refuses a
negative `width` outright — the rect is not drawn at all, and the console
says `<rect> attribute width: A negative value is not valid`, which names
the attribute and not the chart, so the report that arrives says the kit
broke. One page of adversarial payloads produced 904 of those lines. Two
families reach it and both come from ordinary work: a gap subtracted from
a cell thinner than the gap — 900 bins across a 576px plot give each bin
0.64px, and the 1px inter-bar gap takes the width to -0.36 — and a pair
written the wrong way round (`q3` below `q1`, `high` below `low`, `end`
before `start`), where the span is the difference of two scaled
coordinates. `markSpan(a, b, gap)` orders the pair, never lets the gap
eat more than half the span, and floors the result at `MIN_MARK_PX`;
`markSize` is the one-sided half. Ten call sites use them. The floor is
sub-pixel (0.5) deliberately — at 900 bins the honest picture IS a dense
band and a 1px floor would make every bar overlap its neighbour — but
zero is not an option either, because a rect of width 0 draws nothing and
cannot be hovered.

The inverted pair is ALSO a data error the author can fix, and the
renderer drawing it ordered is exactly what hides it: the figure looks
right and reads wrong. So `oku check` reports `chart-inverted-range`
naming the row and the two fields, for box-plot, range-bar, histogram,
gantt, candlestick and a bullet track's zones. Equality passes throughout — a zero-width bin is
degenerate, not backwards, and a check that guesses at intent is one
authors learn to ignore. Held by `test_chart_degenerate_payloads.py`,
whose cases are derived from `kit/schema/examples.json` rather than
listed: every shipped example mutated four ways, so a chart type added
tomorrow is covered on the day it lands.

**A figure that takes the pointer answers it, and the answer describes
the picture.** Every chart type must produce a reading for a reader who
points at it — from the mark if it draws marks, and from the cursor if
it does not. `browser/test_hover_shows_a_reading.py` is a sweep derived
from `kit/schema/examples.json` and it no longer skips: a chart with no
mark falls through to its own cursor and must read out there. Two shapes
had neither. A violin drew a median line and an IQR box and named
neither, in two renderers that share nothing — the value runs along x in
one and up y in the other, and the vertical one wired no cursor at all,
so it answered with nothing. A density plot is one curve with no mark to
hover, and its cursor swept the plot reporting silence.

**What the reading contains is the other half.** It says what the reader
is looking at, in the units the picture is drawn in. Density reports its
height as a share of its own peak, because the plotted height IS
`d / maxDensity` — a raw KDE density in units of 1/x answers a question
nobody asked, and `fmtNum` renders 0.0043 as `0.00`, so the honest
number is also the unformattable one. Where two renderers give the same
reading it is built ONCE (`okuDistributionPayload`): two copies of a
chart's reading is how two orientations stop agreeing about what the
chart says.

A chart may legitimately have both paths — marks that read and a cursor
that only aligns. Beeswarm is the pattern: the dots carry the payload
and the line is an alignment aid. That only works because the tooltip
has an owner (see the single-owner pitfall below); before that, wiring
both meant the cursor deleted the mark's reading.

**Timeline is not step-flow, and the difference is the point.** A
step-flow is a procedure the reader is meant to follow, so every step
is equally true. A timeline is a record of what happened, and an entry
on it can be a claim that was later dropped — which is why its dot
carries a status (`note` / `done` / `open` / `dropped`) and a step
numeral does not. The status carries the colour, the author's `label`
carries the word ("claim #1", "2026-03-04", "v0.4.0"), so a new kind of
entry never needs a new colour. The rail and the dots are positioned by
two independent rules; `test_every_timeline_dot_sits_on_the_rail` and
its narrow-width twin measure them onto the same axis, because tuning
the list padding without the dot offset is the failure and it only
shows below 560px.

**A copy region hands over the source, not the DOM.** All three formats
come from re-rendering the author's markdown into a detached host.
Reading the visible region would hand over the line-number gutter, the
fold markers, the kit's own copy button and, in a diffed pair, the
`<del>` / `<ins>` marks — rendering from source is what makes those
marks safe to draw at all. **Markdown is the source verbatim**:
re-serialising the DOM gives back *a* markdown, not *the* one, and the
round trip is the whole reason that format is offered. Rich is a
`ClipboardItem` carrying `text/html` AND `text/plain` so a paste into a
plain field still lands, with every attribute stripped but a per-tag
keep-list — the target applies its own styles, and `class="okt-card"`
arriving in a wiki looks pasted in and follows no theme. The `before`
half offers plain text alone, because its job is to be *found* in the
target document and no search box takes rich text. Held by
`test_copy_region.py`.

The diff is word-level and on by default; `"diff": false` is for a
rewrite rather than an edit. Contiguous changed words become ONE mark,
not one per word — three abutting boxes read as three separate edits and
the reader then looks for three. Text inside `<pre>` is deliberately
skipped: Prism rewrites a block from its own text and the line-wrap pass
rebuilds its innerHTML, so a mark there would vanish on the next pass.
Inline `<code>` is diffed.

**Quoted content is not the kit's words.** A copy region's body carries
`data-oku-verbatim`, and `localize()` returns early inside it. Without
that, a translated page rewrites a paragraph the reader is about to
paste somewhere else, because it happened to match a string-table key.

**A table copies to two destinations, and one attribute names which.**
TSV goes to a spreadsheet; GFM goes to a pull request, an issue or
another markdown document — and that second one had no button, so the
only way out of the page was to retype the table. Both come off ONE
reading of the live table, so a filtered table copies the rows on screen
in either format and the two never disagree about which rows those are.
The buttons are `data-copy="tsv"` and `data-copy="md"`, not a second
attribute name: the toolbar sizes and orders its icons through
`[data-copy]`, and a button called `data-copy-md` fell out of every rule
in that list — a 22x10 box around a 0x0 icon. Held by
`test_table_copy_formats.py`.

**`oku preview` is a contract with code outside this package, and the
JSON it prints is the contract.** The IntelliJ plugin under `ide/intellij`
runs it, and before it existed that plugin imported private `oku.cli`
helpers from a bridge script, which is coupling nothing here could see.
Two things keep it honest. The page goes through `page_from_markdown` and
`build_standalone`, the build's own path, so the preview is what the build
ships — `test_preview.py` compares the inlined page with `oku build`'s.
And `--serve` keeps a tree's manifest between requests, which is the cache
`oku serve` once kept past a kit.json edit: a tree whose snapshot changed
goes through `_forget_tree_state` first. Changing a request or response
field means raising `PREVIEW_PROTOCOL`, because the greeting is how an
editor tells an oku it does not speak to from one that is merely slow.

**A tree's `index.html` previews as the page it is the door to.**
`oku preview` refused every `.html` with "not a markdown page", so the
file a reader opens first opened in an editor as markup. `_preview_source`
answers what the runtime answers: the `.md` beside a shell
(`_source_sibling`), else — for an `index.html` — the front door, built as
`oku build` ships it (the on-disk shell, no page, the runtime drawing the
manifest). The reply's `page` is then null, which is why the protocol is
5. The plugin takes a shell by sniffing for `_oku/renderer.js` and an
empty body, and `OkuShellTest` holds that against the stub the oku under
test writes rather than a copy of it.

**A front door speaks the tree's language, and every page leads back
to it.** The front door took its title from the shell's `<title>`, which
`oku init` writes in English, and headed its list with an English word,
under `<html lang="en">`; a Turkish tree opened on two English words, and
no page's site tree led back to it, since it is not a page. The manifest
now says what it is drawn with (`_front_door`: the tree's `lang` —
`defaultLanguage`, else the language most pages are in — kit.json's `name`
and `description`, and `home`, its path), both builds stamp that language
on it (`_built_language`), the renderer puts the language on `<html>`
before it asks for the string table, and the site tree's label becomes a
link to `home`. Two defects sat under it. **The string table was loaded
once per page whatever the language**: the site tree asks for it as soon
as the manifest is in hand, which on a front door is before the page has
said its language, so a Turkish front door kept the English table; a
different language is now a different load. And **`oku serve` handed the
shell over as it was on disk**, with the manifest of the day init wrote
it, while both builds refreshed it; `_serve_shell` refreshes it the way
the build does. Held by `browser/test_front_door.py`, all ten of whose
cases fail without the change, in three delivery modes.

**What an editor offers an author is what `oku check` accepts.** The
greeting's `snippets` are `oku spec`'s examples, one per fence kind and
chart type, laid out a key and a record per line (`fence_snippets`), and a
test builds one page of all of them and requires no error from the check.
A `"registry": true` request answers what a page can name with `#g/` and
`#x/` through `_active_registry`, the slice the check resolves links
against, and its test requires the term it leaves out to be the one the
check reports. A completion list that offers what the check then rejects
teaches an author to stop reading the list.

**Protocol 6 hands an editor the rest of what an author types by hand.**
The greeting's `front_matter` names a JSON schema of a page's front matter
(`front_matter_schema`: each key with what it is for, and a derived key
saying what the build derives it from), and `admonitions` the alert types
with what each is for, held against the renderer's `ADM_CLASS` by
`test_preview.py`. The registry reply carries the tree's `pages`, by the
id `parent:` names. A `"fix": true` request returns the buffer as `oku
check --fix` would leave it (`fix_buffer`: the check first, the rewrite
only where it reported `path-in-code-span`, with the build's predicate).
One trap was on the editor's side: IntelliJ's JSON support asks a
content-aware schema provider only when no registered provider takes the
file, and the Markdown plugin's takes every front matter — so the plugin
gives oku's front-matter schema as a registered provider placed first,
not the content-aware one its fence schemas use.

**A save in a served tree costs what reading titles costs, not what
building pages costs.** `--serve` keeps a tree's manifest and computes it
again when anything in the tree changes, which in an editor is every
autosave — so the first render after a save paid for the whole tree:
1.6-2.5 s on a 21-page tree whose pages cite files, 12.6-14.3 s on an
852-page one. Three causes, three fixes. The manifest converted every page
in full, carrying the files each page's chips name, to read titles:
`compute_manifest` walks with `carry=False`. Git dates came from one
`git log` per directory, each a walk of the whole history, and the save
dropped them though only a commit can change a date: `_prime_git_dates`
runs one log at the tree root and keeps it while HEAD holds. And the tree
snapshot entered `.git`, `.venv` and build outputs before filtering them:
`_snapshot_tree` prunes as it walks. After: 0.3-0.4 s and 0.85-1.2 s.
Held by `test_file_closure.py::test_the_site_manifest_reads_no_carried_file`,
the last two cases of `test_git_dates.py` and `test_tree_snapshot.py`;
`ide/intellij/tools/save_cost.py` measures it.

**An editor's check is `oku check` on the buffer, inside its tree.** A
`"check": true` request swaps the unsaved text in for the page's file
and lints the whole tree, returning only that page's findings — a
single-page check would miss every finding that is about another page
(an anchor a link expects, a translation's original, the accents beside
it). What makes that affordable is `check_pages(schema_for=…)`: schema
validation is per page with no reach across pages and was 1.55 of 1.97 s
profiled over this repo's docs, so only the checked page is validated.
The greeting's `fences` are generated from `page.schema.json` by
`fence_schemas` — `$defs[kind]` without `k` required — so the fence list
and its shapes have one source. Held by the last three cases in
`test_preview.py`, whose buffer case compares the reply with
`oku check --json` on the same text saved.

**An edit re-renders the blocks it touched and no others.** A reload,
or a second `render()`, rebuilds every block — an open `<details>`
closes, a table forgets its filter, every diagram is drawn again — and
an editor's preview does one per keystroke. `OkuRenderer.update(page)`
builds the new page into a detached `<main>`, keeps the live node of
every UNIT (a child of `main` that is not a section, or a child of a
section) whose markup did not change, and puts the unit the reader was
looking at back at the same height. A unit's signature is its markup AS
BUILT, read before anything is connected — once in the document,
enhancement rewrites it (Prism, table wiring, a chart's SVG) and it would
never match a fresh build again. That is why `render()` builds detached
too, and the rule it leaves: **nothing in the build may need the
document** — a renderer that measures, or looks up an element it just
made by id, sees nothing until `_announce`. `oku preview` returns `page`
(the inlined JSON) and `shell` (a digest of the rest of the HTML); the
plugin hands `page` over only when `html` and `shell` match what the
panel holds, and reloads otherwise. Held by
`browser/test_update_in_place.py`, three of whose four cases fail against a
plain `render()`, and by the shell cases in `test_preview.py`.

**A page inside an editor opens files in the editor.** `window.__okuHost
= { name, openFile(path, line, anchor) }` is set by the embedder, and
`__okuHostOpen` asks it first at the two places a reader opens a file —
`__okuFileOpen` (every chip, the viewer's too) and the `.md` link
handler. The `.md` link hands over its `#fragment` as `anchor`, decoded,
and never a line: the kit knows the heading ids of the page it shows and
not the lines of another page's, which `oku preview`'s `anchor` request
answers from the ids `oku check` collects — so `other.md#setup` lands the
editor on the heading instead of the top of the file (held by
`browser/test_host_hook.py` and `test_preview.py`). Only `true` means handled; anything else, or a throw, falls
through to the viewer, because a host that cannot open one file must
not leave the reader with nothing. It is read at click time, so a host
injected after load works. The path it gets is `absPath`'s, which over
`file://` used to come only from a URL under `dist/standalone/` — so an
`oku preview` page, written into an editor's own directory, knew no
full path at all: no path in the viewer, no editor, nothing to hand a
host. `pageOnDisk` now also reads the inlined manifest's `root_abs` and
finds the page by the suffix of its URL, the rule the language switch
already follows; only `oku preview` inlines a `root_abs`, so a built
standalone page is unchanged. Held by `browser/test_host_hook.py`, all
six of whose cases fail without the path half.

**A page beside an editor knows the source line of every block, and
keeps it out of the markup.** `oku preview` writes `m._lines` (one
1-based line per entry of `b[]`, from `md_to_v2_page`'s `block_lines`);
`parseMarkdown` gives each top-level node the line it starts on, and
`_build` emits a string block one node at a time so what each node drew
can be given its line. Two traps decide the shape. **`extractDefinitions`
removes lines before the parse**, so a line counted in the parsed text is
not a line of the source after the first link definition — it records
the original index of every line it keeps. And **the line lives in a Map
beside the DOM, never in an attribute**: a unit's signature is its
markup, and one line typed above would change the markup of every block
below it, so `update()` would rebuild the whole page. `update()` copies
the NEW build's line onto a kept node instead. `scrollToLine` /
`lineAt` interpolate between units by line; a double-click on the page
calls the host's `revealLine` — never on a link, a control or an
`oku-chart`, whose double-click resets its zoom. `m._lines` is
preview-only: in a built page every edit above a block would change
every artifact. Held by `browser/test_source_lines.py`, each of whose
guards was removed in turn and failed exactly its own case.

**And the reader's scrolls go back, the page's own never do.** The
reader scrolling the page hands the host the line now at the top
(`__okuHost.pageTop`), so the editor follows the page as the page follows
the editor. Reporting a scroll `scrollToLine` made would move the editor
to where the page landed — a fraction off — which moves the page again,
and the two panes chase each other. So a scroll counts as the reader's
only while a pointer is held, or within a second of a wheel, key or touch
made after the host last placed the page; what the page does by itself
(an update keeping the reader's place, a deep link) never counts. The
host does its half: a line the page reported is recorded as the editor's
own position, so the editor's scroll to it is not sent back
(`OkuFollower.followPage`). Held by four cases in
`browser/test_source_lines.py` and by `OkuFollowerTest`.

**`oku build` runs the checks `oku check` runs — it did not, and the
gap was the whole point of one of them.** `find_unparseable_json`
exists because `find_json_pages` catches `JSONDecodeError` and moves
on, so a page whose JSON stops parsing disappears from discovery
without a word. Only `cmd_check` ever called it. `cmd_build` called
`check_pages` over whatever discovery RETURNED — which is the set that
parsed — under a comment saying it "runs the same checks as `oku check`
so the build never produces a doctree that the standalone linter would
have rejected". Reproduced: a legacy page JSON with a trailing comma,
its own `.html` stub sitting beside it, and `oku build` printed
`✓ Doctree check: 1 page(s) clean`, exited 0, and wrote a site with the
page gone from the tree, the manifest and the search index. The refusal
path was already there and had nothing to refuse. Both surfaces call
`unparseable_json_issues` now, so there is one scan rather than two
lists that can disagree.

**And its severity follows what can be known, which is the reason it
could not just be switched on.** Every unparseable `.json` was an
`error`, and a real tree is full of `.json` that was never a page:
measured on a research tree of 73 markdown pages, 104 of them, three
being saved HTTP error responses an author had deliberately kept as
evidence and annotated as such. Honouring the scan in the build without
touching the severity would have refused to build that site over files
that are not in it. A file that will not parse cannot be shape-tested,
and shape is what `_is_page` decides page-ness by — so two facts
survive and the rest is a warning: **`kit.json`**, where the NAME is
the contract and a malformed one silently reverts the accent, the
domains, the languages and the placeholders for a whole tree; and **an
`.html` stub of the same stem**, which is the authoring pairing the kit
documents, so the file IS a page and the message says which page went.
A warning is printed by default and `--strict` still fails on it.

The severity and the code lead each branch as literals, which is the
convention `test_authority_agreement` needs — it reads emitted codes
out of the source, and a code reached only through a variable is one
the docs table is then told nothing emits. Held by
`test_check.py::TestAJsonThatWillNotParse`, six cases: the stub case
errors, the unclaimed case warns, `--strict` fails on the warning,
`kit.json` errors by its name, the build refuses and the page is
absent, and the build still ships over a `.json` that is not a page.

**A project may declare .gitignore its skip list, and must ask for
it.** `kit.json`'s `skip_gitignored: true` adds everything git ignores to
the walk's prune set — one `git ls-files -o -i --exclude-standard
--directory` per root, cached, `--directory` collapsing a wholly-ignored
subtree to one entry so the walk prunes instead of stat-ing it. It exists
because `SKIP_DIRS` can only list the names somebody remembered, and the
names that matter differ per project: `tmp`, `build`, `out`, `target`, a
recovered dataset, a scratch copy of the file being edited. One of those
is how it was found — a backup of `CLAUDE.md` under `tmp/` was walked,
turned into a page, and reported as fifteen `unresolved-link` warnings
against links that are correct where the original sits.

**Off by default, and that is the load-bearing part.** Gitignore is a
version-control policy; this is a publication policy. Plenty of projects
gitignore generated pages they fully intend to publish, and with the flag
on, editing `.gitignore` silently changes what the site contains — action
at a distance from a file nobody thinks of as build configuration. A
project that says nothing gets exactly the old walk, and `skip_dirs`
remains the direct way to say it, needing no git at all.

Switched on, the failure it introduces is a page that should build going
missing in silence, so: it stands down where it cannot know better (no
git, no repository, or a root that is ITSELF ignored — git answers `./`
there and everything below would look like junk), and it names itself
where it acts, one line counting what git pruned and listing only paths
the other rules would have walked. `dist` and `.idea` in that line would
be noise, and a line that is mostly noise is one nobody reads when it
finally matters. Held by `test_gitignored_walk.py`, whose first two cases
are the default path.

**A word a reader might also write cannot be a string-table key.** The
localize walk matches a key against the leaf text of every descendant of
an `.okt-*` host, and author content lives there too. The comment used to
say author prose was "unreachable twice over"; it is not. Measured on
this repo's own docs, the single word `Charts` as a key would rewrite 18
places — a page title in the tree, an `<h2>`, a `<tspan>` inside a
diagram. So the rail's landmark words (`Chart`, `Table`, `Section`,
`Figure`, …) go in under a `rail:` prefix that no author writes, reached
through `railKind()`, which falls back to the English word rather than to
the key. `test_i18n_coverage.py` derives the required set from
`RAIL_FIGURES` itself — a new rail figure fails on the day it is added,
not the day someone remembers — and asserts no bare rail word is a key;
`test_i18n_runtime.py` injects those words into author content, runs the
pass by hand, and requires them to come through unchanged.

Until then the rail was English on every page: `tipKind` was interpolated
raw into `Jump to {0} in {1}`, so a Turkish page read `Chart` inside a
Turkish sentence, and the tooltip is built on hover — after the one-shot
localize pass has already run, which is why the DOM walk was never going
to reach it.

**A path in a document is a thing the reader can look inside.**
`[label](#f/<path>)` renders a chip: hover for a preview, click for the
whole file, copy button for the path. It exists because a path in a code
span is a dead end — the reader leaves the page, finds the file, comes
back — and that is what every document does with the paths it mentions.

**Two bases, page first then the project root.** A relative path in a
markdown file means "beside this file" everywhere else, so that is tried
first and an existing reference cannot change meaning because a file of
the same name appeared at the root. But prose does not write paths that
way: a sentence about `src/oku/cli.py` says it from the root, which is
how the reader would type it into an editor, and from `docs/reference.md`
that resolved nowhere — the chip rendered and its preview never opened.
The fallback only runs where the answer was already `missing`, and a
failure still reports the page-relative attempt, because that is what the
author wrote.

**A primitive nobody can discover is not a primitive, and telling an
author about one is only half of discovery.** Four surfaces now: the
skill briefing carries the decision rule (use it wherever you would have
put a path in a code span), `oku spec` lists the three inline kinds
beside the fences and `oku spec filepath` prints the syntax WITH a note
on when to reach for it, `oku check` says `path-in-code-span` when a code
span names a file that is really there, and **`oku check --fix` does the
rewrite**.

That last one is what changed the third. The nudge was an `info`, on the
reasoning that the check cannot tell "this file" from "a file of that
name" — but the gate had already answered that: `_looks_like_a_path`
requires a SEPARATOR, so a page telling a reader to create a `kit.json`
is not judged at all, and the file must additionally resolve inside the
project. What info bought instead was invisibility. An info note is one
summary line naming the code, so the rule reached nobody: measured, this
repo's own reference page named `src/oku/cli.py` in prose and five other
pages did the same, ten spans that had survived every build. It is a
`warning` now, printed by default and answerable by `--strict`.

Raising a severity without a mechanical remedy is just nagging, which is
why the two shipped together. `--fix` is defined as APPLYING WHAT THE
REPORT SAID — it takes the issue list rather than walking the tree again,
because which pages qualify has several answers already baked into the
check (a materialised README is exempt, a reference outside the project
does not resolve, a page behind `skip_gitignored` was never walked) and a
second walk is a second set of answers waiting to diverge. It rewrites
prose, GFM cells and `oku-*` payloads, leaves front matter, plain fences,
island raw-text regions and existing links alone, re-parses any fence it
touched, and is idempotent because a chip's label is a code span inside a
link construct. Held by `test_filepath_refs.py`.

**A materialised page is never nudged.** A README or a CLAUDE.md renders
through the kit and is also read on GitHub, where `#f/…` is a link to an
anchor that does not exist — the one place this rule would make the file
worse.

`_INLINE_KINDS` in cli.py is the authority for the set, held against
renderer.js's own prefix dispatch by `test_authority_agreement`.

**The bytes travel inside the page, and that is what shapes the rest.**
No delivery mode can fetch the file when the reader clicks: `oku serve`
and `dist/site` serve the docs tree while the references worth making
point outside it (`../src/oku/cli.py`), and a standalone page is opened
over `file://`, where fetch is refused before a request is made. So
`_page_from_source_file` resolves every reference once and puts the
result in `m._files`, keyed by the path AS AUTHORED — the same key the
element carries and the runtime looks up, so the two cannot drift by
disagreeing about how to normalise a path. `m._files` rides in the page
dict, which is the one thing all three modes already carry, and it is
computed by ONE function, `carry_file_refs`, so serve, check and both
build trees get it without three call sites to keep in step. It is
called where a page dict is made, and there are two such places: a `.md`
source as it is converted, and a page that is JSON on disk as it is read
(`find_json_pages`, and the serve handler for a `.json` request). Only
the first called it once, so every chip in a JSON page rendered with
nothing behind it in all three modes while `oku check` resolved the same
references and said nothing; a v1 page is read through the shim, since
it writes a link as an inline object, and its files go in `meta`, which
the shim carries over as `m`. `dist/site` writes such a page as a dict
rather than copying the file, and the file on disk is never rewritten.
Held by `browser/test_json_page_carries_files.py`.

Two consequences are decisions. **The project root is the fence**:
nearest ancestor with `.git`, else with `kit.json`. Not the docs root —
this repo has `docs/kit.json`, and a docs-rooted fence would refuse
`../src/oku/cli.py`, the reference an author most wants. The fence is
not about trusting the author, who typed the path; it is about what the
page PUBLISHES, since the build copies those bytes into an artifact that
gets sent to people. **A reference that does not resolve still renders a
chip that still copies** — the failure mode has to be "the preview does
not open", never "the page lost the reference the author wrote".
`filepath-missing`, `filepath-outside` and `filepath-not-carried` say so
at build time instead. Held by `test_filepath.py`, which runs against the
standalone build because it is the mode with the least to work with.

**A file opened from a page fills the frame, says where it is, and can
open the next file.** A reader named four defects in one sentence. A
code file opened in `.okt-fp-view`, a box capped at 1100 x 774 in the
middle of the screen whatever the screen's size, with its own scrollbar
for no reason the screen could see, while a markdown file filled the
frame: two previews, two rules. The preview could not be opened
anywhere else and named the file by the path as authored
(`../../../../src/oku/cli.py`). A file opened from a viewed file
REPLACED it with no way back. And most chips inside a viewed file were
dead — measured on a delivered research page, 20 of 45 — because the
page carried the files IT named and not the ones they named. Every
kind now opens in the one viewer (`__okuMdViewer`), which fills the
frame, shows the full path with a copy button, offers a new tab, and
keeps a trail.

**A markdown file in the viewer uses the frame it is given.** The
frame is the whole screen and the file sits in the page's reading
column, so a wide screen left a band of nothing either side — 262px a
side at 1440, about 500 at 1920, which a reader called a block in the
middle with wasted space around it. The column is a rule, so the prose
was not widened. The file's own `h2`/`h3` go in the left gutter as a
sticky list that marks the section being read and jumps on a click,
without touching the page's address; it is drawn only where it fits
beside the column (`fitContents` MEASURES the room, because the window,
the width stop and the text scale all decide it) and not at all where it
does not, never over the text. And the bar carries the width stops,
because the presentation menu is under the overlay — the PAGE's setting
through `setContentWidth`, not a second one, hidden below 740px where
all three stops draw the same column. Max gives every track to the text
and the list goes with it. Held by
`browser/test_viewer_contents_and_width.py`.

**Nesting lives in the viewer, not in the lightbox.** The lightbox
holds one thing: `open()` while open empties the holder and overwrites
`currentOpts`, so the first item's `onClose` never runs. The viewer
keeps a stack inside its one frame instead — each file with its own DOM,
view and scroll position — with a back button, Alt+Left, a clickable
trail, and browser semantics for opening from partway back (what was
ahead is dropped). Escape closes the whole trail.

**The build carries what the carried files reference.**
`collect_file_closure` walks every carried markdown file breadth-first,
under `MAX_FILE_CLOSURE_BYTES` (4 MB, furthest first to go), and carries
each further file in `m._files_more` keyed by `rel` — its path from the
project root — because a path as authored inside a viewed file is
relative to THAT file and the page's own keys cannot answer it. The
references are found by making the carrier a page dict and walking its
strings, the way its own page would: a scan of the raw markdown found
one of the eleven references on the measured page, because the rest sat
in a table fence and `_strip_code` blanks fences with the code. A chip
inside a viewed file looks itself up by place
(`[data-oku-file-base]` + `__okuFileStore.lookup`, the build's two bases
from the file's own directory) and never by the page's keys — the same
string can name a different file. Measured on the research tree: 0
dead chips, and the standalone tree 1.8% larger.

**And the images a carried file shows travel by its place too.** A
note a chip carries wrote `![x](img/dot.svg)`, and the build read it as
the page's own: `_asset_hrefs` and `_rewrite_assets` walked the whole
page dict, carried text included, and resolved the href against the
PAGE's directory. Measured on a two-file tree where the page and the
note each hold an `img/dot.svg`: the standalone build rewrote the note's
text with the page's picture as a data: URI, so the viewer's Source view
showed a file that is not on disk, and in all three delivery modes the
viewer showed the page's 10 px picture where the note's 30 px one
belonged; an image beside a file the note names, above the docs tree,
loaded in none. `_CARRIED_KEYS` keeps the page's own scan and rewrite
out of `_files`, `_files_more` and `_file_assets`. `collect_file_assets`
resolves each carried markdown file's images from that file's place and
carries them in `m._file_assets` as data: URIs, keyed by the path the
href NAMES from there (the runtime has only that string), inside the
project, each under `MAX_INLINE_ASSET_BYTES` and all under
`MAX_FILE_ASSET_BYTES` (4 MB, nearest files first). The viewer hands
`renderMarkdownInto` an `asset` lookup (`__okuFileStore.asset`) that
runs before the rebase, for `src`, `poster` and `srcset`, the spellings
the build scans. It never tries the root as a second base, as a chip's
`lookup` does, because a browser resolves an image from one place.
`srcset` is read the way the HTML parser reads it, since a split on
commas cuts a data: URI in two. A carried file with no image spelling
is not parsed (`_may_show_an_image`, a superset of the scanner): on a
page carrying 754 KB of markdown in 18 files the parse added 47 ms to
every conversion, which an editor's preview pays per keystroke; the
check adds 2.8. Held by `test_viewed_file_images.py` and
`browser/test_viewed_file_images.py`, in all three delivery modes.

**And a viewed file's `.md` link is that file's, not the page's.**
`linkHref` made `[sib](sib.md)` in a viewed note `sib.html`, resolved
against the page: measured on a note outside the tree, a click left the
page for the page's own `sib.html`, or for Chrome's error page and a 404
where there was none. In a document drawn with `viewed` the link stays
as written; the click resolves it from `data-oku-file-base`, opens a
page of the tree (manifest `source`, `__okuFileStore.pageUrl`) as that
page and anything else in the viewer, looked up by place and never in
`__oku_local_docs__`, which is keyed by the page's hrefs. The closure
carries those files by place, from the file's own directory only, as a
browser resolves a link, and `collect_local_docs` no longer reads
carried text as the page's. See
[the .md link rule](PRESENTATION-RULES.md#a-link-to-a-md-file-opens-the-kit-s-viewer-not-t).

**The full path is derived, never shipped.** A built page works out the
docs root from its own URL (`…/dist/standalone/<page>.html`) and the
project root from `m._rel`, the page's own place in the project; both
directions occur, a docs tree inside its project and a build run above
it. Under `oku serve` the server puts `root_abs` in the manifest, and
only while bound to loopback — `--host 0.0.0.0` publishes the server
and the path must not go with it. A deployed site knows neither and
shows the project path. That keeps the artifact naming a layout and
never an account, which is the rule the rebuild command already
follows. **Open file** opens a markdown file that is a page of the tree
as that page, and any other file as itself over `file://`; a served page
cannot hand the browser a `file://` URL, so there it is not offered
rather than offered broken. Held by `browser/test_file_viewer.py`,
whose behaviour cases all fail against the kit without this change, and
`test_file_closure.py`.

**A shared page carries only itself, and what it reaches.** `oku build`
publishes a tree, so one report sent out of `atolye/raporlar` took the
titles of fifty others with it (manifest, llms.txt, Pagefind), its
carried notes kept their `/Users/...` paths, and its PDF chips opened
nothing because a PDF is named, never carried. `oku pack` is the shape
for sending: the named pages, the pages of the same project their prose
`.md` links reach (one past the fence goes only when it is named on the
command line), every file any of them names as a real file (a chip's payload gets the
file's relative `url`, which is what makes a PDF chip open it in a tab),
under the common root of all of it, with the site tree, manifest and
llms.txt built from those pages alone. No Pagefind (its worker and wasm
would loosen a host's CSP; `_pack.json` carries each page's plain text
instead) and no rebuild command. The leak check runs on the BUILT
package, before the swap into `--out`, and reports each hit against the
markdown that carried it, at its line; there is no flag to skip it,
because the fix is in the source. It reads what a recipient can open, not
only the bytes: a PDF's compressed streams and UTF-16 title, a zip's
members, a base64 image inside the page JSON (`_readable`), and a load in
any spelling HTML has (`_html_refs`). Held by `test_pack.py` and
`browser/test_pack_under_a_prefix.py`, which serves the package under
`/d/x/` behind the strict CSP a host would send.

**A host with many packages serves one kit: `oku kit export` + `oku pack
--kit <export> --kit-url /k/`.** chrome.js found both the docs root and the kit by
the `_oku/` in its own tags, so a stub naming `/k/<id>/` lost both — the
root fell back to the page's directory and every lazy load (mermaid,
Prism, i18n, the registries) went to an `_oku/` the package lacks. The
stub now names them: `oku-docs-root` (relative, so prefixes still work)
and `oku-kit-base`, which `__okuKitBase` reads; every kit-relative URL in
chrome.js goes through `__okuKitBase`, never `__okuDocsRoot + '_oku/'`.
The export is addressed by its content, so it carries every grammar of
the pinned Prism (cached in `~/.cache/oku/`), not the vendor directory's
grammars, which grow with every project's build. The export is five
layers named for their content (`core-`, `fonts-`, `mermaid-`, `prism-`,
`katex-` + 16 hex, `layer_id` in pack.py; pano checks every name with the same
rule), so a release that changes only oku's code renames only the core
and readers keep mermaid and the fonts cached. The stub names each
vendor layer (`oku-vendor-<name>`), which `__okuVendorPath(part)` reads;
a vendor load that skips it still works and quietly loses that. Held by
`browser/test_pack_shared_kit.py`, which watches each lazy load arrive
from its own layer, since a load that never happens fails nothing.

**A file in the viewer can be handed to the reader's editor, and the
reader names the editor.** `__okuEditors` holds three URL formats, each
as the editor's OWN source parses it — VS Code's `vscode://file/<path>`
(app.ts), IntelliJ's `idea://open?file=…&line=…` (rewritten into an open
command by the macOS launcher and by nothing on Windows or Linux, and
without `line` it takes the open-a-project path), Zed's
`zed://file<path>` (open_listener.rs, which never strips the slash in
front of a drive letter). So IntelliJ is listed on macOS only and Zed
not for a Windows path: an editor is offered where its link opens a
file, never offered broken. Nothing guesses the choice — before one is
made the control is a menu whose rows are real links, so the first pick
opens the file in the same click that records it under `oku-editor`.
It appears only where `absPath` knows the full path, which is the same
fence as the path line above it: a deployed site shows nothing. Below
640px the viewer's actions give up their words and keep their icons
(461px of actions against a 316px row), and the list is placed by
measurement because the control sits at the left of a code file's bar.
Held by `browser/test_open_in_editor.py`, with the platform pinned so
the runner's own OS cannot decide what is expected.

**A reference can name a line.** `#f/path:120` and `#f/path:120-140`,
the form compilers print and editors take — a sentence about one
function should land on that function, not on the top of a 2,000-line
file. Two rules decide it and both sides apply them identically
(`split_line_suffix` / `resolve_file_line` in cli.py, `__okuSplitLine`
in chrome.js): the whole string is tried as a path first, which is
Zed's rule and keeps a file named `notes:2` reachable; and the file is
carried ONCE, under the path without the suffix — keyed per line, a
page naming five lines of a 400 KB source would carry it five times.
The card previews the twelve rows around the line, numbered, the named
ones marked; the viewer marks them and scrolls them to a third of the
frame, after WAITING for the rows, because the line-numbering pass runs
from Prism's `complete` on no schedule a caller can name; a line of a
markdown file opens its Source view, since that is what the number
counts; the editor link carries the line. `filepath-line` reports a
line past the end, a range written backwards, and a line in a file that
has none. The nudge and `--fix` read `src/x.py:12` in a code span as
the file it names, so the commonest way a document points at code
becomes a chip that keeps its line. Held by
`browser/test_filepath_lines.py`, all six of whose cases fail against
the kit without the runtime half, and by the line section of
`test_filepath_refs.py`.

**The card colours code the way the viewer does.** It set `textContent`
and never asked Prism, so a `.py` chip previewed grey text and opened
coloured. The window is highlighted from the file's FIRST line in a
detached block and split back into its rows by the viewer's splitter —
a window highlighted alone reads the middle of a docstring that opened
above it as code — and moved in, never highlighted in place, because
Prism stamps `language-*` on the parent `<pre>` and the kit's rule for
that takes the card's background. Worst case measured, a line at the end
of a 405 KB file: about 165 ms, after the plain card is already up.
Held by `browser/test_file_card_highlighting.py`.

**A card appears when the pointer arrives, not when the page moves under
it.** `mouseenter` fires when a layer above an element goes away, so
closing the popup a chip opened put that chip's card back under a cursor
that never moved — a dismissed popup returning as a tooltip. The
controller ignores an enter with no `mousemove` behind it. The same pass
made the focus branch `:focus-visible` only (a mouse click focuses too)
and gave every `role="button"` chip a keydown handler, because Enter and
Space fire click on a real `<button>` and on nothing else.

**Focus is a promise, and the kit has broken it three times.** Anything
the kit makes focusable — `tabindex="0"`, `role="button"`, a real
`<button>` it draws — has told the reader there is something to do once
they get there. Three elements took focus and did nothing with it, and
none of the failures is visible to anyone using a pointer:

- the filepath chip carried `role="button"`, was reachable by Tab, and
  could not be opened, because Enter and Space fire click on a real
  `<button>` and on nothing else;
- every network node group carries `tabindex="0"`, so Tab reaches each
  node in the graph, and every key did nothing. Worse than the chip's
  version: dragging a node apart was the whole point of that figure and
  there was no other way to do it, so a reader on a keyboard could look
  at the tangle and nothing else.
- every legend chip on a marimekko, a stream and a sunburst carried
  `tabindex="0"` AND was handed `aria-pressed="false"` by the wiring
  pass, so it announced itself as a toggle button with a state — and
  moved nothing. The three use the shared `_renderSeriesLegend` row,
  whose chips carry `data-series-idx`, and the wiring toggles
  `.okc-series[data-series-idx]`, which none of the three emitted. The
  fix is DOM shape rather than a fourth copy of the toggle: each
  renderer wraps its shapes in the group and the existing wiring, CSS
  and solo behaviour apply unchanged. Two consequences are decisions —
  marimekko paints cells column-first, so its cells are collected per
  series (a group built per column hides a third of a series), and its
  category ticks stay OUTSIDE the groups, because a chart whose axis
  labels fade as you mute is unreadable exactly when the reader is
  comparing what is left.

Two near neighbours, from the lightbox, where the promise is broken
without any element lying about itself. **A control's keys must be bound
where focus actually lands**: the pan/zoom stage listens for `+`, `-`,
`0` and the arrows, and `open()` focused the holder AROUND it, so every
keydown bubbled up and away from the listener — expand a figure, press
`+`, nothing. And **a dialog that says `aria-modal="true"` has to keep
focus**: the close button is drawn before the content, so tabbing
forward left the overlay for the page behind at 39 presses. Both are
invisible to anyone using a pointer, and neither shows up as a control
that does nothing when you press it. Held by
`browser/test_lightbox_navigation.py`.

The check is mechanical and belongs in the browser suite: focus it, press
the keys it implies, assert the same thing the pointer path asserts. Where
both paths exist they go through ONE function — the network's drag and
its arrow-key nudge share a mover, because two copies of "write the
transform, the two data attributes and every touching edge" is one rule
that the second edit stops matching. Held by
`browser/test_filepath.py::test_the_chip_opens_from_the_keyboard`,
`browser/test_network_untangle.py` and
`browser/test_legend_is_a_control.py` — the last one a sweep derived
from `kit/schema/examples.json`, so a chart type added tomorrow is
covered on the day it lands. Measuring first is half the rule: the same
sweep found that donut, pie, waffle and radar — the four the roadmap
asked for — had shipped, and that box-plot has no legend to wire.

**The sidebar's two lists each keep their room.** The site tree and
the page's contents shared one scroll region, so a long tree pushed the
contents out of sight — measured on a delivered research page, the
contents began at y=1993 in a 900px window. Each list scrolls on its
own now (`.page-nav-panel`, `page-toc .toc-list`), and they share the
height 3:4, either one taking what the other leaves: grid tracks of
`minmax(0, max-content)`, three spanned by the tree and four by the
contents. The contents used to claim height first, up to 64%, and a tree
beside a long outline was a sliver of two rows. Two consequences:
the scroll-spy's `revealActive` scrolls the TOC's own list, and the tree
scrolls ITSELF to the page being read (`_revealActiveRow`, arithmetic on
the panel's `scrollTop`, never `scrollIntoView`, which takes the
document with it). The panel stands over the top band (z 195 over 190),
which had painted over the filter in its first row at every desk width.

**Each row names its file.** Near-same titles could not be told apart,
so a row is `.page-nav-title` over `.page-nav-file` — the basename of
the manifest's `source`, mono, a size down, in `--text-soft` because it
is the fact that disambiguates and a fact below the contrast floor is
not one the reader has. Both are inside the link: the whole row is the
target and a screen reader hears the name. A test reading a row's title
reads `.page-nav-title`.

**One filter, both lists, as you type.** `__okuFuzzy` folds one
character to one character — lowercase, accents off, Turkish İ / ı / I
all to `i` — so an index into the folded text is an index into the
original and the marks land on the right letters. A token matches as a
substring first; three letters or more may match as a subsequence only
when it spans at most twice the token plus one (`tkt` finds `tüketici`
and not a t, a k and a t scattered across a title). Every word must
match, in the title or the file name. It filters and does not rank: the
lists keep their order because their order is the document's shape. A
hit keeps its ancestors as dimmed context, counts are bare numerals, Up
and Down walk the visible links, Enter follows the first, the first
Escape clears and the second closes, and a peek stays open while the
filter has focus wherever the pointer wanders. The input sits in the
Contents button's own row, which the panel's top padding already
reserves; below 520px the corner cluster stands over that row (measured
at 360px, the search button sat on the filter) and it takes a row of its
own. Held by `browser/test_sidebar_lists.py` — 12 of its 15 cases fail
against the kit without this change, and the other three were tightened
to assert the mechanism (the tree really is its own scroller, the
reveal was really needed).

**Neutral count visual language.** Stats counter / chip badges /
group count badges render bare numerals ("5" or "3/5"), never
English words. The page can flip to TR or EN without touching kit
code.

**No demo sibling pages.** Every example for a primitive lives
inside `docs/reference.md` next to the primitive's heading: code
sample + rendered block. Don't create `docs/<thing>-demo.{html,json}`
— `src/oku_tests/test_content_regression.py::TestNoStrayDemoPages` enforces.

**No process/round/historical references in docs.** "Round-N",
"v2 review", "fixed in round 5" etc. are forbidden in `docs/*.md`.
Refer to current behaviour, not how it got here. Past sessions left
this kind of breadcrumb in many places; `git grep -i round docs/`
should return nothing relevant.

**A long table keeps its column labels in view.** Every `thead th` had
`position: sticky` and it stuck to the wrong thing: a sticky element
sticks to its nearest SCROLL CONTAINER, and `.okt-table-scroll` is one
— `overflow-x: auto` makes y a scroll axis too — so the header was
pinned to a box that grows with the table and never scrolls, and the
labels left with the first row. The old comment called that acceptable
"since the wrapper is tall enough that thead still feels sticky"; it
was not. Two answers, by width, because one does not cover both. A
table that FITS its column gives the container up (`data-fit="1"`,
measured by a ResizeObserver) and the header sticks to the viewport
natively — nothing else runs. A wider table keeps it, since the rows
still have to scroll sideways, and gets `.okt-table-ghost`: a clone of
the thead placed BEFORE the box, sticky on its own, sized cell by cell
from the real one's computed style (not rects — the reading column is
`zoom`ed and a rect is in viewport px), a scroller of its own with the
bar hidden and kept in step with the box both ways — so a wheel over
the stuck header moves the rows under it, and nothing in it is clipped
out of reach. It is a `display: table` div, not a second `<table>`: the
rail's thumbnail read `0 × 0` off the first table it found in the wrap.
Hidden and untouchable until it measures stuck above the
real header, so at rest the author's header takes the pointer; a click
on the stuck ghost is forwarded to the real cell. Both park under the
rail (`--okt-rail-h`, now on `:root` because it is no longer only the
rail's business), and inside the lightbox at 0, where the scrollport is
the lightbox's own box.

**And both park under the chrome buttons that stand over their own
columns.** The fixed 44px boxes float over the top of the reading column
at every scroll position, which is their rule and costs prose nothing —
a line passing under one is gone in a moment. A sticky header parked
under one is a column label the reader never sees, at any scroll
position. Measured on this repo's own table page: at 1100px the search
button covers the last column, and at 760px and below the Contents
button covers the first while search and the menu cover the last — so
this is most window widths, not a phone case. `chromeFloor()` measures
the fixed boxes that actually intersect this table's columns and sets
`--okt-sticky-top` in viewport pixels; the CSS divides by the text scale
once, for both mechanisms. A breakpoint would have been a guess: which
buttons overlap depends on the column's width, and the reader sets that
with the width control. The opaque band behind the corner row (`.okt-top-veil`,
68px of page colour) is one of those boxes and spans every column, so a
pinned header parks at 72px at every width: text scrolling under the row
is hidden, never half-read through a translucent strip (measured on a
delivered report at 390px, where a 94% strip with a blur headless WebKit
does not draw left a bold line legible behind the capsule). It is re-measured on `oku:rendered` and on
`load` as well as on resize, because the cluster is assembled while the
page renders — search arrives when its subsystem initialises, and adding
a button resizes nothing the observer watches. Held by
`browser/test_sticky_table_header.py`, which asserts no fixed chrome box
intersects the parked header at desktop, 1.25 text scale and 360px, and
which asks the rest from the reader's side — under the rail, in this
column, is there a cell with this label — so it does not care which
mechanism answered.

**And the offset is the viewport's, so only a header the viewport holds
takes it.** `top` on a sticky cell is measured from its NEAREST scroll
container, and a wide table's `.okt-table-scroll` is one that never
scrolls vertically. Once the rail joined the chrome `chromeFloor`
measures, `--okt-sticky-top` went from 0 to 60px for every table, and a
wide table's real header sat 60px down inside its own box at every
scroll position: an empty band above the labels and the first row's
opening line drawn under them, on a delivered page. That header parks
at 0 now (`.okt-table-scroll:not([data-fit="1"])`); the ghost is what
sticks for it. Held by `test_at_rest_the_header_sits_on_its_own_table`
— the pointer test beside it could not see this, because the shifted
cell is still the cell under its own centre.

The same mistake had two more homes. A copy region clipped its corners
with `overflow: hidden`, which made the card the scroll container its
table's header stuck to, so the header never followed the reader;
`overflow: clip` cuts the corners without making one. And the viewer's
scroll box has top padding, inside which a sticky inset is measured, so
its tables park at minus that padding (`--okt-mdview-pad-top`). Held by
`browser/test_sticky_header_in_containers.py`.

**Measure in a ResizeObserver callback, write in the next frame, and
only write what changed.** Both of the sticky header's writes invalidate
layout: `--okt-sticky-top` is the ghost's `top`, and `data-fit` switches
the scroller's overflow. Making them from inside the callback is how a
page comes to tell its reader `ResizeObserver loop completed with
undelivered notifications` — a callback resizing something the delivery
pass has already visited leaves the browser to defer the rest a frame,
and it says so on the window. The measurement stays in the callback, the
write moves to a `requestAnimationFrame` outside the pass, and an
unchanged value is not written at all. Measured on a delivered 31-table
page over a load and four resizes: 155 `--okt-sticky-top` writes of
which 62 set the value already there, and 93 `data-fit` writes of which
91 did. Held by the last two cases in
`browser/test_sticky_table_header.py`, which count the writes and assert
none lands while a callback is on the stack.

**A loop over cells reads every cell before it writes any.** A style or
layout read straight after a write makes the browser restyle or lay out
the whole document first, so a loop that reads one cell, writes it and
moves on pays a full pass per cell. Two did. The column-resize wiring asked
each header cell for its `position` right after appending the previous
cell's handle — 220 forced passes and 346 ms of a delivered 211 KB page's
load, its first paint at 848-912 ms — and the sticky header's ghost
measured each real cell right after sizing the previous copy, three passes
per cell. Both read first now: the wiring reads every table's header cells
before the loop that wires them, and the ghost is measured, built detached
and written in one go. First paint on the same page: 468-516 ms. Held by
`browser/test_table_wiring_cost.py`, which compares six columns with twelve
on otherwise equal pages (both wider than the column, so both take the
ghost) and requires the forced passes not to grow with the cells — a
statement that does not care which function is at fault, so the third
loop of this shape fails it too.

**The indicator says what is wrong with the DOCUMENT, and a browser
notice is not that.** Three delivered documents came back from a reader
with an alarm badge: `ResizeObserver loop completed with undelivered
notifications` on all three and `Script error. @ ?:0` on one, and
nothing was wrong with any of them. A ResizeObserver notice is not a
failure — the spec defers the remaining observations to the next frame
and fires this to say so. An error with no filename AND no error object
is the cross-origin sanitised form, which the page is not permitted to
read: over `file://` that covers the kit's own vendored bundles, and
everywhere it covers a script a browser extension injected, which is the
one a reader meets most. The kit cannot attribute either, so it cannot
ask the reader to do anything about them, and a panel that cries wolf is
the one nobody opens when a diagram really does fail to parse. **Neither
is dropped**: both go to the console once per distinct message, because
a silent drop is how the next real defect goes unreported. Held by
`browser/test_warning_indicator_signal.py`, where every case is paired
with its opposite — an error the page can name, and a warning the kit's
own subsystems push, must still badge, or the file would pass on an
indicator that never fires at all.

**The column labels are a band, and while they float they cast a
shadow.** `th` and `td` shared one background — the rows sit on `--bg`
and so did the header — so the only thing between a label and the data
under it was a 2px rule. It is worst exactly where the sticky header
earns its keep: pinned, the header floats over rows that look identical
to it, and a reader scrolling a long table loses which is which.
`--table-head` is a lightness step from the rows (L* 93.5 against 98.2
in light, 11.3 against 4.0 in dark — dL* >= 4, the floor below which two
fills read as one field; a contrast RATIO does not answer that question,
which is why `_colour.lightness` exists beside `contrast`). The shadow
is a STATE, raised only while the header is detached from its place, and
both mechanisms raise it off one `data-stuck` flag on the wrap, because
which of the two is pinning the header is not the reader's business.
Scoped to `thead th` and the ghost's clone: a `th[scope=row]` in the
list view is a row label inside the data. Held by
`browser/test_sticky_table_header.py`, which measures the lightness step
in both themes and asserts the shadow is absent at rest.

Two traps, both found by measuring. **A rule using `:is()` carries the
specificity of its strongest argument**: the base cell rule is
`:is(table, .okt-table-ghost) th`, so a plain `table thead th` loses to
it and the band never appeared — the answer is to match the shape, not
to reach for `!important`, which would have hidden which rule was
winning. And **a sticky `th` moves while its `<thead>` does not**:
`position: sticky` is on the cell, and Chrome leaves the section box
where the flow put it, so the thead's rect read -1256 in the same frame
its cells read 12. Anything asking "is this header pinned" must measure
a CELL.

**A layout table is written as the picture it lays out.** The tile
map's grid was a hand-written `{code: [col, row]}` map, and 14 of its
cells held more than one country — AR over CL, NO over SE over DK, CZ
over SK over HU over RO. 18 of 59 regions were drawn at another's
coordinates and painted over by it: the value was in the chart, the
tooltip answered for it, and nothing on screen said the tile was there.
A map that silently drops a quarter of what it is given is worse than
one that refuses to draw. It is `TILE_ROWS` now — one line per grid
row, one token per column, `.` for empty — so two regions cannot share
a cell, because a cell holds one token, and a collision is a typo
visible in the source. The grid's own width and height are derived from
it rather than restated as constants. Geography stays approximate on
purpose; what is not approximate is that every region gets a cell. Held
by `browser/test_tile_map_cells.py`, which asks the rendered result —
every code drawn once, no two codes at one point — because the question
is what the reader sees, not what the table says.

**The cover is the hero card, drawn as one gradient.** Eyebrow (a hue
square and a label), title, subtitle and meta sit on a tint of the
first hue fading to white, radius 22, one ring, with a soft circle in
its corner, the way the chosen reference page opens. A tinted cover
was a defect once, and the reason it was is still the rule: it was
three overlapping layers of `--accent-soft`, so the tint doubled where
they crossed and the field read blotchy, and it spent the tree's accent
on decoration (amber read as a promotion). The hero is ONE gradient,
so nothing doubles, and its hue is the ramp's first, which is the
page's accent. Held by `test_invariants.py::test_the_cover_is_the_hero_card`,
which counts the gradient layers.

**The cover answers "is it over, who has it?" in one quiet line.**
`facts: Status=Solved; Length=3 h` in the front matter, or the same as a
mapping or a list when a value holds a `;`. The value stays in `m.facts` as
the author wrote it (a string, a dict, a list), so `page_to_md` writes back
the spelling it read; `cover_facts` in cli.py and `coverFacts` in renderer.js
are the two readers of it, and the viewer parses a file's raw front matter
with `factsOfFrontMatter`, the mirror of `_facts_block`. The front-matter
scanner joins continuation lines with a space, which a mapping cannot be read
back from, so the lines under an EMPTY `facts:` are kept apart. A sixth fact
is drawn and reported, never dropped. Held by `test_cover_facts.py` and
`browser/test_cover_facts.py`.

**Images on consecutive lines are a group; two labelled ones are a pair.**
No new syntax, so the source reads on GitHub: a run of image lines with
nothing else in the paragraph stands side by side, words under each. What
keeps an existing page as it was is what is NOT a group: a blank line
between, an image inside a link (a README's badges), a hard break, a word in
the paragraph; and a row whose loaded images are all under 48px tall goes
back to a line of small print (`__okuSizeImages`). `Before |` / `After |`
(and Önce/Sonra, Old/New, Eski/Yeni) open the before/after line. A single
`|` counts for those words only, because alt text holds bars of its own; any
other label is marked with two. The line is a slider on `touch-action:
pan-y`, so a vertical swipe over it is the page's scroll. Its CSS is under
`@media screen`: on paper the frame is a two-column grid. `imageRun` /
`imageLabel` in renderer.js and `_md_image_runs` / `_image_label` in cli.py
mirror each other. Held by `browser/test_images_side_by_side.py` and
`test_image_pairs_check.py`.

**Every figure is one system, and it is drawn at the size it is shown.**
One drawing unit is one CSS pixel: `_figW` reads the card's content width
and a ResizeObserver lays the figure out again when it changes. A fixed
640-unit viewBox scaled to its column was the old way, and it is why
12px labels were read at 6px on a phone and at 16px in Max width. The
title is HTML above the drawing, at the card's left edge, so it wraps and
is one size in every figure. Type is three tokens (`--okc-font-label`,
`-tick`, `-value`), which the stylesheet draws with and `okuTextW`
measures with, so what is measured is what is drawn.

**Colour is assigned by its job, and a status colour is a status.**
Categories take `--series-1..10` in order; one series is `--series-1` and
never the page accent, which belongs to links and controls. Magnitude is
`--seq-1..9`, one hue; signed values are `--div-1..9`, orange through
neutral to blue; a waterfall's rises and falls are `--chart-pos` and
`--chart-neg`. None of these is green against red: a reader takes that
pair as good and bad, and most figures say neither. `success` / `warning`
/ `danger` appear only where the author writes them, and an author's
`color` always wins. Every ramp has its own dark steps. Held by
`test_colour_contrast.py` and `test_svg_colour_agreement.py`. See
[the figure system](PRESENTATION-RULES.md#every-figure-is-one-system)
for the reasons and the per-family decisions.

**The mark under the pointer comes forward, and one series is not a
highlight.** `_wireMarkHighlight` puts `okc-hl-on` on the chart and
`okc-hl` on the mark, or on the unit it belongs to: a series, or a mark
with its label (`okc-hl-group`). In a chart of one series the unit would
be every mark, so there the marks quieten each other (`okc-hl-one`). A
legend chip uses the same highlight. Never for touch, and by keyboard
only on `:focus-visible`. What counts as a mark is `OKU_HL_MARKS`, held
against the reading and the stylesheet by
`test_hover_highlight_selectors.py`, and the effect by
`browser/test_hover_highlight.py`.

**A label's room is decided before its text is.** Every renderer that
reserves space for text measures it on a canvas in the face the figure is
drawn in (`okuTextW`), because the SVG string is built before it is in
the DOM. The measurement is not the defect this rule is about; reserving
room as a FUNCTION of the text with no ceiling is: slope asked for
`24 + len * 6` of a 480-unit surface, so a 60-character label made the
plot width negative and every slope drew backwards. **A gutter is a share
of the surface first and a function of the text second** —
`okuFitLabelGutter` says so (`maxFrac`), and every gutter goes through
it.

Ticks along an axis had no such helper and nothing was fitting them at
all: measured with real labels, stream collided 19 times, horizon 14,
waterfall 11, bump 10. `okuFitAxisTicks` gives a tick the slot it
actually has, and where even a shortened label would be a stub it labels
FEWER categories — `k…` under every column says nothing, where every
third label under a dense axis still says what the axis is. Columns whose
names all matter (a waterfall, a pareto, a heatmap) go through `okuNames`
instead, which wraps a name onto two lines and turns the row only when
that is not enough. The last category is
always labelled, and the one before it is dropped when both would sit
closer than 0.6 of a step.

Radial labels get the same treatment from their own geometry: a radar
spoke label is anchored by the side it is on and capped by the chord
between adjacent spokes, which is what actually decides the room —
three axes leave space for a sentence, ten for a word.

**An axis label says its gridline's value, judged against the axis's
own step.** `fmtNum` takes its precision from a number's MAGNITUDE — a
`k` with one decimal from 10,000, no decimals from 10 — which suits one
reading and fails an axis whose ticks sit closer together than that. A
gantt over the years 2024 to 2026.5 drew five `2k` ticks; a box plot of
values between 10 and 12 read `10 11 11 12 12`. Every shipped example
shifted by 2000 or squeezed into [10, 12] found the same on 34 cases,
the cartesian axis among them. `fmtTicks` takes
the whole axis: fmtNum's labels stand when each lands within a tenth of
a step of its tick, which keeps every axis that was right as it was, and
otherwise every tick gets the fewest decimals that do, so one axis never
mixes `2k` with `2024.5`.

A spelled-out label is longer, and that has two consequences, both
measured before they were fixed. **A y gutter is sized from its labels**
(`okuTickGutter`, the renderer's old constant as the floor): a fixed 48
cut `2002.53` to `2002.…` beside four more of the same. The cartesian
gutter is decided per view and only grows, so a zoom that makes the
labels finer widens it and a pan never shakes the plot. **An end tick
is anchored inward when it would hang off the frame** — the fit pass
measures it, the way `okuTickAnchor` already answers for category
labels, because a number's width is known only after `fmtTicks` has
chosen its precision. Held by `browser/test_axis_ticks_say_their_value.py`,
which asks of every axis whether two labels read the same and whether
any was cut.

**The figure prints compact labels; a reading says the value.** A
label drawn on the figure — a treemap cell, a donut's total, a slope's
end readout — is where room is short, and `fmtNum` stays there. A
reading is where the reader goes FOR the number: the tooltip, a mark's
`<title>`, its `aria-label`. Those went through `fmtNum` too, so a gantt
bar over 2024 to 2025 read `start 2k`, `end 2k`, and every reading from
1000 up was rounded to a hundred — while the bar charts, drawn by
renderer.js through `numText`, already said the value. `fmtReading` is
`numText`'s rule in chrome.js: float noise cut at the sixth decimal,
which leaves what an author typed as typed, no grouping, so one chart
family cannot read `1234567` beside another's `1 234 567`. A value read
off the POINTER is the one exception, because the pointer is only as
precise as one unit of the drawing: `fmtAt(v, unit)` gives it that many
decimals and no more, rather than six digits nobody aimed at. A `<title>`
holding a drawn label's full text is a reading too — the slope's carried
the compact readout until it got its own. Held by
`browser/test_readings_say_the_value.py`: every shipped example shifted
by 2000, the readings in the document read straight off it and the ones
the pointer builds read off the tooltip.

**Text is measured, never counted.** There were four character-width
estimates, 0.51em to 0.66em, and every one was wrong for some string: the
legends' was 18% short, so chips were drawn over each other. `okuTextW`
replaced all of them, and a figure measured before the faces arrived is
laid out again once they have.

Held by `browser/test_labels_do_not_collide.py`, which imports the
detector from `tools/text_fit_audit.py` rather than copying it: two
implementations of "is this label cut" drift, and the copy in the test
is the one that stops matching what the audit reports.

**A label that is cut is cut by the nearest box, not by the outermost
one.** The post-paint fit measured against the viewBox, which is the
outer box and for most labels the only one — but every Cartesian
renderer clips its plot, so points panned past the axes do not leak,
and a label beside a dot near an edge is cut at a rect well inside the
viewBox. Measured on the SHIPPED bubble and quadrant examples, with
nothing long involved: a one-character point label sat 16.9 units past
the clip and the fit reported nothing to do. It walks to the nearest
clip in force and intersects now.

Which side a point label sits on is decided from the dot alone
(`px < plotMidX`), and that is right for a short label and wrong for a
long one — a dot just left of the middle sends a 40-character label off
the right edge. The side is re-decided once the labels are in the
document and can be measured, and only where the other side is
genuinely roomier, so a short label keeps the placement the reader
expects. The same question on the other axis had no answer at all: a
label's baseline is its dot's centre plus 4, so a dot ON the top of the
plot puts the label's ascender above the clip. Both are clamped in one
measured pass, which is also why the pass ORDER is now explicit —
`_deconflictLabels` then `_fitTextToViewBox`, because the side decides
the room and the fit shortens to the room it finds.

**Where a label stops is its neighbour's business, and only a
measurement in place knows where that is.** Every gutter and tick in the
kit is sized before the string is in the DOM, and what is measured there
cannot see what CSS does to the glyphs. `.okc-parcoord-label` was set in tracked-out capitals,
so a lowercase label was drawn about 40% wider than the count
predicted: four axis names ran 279 units into each other with the fitter
reporting them fitted. The capitals have since gone with every other
capital label (the sentence-case rule under the two voices); the next rule that widens glyphs is what this
still guards against. Tuning a constant per class is the fragile
version — it fixes the class somebody measured and leaves the next one.
`__okuTextRowBounds` takes the bound from the NEIGHBOURS instead and
hands it to the post-paint fit, which measures real glyphs. Same class
only: two different classes at one baseline is a spacing question for
the renderer, and shortening one of them answers a question nobody
asked. Rotated labels sit it out, because their box is not their row.

Two things about it were wrong first, and both destroyed labels that
had been fine. **Only a pair that ACTUALLY runs together is bounded**,
and the bound splits the gap the two are contesting. Bounding every row
at the midpoint of its anchors is wrong wherever the anchors are packed
to CONTENT rather than spaced along an axis — a legend puts the next
chip's anchor just past this chip's text, so halfway is inside the
word: measured, a 3-character marimekko series name went to one letter
with nothing colliding, and stream and gauge did the same. And **a row
is a row in SCREEN space**, not in the `y` attribute: a network's node
labels each sit in their own translated group, so two unrelated nodes
shared a `y` of 0, were read as neighbours and cut each other to single
letters. Everything is measured through `getBoundingClientRect` now,
which accounts for a translated ancestor; a rotated one still opts out,
because the axis-aligned bounds of a turned label are neither a row nor
a width.

**And the fit's safety margin is in screen pixels, so it has to scale
with the drawing.** `__OKU_FIT_SLACK` is -2px: a label counts as fitted
only once it clears the edge, because glyph advances round to device
pixels. But an SVG is drawn at whatever size its column gives it, so
the same 2px costs a chart at 286px two and a half times as much of its
own drawing as it costs one at 720 — a y-axis label reading `Value`,
anchored 14 units from the edge of a 640-unit viewBox and sitting 1.3px
inside the frame at 360px wide, came out as `V…`. It was not over the
edge; it was inside the margin. `__okuFitSlack` scales the demand with
the drawing and never asks for more than the 2px, so a full-size chart
is unchanged.

That last exclusion is why two more were renderer fixes rather than
rule fixes. An **axis label** is centred on its axis and grows both
ways with nothing telling it the axis is the limit; rotated, it grows
UPWARD into the title. And the parallel-coordinates **title row** was
budgeted for two rows where three live — title, each axis's max tick,
each axis's name — so the tick row began 6 units inside the title's
box. Title descent plus tick ascent is the number that decides that,
not the title's baseline.

One renderer was hand-rolling a legend and had the same defect the
shared one had: the dumbbell's two chips sat at constant offsets, so
`to` was 86 units after `from` whatever `from` said, and any label past
a word was drawn under the next swatch. Each chip takes half the row
now and the second starts where the first ends.

Held by `browser/test_labels_do_not_collide.py`, whose figure list
grew by seven, and by `browser/test_the_detector_can_still_see.py`,
which pairs each of the audit's two "stay quiet" rules with the shape
it must still report — a scroller between the text and a clipping box
means off screen and reachable, and visibility is inherited in effect,
so an element's own three properties do not decide it.

**A legend is never drawn over the data it names.** The Cartesian
charts drew theirs inside the plot's top-right corner, on an opaque
backing whose comment said it was there to hide the dots behind it; the
shipped scatter example has a point in that corner, invisible and out
of the pointer's reach at every width, and a pan or a zoom brings any
point under any corner. It is a row above the plot now — the shared
series legend, its room reserved from `_seriesLegendLayout`, the same
layout that paints it — and it goes away where the lines can be named at
their own ends, or where there is only one series and the title names it. Three charts already on that row reserved its
room with their own copy of the wrap rule — sunburst with an older
character width, marimekko and stream with one row whatever the labels
— so a second row was painted over the plot. The radar's row sat at a
fixed height and seven axes put two spoke labels under it; it goes below
the lowest label now. Held by `browser/test_legend_never_covers_data.py`,
whose last case sweeps every shipped example, and the radar at three to
eight axes, for a legend chip overlapping any text or mark.

**A test helper that lengthens every string breaks every reference.**
The audit's `longify` is how a figure gets measured with labels as long
as author text really is, and twice it reported a defect it had caused.
A sankey drew four nodes in one column with no links, because `source`
and `target` had stopped matching the `id` they point at. Then a
scatter-matrix drew 16 marks where the shipped payload draws 64,
because `variables[].key` is a FIELD NAME of every record beside it and
`record[key]` had become undefined. The rule is a value under `id`, and
any string that is also a key somewhere in the payload — deliberately
broader than the case that prompted it, since naming the keys one at a
time is what produced the second case. Its cost is that a label
spelling a field name is not lengthened, which loses a little coverage
and cannot invent a finding.

**A code span in a cell is one token or it is a phrase, and only the
second one may be broken.** `table td > code { white-space: nowrap }`
said "an identifier in a cell is one token" — true, and said
unconditionally, so a cell holding an exception message had no break
opportunity at all. Measured on a comparison table at a 1500px
viewport: the span drew as one 780px line, the table came out 1379px
wide inside a 1086px scroller, 293px of forced sideways scrolling, and
the `Same?` and `Note` columns were off screen entirely — a reader
could not see those values, and the row was 177px tall for two lines of
text because the column that had been pushed out of sight was wrapping
into many lines there.

**It cannot be a CSS rule, and the reason is the whole of it.** A
blanket `white-space: normal` fixes the message and breaks every date:
measured against `2026-12-31` in a 40px box, `hyphens: none`,
`word-break: keep-all` and `line-break: strict` all leave min-content at
36px, because a hyphen is a break opportunity under UAX #14 and nothing
but `nowrap` suppresses it. The date column's min-content then collapses
to five characters, the auto layout hands the slack to the prose column,
and every date renders as `2026-12- / 31` — the same failure the `td`
rule's own comment describes for `overflow-wrap: anywhere`.

So `wireTable` marks a cell's `code` when its text holds whitespace, and
the CSS wraps only those. Whitespace is the real distinction rather than
a length threshold: `2026-12-31` and `cast_ntz_to_date` are one token
each, `UnsupportedOperationException: Cannot cast …` is a sentence set
in mono. It is a CONTENT test and deliberately not a layout one — a rule
keyed on the measured `data-fit` state oscillates, because applying
`anywhere` makes the table fit, which withdraws it, which makes it not
fit. After: 0px of sideways scroll at 1500px, every column visible,
tallest row 90px, and the dates still on one line.

**A URL or a path is the token that breaks, and only at its
separators.** Chrome does not break an address at its slashes, so after
the phrase rule 31 of the 47 tables still pushed sideways in a
delivered research tree were held open by one — the widest a
99-character Wiktionary address drawn as a 539px line. `anywhere` would
release it and every word in the table with it, which is the reader's
*Fit to width* and not a default. `__okuBreakPaths` inserts `<wbr>`
where the Chicago Manual of Style puts a URL break (after `//` and a
colon, before a single slash and `~ . , - _ ? # %`, either side of `=`
and `&`), never inside a run of punctuation, and a code span that took
breaks is marked `data-oku-path` so it can leave `nowrap`. Three things
are decisions. **`<wbr>`, not a zero-width space**: it holds no
character, so the cell text, both copies, the filter and a hand
selection read the address as written — a ZWSP would ride into every
clipboard and break the URL there. **Only what is shaped like a path**:
a scheme, `www.`, a dotted host with a slash, `./`, `~/`; in a code
span any slash, because there it is a separator. Prose `and/or` and a
date stay one word. **Not inside source text**: `pre`, `script`,
`style`, `svg` in a cell are read back by Prism, the line splitter or
a diagram, so the walk rejects them. Held by
`browser/test_table_paths_break.py`.

**And a word inside a phrase breaks at its joints.** A phrase wraps,
so its min-content is its longest word, and in an exception message
that word is an identifier: at the 900px reading measure
`UnsupportedOperationException:` held the same six-column table 90px
past its column and put `Same?` and `Note` out of sight again — the
reported defect, back by a different road. `__okuWordJoints` gives the
words of a `data-oku-phrase` span the separators a path breaks at plus
camel humps, so the column can go down to `Unsupported`. A token on its
own is not touched; keeping it whole is the date's rule. The row is
taller for it, in plain view, and the test now says exactly that: a
row may be as tall as its tallest VISIBLE cell, which is what the 177px
row was not.

**And so does a long token on its own, and dense tables set tighter
gutters.** The reading measure took tables that scroll sideways at
1440px from 9 to 29 of 336 in a research tree. Seven were held open by
one long token — a config key, a package id, a snake_case name — so a
token of 20 characters or more (`OKU_LONG_TOKEN`) takes the same
joints; a date or `cast_ntz_to_date` keeps its line. Most of the rest
were six to ten columns of ordinary words, where 28px of padding per
column is a fifth of the table before a word is set, so a wrap holding
a table of six columns or more pads cells 10px a side instead of 14 —
scoped to the wrap so the sticky header's ghost, which copies content
widths, pads alike. And the 9ch floor on every cell, put there when
cells broke `anywhere` and a column could fall to one character, held
columns of short values — an index `#`, a count, a percentage — at 9ch
plus padding; under `break-word` the longest word is already the floor
that means something, so it lives only in Fit to width now. 16 of 336
still scroll: dense tables of long words, which hyphenation would
release in a browser carrying the language's dictionary (headless
Chromium has none for Turkish, so that is not measured here).

What is left is a long token with nothing to break at — a digest, a
base64 run. That one keeps its line and the scroller earns its keep,
which is the honest outcome and what the reader's own wrap control is
for.

**The config popover's rows shrink, and the item that has to know is
the one the row sizes.** `.okt-cfg-colfilter` carried `min-width: 0`
and it is one level too deep: its parent `.okt-cfg-field` is the flex
item, and a flex item defaults to `min-width: auto`, so it refuses to
shrink below the intrinsic width of the `<input>` inside — and a search
input sizes itself from its `size` attribute, not from its box. Every
filter input hung outside the panel's card, over the table behind it,
in a reader's screenshot. `.okt-cfg-label` has the same defect on the
other side of the row: `flex: 0 0 80px` is a basis, not a cap, so a
long column name grows the track past it and pushes the input out.

The test presses the MECHANISM rather than the panel's width — it gives
the inputs a wide `size`. Narrowing the panel would have been the wrong
press: the View row holds four 28px buttons that cannot shrink at all,
so below about 230px that row overflows however the fields behave, and
the assertion would have been measuring an impossible layout instead of
this rule. Held by `browser/test_table_cells_fit_their_column.py`, whose
six cases were each run against the kit without the fix: four fail on
the marking pass and the sixth by 86px on the CSS.

**The reader chooses how cells wrap: one row, three stops, per
table.** Asked for by a reader "without making the table complicated",
so it is the same shape as the View row above it and not a control per
column — a control for every column is a table of controls. *Wrap
text* is the default and the rule above (a phrase wraps, a token keeps
its line). *Fit to width* breaks anywhere so the table holds its
column, which is the one case the default cannot rescue — a single
token with no whitespace that is not a path, because keeping a token
whole is the default's whole point. *One line* wraps nothing and
scrolls. The author's `okt-nowrap` is where it starts, as
`data-default-view` is for the view, and the reader's One line is that
same class, so the two cannot drift. Not persisted, as the view is not.

**A panel built on open is built after localize, so its words are
translated where they are built.** The Configure panel was English on
every Turkish page — title, row labels, subtitle, placeholder — though
three of those had entries in the table; the coverage test was green
throughout because it holds the TABLE, and `'Group by'` reached the
label through a variable and `'contains…'` starts lowercase, so its
patterns never saw them. Localizing the panel as a subtree would be the
wrong repair: its filter rows are labelled with the author's column
names. So each kit word is looked up at build time, and the words new
to the panel go under `menu:` — `Group by` and `Cells` are words an
author writes, a SQL clause in a table cell among them. `View`, `Close`
and `Configure table` keep the bare keys they already had, because the
gear, four other close buttons and the markdown viewer still use them,
and a word may not be both (`test_i18n_coverage` refuses it).

**And the words built when a table is wired are set again when the
panel opens.** On a SERVED page the table is wired before the string
table has arrived; standalone inlines the table, so the same code was
right in one delivery mode and English in the other — measured, the
view and cell buttons and the group-by option on `dist/site`.
`okuTableWords` holds them once, literally, keyed by the value each
control already carries (`data-view`, `data-cells`, an option's
`value`), and `open()` relabels from it after every row is in. The
keys are never the text: the group-by list also holds the author's
column names, which are marked `data-oku-verbatim` — a column named
`View` was coming back as `Görünüm` in that list while the header above
the column read `View`.

**The table panel was one of eight, and the rule is the class: anything
built when the reader acts looks its words up where it builds them.**
The chart configuration panel, every chart reading's pin hint and close
button, the glossary card's `Learn more` and pin hint, the board view's
`All` lane, the lightbox's close and zoom buttons — each was built after
the localize pass and wrote its words as English literals, every one of
them already in the Turkish table, unused. `test_i18n_runtime.py` could
not see it: it sweeps the page as it loads, which is the one state none
of them exist in. The donut's `total` is the ninth and the odd one, since
it is drawn at RENDER, which on a served page can be before the table
arrives — so it is looked up then AND carries `data-oku-t` for the pass
that runs once the table lands, under `menu:` because `Total` is a word
an author writes in a table header. A namespaced key the table lacks
falls back to its English word in that pass, never to the key. Held by
`browser/test_words_built_on_demand.py`, which does each thing a reader
does and sweeps after every step, in both delivery modes.

**A chart reading has two voices, and the payload names them.** A row's
`k` is the AUTHOR's field name (a series, an axis, a column key), shown
verbatim. A row's `kit` is the kit's word for a statistic it computed
(`median`, `share`, `count`), looked up as `reading:<word>`; `vkit`,
`labelKit` and `footerKit` do the same for a value, a label and a footer
the kit composed. They resolve when the reading is SHOWN
(`okuReadingBody`), because most payloads are serialised at render,
before a served page has its table. A mark's `<title>` goes through
`okuReadingTitle`, which also carries `data-oku-t`. The reading body is
`data-oku-verbatim`, so an author's series named `Close` is not given
the close button's Turkish. Never write a kit word into `k`, and never
`k: label || 'fallback'`: split it into `k` / `kit`.
`test_i18n_coverage.py` derives the keys and guards both shapes;
`browser/test_readings_in_the_page_language.py` holds both voices in
both delivery modes. Still English: the placeholder names drawn when an
author leaves a label out (`sparkline`, `Box 2`, `segment`, `Left`).

**Search takes the reader to what it found.** The site index was each
page's markdown source in one hidden `<p>`, so an excerpt read
`> [!TLDR] > **…**`, and with no heading in it Pagefind had no
sub-result: every hit opened at the top of the page. `build_site` now
writes the page's rendered words cut at its headings
(`pack.page_search_sections`), each heading carrying the id the renderer
gives it, de-duplicated as `uniqueAnchorId` does, under the prefix
`SEARCH_ANCHOR_PREFIX` (`oku-idx-`) — unprefixed, the hidden copy would
be a second element with that id, and at parse time the first. chrome.js
strips the prefix from each sub-result's URL; the two constants are held
against each other in `test_build_io.py`. Typed blocks index through
their compact keys (`t`, `b`, `value`), which `extract_page_text` never
read. Results come ten at a time with a "Show more" row, never ten and
stop. The modal was the ninth surface built after localize: its words are
looked up on every open. It sits above every overlay (1200), takes
Escape in the capture phase so one press closes only the search, and a
chosen result closes the modal and any overlay under it; an in-page
`#id` hit is navigated by hand, because the browser scrolls nowhere when
the hash is already that id. A site hit on the page already open takes
that path too: as a pushState it never set `:target`, skipped the 80px
scroll margin and landed under the chrome buttons at 18px. Up and Down
walk the results as they walk the Contents filter; Enter follows the
first. Held by `browser/test_site_search.py` in both delivery modes, at
1440 and 390.

**A control moved into a popover is not in its toolbar any more.**
`setView` updated the buttons with `ctrl.querySelectorAll` at click
time, and the popover MOVES them out of `ctrl` while it is open.
Measured on the shipped kit: clicking List switched the table to list
view and left Table highlighted and `aria-pressed`. The buttons are
held once at wiring time now, for both rows — the nodes are the same
wherever they live, which the comment above the gear's wiring always
said.

Held by `browser/test_table_cells_control.py`, ten cases, all failing
against the kit without this change: each stop does what it says and
the stops are exclusive, the author's `okt-nowrap` is where the control
opens, the panel holds no English kit word on a Turkish page in EITHER
delivery mode, the author's column names come through untranslated in
both, and the panel says which view is on.

**Tables read as one card.** `.okt-table-wrap` carries a border +
padding so two consecutive tables don't bleed into each other. The
filter input + stats counter sit together on the left; chip rack is
a two-column grid (label, chips) directly under the controls bar.
Group count badges go FIRST in the group header (before the title)
so the numbers line up at a consistent x. The controls bar is hidden until the
pointer or focus reaches the table, and it used to keep its layout box
while hidden so that appearing could not push the table — which left a
38px band of nothing above every table, the table starting 48px into
its own card. On a pointer device the bar now sits ON the card's top
edge, out of the flow, its bottom where the table begins (so a second
row grows up into the margin, not down over the column labels); a touch
screen shows the bar always and keeps it in the flow; an expanded table
in the lightbox keeps it in the flow too, because there is no edge
above it to sit on. Held by
`test_presentation_affordances.py::test_a_hidden_toolbar_leaves_no_empty_band`.

**Code blocks: line numbers + language pill + brace folds.** Every
`<pre><code>` gets a gray gutter with line numbers (`.okt-code-gutter`,
`user-select: none` so copy excludes them). When a language class is
present, a small label opens the row above the block. JS / TS /
JSON / CSS code blocks gain a fold marker on every line ending with
`{`, `(`, or `[`; click hides lines until the matching closer at
the same indent. The fold pass is hooked into Prism's `complete`
event because the autoloader replaces innerHTML asynchronously per
block — a `.then()` chain after `highlightAll()` races and loses.

**A code block's controls take a row of their own, above the block.**
> "Mobilde code block köşelerindeki butonlar altındaki yazıyı kapatıyor
> okunmuyor." (the owner, 2026-12-08)

The copy and wrap buttons sat over the block's top-right corner, 30px
tall from 8px down, and the pre's 30px top padding meant to hold them
did not: the first line of code started inside their box. Measured at
1440 hovered: buttons at y 352-382 over a first line at y 377-394; in
the file viewer, whose pre pads 12px, the first line was under them
whole; at 390 they are always drawn, so that line could not be read.
Now `_hdtEnsurePreHost` gives every `.okt-pre-host` a first child,
`.okt-code-bar`: the language label at its start, wrap then copy at its
end, then the pre, which pads 16px on top like its bottom. The row is
there whether the buttons are drawn or not, so the pointer bringing them
moves nothing; it takes the host's top margin's place. Buttons are 30px
at the desk and 44px under `(pointer: coarse)`. A block with no language
has no label to put there, so with a mouse its buttons take a column
beside the code instead of an empty strip above it.

Outside the pre too, because the pre is a scroll container: an absolute
child of it scrolled sideways with an unwrapped line and took the label
off the left edge with the first column. A pre with no host (a chart's,
a snippet's) keeps its label in its corner, inside the 30px band.

**The row is the block's header strip, and the block has no frame.**
The host carries the code fill and the radius, so the label, the
buttons and the code read as one surface rather than a faint mono
caption floating over a bordered box; the pre lost its border. The
label is Atkinson 12px in `--text-soft`, and a single-language page dims
it to 0.55, not 0.18: at 0.18 the label could not be read at all. A
block of five lines or fewer closes its line-number column (counted in
CSS, `:not(:has(.okt-code-line:nth-child(6)))`) because nobody refers to
line 2 of a two-line command; the rows are still numbered underneath.

**The label's word is drawn, not written.** It is an empty span with
`data-language`, drawn by `.okt-code-lang::before { content:
attr(data-language) }`: generated content is in no `textContent` and no
selection, so a hand selection of the block, find in page and a copy of
the page read the code and nothing in front of it. The single-language
dimming reads the attribute, and sweeps when a label is stamped rather
than at 0/200/600 ms after render: labels arrive after Prism's
`complete` or its fallback timer, measured at 5.5 s with Prism from the
CDN and 6.3 s with no network, so every timed sweep ran before the first
label and no page ever dimmed. Held by
`browser/test_code_controls_cover_no_code.py` (every control's box
against every line box of the code, at 390 touch and 1440 desk, light
and dark, wrapped and not, in the file viewer, keyboard included) and
`browser/test_code_label_stays_in_its_corner.py`.

**A figure's toolbar stands on the card's edge, never on the figure.**
The same complaint, the rest of its class: `.okt-bar` (reset, copy, PNG,
configure, expand; a diagram's source toggle) was absolute at the host's
top-right, 30px buttons from 8px down, over the corner where a chart
draws its title and the top of its plot. Measured on the kit's ten
English doc pages: 92 buttons over text at 1440 and 166 at 390. A row of
its own above every figure fixed that and left 38px of nothing at the top
of every card. Now, with a mouse, the bar is a small panel astride the
card's top border, half outside it, raised by hover or focus; it covers
the border and nothing drawn. Without hover it is a row under the figure,
always drawn, 44px buttons under `(pointer: coarse)`. Hidden in print.
Its buttons are icons with an `aria-label`, so it adds no text to find or
a copy.

The bar is the host's last child, but its icons are SVGs too, so a
lookup for the figure asks for `svg.okc-svg` or `svg:not(.okt-bar *)`
and never for a bare `svg`. Held by `browser/test_figure_controls_cover_no_text.py`:
every chart type in the schema's enum, the HTML bar charts, a chart grid
and eleven Mermaid types, each button's box against every text box the
figure draws, at 390 touch and 1440 desk, light and dark; plus no text in
the row, 44px targets, no shift on hover, and the buttons by keyboard.

**Add a regression test with every fix.** The user has explicitly
called out that bugs keep recurring because tests don't cover the
surface. For Python CLI behaviour use pytest under
`src/oku_tests/`. For doc-content regressions use
`src/oku_tests/test_content_regression.py` (walk the doc tree,
assert on shape). For runtime browser behaviour add Playwright tests
under `src/oku_tests/browser/` — wired and running in the default
suite against the real serve handler in headless chromium
(`test_invariants.py` pins the numeric UI invariants below; the
package auto-skips where chromium isn't installed, enable with
`uv run playwright install chromium`). Whatever the layer, the rule
is: a bug found by the user must have a test that fails before the
fix and passes after.


## UI invariants — numeric, enforced

Four rules that prevent the regression class the user has had to
correct repeatedly. Each is phrased as a binary numeric invariant so
a test can assert it. "Looks right" is not an acceptable
formulation — if you can't state the rule as a `boundingBox` /
computed-style assertion, the rule isn't found yet.

1. **Sidebar surface always spans the visible viewport.** If a sidebar
   exists, its background+border extends from `y=0` to `y=innerHeight`
   at every scroll position and on every page. Content inside may
   overflow with its own scrollbar, but the surface never ends
   mid-page. Numeric: `page-nav.boundingBox.height === innerHeight`
   (±1px). Set `height: 100vh` AND `height: 100dvh` — `max-height`
   alone lets content shrink the element.

2. **Hidden modes have a visible reveal.** Collapsed sidebars, closed
   drawers, hidden details — every hidden state keeps a clickable
   affordance visible. No invisible-toggle states. Numeric: the rail
   (collapsed sidebar) is ≥ 18px wide and click-targetable; the
   reveal control's `boundingBox` is non-zero and inside the
   viewport.

3. **Layout invariants are numeric, not eyeball.** Anything you would
   state as "X should look right" can be phrased as a numeric
   assertion: bounding-box position, dimension, or computed style.
   If you can't phrase it numerically, you haven't found the rule
   yet. Don't ship a "fix" backed only by a screenshot — the
   screenshot is evidence, not the rule.

4. **Browser-verify before claiming "fixed".** Pytest is necessary,
   not sufficient. UI changes get opened in a real browser via
   Playwright at desktop AND ~360px width; the relevant
   `boundingBox` figures land in the commit message body as the
   verification record. The record is the proof — no record means
   no verification.

**Print is looked at, sheet by sheet.** The print rules were written and
tested as text, and the first PDF anyone looked at had one letter of code
per line (docs/charts.md came to 447 pages, 88 after). Three traps, all in
chrome.css's `@media print`. A grid cell taken out with `display: none`
moves the next one into its column: the fold marker was the second of a
code line's three, so the code names its column. A repeated `<thead>`
paints its cells and not a button inside them, so the sort button is
`display: contents` there. And a transition starts when the media flips,
so the sheet is taken with the screen's colours: transitions are off in
print. Held by `browser/test_pdf.py`, which reads the text, its size in
points and the sheet it is on out of the PDF.

**mermaid and Prism are fetched once, not per page.** Both were loaded
from a CDN at runtime, so a built page with no network drew no diagrams
and highlighted no code. `oku vendor` fetches them into
`kit/vendor/` (gitignored, not in the wheel — it is a cache), `oku build`
does it automatically the first time, and the build copies one shared
`_oku/vendor/` beside the output. Every loader tries that copy and falls
back to the CDN, so a page that travels away from its vendor directory
still works with a network.

**mermaid is one release, named by its bytes.** `_MERMAID_VERSION` was
`"10"`, a range, and the fetch skipped any file that existed, so a copy
vendored once stayed for good: this checkout still served 10.9.8, whose
bundled KaTeX has GHSA-238p-pmpm-9mq7, after the pin said 12. The pin is
now a release plus its SRI digest (`_MERMAID_SRI`): other bytes are
refused, a vendored copy with another digest is deleted and refetched,
and chrome.js's CDN fallback names the same release with the digest as
`integrity`. Moving the pin means moving both, which
`test_vendor_pins.py` holds. The kit sets `securityLevel: 'strict'` and
`suppressErrorRendering: true` itself (`browser/test_mermaid_security.py`),
and `look: 'classic'` plus `layout: 'dagre'` for the graph types,
because 12.x defaults them to ELK and the shaded 'neo' look, which
ignore the kit's spacing and shade under its palette.

**A page asks for the grammars it uses, and only for those.** The
autoloader takes ONE base, so once Prism is served locally a component
that is not in the vendor directory cannot fall back to the CDN — it
404s and the block renders as plain text, with the reader's console the
only place that says so. Two halves, because there were two failures.

**The tree says which grammars it needs.** `_PRISM_LANGS` is a hand
list, so it holds the languages somebody thought of; an author writing
an `hcl` fence got a failed request and an unhighlighted block past a clean
`oku check`. `oku build` now collects the languages its pages actually
use — through `_code_langs`, the one scanner the check also reads, so
the warning and the fetch cannot disagree — and fetches the missing ones
into the shared cache before the check runs. `oku vendor` does the same
for the tree it is run in, when the cwd is one. The baseline itself is
resolved through the catalog on the way out: it named `php` and not
`markup-templating`, which php requires, so an offline page with a PHP
block loaded neither — a hand list cannot be dependency-complete and is
no longer asked to be.

**The kit stops asking for what it cannot serve.** `oku vendor` writes
`vendor/prism/carried.js` — the directory declaring its own contents,
loaded with a script tag because a standalone page is opened over
`file://` where fetch is refused before a request is made — and the
loader refuses any name outside it. That used to be declined for want
of an alias list, and the note said so; the list exists now. A refusal
loses nothing, because the request it replaces returns 404: measured on
this repo's own docs, 16 `text` fences at one failed request each,
plus one per grammar the baseline had not thought of. Two things keep it
honest — it applies only when the core was served locally, since from
the CDN every grammar is reachable, and it resolves aliases the way the
autoloader does (`rb` is ruby, `adoc` is asciidoc), because a rule
reading ids alone refuses every alias of a language it is carrying.

**`src/oku/prism_catalog.json` is what makes both decidable**, generated
from Prism's own components.json by `tools/prism_catalog.py` and
committed so `oku check` answers the same on a fresh clone with no
vendor directory and no network. It carries the three facts the
directory cannot: which names are grammars (`hcl` is, `text` is not, and
only the first is worth a warning), what an alias resolves to, and what
each grammar requires. `code-lang-missing` is the warning; it stands
down entirely where no Prism is vendored, because then every component
comes from the CDN and nothing is missing. Held by
`test_prism_catalog.py`, the `TestACodeFenceNamesAGrammarTheKitCarries`
section of `test_check.py`, and `browser/test_code_language_carried.py`
in both delivery modes.

Four spellings reach Prism and `_code_langs` reads all four: a fence's
info string, a `code` / `annotated-code` / `live-snippet` block's `lang`,
and an HTML island writing `class="language-x"` — that last one is
highlighted by the same page-level sweep, so it needs the same grammar.
It is judged on the text with fences and code spans blanked, which is
where every SAMPLE of that attribute lives; a page documenting islands
shows it inside a fence and the rule never sees that one.

**An unclosed code fence takes the rest of the page with it, and now
says so.** A fence opener has to start its line, so a ``` run named
mid-sentence is nothing — which is what makes the slip easy: wrap a
paragraph so the next line BEGINS with one and CommonMark opens a block
that runs to the end of the document. Every heading, paragraph and
figure after it is inside a code block and the ids they carried are gone
from the page. It happened while writing the vendor paragraph on
`docs/cli.md`: `## oku migrate` disappeared, the page built, `oku check`
was clean, and the only thing that fired was `translation-anchor-drift`
on the OTHER language, because the two files stopped agreeing about
which ids exist — on a monolingual page nothing would have said
anything. `_split_md_fences` records whether each fence closed (the
record was emitted either way before, so no reader of that function
could tell) and `fence-unclosed` is an error, for the reason
`island-unclosed` is one: the content after it is not mis-styled, it is
gone. Held by `TestAFenceThatNeverCloses` in `test_check.py`.

**They are deliberately NOT inlined.** mermaid is 5.8 MB against a 1.5 MB
standalone page, and a tree would carry one copy per page that draws
anything. Offline does not require a single file — it requires the bytes
to be reachable, which one shared directory achieves at 1/38th the cost
here. `test_vendor_offline.py` blocks every origin and asserts the
diagram draws, the code is coloured, and nothing reached a CDN; the last
one matters because the fallback would otherwise mask a broken local
copy. It also asserts the page did NOT grow, which is what catches
someone "fixing" offline support by inlining.

**The typefaces are vendored too, and they have no CDN behind them.**
`chrome.css` used to open with an `@import` of fonts.googleapis.com, so
every page of every built tree fetched two families from a third party
on load — measured on a standalone page opened over `file://`: three
requests, one to fonts.googleapis.com and two to fonts.gstatic.com. That
is the kit telling Google who is reading a document it was handed, which
is the exact thing the rebuild button refuses to do for its own build
stamp. `oku vendor` fetches eight variable woff2 (Atkinson Hyperlegible
Next in both styles, Bricolage Grotesque and JetBrains Mono, latin +
latin-ext) into `vendor/fonts/`, and the `@font-face` rules name
them relative to chrome.css — so serve and `dist/site` resolve them with
nothing injected, and `build_standalone` repoints them at its own
`_oku/vendor/` copy through `_retarget_font_urls`.

Three parts of that are decisions. **latin-ext is not optional**: `ş` and
`ğ` live there, so shipping only latin changes typeface in the middle of
a Turkish word. **No file, no rule** — when the fonts were never fetched
both builds DROP the `@font-face` blocks rather than shipping a URL to a
file they did not carry, because a failed request per page buys nothing
the font-family fallbacks do not already give. And **a missing face
counts as none at all** (`vendor_fonts_present` is all-or-nothing), since
half a set renders one alphabet in Inter and the other in the system
stack, which reads as a rendering bug. Held by
`test_fonts_are_local.py`, which loads both delivered trees with every
non-local origin refused, asserts the route actually fired, and asserts
Turkish letters resolve to a loaded face.

**`__okuVendorPath()` is a function; `window.__okuVendorBase` is a
string.** The names differ deliberately. A top-level
`function __okuVendorBase()` and the injected
`window.__okuVendorBase = "../_oku/vendor/"` share one global binding,
and whichever loads second wins — which presented as every dependency
failing to load, including the line numbers that had nothing to do with
the change.

**Seven sources decide what a block kind is, and they cannot see each
other.** `_FENCE_KINDS` (cli) and `FENCE_KINDS` (renderer.js) say what
lifts; `$defs` says what validates; the `case` dispatch says what draws;
`_KNOWN_BLOCK_KINDS` says what the lint accepts; `examples.json` says
what `oku spec` can answer for; and the `required` map at the foot of
renderer.js mirrors the schema's own `required` arrays. A kind in some
and not the others is never a crash — it is a fence that lifts into a
block nothing validates, or a linter rejecting a page the kit draws.
Both have shipped: `oku-chart-grid` (rejected by the lint, drawn by the
renderer) and `oku-tldr` (documented fence, validated by nothing).

`test_authority_agreement.py` holds them against each other, and
`test_block_contract.py` covers the required-field mirror. The rule:
**anything an author can write must validate, draw, and be printable by
`oku spec`.** Adding a primitive means adding it in all of them — the
tests name which one you missed.

A ninth source is the interactivity table in `docs/roadmap.md`, and it
had already rotted: 28 variants recorded against a kit shipping 53, so a
reader who took it for the catalog saw about half of one, with three
stale footnotes under it. A hand-maintained list beside a growing enum
never fails on its own. Only ROW COVERAGE is held by a test — the rows
must be the chart types the kit ships, and the two language files must
carry the same marks — because that is a set comparison and it is the
half that rots. The CELL values are a browser measurement and come from
`tools/chart_capabilities.py`, which is committed for exactly that
reason: a number nobody can reproduce is a number nobody should trust.
Two things about that script are load-bearing and were both learned by
getting them wrong. **One chart per page and one page LOAD per chart** —
measuring on a shared 53-chart page returns different answers on
different runs, because an earlier hover, pin or focus is still in
effect. And **a detector must match what the kit draws, not what one
helper happens to use**: reading only `.okc-generic-cursor` and
`.okc-cartesian-cursor`, two of the seven cursor classes that exist,
reported ridgeline, sparkline, gauge and the DIV bar charts as having no
cursor — the very charts the old footnote called the sweep-axis ones,
which is what made the error visible.

A tenth is `kit/schema/project-kit.schema.json`, which is the strangest
of them: it ships in the wheel, an editor autocompletes from the URL a
`kit.json` names in its first line, and until now **nothing in this tool
ever opened it**. It said `additionalProperties: false` over eleven
properties while `cli.py` read five more — `languages`,
`defaultLanguage`, `skip_dirs`, `skip_gitignored`, `rebuild_command` —
so the published contract refused three keys this repo's OWN
`docs/kit.json` sets, and the file naming the contract was invalid
against it.

The drift is only half of it. Every reader of a `kit.json` is a
`data.get("key")` with a default behind it, which is the right shape for
a file whose keys are all optional and the wrong shape for one nobody
validates: `personalisation` for `personalization` is not an error
anywhere — not in the CLI, not in the browser console, not under
`oku check --strict` — it is every reader placeholder in the tree
silently going unfilled. `oku check` reads the file now
(`kit-invalid`, warning, with the nearest key it does know), a malformed
one is an error rather than a silent revert to defaults (it came off
`find_unparseable_json`'s exclusion list, which exists so a stray
`package.json` cannot break a build and had taken the kit's own config
with it), and `oku spec kit` prints the keys — because raising a
complaint without somewhere to look up the answer is nagging. Both
directions are held by `test_kit_config.py`, and the forward one is
derived from the AST rather than listed: a hand-written list is exactly
what the schema was.

**The check resolves a registry reference the way the runtime does, or
it is checking a different page.** `resolveGlossary` walks
`kit.domains` — the list `kit.json` activates, empty when it activates
nothing — and searches the central file for each plus the project's own
entries merged over it. `oku check` used to index every file under
`kit/glossary/` and never open `kit.json`, which was wrong in both
directions at once: the documented way to add a project term
(`"glossary": {"web": {"OurInternalTerm": …}}`, the example
`docs/glossary.md` prints) was reported `unresolved-glossary` and failed
`--strict`, while a term from a domain the project never activated
passed and rendered as an unknown-entry card on hover. A project with
no `kit.json` at all resolves NOTHING at runtime, and the check said
every reference was fine. `_active_registry` cuts the slice the lookup
would see, and the message says which of three things happened — no
domains declared, the entry lives in a domain you did not activate
(named, so the author adds a domain rather than respelling a reference
that is spelled right), or it is nowhere. Held by the glossary section
of `test_check.py`; the runtime's own four documented rules — domain
order, `lang` then `lang_fallback` then any, local-over-central, the
same for ext-refs — are held in both delivery modes by
`browser/test_registry_resolution.py`, and the two modes are required to
agree.

The element form is the second half of the same rule. The link form
carries the id alone, so a QUALIFIED reference — `in="…"` to pin one
domain — is written as `<glossary-term term="…" in="…">` inside an HTML
island, which is what `docs/glossary.md` shows and the only way to write
it. The check read the link form and nothing else, so an island naming
a term that exists nowhere, or restricting the lookup to a domain the
project never activated, passed `--strict` and rendered as an
unknown-entry card in both delivery modes. `_lint_md_string` collects
the element form on island lines — on the MASKED line, so a tag inside a
code span is the tag being named, and never inside a raw-text body,
where it is a sample — and returns it beside the link-form lists, with
the line it was on. `in` is mirrored the way the runtime reads it:
`kit.glossary[in]` holds the central file if the domain is active plus
the project's local entries whatever `domains` says, so an `in` naming
a domain reachable by neither is reported as that, not as "not found".
And the severity + code lead each row of the table that drives the
loop, because `test_authority_agreement` reads emitted codes out of the
source — a code reached only through a loop variable is one the docs
table is then told nothing emits.

**`info-tip` is a fence now.** It was drawn by the renderer, documented
in the briefing as the canonical wrong-but-valid example, and reachable
from nowhere: no fence, no `$defs`, and the v1 shim turns legacy ones
into markdown. `docs/reference.md` demonstrated it with a `> [!TIP]`
admonition standing in for the real thing. It has a schema entry and a
fence, so the primitive the renderer implements is one an author can
actually write.

## Common pitfalls

- **`page.route("https://**", …)` matches NOTHING.** Measured: the
  callback fires 0 times and the CDN answers 200. `**/*` and
  `https://*/**` both work; filter inside the handler. This is why
  `test_vendor_offline.py` — the file CLAUDE.md cited as proof that a
  built page works with no network — passed for months against a live
  CDN, with its "nothing reached a CDN" assertion true only because the
  callback that records the reaching never ran. **A test that blocks,
  denies or intercepts must assert that it actually did**: count the
  interceptions and require the count, or the test degrades into a test
  of the happy path without anyone editing it.

- **`__okuRendered` is the end of the walk, and `__okuBusy()` is what
  the walk left running.** A Mermaid draw, Prism's page sweep and a
  KaTeX formula each finish behind a fetch, and the document holds still
  while it is in flight. A waiter polling for the page to stop changing
  reads that quiet spell as the end. CI compared a `dist/site` page
  whose diagram still read `Rendering…` with a standalone one where it
  was drawn (okt-host 1 vs 2, svg 4 vs 9), on a tree that passed
  locally. `__okuWork.track(promise)` counts such work, `page_quiet` waits
  for `__okuBusy() === 0` before its stability poll, and a new pass that
  draws after a fetch goes through `track`. A figure that
  `__okuFigures` holds back for the reader is not counted until it starts.
  Held by `browser/test_page_quiet_waits_for_late_work.py`, which holds
  each request and asserts the hold fired.

- **`dist/site` and `dist/standalone` are two recipes, and only one of
  them was covered.** `build_standalone` copied `kit/vendor/`, injected
  the manifest, the vendor base, the kit bundle and the string table;
  `build_site` copied none of it and `oku verify` never opened that tree
  at all. A deployed site therefore drew no diagrams and highlighted no
  code without internet, and its search index held titles only. `oku
  verify` walks BOTH trees now (site over a local HTTP server, because
  those pages fetch), and `test_delivery_parity.py` diffs the two —
  primitive tally, text length, controls, tree, TOC, rail — so a block
  that renders in one tree and not the other fails a test rather than
  being reported by a reader.

- **A standalone page runs chrome.js with `document.body` still null,
  because an inline script ignores `defer`.** The stub loads the kit as
  `<script src="_oku/chrome.js" defer>`, so under `oku serve` and in
  `dist/site` every top-level statement runs against a parsed document.
  `build_standalone` replaces that tag with the file's contents, and
  `defer` means nothing on an inline script — the same statements now run
  mid-`<head>`. Top-level code that touches the DOM must go through the
  `document.readyState === 'loading'` check the file uses everywhere
  else; one line that didn't (the drawer-pin restore) threw, and because
  the throw was top-level the rest of the kit never ran: no chrome
  cluster, no sidebar, not one control. It reached only readers who had
  pinned the drawer — file:// shares one localStorage across a whole
  tree, so after that every standalone page they opened was bare — and
  they could not undo it, since unpinning needs the button that was lost
  with the rest. Held by `test_standalone_stored_state.py`, which seeds
  every key the kit persists (the list is derived from the source, so a
  new key arrives as a failure) and requires the chrome to be built
  anyway.

- **A custom element is defined at the foot of chrome.js, never where
  its class is written.** Served, chrome.js is deferred and runs over a
  parsed body, so `customElements.define` upgrades every matching
  element on the spot and its `connectedCallback` runs MID-FILE — before
  the top-level `var`s further down are initialised. A page that writes
  its own HTML and uses the kit for the chrome alone met it: `page-chrome`
  wired a table and threw on `OKU_URL_SHAPED`, and a chart read its
  label width as undefined and cut both axis titles to an ellipsis.
  Standalone hid it, because the inlined kit runs before the body is
  parsed. `__okuDefine` queues and the last statement of the file
  defines, so an upgrade only ever sees a fully evaluated kit. Held by
  `test_element_definitions.py` (no direct define) and
  `browser/test_chrome_only_page.py`. The same page shape is why
  `oku verify` waits for `__okuRendered` only where `OkuRenderer` exists:
  such a page has no renderer to set it, and every one timed out
  unchecked.

- **An address with a fragment is the kit's to honour, not the
  browser's.** `dist/site` draws its text after a fetch, so a page whose
  text came after the browser stopped looking for the fragment stayed at
  the top; an in-place move has no fragment scroll at all, and handed
  over `#%C3%B6zet`, which is no element's id. `__okuLanding` puts the
  target 80px down on the first render, on an in-place move and on
  `hashchange`, and puts it back whenever the page changes height, until
  the reader moves. While it does, native scroll anchoring is OFF, which
  is what makes the rule simple: an offset the kit did not leave is the
  reader's, scrollbar included. With anchoring on, the browser moves the
  offset too, and telling the two apart took a rule about signs and
  screens that lost the target under load. A reload is not an arrival:
  the history entry carries the line (`okuTop`), the address only names
  its section. The line is written when scrolling stops, because Chromium
  reads the entry as the reload starts and `pagehide` is too late.
  The place asked for is also what the scroll-spy marks at the end of the
  page (`__okuReadingJump`), or it rewrote `#t2` to the last section on
  screen. Held by `browser/test_an_address_opens_at_its_place.py` and
  `browser/test_lazy_figures.py`.

- **Never read an element that may hold a formula with `textContent`.**
  KaTeX leaves MathML, the TeX and a visual copy side by side, so a
  copied cell said `speed y4y_4y4`. `__okuText` reads a formula once, as
  its TeX, which stays on the element as `data-oku-tex`; the attribute is
  also what lets a CLONE of a drawn formula (the sticky header's ghost, a
  rail thumbnail) know it is drawn. Held by the last two cases of
  `browser/test_math_renders.py`.

- **The runtime asks only for the central registry files the kit
  ships.** `OKU_CENTRAL_REGISTRIES` in the kit loader lists them by
  kind, held against `kit/glossary/` and `kit/extrefs/` by
  `browser/test_registry_requests.py`. A domain a project defines only
  in its own `kit.json`, or a central domain with a glossary file and no
  ext-refs file, was a 404 on every served page load and a failed
  `oku verify`. Adding a central domain file means adding it there.

- **Stale chrome.js in the browser.** The CDN-loaded Prism autoloader
  fires `complete` twice per block (once before the language module
  arrives, once after). The line-wrap / fold pass guards against the
  second pass via `code.querySelector('.okt-code-line')` — DO NOT
  guard with a one-shot `data-` attribute; the second Prism pass
  wipes the spans, and a one-shot guard then refuses to re-apply.

- **Prism rewrites a block from its own text, so nothing that is not
  code may be inside `pre code` when it runs.** `highlightElement`
  reads `element.textContent` and writes `element.innerHTML`. Any
  decoration living inside the code element is read back as program
  text on the next pass: `<oku-annotated-code>` puts its marker chips
  and hover tooltips there, and a second pass highlighted the
  commentary as source and wiped the chips — reported from another
  project as a page inflated by 25,000px, reproduced here at 3366px
  for a three-line program.

  Two rules, and they are separate because they fix different halves:

  1. **A caller that decorates the result uses
     `__prismLoader.highlightOnce(root, lang)`, never `highlightAll`.**
     highlightAll hands the block to the autoloader, whose promise
     resolves when the highlight was *requested* — inside the window
     before the grammar lands and the block is read again. highlightOnce
     loads the grammar first, so one pass runs and there is no second
     read to lose the race to.
  2. **A block that has finished decorating sets `_okuMarkersBuilt`,
     and the `before-sanity-check` hook in `__prismLoader` blanks
     `env.code` for it.** More than one driver highlights a given block
     — the element does its own, the page-level sweep runs on
     `oku:rendered` — and neither sees the other's timing, so the guard
     cannot live at a call site. Blanking `env.code` makes Prism fire
     `complete` and return without touching innerHTML, which is the
     same suppression the autoloader itself uses.

  Every annotated block in this repo's docs is **javascript**, whose
  grammar the loader preloads, so it takes one pass and the defect was
  invisible here for as long as it existed. `test_annotated_code_
  highlighting.py` uses python deliberately.

  The related trap: a `(1)` marker in live code is split by Prism into
  `(`, `1` and `)` in three token elements, so a per-text-node regex
  matched nothing and silently left `(1)` in the program. `injectMarkers`
  matches the flattened text and splices with a Range — the same shape
  `markNeedleInScope` already used next to it.

- **A Prism grammar asks for a language out of the DOCUMENT's content,
  not out of what the author tagged.** Two 404s per page came from that,
  and neither name is written anywhere in the source. Prism's markdown
  grammar reads a fence's info string inside a markdown SAMPLE and calls
  `autoloader.loadLanguages()` itself, from a `wrap` hook — so a page
  documenting this kit fetched `prism-oku-chart.min.js`, which can never
  exist. And Prism's JavaScript grammar gives a regex literal's source
  the alias `language-regex`, so any page with a regex in a JS block
  asked for a component the kit had not vendored. The page renders and
  most code still highlights, so the only thing that says anything is
  wrong is the reader's console.

  The two get opposite fixes, and the asymmetry is the rule: a name the
  kit CAN serve is served (`regex` is in `_PRISM_LANGS` now), and only a
  name that never could is refused. The refusal wraps
  `autoloader.loadLanguages`, because that is the property the markdown
  grammar calls — neither the autoloader's `complete` hook nor the kit's
  nested-language pass is on that path, and both were written and thrown
  away before a `createElement` stack trace said so. It refuses the
  `oku-` prefix only: that prefix can never be a Prism language, so
  refusing it cannot lose highlighting, where an allow-list would
  silently stop highlighting every alias nobody remembered to add. Held
  by `browser/test_prism_asks_only_for_what_it_has.py`.

  How that measurement went wrong first is worth as much as the fix.
  Three "still 404" readings came from opening
  `docs/dist/standalone/reference.html` while running `oku build` from
  the REPO ROOT, which writes `./dist/` — so the artifact under the
  microscope predated every fix being tested against it. That is the
  defect the build-provenance footer exists for, arriving from the other
  side. Build in the directory you are about to read from.

- **The line splitter rebuilds a block, so it has to rebuild the whole
  tree.** Prism highlights a nested language by itself: its markdown
  grammar puts `token code-block language-bash` inside the single
  `token code` that spans a fenced block, and its markup grammar hands a
  `<script>` / `<style>` body to JavaScript and CSS. The kit's per-line
  pass then threw it away — an element straddling a newline was cloned
  per line with `clone.textContent = seg`, which drops every descendant,
  under a comment calling nested tokens across newlines "very rare". A
  fenced block inside a markdown sample is exactly that, and this repo's
  docs are made of them, so nested highlighting read as a missing
  feature and was a deletion. `emit` recurses now and `newline()` closes
  and reopens the open stack per line. An element whose content ENDS on
  a break prunes at its own close the clone it reopened and never used:
  the per-break pruning only reaches a clone a LATER break arrives at,
  and Prism's `<script>` body span starts and ends with a newline every
  time. Held by `browser/test_nested_code_highlighting.py`.

- **One element with several writers needs a single-owner rule, and the
  hide is where it bites.** A chart has ONE `.okc-tooltip` and three
  things write it: the Cartesian `.okc-dot` path's `showTip`, the
  per-mark anchors' `showRich`, and the vertical cursor's
  `_showCursorTip`. Each hide cleared it unconditionally, so the last
  writer to hide won regardless of who had shown. The cursor's guard
  calls `_hideCursorTip()` on every mousemove landing outside its plot
  band — and a data mark can sit outside the band its own chart
  declares, which is not an edge case: beeswarm's leftmost dot is at
  viewBox x=22 against a band starting at `pad.left`, and bump's top dot
  at y=34 against a band top of 36. Hovering those marks built the right
  tooltip and deleted it in the same gesture. Whoever showed it owns it;
  only the owner may hide it. **All the writers must claim, not the two
  that showed up in the bug** — a rule covering two of three is the same
  defect with a smaller blast radius. The symptom gives nothing away:
  the content is correct, the anchor's events all fire, and the only
  thing missing is a class. Held by
  `browser/test_hover_shows_a_reading.py`.

- **A tooltip that prints an offer has to be able to keep it.** Every
  tooltip in the kit renders `click to pin`, and three writers render
  it: `rich()` for the per-mark anchors, `_showCursorTip` for the SVG
  cursors, and `showCrossing` for the DIV bar charts. Only two bound a
  click. The cursor has no anchor to take one — it places the tooltip at
  a coordinate rather than against an element — so the HOST takes the
  click and the frozen cursor line stands in for the `.okc-pinned`
  marker a mark would carry. One flag covers all five call sites,
  because `_tipPinned` is what every cursor already tests before it
  redraws.

  Two things only surfaced once the click worked, and both are the same
  shape: **a path written before pinning existed does not know to leave
  a pin alone.** The dot path's `hideTip` hid whatever was on screen, so
  leaving the dot took a pinned cursor reading with it. And a mouse
  click FOCUSES a dot, whose `focus` handler replaced the cursor readout
  the reader was about to pin with that one point's coordinates —
  `:focus-visible`, not `focus`, which is the same rule the filepath
  chip's card controller already follows, and Tab still shows a dot its
  reading.

  **Where the gesture is already spoken for, do not print the offer.** A
  network node is dragged and `_wireNetworkDrag` calls
  `svg.setPointerCapture` on pointerdown, so the node never sees a
  mousedown, a mouseup or a click — `elementFromPoint` names its own
  `<circle>` and the click arrives at `svg.okc-svg`. Its payload carries
  `pinnable: false` and `showRich` omits the hint. Bolting a click onto
  a drag would be the wrong repair. Held by
  `browser/test_hover_shows_a_reading.py`, one case per WRITER — the
  53-chart version of that test was flaky, because it hovers whichever
  mark it can reach on a crowded page.

- **A silent `catch` around a hand-off hides a throw that happens every
  time.** Reader personalization — `kit.json` declares keys, the menu
  grows a Placeholders row, `{{key}}` is swapped at read time — had
  never run in any delivery mode, and three defects were stacked so each
  hid the next. `init` read `if (!btn) buildButton();` against a `btn`
  that was never declared, a leftover from when the control was a corner
  button rather than a row it registers, so it threw on its first
  statement. The served modes DID call it, inside
  `catch (e) { /* ignore */ }` — a swallow over a guaranteed throw, and
  the reason nobody noticed for the life of the feature. And the
  standalone branch of the kit loader never called `init` at all: it
  hydrated the keys from the inlined bundle, marked the kit loaded and
  notified its waiters, so fixing the first two would still have left
  the mode readers are handed a file of doing nothing.

  Three rules out of it. **A `catch` around a subsystem's start-up says
  what failed** — the console line is the only thing standing between a
  dead feature and a bug report years later. **Every branch of a loader
  leaves through one exit**, because the branch that forgets is always
  the one nobody serves; `load()` has a single `settle()` now.
  And **documenting a feature is a test of it**: this was found by
  writing the reference-page section for it and building a page that
  used it. Held by `browser/test_reader_placeholders.py`, which covers
  both trees on purpose.

- **The string table is applied by a walk, and the walk is scoped by
  class prefix — so a string can be translated in the table and English
  on the page.** `localize()` visits `.okt-*` / `.okc-*` / `.okd-*`
  hosts, the chrome elements by tag, and `[data-oku-t]`, and rewrites
  exact-match text and three attributes underneath them. Anything built
  outside those is never visited. Two things were: `<oku-snippet>`, the
  one element in the kit still carrying a prefix of its own (`hds-`,
  from before the rename), whose every control read English on a
  Turkish page that had fetched the table; and the `example` block's
  column labels, plain `example-col-label` divs, which put `Code` /
  `Output` on a Turkish reference page 84 times. `test_i18n_coverage.py`
  was green throughout — it holds the TABLE, and every one of those
  words was in it. Two fixes, one each: the snippet's classes are
  `okt-snippet-*` now, and the renderer marks the two labels
  `data-oku-t`, which is the mechanism it already used for `Footnotes`
  and `Last updated {0}`. Held at the DOM by
  `test_i18n_runtime.py::test_no_table_key_survives_in_english_on_a_turkish_page`,
  a sweep over this repo's own Turkish pages: every table key whose
  translation differs from itself must be absent from text and
  attributes outside code and verbatim regions. The docs rather than a
  fixture, because they use every primitive; a fixture covers the ones
  somebody remembered. `browser/test_live_snippet.py` holds the
  playground's own four documented claims beside it, in both modes.

- **A builder that runs more than once owns the listeners it adds.**
  `buildTOC` runs on every `oku:rendered` and `buildRail` on every
  resize, render, text-scale step and body resize, and both added their
  listeners to things that outlive the build — `window`, the rail, the
  mark host — so every rebuild stacked another copy. Nothing visible gave
  it away, because the stale handlers held detached headings and marks
  and mostly did nothing: the cost was a scroll-spy per page visited and
  the swell run once per build on every pointer move. Each build now
  aborts the previous one's `AbortController` before adding its own.
  Held by `test_page_rail.py` and `test_sidebar_lists.py`, which count
  live listeners rather than guess at a symptom.

- **The lightbox nests: one overlay per open.** `open()` over an open
  lightbox drained the one holder and overwrote its options, so a table
  expanded inside a viewed file took the viewer's frame with it and the
  viewer's `onClose` never ran — the viewer still thought it was open,
  and the next file link drew into a frame no longer on the page. A
  second open is a second overlay on top, Escape and the close button
  take down only the front one, and the covered frame is never moved, so
  it keeps its scroll and its live elements. Code that needs ITS overlay
  asks `closest('.okt-lightbox')`, never `querySelector`. Held by
  `test_file_viewer.py::test_a_table_expanded_inside_a_viewed_file_closes_back_into_it`.
  What the kit draws for a reader inside an overlay is drawn in the
  overlay's layer, at its own size. A hover card is mounted on `<body>`
  at 300 and opened under the viewer and every expanded table (1000)
  until it took one above its trigger's highest layer; an expanded
  table's controls row kept the page's `z-index: 3` and painted over
  the close button in its corner; a chart's reading inside the pan/zoom
  stage was drawn at the stage's scale, a quarter to twelve times its
  size, until `__okuSetFixedPos` undid the transform's part with the
  element's own `zoom`. Held by `browser/test_overlay_layers.py`.

- **A client measurement is written in the frame it lands in.**
  `getBoundingClientRect()` and `clientX` are client pixels; a length
  written into `style` or `scrollTop` is read in its element's frame,
  which the text scale zooms (the reading column, the viewer's body,
  the sidebar) and a transform re-roots (a fixed tooltip inside an
  expanded figure's pan/zoom stage is placed against the stage).
  `__okuZoomOf(el)` is the divisor. `__okuSetFixedPos` takes a viewport
  coordinate into a fixed element's real containing block, which
  `__okuFixedContainer` finds from the ancestors' style — a list held
  property by property against where the browser actually puts a fixed
  child, because `zoom` and `container-type` are the two a reader
  guesses wrong. Six sites wrote client pixels straight in: at 1.25 a
  bar chart's cursor sat 127px off the pointer, a 40px drag grew a
  column by 107px, a `#f/file:200` reference opened a screen away, and
  both sidebar lists scrolled their current entry out of view. At a
  text scale of 1 every one was right, which is why nothing failed.
  Held by `browser/test_lengths_in_their_frame.py`, every case at 1
  and 1.25.

- **CSS rules silently dropped by Chrome.** A multi-line comment
  inside a rule body, containing certain Unicode punctuation, has
  been observed to make Chrome's parser drop the trailing
  declaration. If a rule that should win according to specificity
  ISN'T winning, move the comment outside the braces.

- **page-toc adoption is async.** `PageNav.connectedCallback` queues
  a microtask to adopt the sibling `page-toc`. If you query the
  sidebar shape during init you'll see them as separate elements
  until the microtask runs.

- **`connectedCallback` fires on every reparent.** "Expand to
  fullscreen" moves the LIVE host into the lightbox and back on
  close. Every custom element that consumes its own source
  (`<script type="text/x-mermaid">`, `text/x-code`, `text/plain`)
  and then overwrites `innerHTML` MUST carry the
  `if (this._initialized) return;` guard, or the second pass reads
  an empty source and blanks the block. Chart, diagram, snippet and
  annotated-code all have it; a new element of that shape needs it
  too. `test_reparent_safety.py` pins it.

- **Inline styles beat the lightbox stylesheet.** The diagram render
  pass pins the authored width as an inline `max-width`, so the
  `max-width: none` rule for `.okt-lightbox-*` loses. Anything that
  should change inside the lightbox and was set inline must be
  stashed and restored by the expand handler, not fought in CSS.

- **There is exactly one way to write a TL;DR: `> [!TLDR]`.** A
  ```oku-tldr fence used to lift into a typed block that no `$defs`
  entry validated and no renderer case drew — so the documented fence
  could not work, and nothing failed because nothing in this repo used
  it. The fence is gone; `_MARKDOWN_FORM_OF` names the survivor, so an
  author who reaches for it is told what to write instead of reading a
  list that lacks what they typed.

## Browser verification flow

1. `oku build` (validates schema + emits artifacts).
2. `oku serve --no-watch --no-search`.
3. Open the changed surface in a browser.
4. Force a hard reload (`Cmd+Shift+R` / `Ctrl+Shift+R`) — soft reloads
   keep the prior chrome.js in memory.
5. Walk the user-facing path (filter, group-by, chip toggle, fold,
   collapse, etc.) and verify; not just look at the screenshot.
6. Encode the verification as a content-regression test (or a future
   Playwright test).

## What NOT to do

- Don't introduce a `docs/<thing>-demo.{html,json}` page. Fold demos
  into `docs/reference.md`.
- Don't reintroduce the dual-pane sidebar / right-side TOC / mid-edge
  collapse tab. They were explicitly removed.
- Don't add English words to count badges or stats text. Numbers only.
- Don't say "since round N" / "fixed in round N" in docs.
- Don't claim a fix is done after only running pytest. The Python
  test surface doesn't cover the browser behaviour where most bugs
  hide.
- Don't add an `!important` to win a cascade fight before checking
  whether a sibling rule is dropping a declaration silently (see
  pitfalls above).
