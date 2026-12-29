# Judging a figure

> [!TLDR]
> Read this when a figure feels weak, when two shapes compete, when the
> sections start to look alike, or when you need what a primitive is for.
> `SKILL.md` keeps the short tiers and the fence table.

## Why the page is HTML at all

Markdown rendered as colored HTML is **not** visual communication. A
reader who needs to read a paragraph to absorb your point hasn't been
helped by adding a green pill at the end of it. The whole reason to
ship an HTML artifact instead of a markdown reply is that the medium
supports **diagrams that the eye parses geometrically** — size,
position, direction, color regions, sequence — and absorbs in
fractions of the time it takes to read prose.

**Default position:** every section header should be answerable by
glancing at one visual. Prose is the caption underneath, not the
delivery mechanism.

## What a good figure does

Three properties separate a figure that does the work from one that
merely occupies the space. Aim for all three; accept two.

1. **It shows the whole at a glance.** The reader sees the shape of
   the answer before reading a single label — which bar is tallest,
   where the line turns, which box everything flows into. A figure
   that has to be read left-to-right like a sentence has not bought
   anything over the sentence.
2. **It packs information into a small space, meaningfully.** Density
   is only a virtue when every mark is carrying a value: position,
   length, angle, colour scale, containment. Twelve numbers in one
   sparkline beats twelve tiles. Twelve *labels* in one diagram is
   just a list drawn sideways.
3. **It tells the story without stopping the reader.** No legend to
   decode before the point lands, no mental arithmetic, no "compare
   the third row against the seventh". If the reader has to *work* the
   figure out, the figure is the work, not the answer.

## The tiers, with their reasons

| Tier | Shapes | Why |
|---|---|---|
| **Reach for first** | charts with a real axis, small multiples, mermaid flow / state / sequence / ER, annotated code, before-and-after pairs on one scale | Position and length encode magnitude; arrows encode direction; containment encodes scope. Measurable with a ruler. |
| **Legitimate, lower ceiling** | tables with a filter, step flows, compare grids | Structure the reader can *scan*, but every cell still has to be read. Worth it when the content genuinely is N things × M attributes. |
| **Almost never a visual** | KPI tiles, status pills, coloured callouts, icon rows, "key concepts" cards, a flowchart whose boxes are the section headings | Nothing is encoded. Colour is decoration, adjacency is not comparison, and the box restates prose already on the page. |

**The rule that follows:** when a section's content is numeric, it gets
a chart, not tiles. When it is a process, it gets a diagram, not a
step-flow of paragraph summaries. Drop to the lower tiers only when the
content really has no encodable dimension — and then say so in one
sentence rather than dressing the prose.

**The covering test:** put your hand over a section's prose. Can you
still get the point from the diagram alone? If not, the diagram is
either missing or too small to carry the point. Add it; don't paste
more text.

## The primitives in full

Pick by what the content *is*, not by what looks good — and within that,
by what the primitive **encodes**.

| Fence | The relationship it carries | Reach for it when |
|---|---|---|
| `oku-chart` | magnitude, distribution, change over time, part-to-whole, correlation | Any set of numbers that share a unit. ~50 types; `bar` and `plot` cover most cases. |
| `oku-chart-grid` | the same shape repeated across N groups | Small multiples — one chart per region, per engine, per week. The panels share one scale; `"scales":"separate"` when their units differ. |
| `oku-table` | a matrix — N things × M attributes | More than three parallel things with the same fields. Every table, a GFM one included, gains filter, sort, group-by and card/board views. |
| `oku-compare-grid` | two or more options weighed side by side | A decision with alternatives. `verdict` marks the winner; `accent` colours the card. `preview: true` turns a grid of in-page links into a picker — each card shows a silhouette of the figure it points at, cloned from the render so it cannot drift. |
| `oku-step-flow` | ordered stages, or unordered parallel options | A pipeline, a procedure, a migration. `ordered: false` for a 2-up grid of links with no implied sequence. |
| `oku-timeline` | what happened when, with a status per entry | A record rather than a procedure: an entry can be a claim that was later dropped. |
| `oku-kpi-grid` | headline numbers, no shared axis | Two to four figures that open a section — and know that this is a tier-three shape: nothing is encoded, adjacency is not comparison. Values that share a unit belong in a chart. |
| `mermaid` | topology, sequence, state, containment, timing | Any diagram. Mermaid computes positions and avoids label collision; prefer it over hand-drawn SVG. |
| `oku-info-tip` | detail the curious 5% want and the rest do not | A `<details>` disclosure. Keeps a long aside off the main line. |
| `oku-diagram` | the same, with steps or a caption | When the reader should follow it step by step (`steps`). For a caption alone, a plain `mermaid` fence with an italic line under it does. |
| `oku-annotated-code` | a line of code and the reason for it | Walking through an implementation. Numbered markers in the source pair with a side panel. |
| `oku-example` | input beside its rendered output | Documenting a format. This is how `docs/reference.md` shows every primitive. |
| `oku-copy` | text the reader will paste elsewhere, and what it replaces | Pointed edits to a document someone else owns. Three clipboard formats off one source — markdown verbatim, plain, rich — and `before` adds a word-level diff so the edit is visible rather than inferred. |
| `oku-live-snippet` | code the reader can edit and re-run | Teaching a syntax where trying it beats reading about it. |
| `oku-insight` | one sentence that must not be skipped | Sparingly. It is text-shaped, and three of them in a row is a bullet list. |
| `> [!TLDR]` | the page in one line plus three points | The opener. A blockquote alert, not a fence — there is no `oku-tldr`. |

Admonitions (`NOTE`, `TIP`, `IMPORTANT`, `WARNING`, `CAUTION`, `TLDR`)
are GFM blockquotes. **They are not visuals.** A coloured box around a
paragraph is decorated text — `oku check`'s density rule does not count
one, and neither should you.

**Numbers on figures.** A diagram, chart, chart grid, image or svg with
a `caption` or an `id` is "Figure N"; a table with either is "Table N",
each counted in document order. A link with no words, `[](#id)`, writes
the number (or a section's title), so a reference stays right when a
figure is inserted above it. In a payload the figure takes `"id"` and
`"caption"`; an italic line right under a mermaid, chart, chart-grid,
table or diagram fence, or under an image, is the caption and takes the
id: `*The pipeline.* {#flow}`.

**Numbers on equations.** A display formula is numbered only when it has
an id, written in the info string: ```` ```math {#eq-energy} ````. It
gets "(N)" at the column's right, on its own count, and `[](#eq-energy)`
writes "(N)". Give an id to the formulas the text refers to, and to no
others.

## How figures fail

**The repetition test:** are you producing the same shape (table,
KPI grid, callout) for every section? Vary the visual vocabulary so
each section gives the eye fresh information. A document that's "just
tables" is not visually richer than one that's "just paragraphs".

**The pretty-prose trap:** colored callouts, status pills, and KPI
tiles dressed around paragraphs are the most common failure mode.
They feel visual to the writer (because adding them was an extra
step) and read as decorated text to the reader. Test by removing
the prose around them — is the surviving thing self-explanatory? If
not, you've decorated text, not built a visual.

**Visual anti-patterns** (the ones that turn an HTML artifact into
disguised markdown):

- Don't conflate "added a pill" with "added a visual". A pill is a
  colored word. A visual is a thing the eye parses geometrically —
  size, position, direction, color regions, sequence.
- Don't write a paragraph then drop a status pill at the end. The
  pill should *replace* the sentence, not adorn it.
- Don't ship a "diagram" that's just the bullet list it replaced with
  boxes around it — it isn't pulling its weight. Cut it or replace with
  a real chart.
- Don't dump deep-dive content inline. An `oku-info-tip` keeps the
  structure visible to a skim-reader and the depth available on click.
- Don't ship a section with three or more paragraphs of prose without
  at least one visual. Either find the figure, or rewrite as a table,
  card grid, or comparison block. `oku check` names the section.
- Don't reuse a colour for two distinct concepts.
- Don't auto-play, auto-scroll, or hijack the reader's pace (`autoplay`
  is a check).
- Don't include images or fonts that need network unless the page
  degrades cleanly without them. A file beside the page is fine — the
  build carries it, and a standalone page inlines it — but a rendered
  figure beats a picture of one at every width and in both themes.
- Don't label every point of a crowded scatter: the kit's placement
  moves labels off their dots, and at 360px they cannot be read. Label
  the few the text names.

**Two of these are decidable, so `oku check` enforces them:**
`figure-restates-headings` fires when a diagram's boxes are the page's
own section titles, and `group-of-one` fires on a compare-grid, step
flow, KPI grid or chart grid carrying a single member — a primitive
whose entire job is the relationship between members, used where there
is no second member. The rest of this section needs your judgement and
no linter will do it for you.
