---
title: Reference
eyebrow: Reference
subtitle: Everything an author needs in one page — project setup, page anatomy, every primitive with its JSON shape and a live example, per-page metadata, build outputs.
date: 2026-05-18
order: 20
facts: Written in=Markdown; Read as=HTML; Checked by=oku check
summary: Project setup, page shape, every primitive with JSON shape + live example, metadata, build outputs.
---

> [!TLDR]
> Set up a project once, then write markdown pages. A page is front matter plus a markdown body, and each kit primitive is a typed `oku-*` fence holding one JSON object. This page documents the primitives (inline, prose, emphasis, layout, visual) with their JSON shapes, per-page metadata, and the build outputs.
>
> - Setup · oku init creates _oku symlink + an index.html stub. One-time per project.
> - Page · front matter (title, summary, order, parent) + a GFM body; each `## Heading {#id}` opens a section. Older JSON pages still render, and oku migrate turns one into markdown.
> - Inline · glossary-term, ext-ref, code, em, strong, link
> - Prose · paragraph, heading, list, code, annotated-code
> - Emphasis · callout, insight, info-tip
> - Layout · tldr, kpi-grid, table, compare-grid, step-flow
> - Visual · chart (scatter / line / area / bubble / quadrant / bar / stacked-bar / grouped-bar / donut), diagram, live-snippet
> - Build · oku build → dist/standalone/ (single files) and dist/site/ (+ manifest, llms.txt, Pagefind)

## Project setup {#setup}

One-time per project. Links the kit so pages can reference _oku/chrome.js and friends without copying anything.

```bash
cd path/to/your-project/docs
oku init     # creates _oku symlink + index.html in cwd

# Optional: drop a starter page into the docs root
# (The starter pair ships inside the html_doc package — for a
# git checkout it lives at src/html_doc/templates/starter.json.)

cd ..
oku serve    # http://localhost:9876 with live reload
```

After init, your project has a `docs/_oku/` symlink pointing at the kit repo. Every page references the kit via `<script src="_oku/chrome.js">` and `<link href="_oku/chrome.css">` — no copies, no version drift. Update the kit in one place and every project picks it up.

> [!NEUTRAL] kit.json — declare your project
> Each project's docs/kit.json picks which glossary domains to activate, the preferred language, and any project-local glossary or ext-ref overrides. The kit ships starter domains (data-platforms, web, ai-llm) — pick whichever fit. The glossary page covers domain selection in detail.

## Anatomy of a page {#anatomy}

A page is one markdown file: YAML front-matter, then a GFM body. There is nothing else to keep in step — no wrapper, no build step for the content, no second copy of the page in another format. GitHub renders the same file as ordinary markdown; the kit renders it with the chrome.

````markdown
---
title: My note
summary: One line describing the page.
order: 10
---

> [!TLDR]
> What a reader who stops here should leave with.

## Overview {#overview}

Plain prose, with *emphasis*, `code` and a [link](other.md).

```oku-chart
{"type":"bar","rows":[{"label":"before","value":31},{"label":"after","value":74}]}
```

*An italic line right after a figure is its caption.*
````

Three things in that file are the whole format:

- **Front-matter is metadata, never content.** `title` is required; `summary` is the one other field worth writing on most pages. [Per-page metadata](#metadata) has the rest, and `oku spec front-matter` prints the list the code itself reads.
- **`##` opens a section**, and `{#id}` pins its anchor. Left off, the id is slugged from the title — fine until the title changes or the page is translated, because `slugify` strips non-ASCII and a translated heading has to carry its original's id verbatim.
- **A primitive is a typed fence** whose body is one compact JSON object. `oku spec` lists them; plain `mermaid` works too, and GitHub draws that one natively.

> [!TIP] Why summary matters
> `summary` is surfaced in four places: the page-nav tooltip on hover, the llms.txt sitemap line for AI consumers, the Pagefind search excerpt, and the cover subtitle. Keep it one tight sentence focused on what the page contains — not a teaser.

### Older pages: JSON {#json-pages}

A page written before the markdown format keeps rendering, indefinitely and without a flag: v2 (`k` / `t` / `m` / `b`) natively, v1 (`kind` / `title` / `blocks`) through an in-memory shim. `oku migrate <path>` converts one to a `.md` source when you want it converted — deterministic, and it removes the `.json` it replaced. New pages are markdown; the JSON path is for what already exists.

### Existing markdown drops in {#markdown-sources}

Existing `.md` files anywhere under the docs root are first-class pages — they appear in the site tree, render with the kit's TOC + chrome, and survive `oku check / build / serve` alongside JSON pages. You don't have to convert anything before adopting the kit; existing Markdown documentation drops in unchanged.

#### Markdown → kit conversion

Every Markdown construct maps to a specific kit block or inline node. The table is the source of truth — same row order the converter walks the parse tree.

```oku-table
{"headers":["Markdown","Becomes"],"rows":[["YAML front-matter (`--- ... ---`)","`page.title` + `page.meta`"],["ATX heading H1","`page.title`"],["ATX heading H2","`section` (id auto-slugged from title)"],["ATX heading H3 / H4","`heading` block inside the active section"],["Paragraph with `**bold**` / `*italic*` / `~~strike~~` / `` `code` `` / `[text](url \"title\")` / `![alt](src)` / `<https://auto.link>`","`paragraph` + inline nodes"],["Backslash escape (`\\*`, `\\[`, `` \\` ``)","the literal character — emphasis does not fire"],["Character reference (`&amp;`, `&mdash;`, `&#8594;`)","the decoded character"],["Hard line break (two trailing spaces, or a trailing `\\`)","`<br>` inside the paragraph"],["Reference-style links `[text][label]` + `[label]: url`","link inline node"],["Footnotes `[^id]` + `[^id]: …`","Numbered superscript + a 'Footnotes' section"],["Definition list (`term\\n: definition`)","`<dl>` via html-inline"],["Inline HTML allowlist (`a, code, em, strong, span, sup, sub, br, mark, kbd, samp, del, ins, abbr`)","html-inline pass-through"],["Fenced code block (` ```lang `)","`code` (language preserved)"],["Fenced `mermaid` block","`diagram` (rendered via the kit's diagram primitive)"],["Unordered + ordered lists, nested","`list` (with html-inline children)"],["Blockquote (`>`)","`<blockquote>` behind a grey rule, and a last line starting with a dash (`> — A. Reader`) becomes who said it, on a line of its own; a GFM alert (`> [!NOTE]`, `[!TIP]`, `[!WARNING]`, `[!CAUTION]`, `[!IMPORTANT]`, plus the kit's `[!TLDR]`) becomes a `callout` of that type"],["GFM pipe table","`table`"],["Thematic break (`---`, `***`, `___`)","`<hr>`"]]}
```

> [!INFO] Relative .md links rewrite to .html
> `[overview](other.md#section)` in a Markdown page becomes `other.html#section` at render time, so links between .md pages work the same as between .json pages. Absolute URLs (http, https, mailto), fragment-only refs (`#section`), and absolute paths (`/x`) pass through unchanged.

### Markdown viewer {#markdown-viewer}

A link that still says `.md` when the reader clicks it opens in the kit's read-only viewer instead of handing them to the browser's plain-text rendering of the file.

<div class="callout tip">
<h4>Try it</h4>
<p><a href="reference.md">Open this page's own Markdown source</a>. The link is written inside an HTML island, which is why it reaches you still saying <code>.md</code> — a relative link in prose would have been rewritten to <code>reference.html</code> and taken you to the page you are already on.</p>
</div>

The viewer opens over the page, which never navigates, and fills the window. It carries the file's full path — one click copies it — the front-matter `title` and `summary`, the rendered document, and a **Source** pane holding the exact bytes with a copy button. **Open file** opens it in a new tab: as its built page when the file is a page of this tree, as the file itself otherwise. **Open in editor** hands the file to VS Code, IntelliJ IDEA or Zed through the URL scheme each one registers when installed. Nothing picks the editor for you: the first time it is a list, and the editor you pick becomes a one-click button. It appears only where the file's full path is known (a standalone page inside its build tree, or `oku serve` on loopback), because only there is the file on your own disk. IntelliJ is listed on macOS only, the one platform where its `idea://` link opens a file, and VS Code asks before opening a local path until you allow it. A file opened from inside a viewed file opens on top of it, with the trail in the bar: the back button (or Alt+Left) returns to the file before, with its place kept, and a name in the trail jumps to it. A `.md` link inside a viewed file is read from that file's place, as a browser would: a page of this tree opens as that page, any other file opens on top in the viewer. Escape, the backdrop and the close button dismiss the whole trail.

Which links reach it follows from the rewrite above. A *relative* link written in prose becomes `.html`, because that file is a page in this tree and the whole page beats a file viewer. What the rewrite deliberately leaves alone is what the viewer gets:

```oku-table
{"headers":["Link","Reaches the reader as","Opens"],"rows":[["`[plan](notes/plan.md)` in prose","`notes/plan.html`","the rendered page"],["`[plan](/notes/plan.md)` in prose","`/notes/plan.md`","the viewer"],["`<a href=\"notes/plan.md\">` in an island","`notes/plan.md`","the viewer"],["`[spec](https://example.com/s.md)`","unchanged","the other site, in a new tab"]]}
```

A plain left-click only. Cmd / Ctrl / Shift / middle-click, a `target`, and `download` all mean *give me the file, not your reading of it*, and keep the browser's behaviour.

**The viewer renders a document; it does not run one.** A `<script>`, an `on*` handler, a `javascript:` destination, a framing element (`iframe`, `object`, `embed`) and a `<link>` are removed before the file reaches the page, and the viewer says how many went — Source still holds every byte. A `<style>` is kept and confined: it is wrapped in one CSS nesting block keyed to the viewer, so the document keeps its own styling and a rule naming `body`, `html` or `:root` reaches nothing — those three are the page the reader is on, and `body { display: none }` in a linked file used to blank it with no control left to undo it. An HTML island in a *page* is unaffected and keeps full capability: the author wrote it into their own page. A linked file is a different thing, and the difference is who reviewed it. Diagrams, charts and live snippets draw as they always do, because their payloads travel in `text/x-mermaid`, `text/x-code` and `application/json` holders, which are data. An author who wants a live island in a document makes that document a page.

The three ways a page is published reach the file differently, and the reader cannot tell which one ran:

```oku-table
{"headers":["Opened from","How the file is read"],"rows":[["`oku serve`","fetched from the dev server"],["`dist/site/`","fetched — the build copies each `.md` source next to its `.html`"],["`dist/standalone/` over `file://`","read from a map inlined into the HTML at build time"]]}
```

The `file://` case is why the build is involved at all: a page on a `file://` origin cannot read the file sitting next to it, so `oku build` inlines every `.md` its pages link to, keyed by the href as authored. A link the build could not resolve — missing, outside the tree, or over 512K — is reported at build time rather than failing in front of a reader.

> [!NEUTRAL] Every Markdown file is a page by default
> README.md, CHANGELOG.md, CLAUDE.md, AGENTS.md, LICENSE.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md and any other `.md` the walker reaches all surface as pages. Hide one by moving it under a SKIP_DIRS subdirectory (`dist/`, `_oku/`, `.git/`, `.venv/`, `node_modules/`, `templates/`, `_internal/`).

## Prose primitives {#prose}

paragraph, heading, list, code — the four building blocks of any prose section. Used together they cover ~80% of typical content.

### paragraph {#paragraph}

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"paragraph\", \"content\": [\n  \"Plain prose with a \",\n  { \"kind\": \"strong\", \"text\": \"bold token\" },\n  \" and a \",\n  { \"kind\": \"code\", \"text\": \"code\" },\n  \" span.\"\n] }","lang":"json"},"output":"Plain prose with a **bold token** and a `code` span."}
```

### heading {#heading}

Sub-headings inside a section. `level` is 3 or 4 (h1 = page title, h2 = section title — both produced automatically). Optional `id` for permalinks; auto-slugified if absent.

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"heading\", \"level\": 3, \"title\": \"Sub-heading\", \"id\": \"sub\" }","lang":"json"},"output":"### Sub-heading {#heading-sample-3}"}
```

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"heading\", \"level\": 4, \"title\": \"Sub-sub-heading\" }","lang":"json"},"output":"#### Sub-sub-heading {#heading-sample-4}"}
```

### list {#list}

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"list\", \"style\": \"bullet\", \"items\": [\n  \"Plain string item.\",\n  [\"Or an array with \", { \"kind\": \"code\", \"text\": \"inline\" }, \" nodes.\"]\n] }","lang":"json"},"output":"- Plain string item.\n- Or an array with `inline` nodes."}
```

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"list\", \"style\": \"numbered\", \"items\": [\"step 1\", \"step 2\", \"step 3\"] }","lang":"json"},"output":"1. step 1\n2. step 2\n3. step 3"}
```

### code {#code}

Code blocks. `language` is informational; the renderer puts a `language-*` class on the inner `<code>` so Prism (loaded lazily from CDN) highlights on demand. The runtime then adds a gray gutter with line numbers and — for brace languages — a click target on each foldable region's opening line. In a `diff` block, a deleted and an added line each have a band with an edge in a colour of their own, the same on every page whatever its accent, and the `-` or `+` in front is bold.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"code\",\n  \"language\": \"python\",\n  \"source\": \"def hello():\\n    print('world')\"\n}","lang":"json"},"output":"```python\ndef hello():\n    print('world')\n```"}
```

The fence's info string says two more things, and GitHub ignores both, so the source still reads there. `title="src/rooms.py"` puts the file's name in the block's header. `{2-3}` marks lines: a list of lines and ranges, `{1,4-6}`, counted from 1.

```oku-example
{"code":{"k":"code","src":"```python title=\"src/rooms.py\" {2-3}\ndef book(room, night):\n    with lock(room.no, night):\n        if room.taken(night):\n            raise Taken(room.no)\n        return Booking(room.no, night)\n```","lang":"markdown"},"output":"```python title=\"src/rooms.py\" {2-3}\ndef book(room, night):\n    with lock(room.no, night):\n        if room.taken(night):\n            raise Taken(room.no)\n        return Booking(room.no, night)\n```"}
```

For a change, name the language on the `diff` fence: `lang=python`. Each side keeps its own colours, a removed and an added line have their bands, and the header counts them. The signs stand in a column of their own and are not part of the text. The line numbers are the file's: the old one for a removed line, the new one for the rest, starting where a `@@` line says. The copy button gives the code as it is after the change. A bare `diff` fence, with neither key, stays a patch, and its copy button gives the patch.

```oku-example
{"code":{"k":"code","src":"```diff lang=python title=\"src/rooms.py\"\n def book(room, night):\n-    if room.taken(night):\n-        raise Taken(room.no)\n-    return Booking(room.no, night)\n+    with lock(room.no, night):\n+        if room.taken(night):\n+            raise Taken(room.no)\n+        return Booking(room.no, night)\n```","lang":"markdown"},"output":"```diff lang=python title=\"src/rooms.py\"\n def book(room, night):\n-    if room.taken(night):\n-        raise Taken(room.no)\n-    return Booking(room.no, night)\n+    with lock(room.no, night):\n+        if room.taken(night):\n+            raise Taken(room.no)\n+        return Booking(room.no, night)\n```"}
```

`oku check` reports a marked line the block does not have, a `diff` with a language and nothing changed in it, and a key one letter off (`code-info`). A note about one line is [annotated-code](#annotated-code) with `"notes":"under"`.

### annotated-code {#annotated-code}

Numbered code annotations. Markers like `(1)` / `(2)` inside the source become circular accent chips, paired with a numbered side panel. Hovering a chip drops a tooltip BELOW the line (never blocking the code) and highlights the line it points at. Click to jump between chip and panel item. A comment that holds nothing but markers, `# (1)` or `// (1)`, goes away with them, on the page and in what the copy button gives.

Each annotation can also declare `lines` (a 1-based line spec — `"3"`, `"1-3"`, `"1,5-7"`) to mark a range or set, and / or `match` (string or array) to highlight specific substrings on hover. When `lines` is set and no inline `(N)` marker is present, the chip auto-places at the start of the first listed line — the source stays clean.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"annotated-code\",\n  \"language\": \"javascript\",\n  \"source\": \"const x = 1; // (1)\\nfunction greet(name) {\\n  return `Hello, ${name}!`;\\n}\",\n  \"annotations\": [\n    { \"id\": 1, \"content\": \"<code>const</code> creates a block-scoped binding.\" },\n    { \"id\": 2, \"content\": \"Function body — highlights lines 2-4.\", \"lines\": \"2-4\" },\n    { \"id\": 3, \"content\": \"Template-literal interpolation.\", \"match\": \"${name}\" }\n  ]\n}","lang":"json"},"output":{"k":"annotated-code","src":"const x = 1; // (1)\nfunction greet(name) {\n  return `Hello, ${name}!`;\n}","lang":"javascript","annotations":[{"id":1,"content":"<code>const</code> creates a block-scoped binding."},{"id":2,"content":"Function body — hovering this chip highlights lines 2-4 in the gutter.","lines":"2-4"},{"id":3,"content":"Template-literal interpolation — hovering this chip highlights the <code>${name}</code> substring.","match":"${name}"}]}}
```

`"notes":"under"` turns the annotations into a reviewer's notes: each one stands under the last line it is about, in full view, with no chip and no list. A note may have a `title` and a `tone` (`note`, `warning`, `danger`, `success`), the colour of the dot beside the title. `title`, `marks` and `"diff":true` on the block are what the [code fence](#code) has. `lines` counts the lines of `src` as written, from 1, in a diff too. The copy button leaves the notes out.

```oku-example
{"code":{"k":"code","src":"{\n  \"lang\": \"sql\",\n  \"title\": \"src/rooms.sql\",\n  \"diff\": true,\n  \"notes\": \"under\",\n  \"src\": \" SELECT room, night\\n-FROM bookings\\n+FROM bookings FOR UPDATE\\n WHERE room = 12\",\n  \"annotations\": [\n    {\n      \"id\": 1,\n      \"lines\": \"3\",\n      \"title\": \"Important\",\n      \"tone\": \"warning\",\n      \"content\": \"The rows are locked before they are read, so two people cannot book one room for the same night.\"\n    }\n  ]\n}","lang":"json"},"output":{"k":"annotated-code","lang":"sql","title":"src/rooms.sql","diff":true,"notes":"under","src":" SELECT room, night\n-FROM bookings\n+FROM bookings FOR UPDATE\n WHERE room = 12","annotations":[{"id":1,"lines":"3","title":"Important","tone":"warning","content":"The rows are locked before they are read, so two people cannot book one room for the same night."}]}}
```

### Images side by side, before and after {#images}

Images on consecutive lines stand side by side, each with its words under it: the image's title if it has one, `![alt](a.png "Words")`, and its alt text if not. Three share a row, four go two by two, and on a phone they are never more than two in a row. An italic line under the group is the caption of the whole group, and `{#id}` after it makes it a numbered figure. A blank line between two images keeps them one under the other, as before.

```oku-example
{"code":{"k":"code","src":"![The square, used as a car park](img/square-before.svg)\n![The square with trees and a pool](img/square-after.svg)","lang":"markdown"},"output":"![The square, used as a car park](img/square-before.svg)\n![The square with trees and a pool](img/square-after.svg)"}
```

Two pictures of the same place answer "what changed?" faster on top of each other. Open the two alt texts with `Before |` and `After |`, and the reader drags the line between them, or moves it with the arrow keys. `Önce |` / `Sonra |` and `Old |` / `New |` work too. Any other label takes two bars on both images, `2019 || The square`, so a single `|` in an ordinary alt text opens nothing. Paper has nothing to drag: a printed page shows the two side by side.

```oku-example
{"code":{"k":"code","src":"![Before | The square was a car park](img/square-before.svg)\n![After | Trees and a pool](img/square-after.svg)","lang":"markdown"},"output":"![Before | The square was a car park](img/square-before.svg)\n![After | Trees and a pool](img/square-after.svg)"}
```

GitHub draws the same two lines as two images. `oku check` reports labelled images that will not open as a pair, because a blank line parts them or a label is missing (`image-pair`), and a pair whose shapes differ, where nothing lines up under the line (`image-pair-shape`).

### math {#math}

A formula, drawn by KaTeX. A ```` ```math ```` fence is a display formula, set on its own line and centred. Inside a sentence, `$…$` is an inline formula and `$$…$$` a display one. GitHub draws both forms too, so the source stays portable.

A `$` is usually money, so a formula has to look like one. The opening `$` is followed by a character that is not a space, the closing `$` follows one, and no digit comes straight after the closing `$`. A `$` before punctuation and `${` never open a formula. `\$` is a literal dollar sign, and a `$` inside a code span is code. So `$5 and $10`, `$10-$20` and `${HOME}` stay prose.

KaTeX loads only on a page that has a formula, from the kit's vendored copy (one pinned release, its fonts included, so formulas draw offline). Formulas use the text colour, so they follow the theme. `oku check` reports a formula KaTeX will refuse at its line: unbalanced braces or environments are `math-invalid`, and a command KaTeX does not define is `math-unknown-command`. A formula that still fails in the browser shows its source in place and raises a warning in the indicator.

```oku-example
{"code":{"k":"code","src":"```math\n\\int_0^1 x^2\\,dx = \\frac{1}{3}\n```\n\nThe energy is $E = mc^2$, and $a_n = \\sum_{k=1}^{n} \\frac{1}{k^2}$ converges. It costs $5 and $10 — money stays prose.","lang":"markdown"},"output":"```math\n\\int_0^1 x^2\\,dx = \\frac{1}{3}\n```\n\nThe energy is $E = mc^2$, and $a_n = \\sum_{k=1}^{n} \\frac{1}{k^2}$ converges. It costs $5 and $10 — money stays prose."}
```

A display formula with an id is numbered. Write the id in the fence's info string, ```` ```math {#eq-energy} ````, and the formula gets "(N)" at the right edge of the column, on its own count in document order. A formula with no id takes no number and no count, because a number nobody refers to is noise. `[](#eq-energy)` elsewhere on the page says "(1)", like a figure reference says "Figure 1", and it may come before the formula. The number is the same word in every language, so nothing is translated. The id shares the namespace of heading and figure ids, and a reference to an id that is not on the page is `xref-dangling` in `oku check`. In a JSON payload the block takes `"id"`.

```oku-example
{"code":{"k":"code","src":"Mass and energy are one quantity, as [](#eq-ref-energy) says.\n\n```math {#eq-ref-energy}\nE = mc^2\n```","lang":"markdown"},"output":"Mass and energy are one quantity, as [](#eq-ref-energy) says.\n\n```math {#eq-ref-energy}\nE = mc^2\n```"}
```

## Emphasis primitives {#emphasis}

callout, insight, info-tip — three ways to highlight content with different weight. Match weight to reader signal.

### callout {#callout}

Block-level themed note. `type` picks the colour band: `warn` / `warning` / `caution` (amber), `danger` (red), `success` / `tip` (green), `info` / `note` (accent blue), `neutral` (gray, default). Optional `title`. `content` is richString. Optional `bind` pairs this callout with another block of the same bind key — hovering one flashes the other (see Cross-cutting › Synced hover pairs).

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"warn\",\n  \"title\": \"Watch the lock\",\n  \"content\": \"Compaction holds a metadata lock; long jobs block writers.\"\n}","lang":"json"},"output":"> [!WARN] warn\n> Yellow-bordered, used for caveats."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"danger\",\n  \"title\": \"danger\",\n  \"content\": \"Red-bordered, used for breaking changes or risks.\"\n}","lang":"json"},"output":"> [!DANGER] danger\n> Red-bordered, used for breaking changes or risks."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"success\",\n  \"title\": \"success\",\n  \"content\": \"Green-bordered, used for confirmations.\"\n}","lang":"json"},"output":"> [!SUCCESS] success\n> Green-bordered, used for confirmations."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"neutral\",\n  \"title\": \"neutral\",\n  \"content\": \"Gray-bordered, used for general notes.\"\n}","lang":"json"},"output":"> [!NEUTRAL] neutral\n> Gray-bordered, used for general notes."}
```

### insight {#insight}

A pull-quote for a key takeaway. A bold sentence on a grey card, the same in every section, so it is never taken for a warning — used to mark the one sentence per section worth slowing down for.

```oku-example
{"code":{"k":"code","src":"{ \"kind\": \"insight\", \"content\": \"The catalog is the locking primitive. Snapshots are the multi-version mechanism.\" }","lang":"json"},"output":{"k":"insight","b":"The catalog is the locking primitive. Snapshots are the multi-version mechanism."}}
```

### info-tip {#info-tip}

Native `<details>` in disguise — collapsed by default, expand on click. Use to defer optional depth without disrupting the skim path. `content` is an array of the same things a page body holds: markdown strings for prose, typed blocks for anything else.

```oku-example
{"code": {"k": "code", "src": "{\n  \"summary\": \"How the lock actually works\",\n  \"content\": [\n    \"Two writers race on the same key. The second read lands before the first write, so the update is lost with no error.\",\n    { \"k\": \"code\", \"src\": \"with lock(key):\\n    state = read(key)\", \"lang\": \"python\" }\n  ]\n}", "lang": "json"}, "output": {"k": "info-tip", "summary": "How the lock actually works", "content": ["Two writers race on the same key. The second read lands before the first write, so the update is lost with no error.", {"k": "code", "src": "with lock(key):\n    state = read(key)\n    write(key, mutate(state))", "lang": "python"}]}}
```

## Structured-layout primitives {#layout}

tldr, kpi-grid, compare-grid, step-flow — when prose isn't the right shape.

### tldr {#tldr}

Top-level only. Highlighted opener box with optional `title`, a `summary` line, and `bullets` — each bullet is rich-text.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"tldr\",\n  \"summary\": \"One-sentence essence.\",\n  \"bullets\": [\n    \"Three to five concrete points.\",\n    \"Each bullet may include inline kinds like glossary terms.\"\n  ]\n}","lang":"json"},"output":"> [!TLDR] TL;DR (example)\n> One-sentence essence. The summary line is bigger than bullets and reads first.\n>\n> - Three to five concrete points.\n> - Each bullet may include inline kinds like glossary terms or links.\n> - Top-level placement is the canonical use; this one sits inline as a sample."}
```

### kpi-grid {#kpi-grid}

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"kpi-grid\",\n  \"tiles\": [\n    { \"num\": \"17\",   \"label\": \"Primitives\" },\n    { \"num\": \"JSON\", \"label\": \"Source\" },\n    { \"num\": \"0\",    \"label\": \"Build steps for content\" }\n  ]\n}","lang":"json"},"output":{"k":"kpi-grid","tiles":[{"num":"17","label":"Primitives"},{"num":"JSON","label":"Source"},{"num":"0","label":"Build steps for content"}]}}
```

### compare-grid {#compare-grid}

Side-by-side cards. `verdict` is `good`, `bad`, or `neutral` — sets the top-border color. Two cards stand side by side and three in one row; past that they go two by two, and a last one alone fills its row. On a phone they stack.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"compare-grid\",\n  \"cards\": [\n    { \"verdict\": \"bad\",  \"title\": \"Before\", \"content\": \"...\" },\n    { \"verdict\": \"good\", \"title\": \"After\",  \"content\": \"...\" }\n  ]\n}","lang":"json"},"output":{"k":"compare-grid","cards":[{"t":"Authored HTML (v1)","b":"Hand-written tags. Tree-edits via string ops. AI tooling brittle.","verdict":"bad"},{"t":"Authored JSON","b":"Structured tree. Atomic edits. JSON.parse is the contract.","verdict":"good"}]}}
```

Scope variant — set `verdict` to `in` (green border) or `out` (muted), and use `items` for a bullet list inside the card. `content` and `items` can coexist — content renders first, items below.

Set `"preview": true` on the grid to turn it into a **picker**: every card whose `href` is an in-page anchor grows a silhouette of the figure that follows that anchor. The picture is cloned from the rendered figure rather than authored beside it, so it can never disagree with what the reader lands on. Writing is dropped — a figure laid out for the full column is shown at roughly a quarter of it, where a label is dirt rather than text — and the card's own title carries the name. A card that links to prose, or to nothing, is left exactly as it is, so the flag is safe to set on a mixed grid. [`docs/charts.md`](charts.md) uses it for all 53 chart types.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"compare-grid\",\n  \"cards\": [\n    { \"verdict\": \"in\",  \"title\": \"v1\",     \"items\": [\"...\"] },\n    { \"verdict\": \"out\", \"title\": \"Future\", \"items\": [\"...\"] }\n  ]\n}","lang":"json"},"output":{"k":"compare-grid","cards":[{"t":"Ships now","b":"- JSON-source runtime rendering\n- Multi-domain glossary with EN/TR\n- Visual Viewport pinch-zoom fix\n- Pagefind search on built sites","verdict":"in"},{"t":"Out of scope","b":"- Markdown authoring path\n- Server-side rendering\n- Per-user authentication\n- Inline glossary editing UI","verdict":"out"}]}}
```

### step-flow {#step-flow}

Numbered cards for ordered actions, build steps, or migration paths.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"step-flow\",\n  \"steps\": [\n    { \"num\": \"1\", \"title\": \"Init\",  \"meta\": \"~1 min\", \"content\": \"oku init\" },\n    { \"num\": \"2\", \"title\": \"Author\", \"content\": \"Write the JSON page.\" }\n  ]\n}","lang":"json"},"output":{"k":"step-flow","steps":[{"t":"Init","b":"cd into your docs root, then oku init scaffolds the _oku symlink and an index.html stub there.","meta":"~1 min · one-time per project"},{"t":"Author","b":"Write a JSON page and an HTML stub side by side; the renderer fetches the JSON at load time.","meta":"iterative"},{"t":"Build","b":"oku build → dist/standalone/ (single-file HTMLs) and dist/site/ (shared-asset multi-page + manifest + llms.txt + Pagefind).","meta":"before deploy or before sharing standalone"}]}}
```

### timeline {#timeline}

An ordered sequence where each entry carries a **state**. Reach for it
when the order and the state are both part of the point: a debugging
story where a claim is later corrected, a decision log, an incident
sequence, a release history.

The neighbour is [step-flow](#step-flow), and picking the wrong one is
the usual mistake. A step-flow is a **procedure the reader is meant to
follow**, so every step is equally true. A timeline is a **record of
what happened**, and an entry on it can be a claim that was dropped —
which is why the dot carries a status and the step numeral does not.

`status` is one of `note` (default, quiet hollow dot), `done` (filled,
settled), `open` (hollow, claimed but not settled) or `dropped`
(hollow, retracted or superseded). `label` is the author's own word for
the entry — the status carries the colour, the label carries the
meaning, so `"claim #1"`, `"2026-03-04"` and `"v0.4.0"` all work
without inventing a colour each.

```oku-example
{"code":{"k":"code","lang":"json","src":"{\n  \"k\": \"timeline\",\n  \"events\": [\n    {\n      \"status\": \"open\",\n      \"label\": \"claim #1\",\n      \"t\": \"\\\"It is the engine build\\\"\",\n      \"b\": \"First read of the code. Plausible, and **unverified** — a doubt, not a finding.\"\n    },\n    {\n      \"status\": \"dropped\",\n      \"label\": \"corrected\",\n      \"t\": \"Over-stated the other way\",\n      \"b\": \"Then swung to \\\"purely our gap\\\". Also premature; the path was not instrumented yet.\"\n    },\n    {\n      \"status\": \"done\",\n      \"label\": \"verified\",\n      \"t\": \"The gap is real, and it is ours\",\n      \"b\": \"Instrumented the create path. Fixed in `e326b65`.\"\n    }\n  ]\n}"},"output":{"k":"timeline","events":[{"status":"open","label":"claim #1","t":"\"It is the engine build\"","b":"First instinct from reading the code: the vendored build must deliver the value differently. Plausible, and **unverified** — a doubt, not a finding."},{"status":"dropped","label":"corrected","t":"Over-stated, the other way","b":"Then swung to \"purely our gap, the engine is ruled out\". Also premature: the remote path had not been instrumented yet."},{"status":"done","label":"verified","t":"The gap is real, and it is ours","b":"Instrumented the create path. Our converter works *given* the metadata, but the primary API was never overridden — so the value vanished before the converter ran. Fixed in `e326b65`."},{"status":"note","label":"still open","t":"One gap sits downstream, and is not ours","b":"The persisted file omits the field even though the in-memory schema carries it. That loss is inside the vendor's commit path, after it receives a correct schema."}]}}
```

### copy {#copy}

A region the reader is meant to take away, and — when the point is an
edit rather than a quotation — the text it replaces. It exists for one
sentence a reviewer writes often: *replace this with that*.

Three formats, one source. **Markdown** is the source verbatim, so a
round trip through the clipboard changes nothing. **Plain** is the same
text with the syntax gone, for a field that takes no markup. **Rich** is
semantic HTML carrying none of this page's classes, ids or inline
styles — the target applies its own, and a copy that brought this
page's looks pasted in and follows no theme at all.

Give `before` and the two halves are diffed word by word, so the reader
sees the edit instead of two paragraphs to compare themselves.
`"diff": false` turns that off where the halves are a rewrite rather
than an edit. `formats` narrows the buttons. The `before` half always
offers plain text alone: its job is to be *found* in the target
document, and no search box takes rich text.

```oku-example
{"code": {"k": "code", "lang": "json", "src": "{\n  \"k\": \"copy\",\n  \"t\": \"Compatibility table, third row\",\n  \"before\": \"Iceberg 1.10.0 is unaffected.\",\n  \"b\": \"Iceberg 1.10.0 is affected; the fix landed on Apache main.\"\n}"}, "output": {"k": "copy", "t": "Compatibility table, third row", "before": "Iceberg 1.10.0 is unaffected.", "b": "Iceberg 1.10.0 is affected; the fix landed on Apache main."}}
```

## live-snippet {#visual}

Editable HTML/CSS/JS textarea + sandboxed iframe preview.

### live-snippet {#live-snippet}

Editable HTML/CSS/JS with sandboxed iframe preview. 220ms debounce on input. `language` is currently `html-css-js` (the only v1 mode). The Reset button restores the original `source`.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"live-snippet\",\n  \"label\": \"Edit the gradient and message\",\n  \"source\": \"<style>...</style>\\n<div>...</div>\"\n}","lang":"json"},"output":{"k":"live-snippet","src":"<style>\n  body { margin:0; height:100vh; display:grid; place-items:center;\n         background: linear-gradient(135deg, #115e59, #2dd4bf);\n         font-family: system-ui; }\n  .box { background:white; padding:20px 28px; border-radius:12px;\n         box-shadow:0 8px 24px rgba(0,0,0,0.15); }\n  h1 { margin:0 0 6px; color:#0f766e; font-size:20px; }\n  p  { margin:0; color:#475569; font-size:14px; }\n</style>\n<div class=\"box\">\n  <h1>Try the snippet</h1>\n  <p>Edit the source on the left.</p>\n</div>","label":"Edit the markup — preview updates live"}}
```

## Inline kinds {#inline}

Used inside any richString — paragraph.content, list.items[*], callout.content, etc. Mix strings with these objects in an array.

### glossary-term {#glossary-term}

Hover for a tooltip with the definition; click to pin. Resolves the `term` attribute against the active glossary domains in priority order. `in` disambiguates when two domains use the same term. `lang` overrides the project language for that instance.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"paragraph\",\n  \"content\": [\n    \"Hover \",\n    { \"kind\": \"glossary-term\", \"term\": \"ACID\", \"text\": \"ACID\" },\n    \" — click to pin; move toward the tooltip to keep it open.\"\n  ]\n}","lang":"json"},"output":"Hover [ACID](#g/ACID) — click to pin; move toward the tooltip to keep it open."}
```

### filepath {#filepath}

`[label](#f/<path>)` — a path the reader can look inside. Hover for a preview, click for the whole file, and the copy button hands over the path itself. Reach for it wherever you would otherwise have put a path in a code span; `oku check` says `path-in-code-span` when it finds one that names a real file. The label is what shows, so an author writes the path twice and the second one is what GitHub links.

The path is resolved against the page's own directory first, then against the project root — prose writes paths from the root ([`src/oku/cli.py`](#f/src/oku/cli.py)), which is how a reader would type them into an editor, and a path beside the page keeps meaning that even if a file of the same name appears at the root. An absolute path is taken as written.

A path may end in a line or a range, the way a compiler prints it: [`starter.md:3`](#f/../src/oku/templates/starter.md:3), [`starter.md:1-6`](#f/../src/oku/templates/starter.md:1-6). The card then previews the rows around that line instead of the top of the file, the viewer opens on it with the lines marked — a markdown file in its Source view, since a line number is a line of the source — and the editor link opens there too. The whole string is tried as a path first, so a file whose name really ends in `:2` stays reachable, and a page naming several lines of one file carries that file once. `oku check` says `filepath-line` when the line is past the end of the file.

Every kind opens in the same [viewer](#markdown-viewer) a prose link to a `.md` opens, filling the window, with the file's full path and a way back: a `.md` rendered, anything that reads as text as highlighted code with the language taken from the extension, an image, video or audio file as itself. A still image opened from the page itself gets the pan-and-zoom lightbox instead, where the reader wants to look closer.

Reach for it wherever you would have written the path in a code span, a table cell included — a table of files is a list of things the reader has to go and find, which is the dead end the chip exists to close. `oku check` says `path-in-code-span` at warning when a span names a file that is really there, and `oku check --fix` rewrites them: prose, GFM cells and `oku-*` payloads alike, leaving front matter, plain fences and existing links alone. Only a span holding a separator is judged, so a bare `kit.json` — the file a sentence tells the reader to create — is never mistaken for this project's own. Neither is a file you would not publish: a chip carries the file's contents into the page, so a file named like a secret (`.env`, `*.pem`, `id_rsa`) or ignored by git is left as a code span. Write the link by hand to include one.

The bytes travel INSIDE the page — the files it names, the files THOSE name, so a chip inside a viewed file opens too, and the images a viewed markdown file shows, each found from that file's own directory — which is what makes the preview work in all three delivery modes — no mode can fetch the file at read time, because the interesting references point outside the served tree and a standalone page has no origin to fetch from. That is also the limit: a file over the size cap, or one resolving outside the project root, gets a chip that names it and copies its path and says on hover why there is nothing more. `oku check` reports both, so a preview that will not open is a build-time message rather than something a reader discovers by clicking. An image a viewed file shows travels up to 2 MB each and 4 MB in all, the files nearest the page first; one past that is looked for where the page was opened.

```oku-example
{"code":{"k":"code","src":"The project's own settings live in [`kit.json`](#f/kit.json), and a new\npage starts from [`starter.md`](#f/../src/oku/templates/starter.md).\n","lang":"markdown"},"output":"The project's own settings live in [`kit.json`](#f/kit.json), and a new page starts from [`starter.md`](#f/../src/oku/templates/starter.md)."}
```

### ext-ref {#ext-ref}

Like glossary-term but for external entities (tools, papers, people). Same hover-bridge-pin behavior. Reads from `_oku/extrefs/<domain>.json` (or project kit.json overrides). Each entry has a `summary` and a `link`; the tooltip shows the name + summary, with a Learn more button to the link.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"paragraph\",\n  \"content\": [\n    \"Powered by \",\n    { \"kind\": \"ext-ref\", \"name\": \"Pagefind\", \"text\": \"Pagefind\" },\n    \" — hover for the card, click to pin, click the inline link to open in a new tab.\"\n  ]\n}","lang":"json"},"output":"Powered by [Pagefind](#x/Pagefind) — hover for the card, click to pin, click the inline link to open in a new tab."}
```

### code, em, strong, link {#code-em-strong-link}

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"paragraph\",\n  \"content\": [\n    \"Inline \",\n    { \"kind\": \"code\",   \"text\": \"build_manifest()\" },\n    \", \",\n    { \"kind\": \"em\",     \"text\": \"italic\" },\n    \", \",\n    { \"kind\": \"strong\", \"text\": \"bold\" },\n    \", and a \",\n    { \"kind\": \"link\",   \"text\": \"jsDelivr\", \"href\": \"https://cdn.jsdelivr.net\" },\n    \" link (opens in a new tab).\"\n  ]\n}","lang":"json"},"output":"Inline `build_manifest()`, *italic*, **bold**, and a [jsDelivr](https://cdn.jsdelivr.net) link (opens in a new tab)."}
```

Footnotes and reference-style links resolve across the whole page, so a definition can sit far from its use — at the end of the source, or in another block entirely. The paragraph below is live: a footnote[^ref-demo] and a [reference link][pagefind-site] rendered from the definitions at the bottom of this page.

```markdown
A claim that needs a source[^ref-demo] and a [reference link][pagefind-site].

[^ref-demo]: Definitions may appear anywhere on the page.
[pagefind-site]: https://pagefind.app "Pagefind"
```

Inline constructs nest in either order — a link inside emphasis, emphasis inside a link, a code span inside bold. Only a code span keeps a literal body, so markdown written inside backticks stays visible as source.

```oku-example
{"code":{"k":"code","src":"Nesting composes: **[a bold link](https://example.com)**, [**bold** inside a link](https://example.com), **`code` in bold**, and **bold with *italic* inside**. Inside backticks nothing is parsed: `**[a](b)**`.","lang":"markdown"},"output":"Nesting composes: **[a bold link](https://example.com)**, [**bold** inside a link](https://example.com), **`code` in bold**, and **bold with *italic* inside**. Inside backticks nothing is parsed: `**[a](b)**`."}
```

Link text may hold brackets as long as they balance, and a bare address is a link — GitHub's extended autolink. Punctuation that ends the sentence stays out of the link, a closing parenthesis joins it only when the address opened one, and the host needs a dot, so `http://localhost` stays text. An email address is a `mailto:` link the same way, bare or in angle brackets; `kisi@localhost` stays text.

```oku-example
{"code": {"k": "code", "src": "See [the 2025 study **[summary]**](https://example.com/study), or https://example.com/notes. A wiki path keeps its parentheses: https://en.wikipedia.org/wiki/Mercury_(planet).", "lang": "markdown"}, "output": "See [the 2025 study **[summary]**](https://example.com/study), or https://example.com/notes. A wiki path keeps its parentheses: https://en.wikipedia.org/wiki/Mercury_(planet)."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"paragraph\",\n  \"content\": [\n    \"Sanitised inline HTML pass-through: \",\n    { \"kind\": \"html\", \"text\": \"<kbd>Ctrl</kbd>\" },\n    \" + \",\n    { \"kind\": \"html\", \"text\": \"<kbd>C</kbd>\" },\n    \" copies a selection, with H<sub>2</sub>O as a chemistry footnote.\"\n  ]\n}","lang":"json"},"output":"Sanitised inline HTML pass-through: <kbd>Ctrl</kbd> + <kbd>C</kbd> copies a selection, with H<sub>2</sub>O as a chemistry footnote."}
```

## Per-page metadata {#metadata}

Two fields are yours to write: `title` and `summary`. Everything else
is either derived or inherited from the tree, and every one of them can
still be overridden per page when the default is wrong.

`summary` earns its place twice — it is the nav tooltip, the llms.txt
entry and the search excerpt, and it fills the cover subtitle when no
`subtitle` is set.

```oku-table
{"headers":["Field",{"label":"Who supplies it","filter":"chips","values":["Author writes","From kit.json","Derived","Optional"]},"Meaning"],"rows":[["`title`",{"value":"Author writes","values":["Author writes"]},"The page title. The only field with no sensible default."],["`summary`",{"value":"Author writes","values":["Author writes"]},"One line. Nav tooltip, llms.txt entry, search excerpt — and the cover subtitle when `subtitle` is absent."],["`order`",{"value":"Author writes","values":["Author writes"]},"Sort key in the site-tree nav. Lower sorts earlier; ties fall back to title."],["`parent`",{"value":"Author writes","values":["Author writes"]},"Page id of the parent — nests this page under it in the site tree."],["`accent`",{"value":"From kit.json","values":["From kit.json"]},"Named token (teal, amber, indigo, rose…) or any CSS colour. Set it once for the tree in `kit.json`; a page overrides only when it genuinely differs."],["`style`",{"value":"From kit.json","values":["From kit.json"]},"The page's [style](#styles): `spectrum`, `calm` or `cards`. Tree-wide in `kit.json`; a page overrides it for itself."],["`audience`",{"value":"From kit.json","values":["From kit.json"]},"Free-form reader label shown in the cover meta row. Tree-wide in `kit.json`; per-page override for the odd maintainer-facing page."],["`read_time`",{"value":"Derived","values":["Derived"]},"Estimated from the body at 220 words per minute, and omitted below two minutes. Set it to override; a hand-counted figure goes stale on the next edit."],["`updated`",{"value":"Derived","values":["Derived"]},"The file's last commit date. Deliberately not the filesystem mtime — a fresh clone would stamp the whole tree as updated today. Renders as a quiet italic line, and is suppressed when it equals `date`."],["`eyebrow`",{"value":"Optional","values":["Optional"]},"Small label above the H1. Leave it out unless it says something the nav does not already show."],["`subtitle`",{"value":"Optional","values":["Optional"]},"One paragraph under the H1. Only needed when the cover should say something other than `summary`."],["`date`",{"value":"Optional","values":["Optional"]},"Publication date, displayed verbatim — the kit never parses it."],["`facts`",{"value":"Optional","values":["Optional"]},"Up to five key facts, one quiet line on the cover. See [key facts](#facts)."],["`lang`",{"value":"Optional","values":["Optional"]},"BCP-47 code for this page — `lang: tr`. Write it when the document is in one language and its filename does not say so; a `.<code>.md` filename sets it for a translation, and that spelling only works where `kit.json` declares the codes. It reaches `<html lang>`, so it decides how `text-transform: uppercase` maps a letter (Turkish `i` is `İ` under `tr` and `I` under anything else), the voice a screen reader uses, and which string table the kit's own chrome reads. Derived when absent: the one language `kit.json` lists when it lists one (`\"languages\": [\"tr\"]` — a tree in one language, with no switch), else `en`, because the attribute has to say something for the browser to act on."]]}
```

> [!TIP] Where a default belongs
> A value that is the same on every page of a tree belongs in
> `kit.json`, not repeated in eleven front-matter blocks. A value the
> body already implies — how long the page takes to read, when it last
> changed — belongs to the build. `oku check` warns when a page sets a
> field it did not need to.

### Key facts on the cover · `facts` {#facts}

A report is opened with a question the title does not answer: is it over, how long did it take, who has it now? `facts` puts those answers on the cover, a label and a value each, in one quiet line under the title. This page's own cover carries three.

```yaml
title: Water in the north depot
facts: Status=Solved; Length=3 h 40 min; Loss=14 boxes; Owner=Depot team
```

A value that holds a `;` or a `=` needs the longer form, one fact to a line:

```yaml
facts:
  Status: Solved
  Cause: valve A=open; valve B=shut
```

A list of `- Status=Solved` works too. Keep it to five. `oku check` reports a sixth (`facts-too-many`), a piece with no label or no value (`facts-unreadable`), and a fact that says what the cover already derives, the reading time or the last-updated date (`facts-repeat-cover`). The facts are also in the search index, in the page's `llms.txt` line and in `site-manifest.json`, and a markdown file opened in the [viewer](#markdown-viewer) shows its own.

## Build outputs {#build}

oku build produces three trees under dist/, one per audience. Authors don't need to run it during dev — the runtime renderer fetches JSON directly — but build is required for search, the standalone single-file mode, and the llms.txt sitemap.

```oku-step-flow
{"steps":[{"t":"dist/site/","b":"Deployable multi-page site. Every HTML + JSON copied with directory structure preserved. Kit assets bundled at dist/site/_oku/. site-manifest.json sits at the site root, beside the copied kit — chrome.js resolves the docs root from wherever _oku/ sits and fetches it there. Drop on any static host.","meta":"humans, HTTP"},{"t":"dist/standalone/","b":"Single-file artifacts. Every HTML inlines kit JS, CSS, page JSON, glossary bundle, and the manifest as window.__okuManifest. One self-contained file per page that opens offline — email-as-attachment ready. No sidecar manifest or llms.txt needed.","meta":"humans, file://"},{"t":".md sources + dist/site/llms.txt","b":"No twin tree: the .md page sources ARE the canonical AI/LLM surface. The build drops one llms.txt sitemap (one line per page: URL + title + summary, convention from llmstxt.org) at the site root, beside the manifest.","meta":"AI / LLM consumers"}]}
```

> [!SUCCESS] Pagefind search — optional dependency
> If pagefind is on PATH (brew install pagefind, or npx pagefind), build also indexes dist/site/ into dist/site/pagefind/. Soft-fails without it. The search button in the chrome only works on built sites.

## Layout / chrome — not in the page JSON {#layout-chrome}

page-chrome, page-nav, page-toc are set in the HTML stub, not the page JSON. The stub copy-pastes from src/html_doc/templates/starter.html and you usually don't touch it.

```html
<page-chrome></page-chrome>

<div class="layout">
  <page-nav></page-nav>
  <main id="main-content"></main>
  <page-toc></page-toc>
</div>

<script>
  window.addEventListener('DOMContentLoaded', function () {
    OkuRenderer.autoBoot();
  });
</script>
```

- `<page-chrome>` — system cluster top-right (search, warning, and the presentation menu that holds text size, column width, style, theme, language and placeholders). Visual Viewport pinch-zoom tracker. In the top-left corner, beside the Contents button, a back button (`‹`) for a page opened where the browser shows none, such as an app on a phone's home screen. One press leaves the page, however many of its sections you visited. It leads to the page you came from; in a tab with no history, to the page that opened the tab or to the tree's front door. With nowhere to lead it is not drawn, and it is never drawn in a frame, where the page around it has its own way back. A Contents panel open over the page closes first.
- `<page-nav>` — boxed site-tree at the top of the Contents drawer; reads site-manifest.json (or the inline window.__okuManifest in standalone builds). Marks the active page. The Contents button in the top-left chrome strip drives it, and what it does depends on how you use it: hover and the panel appears over the page until you pick a heading or move away, leaving the measure untouched; click and it pins, insetting the column so you can read with the outline beside you and the highlight following your position. Clicking a heading in a pinned panel navigates without closing it. Below 900px there is no room to inset, so a click opens it over the page as before. When the tree has a front door (the index.html oku init writes), the label over the rows leads to it and is marked while you are on it — a tree with no index.md has no row that would. Footer at the bottom carries the kit version.
- `<page-toc>` — section-TOC stacked under the site tree inside the same left sidebar. Heading reflects the current page title; the list is built from main > section > h2/h3 after the renderer fires oku:rendered. The two lists scroll on their own and the TOC claims height first — up to 64% of the column, the tree taking the rest — so a long tree never pushes the outline of the page being read out of sight. Each tree row shows the file's name under its title. The filter beside the Contents button narrows both lists as you type: case and accents fold (`turkiye` finds `Türkiye`, `isik` finds `Işık`), a three-letter-or-longer word may match as a compact subsequence (`tkt` finds `Tüketici`), every word has to match, the matched letters are marked and each list shows how many of its entries remain. Down and Up walk the results, Enter follows the first, and Escape clears before it closes.

> [!TIP] Customizing the layout
> The kit defaults work for ~all KB pages. For one-off pages (a single-page artifact, no nav), drop the `<page-nav>` element from the stub. Without it the layout falls back to two-column (TOC on left, like v1). The renderer doesn't care; it only owns `<main>`.

### Updating the page on screen · `OkuRenderer.update` {#update-in-place}

An embedder that hands the page over again — an editor's preview, after every edit — calls `new OkuRenderer().update(page)` instead of `render(page)`. It builds the new page off screen, keeps the live node of every block whose markup did not change, and puts the block the reader was looking at back at the same height on the screen. An open `<details>`, a table's filter and view, a pinned chart reading and a diagram already drawn survive an edit to another block. Everything else is as after `render`: the title, the language, the accent and the carried files are the new page's, and `oku:rendered` fires, so the contents and the rail rebuild.

It returns `{kept, built}`, the number of blocks kept and built, or `null` for a page it refuses — not `{k: "page"}` — leaving the screen as it was. Before anything has been rendered it renders. [oku preview](cli.md#preview) writes the page to hand over beside its HTML.

### A host that opens files · `window.__okuHost` {#host}

A page shown inside an editor has a better place to open a file than the kit's viewer: the editor, on the right line. The embedder says so before the reader clicks:

```js
window.__okuHost = {
  name: 'IntelliJ IDEA',
  openFile: function (path, line, anchor) { /* open it */ return true; },
  revealLine: function (line) { /* optional: put the caret on this source line */ },
  pageTop: function (line) { /* optional: the reader scrolled; this source line is at the top */ },
};
```

The kit asks it first wherever a reader opens a file — a file chip, a link to a local `.md` — with the file's full path, the line a `#f/path:120` reference names, and the heading id a link like `other.md#setup` names (each `null` when there is none). The kit passes the id rather than a line because the line of a heading on another page is the host's to find: [oku preview](cli.md#preview) answers it. Anything but `true`, or a throw, keeps the kit's own behaviour, so a host that cannot open one file never leaves the reader with nothing. The full path is the one the viewer shows: derived on a page opened from its tree's `dist/standalone/`, stated by `oku serve` on loopback, and read from the inlined manifest's `root_abs` on a page [oku preview](cli.md#preview) wrote. A page that knows no full path never asks.

### Following an editor · `OkuRenderer.scrollToLine` {#source-lines}

Beside an editor, the page and its source scroll as one. `OkuRenderer.scrollToLine(line)` puts a source line (1-based, fractional allowed) at the top of the window; `OkuRenderer.lineAt(y)` says which source line is at a height in the window. Between two blocks the position is interpolated by line, so a long paragraph or code block scrolls through as its lines go by instead of the page jumping once per block. Both need to know where each block starts, which only a page [oku preview](cli.md#preview) wrote carries; on any other page `scrollToLine` does nothing and returns `false`, and `lineAt` returns `null`. The lines follow an edit: after [update](#update-in-place) a kept block answers with its new line.

The other direction is the host's: when it has `revealLine`, a double-click on the page hands it the source line under the pointer. Not on a link, a control or a chart, which answer a double-click of their own. When it has `pageTop`, the reader scrolling the page hands it the source line now at the top, at most once a frame, so the editor can follow. Only the reader's scrolls are reported: one `scrollToLine` made is not, or the editor would be moved to where the page landed and the two would chase each other, and neither is a scroll the page makes on its own (keeping the reader's place across an update, a deep link). A scroll counts as the reader's while a pointer is held on the page, or within a second of a wheel, key, pointer or touch on it that came after the last `scrollToLine`.

## Cross-cutting features {#cross-cutting}

Behaviors that don't introduce a new block kind but change how an existing one renders.

### Data from a file · `src` {#data-src}

An `oku-table` or `oku-chart` payload can name a `.csv`, `.tsv` or `.json` file beside the page instead of carrying its rows: `{"src":"data/orders.csv"}`. A 300-row table is then a file an editor and a diff can read, not one JSON line. The build reads the file and puts the rows into the page, so a delivered page fetches nothing. A table takes the file's first row as headers; a chart's records fill `src_field`. The worked examples are next to each primitive: [rows from a file](tables.md#tables-src) and [records from a file](charts.md#chart-src). `oku spec data` prints both forms, and `oku check` reports a file that is missing or outside the project as an error. The same holds in a markdown file the page opens in its viewer, through a `#f/` chip: the build reads that file's `src` rows from the file's own place and carries them in the page, because the viewer draws the file in the browser, where nothing can read a file. When it cannot carry them (the data file is missing, outside the project, unreadable or too large), the block draws a card that names the file and the reason.

### Continue where you left off {#resume}

A reader who leaves a long page partway through and opens it again later sees a link under the title: *Continue reading: Part 7*. A tap goes to that section; nothing moves until the reader taps, because a page opened from a URL is the page at that URL. The close button forgets the place. The place is kept per page in the browser's own storage, keyed by the page's path, so pages opened from files in one tree do not mix. It is offered only when the reader was more than a tenth of the way in, the page is several screens long, and no link or restored scroll has placed the reader already. When the section has been removed, the link offers the same fraction of the page instead, but only if the page is otherwise unchanged. Nothing to write: every page has it.

### Citation cards via ext-ref {#ext-ref-cards}

Existing `ext-ref` entries auto-promote to type-themed citation cards (paper / rfc / release / blog / other). Type is read from the extref entry or inferred from the link domain. Inline cite text inherits the type's color on its dotted underline; the hover card carries a type-tinted icon, a mono domain pill, optional author + date row, and a summary.

Inline sample — hover any reference to see the card: see [Iceberg paper](#x/Iceberg paper) for the original snapshot-isolation argument, [RFC 9457](#x/RFC 9457) for the HTTP problem-details format, and the [Iceberg 1.4 release](#x/Iceberg 1.4 release) for cross-engine sort orders.

### Collected references · `[@id]` {#references}

A page that cites sources numbers them and lists them at the end, the way a paper does — and the way paper needs, since a printed page cannot hover. The sources live in one ```` ```oku-references ```` fence, each entry with the fields an ext-ref entry has (`name`, `link`, `author`, `published`, `summary`, `type`) plus the `id` a citation names. The fence draws the list where it stands, so put it under the page's own heading for it: the heading is in the page's language and in the contents.

`[@id]` in a sentence cites a source and draws "[N]"; `[@a; @b]` cites two and draws "[1, 2]". Numbers follow the order of first citation, whatever order the fence lists the sources in. Each number links to its line in the list, the line links back to where the source was first cited, and hovering a number shows the source's card, the one an ext-ref shows. Citations work in tables and card text too. `oku check` reports a citation that names no source (`citation-dangling`; it stays literal text), a source no citation names (`reference-unused`; it stays listed after the cited ones), and one id given to two sources (`reference-duplicate`). An ext-ref (`[label](#x/id)`) stays what it was: a hover card for a source in a shared registry, with no number. Use references when the page should say where each claim comes from in a list a reader can scan or print.

````markdown
Events in a distributed system have only a partial order [@lamport78]; an HTTP error has a standard body [@rfc9457].

## References

```oku-references
{"items":[{"id":"lamport78","name":"Time, Clocks, and the Ordering of Events in a Distributed System","author":"Leslie Lamport","published":"1978","link":"https://doi.org/10.1145/359545.359563","type":"paper"},{"id":"rfc9457","name":"Problem Details for HTTP APIs","published":"2023","link":"https://www.rfc-editor.org/rfc/rfc9457","summary":"The JSON shape for an HTTP error body."}]}
```
````

Rendered — events in a distributed system have only a partial order [@lamport78]; an HTTP error has a standard body [@rfc9457], and the first source is cited again here [@lamport78; @rfc9457].

```oku-references
{"items":[{"id":"lamport78","name":"Time, Clocks, and the Ordering of Events in a Distributed System","author":"Leslie Lamport","published":"1978","link":"https://doi.org/10.1145/359545.359563","type":"paper"},{"id":"rfc9457","name":"Problem Details for HTTP APIs","published":"2023","link":"https://www.rfc-editor.org/rfc/rfc9457","summary":"The JSON shape for an HTTP error body."}]}
```

### Synced hover pairs · [data-bind] {#data-bind}

Add `bind: "step-3"` to any two blocks and they flash together when either is hovered or focused. Click one — the offscreen partner scrolls into view. One-line opt-in per pair; no kind change required.

Inline sample — hover or focus this paragraph and the callout below tints in sync. They share the same data-bind key.

> [!TIP] Paired callout
> Hovering the paragraph above lights this callout's border. Hovering this callout lights the paragraph. Same key, both directions.

### Figure and table numbers · `[](#id)` {#figure-numbers}

A figure the text talks about gets a number. A diagram, chart, chart grid, image or svg with a `caption` or an `id` is "Figure N"; a table with either is "Table N". Each has its own count, in document order, on every page. The number opens the caption, upright, before the caption's own words. A table's caption sits above the table and a figure's below it. An italic line of its own right after an image, a mermaid fence or an `oku-chart`, `oku-chart-grid`, `oku-table` or `oku-diagram` fence is its caption, with the id after it if it has one: `*Latency by region.* {#fig-latency}`. A `caption` in the payload wins, and the line stays a paragraph. An image opens large from the button in its corner, or by a click or tap on it; an image that is a link follows the link.

A link with no words, `[](#id)`, says what it points at: "Table 1" for that table, "Figure 2" for that figure, the title for a section. A reference may come before the figure it names, and it follows the figure when another one is inserted above it. In a JSON payload, the figure takes `"id"` and `"caption"`. Under a mermaid fence or an image, an italic line on its own is the caption, and it takes the id: `*The pipeline.* {#flow}`. The image has its line to itself; the caption stands right under it or after a blank line. A formula with an id is numbered "(N)" on its own count, and its reference says "(N)" ([math](#math)). The words follow the page's language ("Şekil 2" on a Turkish page), and the rail names a numbered figure by its number. A `[](#id)` that lands on nothing is `xref-dangling` in `oku check`, an error at its line, because the sentence would show `#id` where it meant to say "Figure 2". A figure's id shares the namespace of heading ids.

````markdown
Run cost is in [](#ref-costs).

```oku-table
{"id":"ref-costs","caption":"Cost per run.","headers":["run","cost"],"rows":[["nightly","4 min"],["release","11 min"]]}
```
````

Rendered — run cost is in [](#ref-costs).

```oku-table
{"id":"ref-costs","caption":"Cost per run.","headers":["run","cost"],"rows":[["nightly","4 min"],["release","11 min"]]}
```

### Change marks · `oku build --changes-since` {#change-marks}

`oku build --changes-since <rev>` marks, in each page, the blocks that differ from the same file at git revision `<rev>`. A marked block has a quiet accent rule in the left margin, so no line of text moves. The presentation menu gains a Changes row on such a page, and the reader can hide the marks there. A build without the flag carries none of it.

It is a build option because the history is only there. A built page is opened over `file://` or from a host that knows nothing of git, and the kit never asks the network for anything, so the answer has to travel inside the page. The page states what it was compared with (the commit and its date, in the menu row), and it names no path on the machine that built it.

A block is a run of source lines between blank lines; a fenced block is one run, whatever blank lines it holds. Two blocks are the same when their text is the same with every run of whitespace collapsed, so a reflowed paragraph or a re-padded table is not a change. A block of the current file is marked when no block of the old file matches it. A removed block has no place left on the page to be marked at, so the page counts it (`m._changes.removed`) and does not draw it. A file that did not exist at `<rev>` is new throughout, so every block of it is marked. A table or chart that reads its rows from a file (`src`) is marked when that file differs, too. A revision that is not a commit, or a tree outside a git repository, stops the build with a message.

### Since you last read {#since-last-read}

A reader who comes back to a long page sees which blocks changed since their last visit: each one gets the change marks' rule in the left margin. The presentation menu gains a *Since last visit* row on such a page, which names the count and hides the marks. Nothing to write: every long page has it.

The browser keeps, per page, a list of block digests and nothing else, never a word of the page. A block's digest is a hash of the words it was built with, whitespace collapsed, read before the kit draws anything around it, and leaving out the words the kit adds ("Figure 3", "Footnotes"). So a block is the same block on every rebuild while its text is the same, in either tree and in either language of the chrome. A block whose digest was not in the last visit's list is new or edited. A block that only moved keeps its digest and is not marked; a removed block has nowhere to be marked. A reload in the same tab still compares with the visit before it. The marks stay off on a first visit, on a page of fewer than 8 blocks or 3,000 characters, in an editor's preview, and when more than half the page differs, because a rule beside every block says nothing. They are not printed. The list is kept for the 40 pages read most recently, keyed by the page's path.

### Last-updated line {#meta-updated}

`meta.updated` renders as a quiet italic line under the cover meta row. Pure trust signal — readers learn at a glance how fresh a page is.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"page\",\n  \"title\": \"My note\",\n  \"meta\": {\n    \"date\": \"2026-05-10\",\n    \"updated\": \"2026-05-18\",\n    \"read_time\": \"~3 min\"\n  },\n  \"blocks\": [ ... ]\n}","lang":"json"},"output":"<div style=\"padding:14px 16px; background:var(--surface-2); border:1px solid var(--border-soft); border-radius:10px; line-height:1.5;\"><div style=\"font:600 22px var(--font-display); color:var(--text); margin-bottom:6px;\">My note</div><div style=\"font-size:12.5px; color:var(--text-soft); letter-spacing:0.02em;\">~3 min read · 2026-05-10</div><div style=\"margin-top:4px; font-size:11.5px; color:var(--text-faint); font-style:italic; letter-spacing:0.02em;\">Last updated 2026-05-18</div></div>"}
```

### Reader placeholders · `{{key}}` {#personalization}

A project declares the keys once in `kit.json`; the reader fills them in from the presentation menu, and every page swaps to their values.

```json
{"personalization": [
  {"key": "apiKey",    "label": "API Key",    "default": "sk_test_...", "type": "password"},
  {"key": "projectId", "label": "Project ID", "default": "proj_demo"}
]}
```

Declare nothing and none of it runs — the Placeholders row appears only where a project has keys, which is the same rule the language switch follows. Values persist in `localStorage` under `oku-personalization`: no account, no server, and no build step, so the substitution happens at read time rather than being baked in.

Substitution reaches `<pre>`, `<code>` and `<kbd>` on its own, so a code sample needs no opt-in — writing `{{apiKey}}` in it is enough. Running prose is opt-in, because a page is full of words an author did not mean as a template: wrap the passage in an island carrying `okc-personalize-target`. In prose every swapped value renders inside a span that names its key on hover, so a reader can tell which text is theirs and which is the document's. Inside a highlighted code block the value is substituted and the span is not kept — Prism rewrites a block from its own text, so nothing that is not code survives there.

<div class="okc-personalize-target">

Send the request to project `{{projectId}}` using `{{apiKey}}` — both of these are the reader's own values wherever this project declares those keys.

</div>

### Styles {#styles}

A style is the look of a whole page: its faces, its colours and how a section is set. Every style works in light and in dark, and with any accent.

```oku-table
{"headers":["`style`","How a page looks","Reads best as"],"rows":[["`spectrum`","The default. A tinted cover and white section cards on a blue-grey page, with a colour of its own for each section and its row in the contents. One sans face.","A reference or a guide the reader jumps around in"],["`calm`","Prose straight on the page; only figures stand on sheets. One accent, hairlines, a serif for reading.","A long text read from start to end"],["`cards`","A large title over white section cards, with a tinted summary and tinted callouts. One accent, a serif for reading.","A report whose first screen carries the message"]]}
```

Set it once for the tree in `kit.json`, or on one page in its front matter, which wins for that page:

```yaml
---
title: Field notes
style: calm
---
```

The reader has the last word: the *Style* row in the presentation menu wins over both and is remembered in the browser. *Auto* goes back to what the author chose. A name the kit does not have is ignored, and `oku check` reports it as `style-unknown`.

A new style takes two edits in the kit: a stylesheet, `kit/styles/<name>.css`, that overrides what differs from `chrome.css` under `[data-oku-style="<name>"]`, and a line in the registry at the top of `chrome-boot.js`. Fonts its `@font-face` rules name are fetched and carried like the others, and the contrast and narrow-screen tests cover it from then on.

### Admonition vocab aliases {#admonition-aliases}

Callout `type` accepts both the kit's original names (`warn / warning / danger / success / neutral`) and the industry-standard aliases (`note / tip / info / caution`). Each row below is the same canonical styling reached from two different vocabularies.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"note\",\n  \"title\": \"note · alias of neutral\",\n  \"content\": \"...\"\n}","lang":"json"},"output":"> [!NOTE] note · alias of neutral\n> `type: \"note\"` reads the same as `type: \"neutral\"` — generic informational tint."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"tip\",\n  \"title\": \"tip · alias of success\",\n  \"content\": \"...\"\n}","lang":"json"},"output":"> [!TIP] tip · alias of success\n> `type: \"tip\"` matches `type: \"success\"` — green guidance accent for positive advice."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"info\",\n  \"title\": \"info\",\n  \"content\": \"...\"\n}","lang":"json"},"output":"> [!INFO] info · alias of neutral with informational tint\n> Same surface as neutral; reserved name keeps Docusaurus / Mintlify habits intact."}
```

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"callout\",\n  \"type\": \"caution\",\n  \"title\": \"caution · alias of warning\",\n  \"content\": \"...\"\n}","lang":"json"},"output":"> [!CAUTION] caution · alias of warning\n> Amber border + icon; same look as `type: \"warning\"`."}
```

[^ref-demo]: Definitions may appear anywhere on the page — the renderer collects them before it emits anything, then lists the referenced ones here.

[pagefind-site]: https://pagefind.app "Pagefind"
