# Load order, walks, listeners, Prism, lightbox

Moved whole from `CLAUDE.md`. The one-line form of each rule is in `.claude/rules/`.

## Common pitfalls

<a id="page-route-https"></a>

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

<a id="okurendered-is-the-end-of-the-walk-and-okubusy-is-what-the-w"></a>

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

<a id="dist-site-and-dist-standalone-are-two-recipes-and-only-one-o"></a>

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

<a id="a-standalone-page-runs-chrome-js-with-document-body-still-nu"></a>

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

<a id="a-custom-element-is-defined-at-the-foot-of-chrome-js-never-w"></a>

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

<a id="the-runtime-asks-only-for-the-central-registry-files-the-kit"></a>

- **The runtime asks only for the central registry files the kit
  ships.** `OKU_CENTRAL_REGISTRIES` in the kit loader lists them by
  kind, held against `kit/glossary/` and `kit/extrefs/` by
  `browser/test_registry_requests.py`. A domain a project defines only
  in its own `kit.json`, or a central domain with a glossary file and no
  ext-refs file, was a 404 on every served page load and a failed
  `oku verify`. Adding a central domain file means adding it there.

<a id="stale-chrome-js-in-the-browser"></a>

- **Stale chrome.js in the browser.** The CDN-loaded Prism autoloader
  fires `complete` twice per block (once before the language module
  arrives, once after). The line-wrap / fold pass guards against the
  second pass via `code.querySelector('.okt-code-line')` — DO NOT
  guard with a one-shot `data-` attribute; the second Prism pass
  wipes the spans, and a one-shot guard then refuses to re-apply.

<a id="prism-rewrites-a-block-from-its-own-text-so-nothing-that-is-"></a>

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

<a id="a-prism-grammar-asks-for-a-language-out-of-the-document-s-co"></a>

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

<a id="the-line-splitter-rebuilds-a-block-so-it-has-to-rebuild-the-"></a>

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

<a id="one-element-with-several-writers-needs-a-single-owner-rule-a"></a>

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

<a id="a-tooltip-that-prints-an-offer-has-to-be-able-to-keep-it"></a>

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

<a id="a-silent-catch-around-a-hand-off-hides-a-throw-that-happens-"></a>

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

<a id="the-string-table-is-applied-by-a-walk-and-the-walk-is-scoped"></a>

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

<a id="a-builder-that-runs-more-than-once-owns-the-listeners-it-add"></a>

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

<a id="the-lightbox-nests-one-overlay-per-open"></a>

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

<a id="a-client-measurement-is-written-in-the-frame-it-lands-in"></a>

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

<a id="css-rules-silently-dropped-by-chrome"></a>

- **CSS rules silently dropped by Chrome.** A multi-line comment
  inside a rule body, containing certain Unicode punctuation, has
  been observed to make Chrome's parser drop the trailing
  declaration. If a rule that should win according to specificity
  ISN'T winning, move the comment outside the braces.

<a id="page-toc-adoption-is-async"></a>

- **page-toc adoption is async.** `PageNav.connectedCallback` queues
  a microtask to adopt the sibling `page-toc`. If you query the
  sidebar shape during init you'll see them as separate elements
  until the microtask runs.

<a id="connectedcallback-fires-on-every-reparent"></a>

- **`connectedCallback` fires on every reparent.** "Expand to
  fullscreen" moves the LIVE host into the lightbox and back on
  close. Every custom element that consumes its own source
  (`<script type="text/x-mermaid">`, `text/x-code`, `text/plain`)
  and then overwrites `innerHTML` MUST carry the
  `if (this._initialized) return;` guard, or the second pass reads
  an empty source and blanks the block. Chart, diagram, snippet and
  annotated-code all have it; a new element of that shape needs it
  too. `test_reparent_safety.py` pins it.

<a id="inline-styles-beat-the-lightbox-stylesheet"></a>

- **Inline styles beat the lightbox stylesheet.** The diagram render
  pass pins the authored width as an inline `max-width`, so the
  `max-width: none` rule for `.okt-lightbox-*` loses. Anything that
  should change inside the lightbox and was set inline must be
  stashed and restored by the expand handler, not fought in CSS.

<a id="there-is-exactly-one-way-to-write-a-tl-dr-tldr"></a>

- **There is exactly one way to write a TL;DR: `> [!TLDR]`.** A
  ```oku-tldr fence used to lift into a typed block that no `$defs`
  entry validated and no renderer case drew — so the documented fence
  could not work, and nothing failed because nothing in this repo used
  it. The fence is gone; `_MARKDOWN_FORM_OF` names the survivor, so an
  author who reaches for it is told what to write instead of reading a
  list that lacks what they typed.
