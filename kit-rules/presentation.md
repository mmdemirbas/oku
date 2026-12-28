# The page: faces, colour, sidebar, cover, phone

Moved whole from `CLAUDE.md`. The one-line form of each rule is in `.claude/rules/`.

<a id="running-prose-is-ragged-right-with-text-wrap-pretty"></a>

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

<a id="the-page-is-a-canvas-and-everything-on-it-is-a-card"></a>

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

<a id="the-accent-is-the-page-a-hue-is-one-section"></a>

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

<a id="a-style-is-one-file-and-one-line-and-it-is-an-override-layer"></a>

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

<a id="the-page-reads-in-two-faces-at-a-reading-measure"></a>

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
[the width rule](../PRESENTATION-RULES.md#the-width-control-has-three-stops-and-the-icon-h)).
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

<a id="the-swell-is-a-transform-and-that-is-the-whole-safety-argume"></a>

**The swell is a transform, and that is the whole safety argument.**
Marks within 46px of the pointer scale on a cosine falloff, like a
dock. A dock that reflows makes you chase the thing you were aiming
at; this one scales the mark's `::before`, so no layout is computed
and no button box moves. It multiplies with the rail's open scale, and
the pair is bounded by the rail's open height (see
[the rail rule](../PRESENTATION-RULES.md#the-rail-does-not-move-and-opening-it-is-not-mov)).
Touch pointers are
ignored — there is no hover to respond to, and a swell on tap moves the
target out from under the finger.

<a id="a-code-block-shows-the-characters-that-are-in-the-code"></a>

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

<a id="a-page-says-which-language-it-is-written-in-and-the-browser-"></a>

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


<a id="the-chrome-buttons-quiet-down-when-nothing-is-reaching-for-t"></a>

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


<a id="the-sidebar-s-two-lists-each-keep-their-room"></a>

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

<a id="each-row-names-its-file"></a>

**Each row names its file.** Near-same titles could not be told apart,
so a row is `.page-nav-title` over `.page-nav-file` — the basename of
the manifest's `source`, mono, a size down, in `--text-soft` because it
is the fact that disambiguates and a fact below the contrast floor is
not one the reader has. Both are inside the link: the whole row is the
target and a screen reader hears the name. A test reading a row's title
reads `.page-nav-title`.

<a id="one-filter-both-lists-as-you-type"></a>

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

<a id="neutral-count-visual-language"></a>

**Neutral count visual language.** Stats counter / chip badges /
group count badges render bare numerals ("5" or "3/5"), never
English words. The page can flip to TR or EN without touching kit
code.

<a id="no-demo-sibling-pages"></a>

**No demo sibling pages.** Every example for a primitive lives
inside `docs/reference.md` next to the primitive's heading: code
sample + rendered block. Don't create `docs/<thing>-demo.{html,json}`
— `src/oku_tests/test_content_regression.py::TestNoStrayDemoPages` enforces.

<a id="no-process-round-historical-references-in-docs"></a>

**No process/round/historical references in docs.** "Round-N",
"v2 review", "fixed in round 5" etc. are forbidden in `docs/*.md`.
Refer to current behaviour, not how it got here. Past sessions left
this kind of breadcrumb in many places; `git grep -i round docs/`
should return nothing relevant.


<a id="the-cover-is-the-hero-card-drawn-as-one-gradient"></a>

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


<a id="search-takes-the-reader-to-what-it-found"></a>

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
