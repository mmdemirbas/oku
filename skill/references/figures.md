---
title: Judging a figure
summary: What a figure has to do, and three ways one fails.
---

> [!TLDR]
> Read this when a figure feels weak, when two shapes compete, or when the
> sections start to look alike. The tier table is in `SKILL.md`.

## What a good figure does

Three properties separate a figure that does the work from one that
merely occupies the space. Aim for all three; accept two.

1. **It shows the whole at a glance.** The reader sees the shape of
   the answer before reading a single label — which bar is tallest,
   where the line turns, which box everything flows into. A figure
   that has to be read left-to-right like a sentence has not bought
   anything over the sentence.
2. **It packs information into a small space, meaningfully.** Density
   is only a virtue when every mark is carrying a value: position,
   length, angle, colour scale, containment. Twelve numbers in one
   sparkline beats twelve tiles. Twelve *labels* in one diagram is
   just a list drawn sideways.
3. **It tells the story without stopping the reader.** No legend to
   decode before the point lands, no mental arithmetic, no "compare
   the third row against the seventh". If the reader has to *work* the
   figure out, the figure is the work, not the answer.

## How figures fail

**The repetition test:** are you producing the same shape (table,
KPI grid, callout) for every section? Vary the visual vocabulary so
each section gives the eye fresh information. A document that's "just
tables" is not visually richer than one that's "just paragraphs".

**The pretty-prose trap:** colored callouts, status pills, and KPI
tiles dressed around paragraphs are the most common failure mode.
They feel visual to the writer (because adding them was an extra
step) and read as decorated text to the reader. Test by removing
the prose around them — is the surviving thing self-explanatory? If
not, you've decorated text, not built a visual.

**Two of these are decidable, so `oku check` enforces them:**
`figure-restates-headings` fires when a diagram's boxes are the page's
own section titles, and `group-of-one` fires on a compare-grid, step
flow, KPI grid or chart grid carrying a single member — a primitive
whose entire job is the relationship between members, used where there
is no second member. The rest of this section needs your judgement and
no linter will do it for you.
