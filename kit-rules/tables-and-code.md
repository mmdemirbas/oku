# Tables, code blocks, copy regions

Moved whole from `CLAUDE.md`. The one-line form of each rule is in `.claude/rules/`.

<a id="a-copy-region-hands-over-the-source-not-the-dom"></a>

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

<a id="quoted-content-is-not-the-kit-s-words"></a>

**Quoted content is not the kit's words.** A copy region's body carries
`data-oku-verbatim`, and `localize()` returns early inside it. Without
that, a translated page rewrites a paragraph the reader is about to
paste somewhere else, because it happened to match a string-table key.

<a id="a-table-copies-to-two-destinations-and-one-attribute-names-w"></a>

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


<a id="a-long-table-keeps-its-column-labels-in-view"></a>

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

<a id="and-both-park-under-the-chrome-buttons-that-stand-over-their"></a>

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

<a id="and-the-offset-is-the-viewport-s-so-only-a-header-the-viewpo"></a>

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

<a id="measure-in-a-resizeobserver-callback-write-in-the-next-frame"></a>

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

<a id="a-loop-over-cells-reads-every-cell-before-it-writes-any"></a>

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

<a id="the-indicator-says-what-is-wrong-with-the-document-and-a-bro"></a>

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

<a id="the-column-labels-are-a-band-and-while-they-float-they-cast-"></a>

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

<a id="a-layout-table-is-written-as-the-picture-it-lays-out"></a>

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


<a id="a-code-span-in-a-cell-is-one-token-or-it-is-a-phrase-and-onl"></a>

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

<a id="it-cannot-be-a-css-rule-and-the-reason-is-the-whole-of-it"></a>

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

<a id="a-url-or-a-path-is-the-token-that-breaks-and-only-at-its-sep"></a>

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

<a id="and-a-word-inside-a-phrase-breaks-at-its-joints"></a>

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

<a id="and-so-does-a-long-token-on-its-own-and-dense-tables-set-tig"></a>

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

<a id="the-config-popover-s-rows-shrink-and-the-item-that-has-to-kn"></a>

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

<a id="the-reader-chooses-how-cells-wrap-one-row-three-stops-per-ta"></a>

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

<a id="a-panel-built-on-open-is-built-after-localize-so-its-words-a"></a>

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

<a id="and-the-words-built-when-a-table-is-wired-are-set-again-when"></a>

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

<a id="the-table-panel-was-one-of-eight-and-the-rule-is-the-class-a"></a>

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


<a id="a-control-moved-into-a-popover-is-not-in-its-toolbar-any-mor"></a>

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

<a id="tables-read-as-one-card"></a>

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

<a id="code-blocks-line-numbers-language-pill-brace-folds"></a>

**Code blocks: line numbers + language pill + brace folds.** Every
`<pre><code>` gets a gray gutter with line numbers (`.okt-code-gutter`,
`user-select: none` so copy excludes them). When a language class is
present, a small label opens the row above the block. JS / TS /
JSON / CSS code blocks gain a fold marker on every line ending with
`{`, `(`, or `[`; click hides lines until the matching closer at
the same indent. The fold pass is hooked into Prism's `complete`
event because the autoloader replaces innerHTML asynchronously per
block — a `.then()` chain after `highlightAll()` races and loses.

<a id="a-code-block-s-controls-take-a-row-of-their-own-above-the-bl"></a>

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

<a id="the-row-is-the-block-s-header-strip-and-the-block-has-no-fra"></a>

**The row is the block's header strip, and the block has no frame.**
The host carries the code fill and the radius, so the label, the
buttons and the code read as one surface rather than a faint mono
caption floating over a bordered box; the pre lost its border. The
label is Atkinson 12px in `--text-soft`, and a single-language page dims
it to 0.55, not 0.18: at 0.18 the label could not be read at all. A
block of five lines or fewer closes its line-number column (counted in
CSS, `:not(:has(.okt-code-line:nth-child(6)))`) because nobody refers to
line 2 of a two-line command; the rows are still numbered underneath.

<a id="the-label-s-word-is-drawn-not-written"></a>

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
