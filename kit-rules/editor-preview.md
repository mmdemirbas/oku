# oku preview and the editor protocol

Moved whole from `CLAUDE.md`. The one-line form of each rule is in `.claude/rules/`.

<a id="oku-preview-is-a-contract-with-code-outside-this-package-and"></a>

**`oku preview` is a contract with code outside this package, and the
JSON it prints is the contract.** The IntelliJ plugin under `ide/intellij`
runs it, and before it existed that plugin imported private `oku.cli`
helpers from a bridge script, which is coupling nothing here could see.
Two things keep it honest. The page goes through `page_from_markdown` and
`build_standalone`, the build's own path, so the preview is what the build
ships — `test_preview.py` compares the inlined page with `oku build`'s.
And `--serve` keeps a tree's manifest between requests, which is the cache
`oku serve` once kept past a kit.json edit: a tree whose snapshot changed
goes through `_forget_tree_state` first. Changing a request or response
field means raising `PREVIEW_PROTOCOL`, because the greeting is how an
editor tells an oku it does not speak to from one that is merely slow.

<a id="a-tree-s-index-html-previews-as-the-page-it-is-the-door-to"></a>

**A tree's `index.html` previews as the page it is the door to.**
`oku preview` refused every `.html` with "not a markdown page", so the
file a reader opens first opened in an editor as markup. `_preview_source`
answers what the runtime answers: the `.md` beside a shell
(`_source_sibling`), else — for an `index.html` — the front door, built as
`oku build` ships it (the on-disk shell, no page, the runtime drawing the
manifest). The reply's `page` is then null, which is why the protocol is
5. The plugin takes a shell by sniffing for `_oku/renderer.js` and an
empty body, and `OkuShellTest` holds that against the stub the oku under
test writes rather than a copy of it.

<a id="a-front-door-speaks-the-tree-s-language-and-every-page-leads"></a>

**A front door speaks the tree's language, and every page leads back
to it.** The front door took its title from the shell's `<title>`, which
`oku init` writes in English, and headed its list with an English word,
under `<html lang="en">`; a Turkish tree opened on two English words, and
no page's site tree led back to it, since it is not a page. The manifest
now says what it is drawn with (`_front_door`: the tree's `lang` —
`defaultLanguage`, else the language most pages are in — kit.json's `name`
and `description`, and `home`, its path), both builds stamp that language
on it (`_built_language`), the renderer puts the language on `<html>`
before it asks for the string table, and the site tree's label becomes a
link to `home`. Two defects sat under it. **The string table was loaded
once per page whatever the language**: the site tree asks for it as soon
as the manifest is in hand, which on a front door is before the page has
said its language, so a Turkish front door kept the English table; a
different language is now a different load. And **`oku serve` handed the
shell over as it was on disk**, with the manifest of the day init wrote
it, while both builds refreshed it; `_serve_shell` refreshes it the way
the build does. Held by `browser/test_front_door.py`, all ten of whose
cases fail without the change, in three delivery modes.

<a id="what-an-editor-offers-an-author-is-what-oku-check-accepts"></a>

**What an editor offers an author is what `oku check` accepts.** The
greeting's `snippets` are `oku spec`'s examples, one per fence kind and
chart type, laid out a key and a record per line (`fence_snippets`), and a
test builds one page of all of them and requires no error from the check.
A `"registry": true` request answers what a page can name with `#g/` and
`#x/` through `_active_registry`, the slice the check resolves links
against, and its test requires the term it leaves out to be the one the
check reports. A completion list that offers what the check then rejects
teaches an author to stop reading the list.

<a id="protocol-6-hands-an-editor-the-rest-of-what-an-author-types-"></a>

**Protocol 6 hands an editor the rest of what an author types by hand.**
The greeting's `front_matter` names a JSON schema of a page's front matter
(`front_matter_schema`: each key with what it is for, and a derived key
saying what the build derives it from), and `admonitions` the alert types
with what each is for, held against the renderer's `ADM_CLASS` by
`test_preview.py`. The registry reply carries the tree's `pages`, by the
id `parent:` names. A `"fix": true` request returns the buffer as `oku
check --fix` would leave it (`fix_buffer`: the check first, the rewrite
only where it reported `path-in-code-span`, with the build's predicate).
One trap was on the editor's side: IntelliJ's JSON support asks a
content-aware schema provider only when no registered provider takes the
file, and the Markdown plugin's takes every front matter — so the plugin
gives oku's front-matter schema as a registered provider placed first,
not the content-aware one its fence schemas use.

<a id="a-save-in-a-served-tree-costs-what-reading-titles-costs-not-"></a>

**A save in a served tree costs what reading titles costs, not what
building pages costs.** `--serve` keeps a tree's manifest and computes it
again when anything in the tree changes, which in an editor is every
autosave — so the first render after a save paid for the whole tree:
1.6-2.5 s on a 21-page tree whose pages cite files, 12.6-14.3 s on an
852-page one. Three causes, three fixes. The manifest converted every page
in full, carrying the files each page's chips name, to read titles:
`compute_manifest` walks with `carry=False`. Git dates came from one
`git log` per directory, each a walk of the whole history, and the save
dropped them though only a commit can change a date: `_prime_git_dates`
runs one log at the tree root and keeps it while HEAD holds. And the tree
snapshot entered `.git`, `.venv` and build outputs before filtering them:
`_snapshot_tree` prunes as it walks. After: 0.3-0.4 s and 0.85-1.2 s.
Held by `test_file_closure.py::test_the_site_manifest_reads_no_carried_file`,
the last two cases of `test_git_dates.py` and `test_tree_snapshot.py`;
`ide/intellij/tools/save_cost.py` measures it.

<a id="an-editor-s-check-is-oku-check-on-the-buffer-inside-its-tree"></a>

**An editor's check is `oku check` on the buffer, inside its tree.** A
`"check": true` request swaps the unsaved text in for the page's file
and lints the whole tree, returning only that page's findings — a
single-page check would miss every finding that is about another page
(an anchor a link expects, a translation's original, the accents beside
it). What makes that affordable is `check_pages(schema_for=…)`: schema
validation is per page with no reach across pages and was 1.55 of 1.97 s
profiled over this repo's docs, so only the checked page is validated.
The greeting's `fences` are generated from `page.schema.json` by
`fence_schemas` — `$defs[kind]` without `k` required — so the fence list
and its shapes have one source. Held by the last three cases in
`test_preview.py`, whose buffer case compares the reply with
`oku check --json` on the same text saved.

<a id="an-edit-re-renders-the-blocks-it-touched-and-no-others"></a>

**An edit re-renders the blocks it touched and no others.** A reload,
or a second `render()`, rebuilds every block — an open `<details>`
closes, a table forgets its filter, every diagram is drawn again — and
an editor's preview does one per keystroke. `OkuRenderer.update(page)`
builds the new page into a detached `<main>`, keeps the live node of
every UNIT (a child of `main` that is not a section, or a child of a
section) whose markup did not change, and puts the unit the reader was
looking at back at the same height. A unit's signature is its markup AS
BUILT, read before anything is connected — once in the document,
enhancement rewrites it (Prism, table wiring, a chart's SVG) and it would
never match a fresh build again. That is why `render()` builds detached
too, and the rule it leaves: **nothing in the build may need the
document** — a renderer that measures, or looks up an element it just
made by id, sees nothing until `_announce`. `oku preview` returns `page`
(the inlined JSON) and `shell` (a digest of the rest of the HTML); the
plugin hands `page` over only when `html` and `shell` match what the
panel holds, and reloads otherwise. Held by
`browser/test_update_in_place.py`, three of whose four cases fail against a
plain `render()`, and by the shell cases in `test_preview.py`.

<a id="a-page-inside-an-editor-opens-files-in-the-editor"></a>

**A page inside an editor opens files in the editor.** `window.__okuHost
= { name, openFile(path, line, anchor) }` is set by the embedder, and
`__okuHostOpen` asks it first at the two places a reader opens a file —
`__okuFileOpen` (every chip, the viewer's too) and the `.md` link
handler. The `.md` link hands over its `#fragment` as `anchor`, decoded,
and never a line: the kit knows the heading ids of the page it shows and
not the lines of another page's, which `oku preview`'s `anchor` request
answers from the ids `oku check` collects — so `other.md#setup` lands the
editor on the heading instead of the top of the file (held by
`browser/test_host_hook.py` and `test_preview.py`). Only `true` means handled; anything else, or a throw, falls
through to the viewer, because a host that cannot open one file must
not leave the reader with nothing. It is read at click time, so a host
injected after load works. The path it gets is `absPath`'s, which over
`file://` used to come only from a URL under `dist/standalone/` — so an
`oku preview` page, written into an editor's own directory, knew no
full path at all: no path in the viewer, no editor, nothing to hand a
host. `pageOnDisk` now also reads the inlined manifest's `root_abs` and
finds the page by the suffix of its URL, the rule the language switch
already follows; only `oku preview` inlines a `root_abs`, so a built
standalone page is unchanged. Held by `browser/test_host_hook.py`, all
six of whose cases fail without the path half.

<a id="a-page-beside-an-editor-knows-the-source-line-of-every-block"></a>

**A page beside an editor knows the source line of every block, and
keeps it out of the markup.** `oku preview` writes `m._lines` (one
1-based line per entry of `b[]`, from `md_to_v2_page`'s `block_lines`);
`parseMarkdown` gives each top-level node the line it starts on, and
`_build` emits a string block one node at a time so what each node drew
can be given its line. Two traps decide the shape. **`extractDefinitions`
removes lines before the parse**, so a line counted in the parsed text is
not a line of the source after the first link definition — it records
the original index of every line it keeps. And **the line lives in a Map
beside the DOM, never in an attribute**: a unit's signature is its
markup, and one line typed above would change the markup of every block
below it, so `update()` would rebuild the whole page. `update()` copies
the NEW build's line onto a kept node instead. `scrollToLine` /
`lineAt` interpolate between units by line; a double-click on the page
calls the host's `revealLine` — never on a link, a control or an
`oku-chart`, whose double-click resets its zoom. `m._lines` is
preview-only: in a built page every edit above a block would change
every artifact. Held by `browser/test_source_lines.py`, each of whose
guards was removed in turn and failed exactly its own case.

<a id="and-the-reader-s-scrolls-go-back-the-page-s-own-never-do"></a>

**And the reader's scrolls go back, the page's own never do.** The
reader scrolling the page hands the host the line now at the top
(`__okuHost.pageTop`), so the editor follows the page as the page follows
the editor. Reporting a scroll `scrollToLine` made would move the editor
to where the page landed — a fraction off — which moves the page again,
and the two panes chase each other. So a scroll counts as the reader's
only while a pointer is held, or within a second of a wheel, key or touch
made after the host last placed the page; what the page does by itself
(an update keeping the reader's place, a deep link) never counts. The
host does its half: a line the page reported is recorded as the editor's
own position, so the editor's scroll to it is not sent back
(`OkuFollower.followPage`). Held by four cases in
`browser/test_source_lines.py` and by `OkuFollowerTest`.
