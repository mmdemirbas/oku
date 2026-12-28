# Charts, diagrams, labels, legends, toolbars

Moved whole from `CLAUDE.md`. The one-line form of each rule is in `.claude/rules/`.

<a id="a-mermaid-diagram-gets-its-colour-from-the-kit-too-and-the-k"></a>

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

<a id="a-diagram-is-drawn-in-a-document-that-has-a-layout-and-waits"></a>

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

<a id="what-mermaid-measures-with-is-what-the-page-has-to-show"></a>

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

<a id="hand-drawn-figures-get-their-colour-from-the-kit"></a>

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


<a id="every-kit-box-that-holds-author-text-may-be-narrower-than-it"></a>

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

<a id="a-mark-the-kit-draws-never-gets-a-negative-extent"></a>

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

<a id="a-figure-that-takes-the-pointer-answers-it-and-the-answer-de"></a>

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

<a id="what-the-reading-contains-is-the-other-half"></a>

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

<a id="timeline-is-not-step-flow-and-the-difference-is-the-point"></a>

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


- **Key facts on the cover** (`facts`). Two readers mirror each other: `cover_facts` in cli.py, `coverFacts` in renderer.js. Held by `test_cover_facts.py`, twice.
- **Images on consecutive lines are a group, two labelled ones a before/after pair.** `imageRun` / `imageLabel` in renderer.js mirror `_md_image_runs` / `_image_label` in cli.py; a single `|` counts only for the known words. Held by `browser/test_images_side_by_side.py`, `test_image_pairs_check.py`.
- **A code block names its file, lines and language in the info string; a reviewer's note is `annotated-code` with `"notes":"under"`.** A diff with a language holds code in the DOM and its signs in CSS (`__okuDiffOf`). Held by `browser/test_code_names_its_lines.py`, `test_code_fence_info.py`.

<a id="a-figure-says-why-and-what-it-is-about"></a>

**A figure says why, and what it is about.** `annotate`, `highlight`,
`subtitle`, `source`, `y_scale`, `forecast_from`, and dates as `x`. Notes
are words only where every one finds a clean place, else numbers with a
list; a highlighted colour is a property on the host (`--okc-iN`), so
bringing another one forward draws nothing again. The tables cli.py and
chrome.js share are held by `test_chart_story.py`. See
[the reasons](../PRESENTATION-RULES.md#a-figure-says-why).

<a id="every-figure-is-one-system-and-it-is-drawn-at-the-size-it-is"></a>

**Every figure is one system, and it is drawn at the size it is shown.**
One drawing unit is one CSS pixel: `_figW` reads the card's content width
and a ResizeObserver lays the figure out again when it changes. A fixed
640-unit viewBox scaled to its column was the old way, and it is why
12px labels were read at 6px on a phone and at 16px in Max width. The
title is HTML above the drawing, at the card's left edge, so it wraps and
is one size in every figure. Type is three tokens (`--okc-font-label`,
`-tick`, `-value`), which the stylesheet draws with and `okuTextW`
measures with, so what is measured is what is drawn.

<a id="colour-is-assigned-by-its-job-and-a-status-colour-is-a-statu"></a>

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
[the figure system](../PRESENTATION-RULES.md#every-figure-is-one-system)
for the reasons and the per-family decisions.

<a id="the-mark-under-the-pointer-comes-forward-and-one-series-is-n"></a>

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

<a id="a-label-s-room-is-decided-before-its-text-is"></a>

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

<a id="an-axis-label-says-its-gridline-s-value-judged-against-the-a"></a>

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

<a id="the-figure-prints-compact-labels-a-reading-says-the-value"></a>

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

<a id="text-is-measured-never-counted"></a>

**Text is measured, never counted.** There were four character-width
estimates, 0.51em to 0.66em, and every one was wrong for some string: the
legends' was 18% short, so chips were drawn over each other. `okuTextW`
replaced all of them, and a figure measured before the faces arrived is
laid out again once they have.

Held by `browser/test_labels_do_not_collide.py`, which imports the
detector from `tools/text_fit_audit.py` rather than copying it: two
implementations of "is this label cut" drift, and the copy in the test
is the one that stops matching what the audit reports.

<a id="a-label-that-is-cut-is-cut-by-the-nearest-box-not-by-the-out"></a>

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

<a id="where-a-label-stops-is-its-neighbour-s-business-and-only-a-m"></a>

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

<a id="and-the-fit-s-safety-margin-is-in-screen-pixels-so-it-has-to"></a>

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

<a id="a-legend-is-never-drawn-over-the-data-it-names"></a>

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

<a id="a-test-helper-that-lengthens-every-string-breaks-every-refer"></a>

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


<a id="a-chart-reading-has-two-voices-and-the-payload-names-them"></a>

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


<a id="a-figure-s-toolbar-stands-on-the-card-s-edge-never-on-the-fi"></a>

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
