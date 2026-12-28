# Layout and install, in full

Moved whole from `CLAUDE.md`.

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

## Names

The project is **oku** (Turkish imperative "read!"). Every layer
reads `oku`: the Python package (src/oku/), the CSS prefixes
(okt- / okc- / okd-), the JS globals (__oku*), the custom-event
names (oku:*), the data-attrs (data-oku-*), and the custom-element
tag names (oku-chart, oku-snippet, oku-diagram, oku-annotated-code,
oku-cite).

The repository was once called `html-doc`; the GitHub repo, the
local clone and every URL now say `oku`. Nothing should mention the
old name except this sentence.

## Where the test of a fix goes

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
