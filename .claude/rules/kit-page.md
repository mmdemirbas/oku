---
paths:
  - "kit/chrome.css"
  - "kit/chrome.js"
  - "kit/chrome-boot.js"
  - "kit/styles/**"
  - "kit/renderer.js"
---

# The kit in the browser

Each line is a rule in force and the test that holds it. Before changing what a line covers, read its
`why`; the text there has the failure and the measurement.


## Chrome

- **Contents drawer: one button, three states.** Held by `test_a_peek_moves_nothing`. → [why](../../PRESENTATION-RULES.md#contents-drawer-one-button-three-states)
- **The default has to render finished.** Held by `test_presentation_defaults`. → [why](../../PRESENTATION-RULES.md#the-default-has-to-render-finished)
- **One column, one right edge.** Held by `test_presentation_measure`. → [why](../../PRESENTATION-RULES.md#one-column-one-right-edge)
- **The rail does not move — and opening it is not moving.** A capsule
  between the corner buttons: section name, progress track with
  landmark marks, percentage; on a phone, no marks, and a tap on the
  capsule opens the contents. At rest the marks are under half strength
  and the capsule's fill is the canvas with no ring, so the band reads
  as a line; opening the rail brings the marks up and the white capsule
  back. Held by `test_page_rail`. → [why](../../PRESENTATION-RULES.md#the-rail-does-not-move-and-opening-it-is-not-mov)
- **Shape says what kind of thing it is.** Four rail-mark silhouettes,
  not eleven — bar for a heading, square/circle/diamond for
  table/chart/diagram, hollow square for every other figure. → [why](../../PRESENTATION-RULES.md#shape-says-what-kind-of-thing-it-is)
- **Panels of a chart grid share their scale.** One value axis per chart
  type, `"scales": "separate"` to opt out, an author's own bound stands.
  Held by `browser/test_chart_grid_scale.py`. → [why](../../PRESENTATION-RULES.md#panels-of-a-chart-grid-share-their-scale)
- **A wide diagram scrolls in its own box on a phone.** Held by `browser/test_phone_sequence.py`. → [why](../../PRESENTATION-RULES.md#a-sequence-diagram-scrolls-in-its-own-box-on-a-phone)
- **The top-right corner is one flex row, not five offsets.** Held by `test_invariants`. → [why](../../PRESENTATION-RULES.md#the-top-right-corner-is-one-flex-row-not-five-of)
- **The back button is there only when it leads somewhere.** `‹` left of
  the Contents button, one press leaves the page past every section
  visited; never in a frame. Every write of `history.state` goes through
  `__okuBack.write`. Held by `browser/test_back_button.py`. → [why](../../PRESENTATION-RULES.md#the-back-button-is-there-only-when-it-leads-somewhere)
- **One button holds every presentation choice.** Text size, column
  width, style, theme, language and placeholders are rows in the menu behind
  `.menu-toggle`; the corner keeps search and the warning indicator.
  Held by `test_chrome_menu.py`. → [why](../../PRESENTATION-RULES.md#one-button-holds-every-presentation-choice)
- **The reader can make the document bigger, and the document is all of
  it.** `zoom` on the reading column, so charts and diagrams grow with
  the prose. Held by `test_text_scale.py`. → [why](../../PRESENTATION-RULES.md#the-reader-can-make-the-document-bigger)
- **The width control has three stops, and you can see which one you are in.** Held by `test_reader_can_cycle_content_width`. → [why](../../PRESENTATION-RULES.md#the-width-control-has-three-stops-and-the-icon-h)
- **The theme control has three stops, and System is the only auto there is.** Held by `test_theme_modes.py`. → [why](../../PRESENTATION-RULES.md#the-theme-control-has-three-stops-and-system-is-o)
- **A link to a .md file opens the kit's viewer, not the browser's raw text.** Held by `test_a_relative_prose_link_is_not_carried`. → [why](../../PRESENTATION-RULES.md#a-link-to-a-md-file-opens-the-kit-s-viewer-not-t)
- **The kit's own strings follow the page's language.** Held by `test_i18n_coverage.py`. → [why](../../PRESENTATION-RULES.md#the-kit-s-own-strings-follow-the-page-s-language)
- **Anything the kit hangs off content must never become content.** → [why](../../PRESENTATION-RULES.md#anything-the-kit-hangs-off-content-must-never-be)
- **A card answers the pointer with light, never with position.** Held by `test_hovering_a_card_does_not_move_what_is_written_on_it`. → [why](../../PRESENTATION-RULES.md#a-card-answers-the-pointer-with-light-never-with)
- **A card that promises a picture shows the picture, and the picture is a clone.** Held by `test_compare_previews`. → [why](../../PRESENTATION-RULES.md#a-card-that-promises-a-picture-shows-the-picture)
- **A wide flowchart turns on a phone.** An LR or RL flowchart whose words
  would fall under `oku verify`'s 7px floor on a screen up to 768px wide
  is drawn top-down at the hand-off to Mermaid, and so are the sideways
  subgraphs of a TB one; the source keeps the author's direction. Held by `browser/test_phone_flowcharts.py`. → [why](../../PRESENTATION-RULES.md#a-wide-flowchart-turns-on-a-phone)
- **A table column is drawn as what it holds, and a doubt draws
  nothing.** Numbers right, dots on known levels, states and yes/no,
  `show` for bars and lines; only empty, `aria-hidden` elements are added,
  so every reader of a cell's text gets the author's. Held by
  `browser/test_table_columns.py`. → [why](../../PRESENTATION-RULES.md#a-table-column-is-drawn-as-what-it-holds)
- **A diagram can be followed step by step.** `steps` on an `oku-diagram`:
  at rest the drawing is whole, a step lights its boxes and arrows, and
  one sentence stands under it. What a path names is read twice, off the
  source by `diagram_steps.py` and off the drawing by chrome.js. Held by
  `browser/test_diagram_steps.py`. → [why](../../PRESENTATION-RULES.md#a-diagram-can-be-followed-step-by-step)
- **A label is fitted to the space it has, and measured after the font
  lands.** A chart's gutter is sized from its own labels, never from a
  constant; anything still too wide is shortened after paint with the
  whole string kept in a `<title>`. Held by `test_chart_label_fit`. → [why](../../PRESENTATION-RULES.md#a-label-is-fitted-to-the-space-it-has)


## The page: faces, colour, sidebar, cover, phone

- Running prose is ragged-right, with `text-wrap: pretty`. Held by `test_presentation_defaults.py`. [why](../../kit-rules/presentation.md#running-prose-is-ragged-right-with-text-wrap-pretty)
- The page is a canvas, and everything on it is a card. Held by `test_invariants.py`. [why](../../kit-rules/presentation.md#the-page-is-a-canvas-and-everything-on-it-is-a-card)
- The accent is the page, a hue is one section. Held by `test_which_colour_speaks_where.py`. [why](../../kit-rules/presentation.md#the-accent-is-the-page-a-hue-is-one-section)
- A style is one file and one line, and it is an override layer. Held by `test_styles.py`. [why](../../kit-rules/presentation.md#a-style-is-one-file-and-one-line-and-it-is-an-override-layer)
- The page reads in two faces, at a reading measure. Held by `test_fonts_are_local.py`. [why](../../kit-rules/presentation.md#the-page-reads-in-two-faces-at-a-reading-measure)
- The swell is a transform, and that is the whole safety argument. [why](../../kit-rules/presentation.md#the-swell-is-a-transform-and-that-is-the-whole-safety-argume)
- A code block shows the characters that are in the code. Held by `test_code_shows_the_characters.py`. [why](../../kit-rules/presentation.md#a-code-block-shows-the-characters-that-are-in-the-code)
- A page says which language it is written in, and the browser is told. Held by `test_page_language.py`. [why](../../kit-rules/presentation.md#a-page-says-which-language-it-is-written-in-and-the-browser-)
- The chrome buttons quiet down when nothing is reaching for them. [why](../../kit-rules/presentation.md#the-chrome-buttons-quiet-down-when-nothing-is-reaching-for-t)
- The sidebar's two lists each keep their room. [why](../../kit-rules/presentation.md#the-sidebar-s-two-lists-each-keep-their-room)
- Each row names its file. [why](../../kit-rules/presentation.md#each-row-names-its-file)
- One filter, both lists, as you type. Held by `test_sidebar_lists.py`. [why](../../kit-rules/presentation.md#one-filter-both-lists-as-you-type)
- Neutral count visual language. [why](../../kit-rules/presentation.md#neutral-count-visual-language)
- No demo sibling pages. Held by `test_content_regression.py`. [why](../../kit-rules/presentation.md#no-demo-sibling-pages)
- No process/round/historical references in docs. [why](../../kit-rules/presentation.md#no-process-round-historical-references-in-docs)
- The cover is the hero card, drawn as one gradient. Held by `test_invariants.py`. [why](../../kit-rules/presentation.md#the-cover-is-the-hero-card-drawn-as-one-gradient)
- Search takes the reader to what it found. Held by `test_build_io.py`. [why](../../kit-rules/presentation.md#search-takes-the-reader-to-what-it-found)

## Tables, code blocks, copy regions

- A copy region hands over the source, not the DOM. Held by `test_copy_region.py`. [why](../../kit-rules/tables-and-code.md#a-copy-region-hands-over-the-source-not-the-dom)
- Quoted content is not the kit's words. [why](../../kit-rules/tables-and-code.md#quoted-content-is-not-the-kit-s-words)
- A table copies to two destinations, and one attribute names which. Held by `test_table_copy_formats.py`. [why](../../kit-rules/tables-and-code.md#a-table-copies-to-two-destinations-and-one-attribute-names-w)
- A long table keeps its column labels in view. [why](../../kit-rules/tables-and-code.md#a-long-table-keeps-its-column-labels-in-view)
- And both park under the chrome buttons that stand over their own columns. Held by `test_sticky_table_header.py`. [why](../../kit-rules/tables-and-code.md#and-both-park-under-the-chrome-buttons-that-stand-over-their)
- And the offset is the viewport's, so only a header the viewport holds takes it. Held by `test_at_rest_the_header_sits_on_its_own_table`. [why](../../kit-rules/tables-and-code.md#and-the-offset-is-the-viewport-s-so-only-a-header-the-viewpo)
- Measure in a ResizeObserver callback, write in the next frame, and only write what changed. Held by `test_sticky_table_header.py`. [why](../../kit-rules/tables-and-code.md#measure-in-a-resizeobserver-callback-write-in-the-next-frame)
- A loop over cells reads every cell before it writes any. Held by `test_table_wiring_cost.py`. [why](../../kit-rules/tables-and-code.md#a-loop-over-cells-reads-every-cell-before-it-writes-any)
- The indicator says what is wrong with the DOCUMENT, and a browser notice is not that. Held by `test_warning_indicator_signal.py`. [why](../../kit-rules/tables-and-code.md#the-indicator-says-what-is-wrong-with-the-document-and-a-bro)
- The column labels are a band, and while they float they cast a shadow. Held by `test_sticky_table_header.py`. [why](../../kit-rules/tables-and-code.md#the-column-labels-are-a-band-and-while-they-float-they-cast-)
- A layout table is written as the picture it lays out. Held by `test_tile_map_cells.py`. [why](../../kit-rules/tables-and-code.md#a-layout-table-is-written-as-the-picture-it-lays-out)
- A code span in a cell is one token or it is a phrase, and only the second one may be broken. [why](../../kit-rules/tables-and-code.md#a-code-span-in-a-cell-is-one-token-or-it-is-a-phrase-and-onl)
- It cannot be a CSS rule, and the reason is the whole of it. [why](../../kit-rules/tables-and-code.md#it-cannot-be-a-css-rule-and-the-reason-is-the-whole-of-it)
- A URL or a path is the token that breaks, and only at its separators. Held by `test_table_paths_break.py`. [why](../../kit-rules/tables-and-code.md#a-url-or-a-path-is-the-token-that-breaks-and-only-at-its-sep)
- And a word inside a phrase breaks at its joints. [why](../../kit-rules/tables-and-code.md#and-a-word-inside-a-phrase-breaks-at-its-joints)
- And so does a long token on its own, and dense tables set tighter gutters. [why](../../kit-rules/tables-and-code.md#and-so-does-a-long-token-on-its-own-and-dense-tables-set-tig)
- The config popover's rows shrink, and the item that has to know is the one the row sizes. Held by `test_table_cells_fit_their_column.py`. [why](../../kit-rules/tables-and-code.md#the-config-popover-s-rows-shrink-and-the-item-that-has-to-kn)
- The reader chooses how cells wrap: one row, three stops, per table. [why](../../kit-rules/tables-and-code.md#the-reader-chooses-how-cells-wrap-one-row-three-stops-per-ta)
- A panel built on open is built after localize, so its words are translated where they are built. Held by `test_i18n_coverage`. [why](../../kit-rules/tables-and-code.md#a-panel-built-on-open-is-built-after-localize-so-its-words-a)
- And the words built when a table is wired are set again when the panel opens. [why](../../kit-rules/tables-and-code.md#and-the-words-built-when-a-table-is-wired-are-set-again-when)
- The table panel was one of eight, and the rule is the class: anything built when the reader acts looks its words up where it builds them. Held by `test_i18n_runtime.py`. [why](../../kit-rules/tables-and-code.md#the-table-panel-was-one-of-eight-and-the-rule-is-the-class-a)
- A control moved into a popover is not in its toolbar any more. Held by `test_table_cells_control.py`. [why](../../kit-rules/tables-and-code.md#a-control-moved-into-a-popover-is-not-in-its-toolbar-any-mor)
- Tables read as one card. Held by `test_presentation_affordances.py`. [why](../../kit-rules/tables-and-code.md#tables-read-as-one-card)
- Code blocks: line numbers + language pill + brace folds. [why](../../kit-rules/tables-and-code.md#code-blocks-line-numbers-language-pill-brace-folds)
- A code block's controls take a row of their own, above the block. [why](../../kit-rules/tables-and-code.md#a-code-block-s-controls-take-a-row-of-their-own-above-the-bl)
- The row is the block's header strip, and the block has no frame. [why](../../kit-rules/tables-and-code.md#the-row-is-the-block-s-header-strip-and-the-block-has-no-fra)
- The label's word is drawn, not written. Held by `test_code_controls_cover_no_code.py`. [why](../../kit-rules/tables-and-code.md#the-label-s-word-is-drawn-not-written)

## Files opened from a page, cards, focus

- Two bases, page first then the project root. [why](../../kit-rules/viewer.md#two-bases-page-first-then-the-project-root)
- A primitive nobody can discover is not a primitive, and telling an author about one is only half of discovery. Held by `test_filepath_refs.py`. [why](../../kit-rules/viewer.md#a-primitive-nobody-can-discover-is-not-a-primitive-and-telli)
- A materialised page is never nudged. Held by `test_authority_agreement`. [why](../../kit-rules/viewer.md#a-materialised-page-is-never-nudged)
- The bytes travel inside the page, and that is what shapes the rest. Held by `test_json_page_carries_files.py`. [why](../../kit-rules/viewer.md#the-bytes-travel-inside-the-page-and-that-is-what-shapes-the)
- A file opened from a page fills the frame, says where it is, and can open the next file. [why](../../kit-rules/viewer.md#a-file-opened-from-a-page-fills-the-frame-says-where-it-is-a)
- A markdown file in the viewer uses the frame it is given. Held by `test_viewer_contents_and_width.py`. [why](../../kit-rules/viewer.md#a-markdown-file-in-the-viewer-uses-the-frame-it-is-given)
- Nesting lives in the viewer, not in the lightbox. [why](../../kit-rules/viewer.md#nesting-lives-in-the-viewer-not-in-the-lightbox)
- A file in the viewer can be handed to the reader's editor, and the reader names the editor. Held by `test_open_in_editor.py`. [why](../../kit-rules/viewer.md#a-file-in-the-viewer-can-be-handed-to-the-reader-s-editor-an)
- A reference can name a line. Held by `test_filepath_lines.py`. [why](../../kit-rules/viewer.md#a-reference-can-name-a-line)
- The card colours code the way the viewer does. Held by `test_file_card_highlighting.py`. [why](../../kit-rules/viewer.md#the-card-colours-code-the-way-the-viewer-does)
- A card appears when the pointer arrives, not when the page moves under it. [why](../../kit-rules/viewer.md#a-card-appears-when-the-pointer-arrives-not-when-the-page-mo)
- Focus is a promise, and the kit has broken it three times. Held by `test_lightbox_navigation.py`. [why](../../kit-rules/viewer.md#focus-is-a-promise-and-the-kit-has-broken-it-three-times)

## Load order, walks, listeners, Prism, lightbox

- `page.route("https://. Held by `test_vendor_offline.py`. [why](../../kit-rules/runtime-pitfalls.md#page-route-https)
- `__okuRendered` is the end of the walk, and `__okuBusy()` is what the walk left running. Held by `test_page_quiet_waits_for_late_work.py`. [why](../../kit-rules/runtime-pitfalls.md#okurendered-is-the-end-of-the-walk-and-okubusy-is-what-the-w)
- `dist/site` and `dist/standalone` are two recipes, and only one of them was covered. Held by `test_delivery_parity.py`. [why](../../kit-rules/runtime-pitfalls.md#dist-site-and-dist-standalone-are-two-recipes-and-only-one-o)
- A standalone page runs chrome.js with `document.body` still null, because an inline script ignores `defer`. Held by `test_standalone_stored_state.py`. [why](../../kit-rules/runtime-pitfalls.md#a-standalone-page-runs-chrome-js-with-document-body-still-nu)
- A custom element is defined at the foot of chrome.js, never where its class is written. Held by `test_element_definitions.py`. [why](../../kit-rules/runtime-pitfalls.md#a-custom-element-is-defined-at-the-foot-of-chrome-js-never-w)
- The runtime asks only for the central registry files the kit ships. Held by `test_registry_requests.py`. [why](../../kit-rules/runtime-pitfalls.md#the-runtime-asks-only-for-the-central-registry-files-the-kit)
- Stale chrome.js in the browser. [why](../../kit-rules/runtime-pitfalls.md#stale-chrome-js-in-the-browser)
- Prism rewrites a block from its own text, so nothing that is not code may be inside `pre code` when it runs. Held by `test_annotated_code_`. [why](../../kit-rules/runtime-pitfalls.md#prism-rewrites-a-block-from-its-own-text-so-nothing-that-is-)
- A Prism grammar asks for a language out of the DOCUMENT's content, not out of what the author tagged. Held by `test_prism_asks_only_for_what_it_has.py`. [why](../../kit-rules/runtime-pitfalls.md#a-prism-grammar-asks-for-a-language-out-of-the-document-s-co)
- The line splitter rebuilds a block, so it has to rebuild the whole tree. Held by `test_nested_code_highlighting.py`. [why](../../kit-rules/runtime-pitfalls.md#the-line-splitter-rebuilds-a-block-so-it-has-to-rebuild-the-)
- One element with several writers needs a single-owner rule, and the hide is where it bites. Held by `test_hover_shows_a_reading.py`. [why](../../kit-rules/runtime-pitfalls.md#one-element-with-several-writers-needs-a-single-owner-rule-a)
- A tooltip that prints an offer has to be able to keep it. Held by `test_hover_shows_a_reading.py`. [why](../../kit-rules/runtime-pitfalls.md#a-tooltip-that-prints-an-offer-has-to-be-able-to-keep-it)
- A silent `catch` around a hand-off hides a throw that happens every time. Held by `test_reader_placeholders.py`. [why](../../kit-rules/runtime-pitfalls.md#a-silent-catch-around-a-hand-off-hides-a-throw-that-happens-)
- The string table is applied by a walk, and the walk is scoped by class prefix — so a string can be translated in the table and English on the page. Held by `test_i18n_coverage.py`. [why](../../kit-rules/runtime-pitfalls.md#the-string-table-is-applied-by-a-walk-and-the-walk-is-scoped)
- A builder that runs more than once owns the listeners it adds. Held by `test_page_rail.py`. [why](../../kit-rules/runtime-pitfalls.md#a-builder-that-runs-more-than-once-owns-the-listeners-it-add)
- The lightbox nests: one overlay per open. Held by `test_file_viewer.py`. [why](../../kit-rules/runtime-pitfalls.md#the-lightbox-nests-one-overlay-per-open)
- A client measurement is written in the frame it lands in. Held by `test_lengths_in_their_frame.py`. [why](../../kit-rules/runtime-pitfalls.md#a-client-measurement-is-written-in-the-frame-it-lands-in)
- CSS rules silently dropped by Chrome. [why](../../kit-rules/runtime-pitfalls.md#css-rules-silently-dropped-by-chrome)
- page-toc adoption is async. [why](../../kit-rules/runtime-pitfalls.md#page-toc-adoption-is-async)
- `connectedCallback` fires on every reparent. Held by `test_reparent_safety.py`. [why](../../kit-rules/runtime-pitfalls.md#connectedcallback-fires-on-every-reparent)
- Inline styles beat the lightbox stylesheet. [why](../../kit-rules/runtime-pitfalls.md#inline-styles-beat-the-lightbox-stylesheet)
- There is exactly one way to write a TL;DR: `> [!TLDR]`. [why](../../kit-rules/runtime-pitfalls.md#there-is-exactly-one-way-to-write-a-tl-dr-tldr)
