# Files opened from a page, cards, focus

Moved whole from `CLAUDE.md`. The one-line form of each rule is in `.claude/rules/`.

<a id="two-bases-page-first-then-the-project-root"></a>

**Two bases, page first then the project root.** A relative path in a
markdown file means "beside this file" everywhere else, so that is tried
first and an existing reference cannot change meaning because a file of
the same name appeared at the root. But prose does not write paths that
way: a sentence about `src/oku/cli.py` says it from the root, which is
how the reader would type it into an editor, and from `docs/reference.md`
that resolved nowhere — the chip rendered and its preview never opened.
The fallback only runs where the answer was already `missing`, and a
failure still reports the page-relative attempt, because that is what the
author wrote.

<a id="a-primitive-nobody-can-discover-is-not-a-primitive-and-telli"></a>

**A primitive nobody can discover is not a primitive, and telling an
author about one is only half of discovery.** Four surfaces now: the
skill briefing carries the decision rule (use it wherever you would have
put a path in a code span), `oku spec` lists the three inline kinds
beside the fences and `oku spec filepath` prints the syntax WITH a note
on when to reach for it, `oku check` says `path-in-code-span` when a code
span names a file that is really there, and **`oku check --fix` does the
rewrite**.

That last one is what changed the third. The nudge was an `info`, on the
reasoning that the check cannot tell "this file" from "a file of that
name" — but the gate had already answered that: `_looks_like_a_path`
requires a SEPARATOR, so a page telling a reader to create a `kit.json`
is not judged at all, and the file must additionally resolve inside the
project. What info bought instead was invisibility. An info note is one
summary line naming the code, so the rule reached nobody: measured, this
repo's own reference page named `src/oku/cli.py` in prose and five other
pages did the same, ten spans that had survived every build. It is a
`warning` now, printed by default and answerable by `--strict`.

Raising a severity without a mechanical remedy is just nagging, which is
why the two shipped together. `--fix` is defined as APPLYING WHAT THE
REPORT SAID — it takes the issue list rather than walking the tree again,
because which pages qualify has several answers already baked into the
check (a materialised README is exempt, a reference outside the project
does not resolve, a page behind `skip_gitignored` was never walked) and a
second walk is a second set of answers waiting to diverge. It rewrites
prose, GFM cells and `oku-*` payloads, leaves front matter, plain fences,
island raw-text regions and existing links alone, re-parses any fence it
touched, and is idempotent because a chip's label is a code span inside a
link construct. Held by `test_filepath_refs.py`.

<a id="a-materialised-page-is-never-nudged"></a>

**A materialised page is never nudged.** A README or a CLAUDE.md renders
through the kit and is also read on GitHub, where `#f/…` is a link to an
anchor that does not exist — the one place this rule would make the file
worse.

`_INLINE_KINDS` in cli.py is the authority for the set, held against
renderer.js's own prefix dispatch by `test_authority_agreement`.

<a id="the-bytes-travel-inside-the-page-and-that-is-what-shapes-the"></a>

**The bytes travel inside the page, and that is what shapes the rest.**
No delivery mode can fetch the file when the reader clicks: `oku serve`
and `dist/site` serve the docs tree while the references worth making
point outside it (`../src/oku/cli.py`), and a standalone page is opened
over `file://`, where fetch is refused before a request is made. So
`_page_from_source_file` resolves every reference once and puts the
result in `m._files`, keyed by the path AS AUTHORED — the same key the
element carries and the runtime looks up, so the two cannot drift by
disagreeing about how to normalise a path. `m._files` rides in the page
dict, which is the one thing all three modes already carry, and it is
computed by ONE function, `carry_file_refs`, so serve, check and both
build trees get it without three call sites to keep in step. It is
called where a page dict is made, and there are two such places: a `.md`
source as it is converted, and a page that is JSON on disk as it is read
(`find_json_pages`, and the serve handler for a `.json` request). Only
the first called it once, so every chip in a JSON page rendered with
nothing behind it in all three modes while `oku check` resolved the same
references and said nothing; a v1 page is read through the shim, since
it writes a link as an inline object, and its files go in `meta`, which
the shim carries over as `m`. `dist/site` writes such a page as a dict
rather than copying the file, and the file on disk is never rewritten.
Held by `browser/test_json_page_carries_files.py`.

Two consequences are decisions. **The project root is the fence**:
nearest ancestor with `.git`, else with `kit.json`. Not the docs root —
this repo has `docs/kit.json`, and a docs-rooted fence would refuse
`../src/oku/cli.py`, the reference an author most wants. The fence is
not about trusting the author, who typed the path; it is about what the
page PUBLISHES, since the build copies those bytes into an artifact that
gets sent to people. **A reference that does not resolve still renders a
chip that still copies** — the failure mode has to be "the preview does
not open", never "the page lost the reference the author wrote".
`filepath-missing`, `filepath-outside` and `filepath-not-carried` say so
at build time instead. Held by `test_filepath.py`, which runs against the
standalone build because it is the mode with the least to work with.

<a id="a-file-opened-from-a-page-fills-the-frame-says-where-it-is-a"></a>

**A file opened from a page fills the frame, says where it is, and can
open the next file.** A reader named four defects in one sentence. A
code file opened in `.okt-fp-view`, a box capped at 1100 x 774 in the
middle of the screen whatever the screen's size, with its own scrollbar
for no reason the screen could see, while a markdown file filled the
frame: two previews, two rules. The preview could not be opened
anywhere else and named the file by the path as authored
(`../../../../src/oku/cli.py`). A file opened from a viewed file
REPLACED it with no way back. And most chips inside a viewed file were
dead — measured on a delivered research page, 20 of 45 — because the
page carried the files IT named and not the ones they named. Every
kind now opens in the one viewer (`__okuMdViewer`), which fills the
frame, shows the full path with a copy button, offers a new tab, and
keeps a trail.

<a id="a-markdown-file-in-the-viewer-uses-the-frame-it-is-given"></a>

**A markdown file in the viewer uses the frame it is given.** The
frame is the whole screen and the file sits in the page's reading
column, so a wide screen left a band of nothing either side — 262px a
side at 1440, about 500 at 1920, which a reader called a block in the
middle with wasted space around it. The column is a rule, so the prose
was not widened. The file's own `h2`/`h3` go in the left gutter as a
sticky list that marks the section being read and jumps on a click,
without touching the page's address; it is drawn only where it fits
beside the column (`fitContents` MEASURES the room, because the window,
the width stop and the text scale all decide it) and not at all where it
does not, never over the text. And the bar carries the width stops,
because the presentation menu is under the overlay — the PAGE's setting
through `setContentWidth`, not a second one, hidden below 740px where
all three stops draw the same column. Max gives every track to the text
and the list goes with it. Held by
`browser/test_viewer_contents_and_width.py`.

<a id="nesting-lives-in-the-viewer-not-in-the-lightbox"></a>

**Nesting lives in the viewer, not in the lightbox.** The lightbox
holds one thing: `open()` while open empties the holder and overwrites
`currentOpts`, so the first item's `onClose` never runs. The viewer
keeps a stack inside its one frame instead — each file with its own DOM,
view and scroll position — with a back button, Alt+Left, a clickable
trail, and browser semantics for opening from partway back (what was
ahead is dropped). Escape closes the whole trail.


<a id="a-file-in-the-viewer-can-be-handed-to-the-reader-s-editor-an"></a>

**A file in the viewer can be handed to the reader's editor, and the
reader names the editor.** `__okuEditors` holds three URL formats, each
as the editor's OWN source parses it — VS Code's `vscode://file/<path>`
(app.ts), IntelliJ's `idea://open?file=…&line=…` (rewritten into an open
command by the macOS launcher and by nothing on Windows or Linux, and
without `line` it takes the open-a-project path), Zed's
`zed://file<path>` (open_listener.rs, which never strips the slash in
front of a drive letter). So IntelliJ is listed on macOS only and Zed
not for a Windows path: an editor is offered where its link opens a
file, never offered broken. Nothing guesses the choice — before one is
made the control is a menu whose rows are real links, so the first pick
opens the file in the same click that records it under `oku-editor`.
It appears only where `absPath` knows the full path, which is the same
fence as the path line above it: a deployed site shows nothing. Below
640px the viewer's actions give up their words and keep their icons
(461px of actions against a 316px row), and the list is placed by
measurement because the control sits at the left of a code file's bar.
Held by `browser/test_open_in_editor.py`, with the platform pinned so
the runner's own OS cannot decide what is expected.

<a id="a-reference-can-name-a-line"></a>

**A reference can name a line.** `#f/path:120` and `#f/path:120-140`,
the form compilers print and editors take — a sentence about one
function should land on that function, not on the top of a 2,000-line
file. Two rules decide it and both sides apply them identically
(`split_line_suffix` / `resolve_file_line` in cli.py, `__okuSplitLine`
in chrome.js): the whole string is tried as a path first, which is
Zed's rule and keeps a file named `notes:2` reachable; and the file is
carried ONCE, under the path without the suffix — keyed per line, a
page naming five lines of a 400 KB source would carry it five times.
The card previews the twelve rows around the line, numbered, the named
ones marked; the viewer marks them and scrolls them to a third of the
frame, after WAITING for the rows, because the line-numbering pass runs
from Prism's `complete` on no schedule a caller can name; a line of a
markdown file opens its Source view, since that is what the number
counts; the editor link carries the line. `filepath-line` reports a
line past the end, a range written backwards, and a line in a file that
has none. The nudge and `--fix` read `src/x.py:12` in a code span as
the file it names, so the commonest way a document points at code
becomes a chip that keeps its line. Held by
`browser/test_filepath_lines.py`, all six of whose cases fail against
the kit without the runtime half, and by the line section of
`test_filepath_refs.py`.

<a id="the-card-colours-code-the-way-the-viewer-does"></a>

**The card colours code the way the viewer does.** It set `textContent`
and never asked Prism, so a `.py` chip previewed grey text and opened
coloured. The window is highlighted from the file's FIRST line in a
detached block and split back into its rows by the viewer's splitter —
a window highlighted alone reads the middle of a docstring that opened
above it as code — and moved in, never highlighted in place, because
Prism stamps `language-*` on the parent `<pre>` and the kit's rule for
that takes the card's background. Worst case measured, a line at the end
of a 405 KB file: about 165 ms, after the plain card is already up.
Held by `browser/test_file_card_highlighting.py`.

<a id="a-card-appears-when-the-pointer-arrives-not-when-the-page-mo"></a>

**A card appears when the pointer arrives, not when the page moves under
it.** `mouseenter` fires when a layer above an element goes away, so
closing the popup a chip opened put that chip's card back under a cursor
that never moved — a dismissed popup returning as a tooltip. The
controller ignores an enter with no `mousemove` behind it. The same pass
made the focus branch `:focus-visible` only (a mouse click focuses too)
and gave every `role="button"` chip a keydown handler, because Enter and
Space fire click on a real `<button>` and on nothing else.

<a id="focus-is-a-promise-and-the-kit-has-broken-it-three-times"></a>

**Focus is a promise, and the kit has broken it three times.** Anything
the kit makes focusable — `tabindex="0"`, `role="button"`, a real
`<button>` it draws — has told the reader there is something to do once
they get there. Three elements took focus and did nothing with it, and
none of the failures is visible to anyone using a pointer:

- the filepath chip carried `role="button"`, was reachable by Tab, and
  could not be opened, because Enter and Space fire click on a real
  `<button>` and on nothing else;
- every network node group carries `tabindex="0"`, so Tab reaches each
  node in the graph, and every key did nothing. Worse than the chip's
  version: dragging a node apart was the whole point of that figure and
  there was no other way to do it, so a reader on a keyboard could look
  at the tangle and nothing else.
- every legend chip on a marimekko, a stream and a sunburst carried
  `tabindex="0"` AND was handed `aria-pressed="false"` by the wiring
  pass, so it announced itself as a toggle button with a state — and
  moved nothing. The three use the shared `_renderSeriesLegend` row,
  whose chips carry `data-series-idx`, and the wiring toggles
  `.okc-series[data-series-idx]`, which none of the three emitted. The
  fix is DOM shape rather than a fourth copy of the toggle: each
  renderer wraps its shapes in the group and the existing wiring, CSS
  and solo behaviour apply unchanged. Two consequences are decisions —
  marimekko paints cells column-first, so its cells are collected per
  series (a group built per column hides a third of a series), and its
  category ticks stay OUTSIDE the groups, because a chart whose axis
  labels fade as you mute is unreadable exactly when the reader is
  comparing what is left.

Two near neighbours, from the lightbox, where the promise is broken
without any element lying about itself. **A control's keys must be bound
where focus actually lands**: the pan/zoom stage listens for `+`, `-`,
`0` and the arrows, and `open()` focused the holder AROUND it, so every
keydown bubbled up and away from the listener — expand a figure, press
`+`, nothing. And **a dialog that says `aria-modal="true"` has to keep
focus**: the close button is drawn before the content, so tabbing
forward left the overlay for the page behind at 39 presses. Both are
invisible to anyone using a pointer, and neither shows up as a control
that does nothing when you press it. Held by
`browser/test_lightbox_navigation.py`.

The check is mechanical and belongs in the browser suite: focus it, press
the keys it implies, assert the same thing the pointer path asserts. Where
both paths exist they go through ONE function — the network's drag and
its arrow-key nudge share a mover, because two copies of "write the
transform, the two data attributes and every touching edge" is one rule
that the second edit stops matching. Held by
`browser/test_filepath.py::test_the_chip_opens_from_the_keyboard`,
`browser/test_network_untangle.py` and
`browser/test_legend_is_a_control.py` — the last one a sweep derived
from `kit/schema/examples.json`, so a chart type added tomorrow is
covered on the day it lands. Measuring first is half the rule: the same
sweep found that donut, pie, waffle and radar — the four the roadmap
asked for — had shipped, and that box-plot has no legend to wire.
