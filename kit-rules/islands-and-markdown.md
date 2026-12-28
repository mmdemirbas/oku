# HTML islands, inline tags, links, heading ids

Moved whole from `CLAUDE.md`. The one-line form of each rule is in `.claude/rules/`.

<a id="html-islands-build-on-the-kit"></a>

**HTML islands build on the kit.** An island is the escape hatch and
keeps full capability, but its colours come from the kit's CSS
variables (`var(--accent)`, `var(--surface)`, `--series-1..10`) and its
structure from the `.okt-*` classes. Hardcoded hex or an inline
`<style>` earns `island-hand-styled`, because the hand-rolled copy stops
following the accent and breaks in the theme nobody was looking at.

<a id="a-tag-the-kit-calls-inline-is-a-tag-the-kit-draws"></a>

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

<a id="a-link-in-a-payload-goes-where-the-same-link-in-prose-goes"></a>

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

<a id="a-link-s-words-may-hold-brackets-and-a-bare-address-is-a-lin"></a>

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

<a id="a-viewed-document-is-read-not-run"></a>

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

<a id="a-style-is-confined-rather-than-dropped"></a>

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

<a id="a-blank-line-ends-an-island-s-block-never-its-element"></a>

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

<a id="a-typed-fence-inside-an-island-splits-the-island-s-own-block"></a>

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

<a id="multi-line-code-inside-an-island-is-a-pre-never-br"></a>

**Multi-line code inside an island is a `<pre>`, never `<br>`.** A `<br>`
renders three lines and copies as one — it carries no newline character,
so a SQL block pasted into another system arrives on one line. A `<pre>`
at column 0 always ran to its own `</pre>`; what was broken was a `<pre>`
nested in a `<div>`, cut at the first blank line, which left `<br>` as
the only spelling. The kit's copy button reaches an island's `<pre>` and
reads the newlines that are there.


<a id="a-heading-s-id-is-one-rule-computed-in-three-places"></a>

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

<a id="never-do-index-arithmetic-on-a-case-folded-copy"></a>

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
