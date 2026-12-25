---
title: When a check fails or a figure looks missing
summary: What oku done and oku check cover, recovery from a failure, querying a figure in the browser, reporting an oku defect.
---

> [!TLDR]
> Read this when `oku done` or `oku check` says something you cannot act
> on, or when a figure looks missing. `SKILL.md` keeps the loop every
> page needs.

## What the gate runs {#gate}

`oku done <page.md>` is the delivery gate: `oku check --strict` over the
page's tree (warnings fail it too), `oku build`, then `oku verify`'s
browser checks on the page's standalone file at 1440px and 360px. Its
exit code is the only signal that matters: 0 delivered clean, 1 a
finding to fix, 2 checked and built with no browser to verify in. Parse
its output for the offending file and line when it is not 0.

- **After every edit**, not only the last one, in a multi-edit session.
  Schema errors compound, and the pointer messages get less precise the
  more invalid blocks coexist. Plain `oku check` (from the docs root) is
  enough for a partial pass; `oku check --strict` or `oku done` before
  delivery.
- `oku check --json` for machine-parseable output, `--verbose` to
  include info-level nudges, `--errors-only` to hide warnings. Zero exit
  under `--strict` means the doctree is clean. It names each finding
  with `file:line`, the offending value and — for anything it can
  compute — the fix. Read what it prints rather than working from a list
  here: a catalogue in this file goes stale against the tool, and the
  tool is the one that is right.
- **Exit 2 / playwright missing:** the globally installed tool is out of
  date — the machine is fine. Say so in the report, name the fix
  (`./ctl deploy` in the oku repository), and do not describe the page
  as verified. Checking the render another way is welcome; calling that
  `oku verify` is not.

## What the check covers

`oku check` after every edit also applies to:

- Page sources under `docs/*.md` and any starter / template. Typed
  fence payloads all validate against the same schema; the strict-GFM
  subset and HTML-island audit run in the same pass.
- Skill-file authoring (this file): not subject to the check, but if
  you touch the kit's schema itself, ALSO re-run check across the
  repo's existing pages.

**`oku check` passing is not proof the content rendered.** Blocks with
a wrong-but-valid payload shape (see `info-tip` below) validate clean and
vanish in the browser. For any block kind you have not used before,
start from `oku spec <kind>` rather than from memory — a shape that came
from the shipped examples is asserted valid against both the schema and
the structural checks, which is the one class of error the linter cannot
catch on its own. The browser half of `oku done` (`oku verify`) is what
reports a figure that rendered an empty box, a diagram that failed to
draw, sideways scroll and a console or page error.

## Recovering from a failure

Failure recovery rules:

- `additionalProperties: false` failures usually mean a typo'd key or
  a property name that belongs on a different block kind. The message
  names the offending key and the missing one — read it before doing
  anything else. `oku spec <kind>` prints a correct payload to compare
  against (`oku done` prints it under the finding); never re-derive the
  shape from the schema.
- `"is not of type 'array'"` on a `content` field means the caller
  passed a string where a richString was expected, or vice-versa. The
  error message is sometimes misleading — investigate the nearest
  enclosing block, not just the literal pointer.
- Chip-filter columns require BOTH the header object's `values: [...]`
  AND each cell's `{ values: [...], value: "display text" }`. The
  pipe-separated-string shape is invalid.
- `engine` is NOT a valid key on `diagram` blocks — Mermaid is the
  only engine; just pass `source: "..."`.
- `info-tip.content` must be a **block array**, never a bare string —
  the linter says so (`'…' is not of type 'array'`). The schema covers
  the shape and cannot cover the render: a disclosure that drops its
  whole body still paints its summary, so it reads as a healthy figure
  from the outside. That is `oku verify`'s job, and it now fails a
  disclosure that opens onto nothing.

## Checking a figure in the browser: query the figure, not `svg`

`oku done` already opens the page; this is for digging further by hand.

The kit paints its own inline SVGs as chrome - copy buttons, wrap
toggles, table view switches, the filter icon - and they are typically
14x14. `container.querySelector('svg')` therefore returns a **button
icon**, not your figure, whenever the container holds a code block or a
table first. Concluding "the figure did not render" from that is a
measurement that answered a different question, and it costs a page
restructure to fix nothing.

Query the figure's own host and assert on content, not on presence:

```js
// mermaid: the kit wraps the rendered SVG in .okd-render
const svgs = [...el.querySelectorAll('.okd-render svg')];
svgs.map(s => ({ w: s.getBoundingClientRect().width,
                 nodes: s.querySelectorAll('.nodeLabel').length,
                 label: s.textContent.includes('SomeNodeLabel') }));
```

Rules of thumb: filter by `getBoundingClientRect().width > 100`; assert a
node/label count above zero, not just that an element exists; open every
`<details>` (`d.forEach(x => x.open = true)`) and wait ~2.5s before
measuring, because mermaid renders lazily; and check for a **marker
string you put in the source**, so a stale render cannot pass.

Established by running it (2026-08-18, oku 0.6.5, kit 2026-08-17-r43):
`code`, `table`, `chart` and `diagram` blocks **all render correctly**
inside `oku-info-tip.content`. A figure that looks missing there is a
measurement error until a minimal reproduction says otherwise.

## Reporting an oku defect

Confirmed defects go to `~/dev/mmdemirbas/oku/BUGS.md`, newest
first, in the schema its header states: symptom, minimal reproduction,
expected vs actual, where the failure was localised, and - kept separate
- what was *observed* versus what was *inferred from reading source*.

Build the minimal reproduction inside `oku` first and confirm the
failure there. A defect that only appears in a large page is not
localised yet, and an entry written from a large page usually describes
the wrong thing. If the reproduction renders correctly, there is no
entry to write.

## A page whose subject is a history

One finding a correct document can earn: `process-breadcrumb`. This
skill's own vocabulary is rounds, and a report that corrects an earlier
round has to cite it by name. A page whose SUBJECT is a history — that
report, an audit, a changelog — sets `documents_history: true` in its
front-matter. It exempts that one rule on that one page; every other
check, `placeholder-text` included, still applies. Do not reach for it
to silence a breadcrumb in a page that documents current behaviour —
there the warning is right and the sentence is the thing to fix.

## Steps that became checks

The density gate is the linter's job, not yours. `oku check` reports
`prose-only-section` for any section with three or more paragraphs and
nothing for the eye — a callout does not count, and an image on its own
line does. It also reports `redundant-meta` for a field that repeats
another, `island-hand-styled` for an island carrying hardcoded colour,
`accent-divergence` for a tree with no colour convention, `group-of-one`
for a compare-grid / step flow / KPI grid / chart grid holding a single
member, `figure-restates-headings` for a diagram whose boxes are the
page's own section titles, `heading-too-deep` for a heading below H4,
`hand-written-chrome` for an island writing `<page-chrome>`,
`<page-toc>`, `<main>` or `<body>`, `autoplay` for media that plays on
its own, and `hand-set-derivable` for a front-matter field the build
supplies. Run it and fix what it names; that removes the whole class of
judgement calls that used to sit here as a checklist.

Anchors and placeholders were on this list and are checks now
(`unresolved-anchor`, `placeholder-text`); opening the page, narrow
width and empty figures are `oku verify`. A step you have to remember is
a step that gets skipped.

What the linter cannot decide, and you still have to: does the figure
carry the point when you cover the prose; is the visual vocabulary
varied; and is any hand-drawn figure robust (the two-pass test in
`islands.md`, in a real browser at 360px).

## A long reference document

**Heavier (long reference documents):**

1. Toggle the theme; nothing strobes, and any island or hand-drawn SVG
   stays legible — confirm its fills and strokes read CSS variables
   rather than hardcoded hex.
2. Does the figure carry the point when you cover the prose?
3. `oku verify --webkit` when the reader is on a phone.
4. Mermaid blocks re-render correctly after a theme toggle.
5. Take screenshots in both modes for the user.

Not on this list any more: blocking the CDN (mermaid and Prism are
vendored — `test_vendor_offline.py` asserts a built page draws with
every origin refused), and "disable JavaScript; the body is still
readable". The second was never true: renderer.js builds the DOM, so a
no-JS page measures 0 characters of body text. Asking for a check that
cannot pass teaches you to report passes you did not get.
