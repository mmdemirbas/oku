---
title: When a check fails or a figure looks missing
summary: Recovery from oku check failures, querying a figure in the browser, reporting an oku defect.
---

> [!TLDR]
> Read this when `oku check` fails and the message is not enough, or when
> a figure looks missing. `SKILL.md` keeps the commands every page needs.

## What the check covers

`oku check` after every edit also applies to:

- Page sources under `docs/*.md` and any starter / template. Typed
  fence payloads all validate against the same schema; the strict-GFM
  subset and HTML-island audit run in the same pass.
- Skill-file authoring (this file): not subject to the check, but if
  you touch the kit's schema itself, ALSO re-run check across the
  repo's existing pages.

## Recovering from a failure

Failure recovery rules:

- `additionalProperties: false` failures usually mean a typo'd key or
  a property name that belongs on a different block kind. The message
  names the offending key and the missing one — read it before doing
  anything else. `oku spec <kind>` prints a correct payload to compare
  against; never re-derive the shape from the schema.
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

Anchors and placeholders were on this list and are checks now
(`unresolved-anchor`, `placeholder-text`); opening the page, narrow
width and empty figures are `oku verify`. A step you have to remember is
a step that gets skipped.

## A long reference document

**Heavier (long reference documents):**

4. Mermaid blocks re-render correctly after a theme toggle.
5. Take screenshots in both modes for the user.

Not on this list any more: blocking the CDN (mermaid and Prism are
vendored — `test_vendor_offline.py` asserts a built page draws with
every origin refused), and "disable JavaScript; the body is still
readable". The second was never true: renderer.js builds the DOM, so a
no-JS page measures 0 characters of body text. Asking for a check that
cannot pass teaches you to report passes you did not get.
