---
name: oku
description: "Standalone visual-first HTML artifact for long replies: reviews, study guides, briefs, design docs. Use for 5+ points, ~1500+ words, a \"visually rich\" ask, or a document read beside another file. One markdown file; the kit renders the rest."
---

# oku

Use it for 5+ distinct points, ~1500+ words of depth, several categories
in one reply, a reply read beside a long document, content that needs
diagrams, code or comparison tables, or an ask for something "visually
rich" / "easy to read" / "to study" / an HTML. Skip it for a one-off
question, a small code change or a quick clarification: HTML is overkill.

## The loop

1. Write ONE file, `<slug>.md`, beside the artifact it answers (the
   docs root holds `kit.json` if there is one). Nothing else to create:
   no HTML, no CSS, no JSON page, no `oku init`.
2. Look up every payload before writing it: `oku spec` lists every name;
   `oku spec <name>` prints a ready-to-paste fence. Several at once:
   `for n in bar line table; do oku spec $n; done`. Never guess a shape
   and never read the schema.
3. `oku done <slug>.md` checks, builds and browser-verifies the page.
   It prints each problem with its fix (for a payload, the example to
   copy). Fix, run it again, until its last line is `→ deliver <path>`.
   Never call a page done before that line. That is the whole
   verification: no screenshots, no browser scripts, no reading the
   kit's source to confirm a feature this page lists.
4. Report it in 1-3 sentences with the top takeaways: a link he can open
   on the phone where the page has one (`~/.claude/rules/phone-first.md`),
   and the absolute path, no `file://`, as secondary text. A page he will
   read on the phone also passes `oku verify --webkit`. Exit 2 means no
   browser to verify with: say the page is unverified, and that
   `./ctl deploy` in the oku repository fixes it.

## Page format

````markdown
---
title: Storage engines
summary: One line for the nav, search and the cover.
---

> [!TLDR]
> The one sentence a reader keeps.
>
> - point one
> - point two

## Section title {#optional-id}

Lead paragraph, full GFM. The title is the front matter's — no `# H1`.

```oku-chart
{"type":"bar","rows":[{"label":"a","value":60},{"label":"b","value":80}]}
```

```mermaid
flowchart LR
  A --> B
```
*An italic line right after a figure's fence or an image is its caption.* {#flow}
````

- `##` opens a section (TOC, rail); `###` inside it; never deeper than H4.
- A typed fence holds ONE JSON object. Charts and tables colour
  themselves: leave `color` out unless it states a status (over budget,
  at risk), never to tell categories apart.
- A data table is a plain GFM table: filter, sort, group-by on any
  column and card / list views come free, nothing to configure. The kit
  aligns numbers and marks known levels, states and yes/no: do neither
  by hand, and keep one unit per column. Long
  rows live in a .csv / .tsv / .json beside the page:
  `{"src":"data/x.csv"}` in `oku-table` or `oku-chart` (`oku spec data`).
  `oku-table` inline only for chip-filter columns or titled row groups.
- A figure with a `caption` or an `id` is numbered; `[](#id)` writes
  "Figure 2" / "Table 1" and stays right when figures move.
- Formulas: a ```` ```math ```` fence for display, `$…$` inline;
  ```` ```math {#eq-x} ```` numbers it and `[](#eq-x)` writes "(N)".
- Sources: `[@id]` cites as "[N]"; one `oku-references` fence lists
  them (`oku spec references`).
- Admonitions: `> [!NOTE]`, `TIP`, `IMPORTANT`, `WARNING`, `CAUTION`,
  `TLDR` — text, not visuals.
- A file the page talks about is a chip: `[cli.py](#f/src/cli.py:120)`,
  wherever you would have put a path in a code span (tables too).
  Glossary and sources: `[term](#g/id)`, `[label](#x/id)`.
- Only `title` and `summary` in front matter; `oku spec front-matter`
  lists the rest. Reading time, dates and the accent are derived. A
  report adds up to five `facts: Status=Solved; Owner=Depot`.

## Visual first — the judgement no check makes

The reason to ship HTML instead of markdown is figures the eye parses
geometrically. Every section should be answerable from one visual;
prose is its caption. Decide **catalog or teaching** before the first
section and say which in the opening: a guide in catalog order is
complete and unusable. Lead with the conclusion, then its reasoning.

- **Reach for first:** charts with a real axis, small multiples
  (`oku-chart-grid`), mermaid flow / sequence / state / ER, annotated
  code, before-and-after on one scale.
- **Lower ceiling:** tables, step flows, compare grids — scannable, but
  every cell is read. Right for N things × M attributes.
- **Almost never a visual:** KPI tiles, pills, coloured callouts, icon
  rows, a diagram whose boxes are your section titles.

Numbers that share a unit → a chart, not tiles. A process → a diagram,
not paragraphs in boxes. Then two tests: **cover the prose** — does the
figure still carry the point? **Vary the shapes** — nine tables are no
richer than nine paragraphs. On a scatter, label only the few points the
text names; the table carries every value, and 40 labels drift off their
dots and are unreadable on a phone.

**Let the figure say why.** Each of these is a field or a line, not a
figure of its own; reach for one when its case is there:

- A chart: `annotate` for what happened (an event, a target, a period),
  `highlight` for the one the text is about, `source` for where the
  numbers come from. Dates go into `x` as ISO dates; `y_scale` when the
  values span more than two powers of ten; `forecast_from` where
  measurement ends and estimate begins (`oku spec chart-fields`).
- A table: `"show":"bar"` on a header when the size matters,
  `"show":"line"` with a list of numbers per cell when the course does.
- A diagram of more than about six boxes whose order matters:
  `oku-diagram` with `steps`, a `path` and one sentence each.
- One place in two states: `![Before | …](a.png)` and
  `![After | …](b.png)` on consecutive lines open a slider. Other images
  on consecutive lines stand side by side.
- Code: `title="src/app.py" {3-5}` in the info string when the text names
  a file or lines; a change is `diff lang=python`; a note on one line is
  `oku-annotated-code` with `"notes":"under"`.

| Fence | Carries |
|---|---|
| `oku-chart` | magnitude, change, distribution, part-to-whole, correlation (`bar`, `line`, `scatter`… `oku spec` lists all) |
| `oku-chart-grid` | one chart shape repeated across groups, on one shared scale (`"scales":"separate"` when units differ) |
| GFM table / `oku-table` | N × M; see the table rule above |
| `oku-compare-grid` | options weighed side by side; `verdict` marks the pick |
| `oku-step-flow` / `oku-timeline` | ordered stages / what happened when, with status |
| `mermaid` / `oku-diagram` | topology, sequence, state, containment |
| `oku-annotated-code` / `oku-live-snippet` | code with its reasons / code the reader runs |
| `oku-example` / `oku-copy` | input beside output / text to paste elsewhere, with a diff |
| `oku-info-tip` | detail for the curious few, folded |
| `oku-kpi-grid` / `oku-insight` | two to four headline numbers / one sentence that must not be skipped |

## What you never write

- Chrome, a stylesheet, a `:root` block or a per-page accent. Theme,
  TOC, search, rail, code line numbers, lightbox, print and the back
  button are the kit's; no "back to index" link at the top.
- An HTML island (a block tag at column 0) when a primitive fits. When
  none does, read `references/islands.md` first: an island's own colours
  come from kit variables, never hex.
- A section of three paragraphs with nothing for the eye; `oku done`
  names it.

## Tone

Detailed, plain, complete sentences. Give background and solution.
"Points toward", not "decided": the reader decides. Say what is
uncertain or single-source and list the open questions. List rejected
alternatives instead of justifying the chosen one. Answer the likely
follow-up questions in an FAQ.

## Also there when a page needs it

- `oku pdf <page>.md` prints the page to a PDF.
- `oku build --changes-since <rev>` marks the blocks changed since a git
  revision, for a reader reviewing an update.

## Files beside this one

Open one only when its line applies.

- `references/checks.md` — `oku done` or `oku check` says something you
  cannot act on; a figure looks missing; you found an oku defect; the
  page's subject is a history; the document is long.
- `references/figures.md` — a figure feels weak, two shapes compete,
  the sections start to look alike, or you need a primitive's details.
- `references/authoring.md` — where the file goes and whether to commit
  it, previewing a tree (`oku init`, `oku serve`), file-link line
  ranges, what the kit draws by itself, scoping an unclear request.
- `references/islands.md` — before writing any HTML island or
  hand-drawn SVG.
