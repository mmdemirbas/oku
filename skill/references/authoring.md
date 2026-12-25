---
title: Authoring details
summary: File links with line ranges, the rail, and what mermaid and Prism do by themselves.
---

> [!TLDR]
> Read this when a file link needs a line range or does not resolve, or to
> see what the kit does with headings, figures and code.

## File links: the check, the path and the line range

`oku check` says `path-in-code-span` at **warning**
when it finds a span naming a file that is really there, and **`oku
check --fix` rewrites every one of them** — in prose, in GFM cells
and inside `oku-*` payloads alike. Reach for the chip while
writing; run `--fix` over a page you have converted from somewhere
else. The path resolves against the page's directory first, then
the project root, so the root-relative spelling prose already uses
works. A line or a range goes after a colon — `[`cli.py:120`](#f/src/oku/cli.py:120)`,
`#f/…:120-140` — the way a compiler prints it: the card previews
those rows and the viewer opens on them, so a sentence about one
function points at that function rather than at the top of a
2,000-line file. The bytes travel inside the page, so the file must
be inside the project and under the size cap; `oku check` reports
both, and a line past the end of the file.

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

## Mermaid and Prism are already handled

The kit lazy-loads both and re-renders Mermaid on a theme toggle,
caching the source so a re-render never reads an emptied node. Write a
`mermaid` fence or a fenced code block with a language; there is
nothing to wire.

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
