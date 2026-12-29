# Authoring details

> [!TLDR]
> Read this for where a page goes and whether to commit it, for
> `oku init` / `oku serve` / `oku build` by hand, when a file link needs a
> line range or does not resolve, or to see what the kit does with
> headings, figures and code. `SKILL.md` keeps the loop every page needs.

## Working with the user

- **Clarify scope if ambiguous** (skip if the user has been explicit).
  Useful axes: depth (zero knowledge / project knowledge / domain
  knowledge), output path (alongside the source artifact, or somewhere
  else), visual aids (mermaid, SVG, tables, code callouts), density
  (progressive disclosure vs. everything inline). Use `AskUserQuestion`
  with concrete options when in doubt; in an autonomous run, choose and
  say so in the page.
- Don't apply structural changes the user hasn't approved. Propose first.
- Don't claim "fixed" when you've only added a comment.
- One reply is one page. Don't cram multiple rounds into one file.

## Where the file goes {#files}

- Path: `docs/<area>/review-YYYY-MM-DD.md`, `<task-dir>/REVIEW.md`, or
  `<task-dir>/notes/<topic>.md`. Place it alongside the source artifact
  so the user can read both side by side.
- Multiple replies in one day: suffix `-01`, `-02`.
- Deliver `dist/standalone/<page>.html`, by absolute path with no
  `file://` prefix — the bare absolute path is clickable. It inlines its
  assets, so it opens in a browser tab with no server. `dist/site/` and
  the source directory both depend on sibling assets — never hand those
  over. `oku done` prints the right path as its last line.

## Shapes that work {#shapes}

- **Engineering-review shape:** foundations → problem → solution shape →
  components → mechanism → decisions → verification → future / FAQ /
  cheatsheet.
- **Domain-brief shape:** TL;DR → context / landscape → findings → open
  questions → next steps.

The principles behind ordering a page (`design-principles.md`,
`teaching-order.md`) are in the owner's always-loaded rules; two things
are specific to this kit and sit in `SKILL.md`: the content layer is the
load-bearing one (hierarchy means the conclusion precedes its reasoning,
not that the heading is bigger), and catalog-or-teaching is decided
before the first section. When both a catalog and a guide are wanted,
build two pages and link them.

## Previewing a tree by hand {#preview}

`oku done` needs nothing set up first. To open pages from an IDE or
serve a whole tree:

- **`oku init`** in the docs root. Run it yourself, silently — don't
  tell the user "run init". It is idempotent: it confirms or refreshes
  the `_oku` symlink and refreshes `index.html` so the inline
  `window.__okuManifest` includes every page in the tree. Run it once
  before authoring and once after adding or updating a page — the second
  run is what makes the new entry visible in the site-tree sidebar when
  the user opens the file directly from their IDE.
- Run `oku init` in the same directory the page lives under (typically
  `docs/`). Running it from the project root when pages live under
  `docs/` creates a stray `_oku` symlink and `index.html` at the project
  root — neither is wanted.
- **`oku serve --no-open`** serves the tree with live reload. Without
  `--no-open` it opens a tab in the reader's own browser, which they did
  not ask for.
- **`oku check`** checks the tree it is run in: run it from the docs
  root. Run from the oku repository it checks the kit's own docs and
  passes without reading your page; run from a project root it also
  checks, and `oku build` there also publishes, every README, CLAUDE.md
  and note in the repository. `oku done` finds the page's tree itself.
- **`oku build`** writes `dist/standalone/` and `dist/site/`;
  `oku build --changes-since <rev>` also marks, in each page, the blocks
  that differ from the same file at git revision `<rev>` (a quiet rule
  in the margin, and a Changes row in the reader's menu to hide them).
- **`oku verify`** opens every built page; `--webkit` also opens every
  standalone page in WebKit at an iPhone's 390x664 touch viewport.

## `oku spec` is the source {#spec}

`oku spec` lists every fence, chart type and inline kind, and prints a
ready-to-paste payload for any of them; `oku spec front-matter` does the
same for the page keys and `oku spec data` for rows read from a file.
They print from the code, so they cannot go stale. `docs/reference.md`
and `docs/charts.md` show every primitive beside its rendered output, but
they live in the kit repo and are **not** in the installed wheel. Do not
carry a count of primitives in prose: it goes stale the day one lands.

## File links: the check, the path and the line range

`oku check` says `path-in-code-span` at **warning**
when it finds a span naming a file that is really there, and **`oku
check --fix` rewrites every one of them** — in prose, in GFM cells
and inside `oku-*` payloads alike (`oku done` applies the same rewrite).
A name secrets are kept under (`.env`, a key file) stays a code span:
a chip would carry its content into the page.
Reach for the chip while
writing; run `--fix` over a page you have converted from somewhere
else. The path resolves against the page's directory first, then
the project root, so the root-relative spelling prose already uses
works. A line or a range goes after a colon — `[`cli.py:120`](#f/src/oku/cli.py:120)`,
`#f/…:120-140` — the way a compiler prints it: the card previews
those rows and the viewer opens on them, so a sentence about one
function points at that function rather than at the top of a
2,000-line file. The bytes travel inside the page, so the file must
be inside the project and under the size cap; `oku check` reports
both, and a line past the end of the file. The chip renders a hover
preview, opens the file on a click (markdown in the kit's viewer,
images and video inline, anything else as highlighted source) and copies
the path. `oku spec filepath` prints the syntax with a note on when to
reach for it. Registry ids in `#g/` and `#x/` links may contain spaces.
A `.csv` separated by `;`, as a Turkish Excel writes it, is read too.
A markdown file a chip opens may hold `{"src":"data/x.csv"}` tables and
charts of its own: the build carries those rows too, resolved beside
that file.

## Citing sources: `[@id]` and one `oku-references` fence

A page that argues from sources cites them as numbers and lists them,
which also prints: `[@lamport78]` draws "[1]", `[@a; @b]` "[1, 2]",
numbered in order of first citation. The sources are the entries of
one `oku-references` fence (`{"items":[{"id","name","link","author",
"published","summary","type"}]}`, `oku spec references`), and
the fence draws the list where it stands — put it under the page's own
`## References` heading. Each number links to its line and hovers the
ext-ref card. `oku check` reports `citation-dangling`, `reference-unused`
and `reference-duplicate`. Keep `[label](#x/id)` for a source from a
shared registry that needs a card and no number.

## What the kit draws for you {#kit-owns}

None of the chrome is yours to write, style or position. The renderer
emits it from the source: the cover, the Contents drawer carrying the
site tree and the on-page TOC, the presentation menu (text size, column
width, light/dark theming that follows the OS until the reader overrides
it, language, placeholders), search, scroll-spy, section permalinks, the
top rail, back-to-top, code line numbers with a language pill and brace
folds, glossary tooltips, the lightbox with pan and zoom, figure and
table numbers, and the print stylesheet. A long page also offers to
continue where the reader left off and, on a return visit, marks the
blocks that changed since their last one — never write "updated" or
"new" notes into the prose for a returning reader.

There is no stylesheet to write and no `:root` block to define. Two
complete CSS variable sets ship in the kit, light and dark, and every
component reads them. The accent comes from `kit.json` for the whole
tree, once — not in each page's front-matter and never in a stylesheet.
**If you are writing CSS, stop and check the fence table in `SKILL.md`.**
You are almost certainly rebuilding something that already exists, and
the hand-rolled copy will not follow the accent or the theme;
re-implementing any of it is the most common way an artifact ends up
worse than the default.

A hand-counted reading time is wrong after the next edit and nothing
says so: don't fill front-matter fields the build supplies
(`hand-set-derivable` says which).

## The rail: what a heading buys

The rail changes what a heading costs you. It is the capsule in the row
of the corner buttons: the name of the section being read, read
progress as a track and a percentage, plus
a tick for every heading — thicker the higher its level — and a mark for
every figure, shaped by kind: a square is a table, a circle is a chart,
a diamond is a diagram, a hollow square is any other figure. Each one
is a button that jumps there, and hovering the capsule opens it so the
shapes resolve. So a page with clear section titles and real figures
gets a usable map — and a name for where the reader is — for free, and
a page that is one long undivided section gets a rail with nothing on
it. That is a reason to break a
page into sections, not a reason to write anything extra.

## Mermaid, Prism and KaTeX are already handled

The kit lazy-loads all three and re-renders Mermaid on a theme toggle,
caching the source so a re-render never reads an emptied node. Write a
`mermaid` fence, a fenced code block with a language, or a ```` ```math ````
fence / `$…$`; there is nothing to wire. A `$` is read as money unless it
looks like a formula (no space after the opening `$`, none before the
closing one, no digit straight after it); `\$` is a literal dollar.
`oku check` reports a formula KaTeX will refuse (`math-invalid`,
`math-unknown-command`).

## Commit the artifact or not

- Commit policy depends on what the artifact IS — don't assume:
  - **One-off / throwaway** (a single-reply review HTML, a postmortem
    or audit doc generated alongside one answer): don't commit by
    default; it's a personal aid, not project history. User opts in.
  - **An ongoing project or knowledge base** the user is actively
    building with the kit (a multi-session study guide, a docs site,
    a living reference): this IS real project work. Version-control it
    like any code — follow the repo's commit conventions and the
    user's `commit.md` cadence. Do NOT label it a "study aid" and skip
    committing; that mislabels real work. If unsure which kind it is,
    ask — the difference is "wrote it once to answer a question" vs.
    "we keep coming back to grow it."

## What `oku init` does in an empty tree

In a docs tree with no pages yet — none in this directory or any
folder below it — init also drops a starter `index.md`: front-matter
skeleton plus a TL;DR block, ready to type into. It never adds one
to a tree that already has pages.

## Pages written as JSON

Hand-authored `.json` pages (v1 and v2) still render, and
`oku migrate` converts one to markdown, but new pages are markdown.

## After the round

- Persistent principles learned in this round → global rules or the
  project's `CLAUDE.md`.
- Project-specific preferences (regulatory framework, language, tone)
  → project `CLAUDE.md`.
- Ephemeral context (current hypothesis, pending decision) → memory.

The artifact itself is the round's deliverable; the rule updates are
the round's compound interest.
