# Build, manifests, front-matter, checks, vendoring

Moved whole from `CLAUDE.md`. The one-line form of each rule is in `.claude/rules/`.

<a id="a-kit-json-governs-its-whole-tree-and-the-language-was-the-o"></a>

**A kit.json governs its whole tree, and the language was the one
thing reading it that asked the page's own directory.** `_tree_defaults`
has always walked up from a page for `accent` and `audience`, and the
runtime says the same thing by fetching `__okuDocsRoot + 'kit.json'`
once per site — but `_page_language` called
`declared_languages(source.parent)`, which looks in two places and
neither of them is up. Measured on a research tree of 73 Turkish pages
with a kit.json at its root: the 17 pages beside it built in the
declared language and the 56 in subfolders were stamped
`<html lang="en">` — English hyphenation breaking Turkish words
mid-syllable, and `i` uppercasing to `I` instead of `İ`, on pages whose
own tree states plainly which language they are in. Nothing failed. The
pages built and only the attribute was wrong, which is this rule's
whole family.

One walk now serves both: `_nearest_kit_data` reads the nearest
kit.json once per directory and `_tree_defaults` and `_tree_languages`
are two readers of it, rather than a second walk that can disagree with
the first. `declared_languages(root)` stays as it is for the MANIFEST,
which is handed the build root and should read the config at it —
`find_kit_json` is deliberately not a walk, because `oku check` is
pointed at a tree and must not report a file above the one it was
given. Held by
`test_languages.py::TestTheLanguageIsTheTreesNotTheDirectorys`, whose
last case reads the attribute off a built page at depth.

<a id="a-translation-is-the-same-page-not-another-page"></a>

**A translation is the same page, not another page.** Authoring is
`<page>.md` + `<page>.<lang>.md` side by side — no new syntax, each file
a complete markdown document that still renders on GitHub. `kit.json`
declares which codes count (`languages`, `defaultLanguage`); without
that key none of it runs and a monolingual site pays nothing. Not a
mirrored `docs/tr/` tree: that duplicates the structure, breaks every
relative link inside a page, and hides the counterpart from anyone
reading a directory listing.

The **manifest** carries the pairing — each base entry gains `lang` and
a `variants` map, and the translations leave the tree. It is the carrier
because it is the one thing that already reaches every page in all three
modes: fetched under `oku serve` and `dist/site`, inlined in a
standalone file. Left in the tree, a ten-page site in two languages
reads as twenty pages. `variants` includes the base itself, so the
switch has no special case for "where do I go back to".

<a id="a-manifest-path-is-in-url-space-and-source-is-not"></a>

**A manifest path is in URL space, and `source` is not.** Every `path`
becomes an href and is compared against `location.pathname`, which the
browser hands back percent-encoded. Left raw, `notes#1.md` built into
`notes#1.html` and the href pointed at `notes` with the fragment `1`:
the page was written, indexed and listed, and the row that named it went
somewhere else. `?` did the same with a query string, and a space ended
the target of the markdown link in llms.txt so the rest of the filename
became a link title. Nothing failed anywhere.

`_url_path` encodes per SEGMENT, so the separators survive, and it runs
on every path rather than only the awkward ones — a name with no special
character encodes to itself. It runs on `parent` too, because a path and
the parent it groups under are compared as strings, and encoding one of
them loses the row. It runs ONCE: `path_parent` is already in URL space
and an author's own `parent:` is not, and putting both through the
encoder turned `sub#dir` into `sub%2523dir`. `source` stays raw — it is
for a human with an editor, and an encoded path there is one the reader
decodes by hand. Held by `test_url_safe_paths.py` and
`browser/test_awkward_filenames.py`, the second one because the chain
that matters is href → request → the server's `unquote` → the file, and
only a browser walks all of it.

<a id="match-the-manifest-path-by-suffix-never-by-equality"></a>

**Match the manifest path by SUFFIX, never by equality.** Manifest paths
are relative to the root the manifest was built from, and that root is
not the same thing in every mode — `reference.html` under `oku serve`,
`docs/reference.html` in `dist/site` and in the standalone inline — while
`location.pathname` is `/docs/reference.html` in the first two and an
absolute filesystem path in the third. Equality against a bare filename
matched under `oku serve` and nowhere else, so the button worked in
development and was missing from both things a reader receives.
Resolving against `__okuDocsRoot` is not the fix either: it doubles the
prefix in the two modes that already carry it. The suffix match also
yields the navigation target — strip it off the pathname and the
remainder is the prefix every variant hangs from.

<a id="every-standalone-page-inlines-the-manifest"></a>

**Every standalone page inlines the manifest**, not just the entry stub.
`build_standalone` injects a freshly computed one; before that only the
stub `oku init` wrote had any, so every other page opened over file://
with no site tree and no switch. `page-nav`'s standalone branch reads it
for the switch AND for the tree, because a variant and a sibling page are
the same relation: the file sitting next to this one.

<a id="standalone-is-how-the-file-carries-the-kit-not-how-many-file"></a>

**"Standalone" is how the file carries the kit, not how many files there
are.** `oku build` writes one self-contained HTML per page side by side
in `dist/standalone/`, so a reader who opens one does have a tree to
navigate — every row points at a file in the same directory. The branch
used to drop the tree on the reasoning that a single file has no site,
which holds only for a one-page build; for every tree the reader lost the
navigation the served modes give them, with the data to rebuild it
inlined in the same file. It now draws the tree unless the manifest lists
one page, or this file's own path is not in it (no suffix match, so no
root for the rows to hang from). A page forwarded ALONE out of a
multi-page build keeps rows that will not resolve — the same bet the
language switch already makes, against the cost of every reader of a
whole tree losing navigation. Held by `test_standalone_site_tree.py`.

The base is the one part that cannot be shared with the served modes:
`__okuDocsRoot` falls back to the page's OWN directory when the kit is
inlined, which is right at the tree root and wrong by one level in every
subfolder. Both the row hrefs and the active-row marking come from
`__okuLangSwitch.locate` — the suffix match above — so there is one
implementation of that rule rather than two that drift. The SPA click
interceptor sits out standalone entirely: each file is self-contained, so
the browser's own navigation is already right, and SPA-rendering would
fetch a JSON `file://` refuses.

The button appears **only where there is somewhere to go**, so there is
no disabled state to explain. Two letters, never a flag (which names a
country) and never a word (which would have to be written in the
language the reader has not chosen). It carries the `#fragment` across,
which is why **a translation's anchors must be identical to its
original's** — `{#id}` is copied verbatim, and a heading whose title
differs between the two languages needs the id pinned on both sides.
Pinning is no longer forced by the slugifier: it keeps the letters now
(see the slug rule below), so a Turkish heading gets a Turkish id and a
translated page that reuses the original's headings needs nothing.

<a id="no-auto-redirect-on-load"></a>

**No auto-redirect on load.** A reader who opens a URL gets the page at
that URL; sending them elsewhere breaks the back button and makes a
shared link mean different things to different people. Nothing stores
the choice: the switch is a link to the other variant, and the tree
still lists base pages under base titles. That is the honest state, not
a missing step. A move between pages in different languages is a full
load, never an in-place render: the chrome around the page was built
and translated in the first page's language, and the string table only
maps English to a target, so in place it stayed Turkish over an English
page. The front door counts as a page in the tree's language: it is
asked its language (`OkuRenderer.frontDoorLanguage`) before it is drawn
in place, through the same `__okuCrossesLanguage` rule. Held by
`browser/test_language_follows_the_page.py`.

Derived values follow the page's language where they are words:
`read_time` is `~17 dakikalık okuma` on a `.tr` page. A declared
language with no phrase of its own falls back to English rather than
guessing. The kit's own chrome follows the page's language through
the string table, `kit/i18n/<code>.json` (see the rules on the localize
walk and on words built on demand below); a declared language with no
table keeps the English chrome.


<a id="a-built-page-says-what-it-was-built-from"></a>

**A built page says what it was built from.** The sidebar footer carries
`oku v0.6.5 · kit 2026-08-14-r37` / `built 3 days ago` / a Rebuild button
that copies `cd <source> && oku build`. It exists because a delivered
report was opened, a rendering defect was reported against it, and the
defect had been fixed three stamps earlier — nothing on the file said it
was old. The facts ride in the manifest's `build` block, which is the one
thing that already reaches every page in all three modes.

Three things about it that are decisions, not oversights. **The button
copies rather than rebuilds**: a `file://` page has no channel to a
shell, and the one surface with a live server (`oku serve`) symlinks the
kit, so a served page is never the stale one — a real rebuild button
would work only where nothing needs it. **The page never says how far
behind the installed kit it is**: that needs the network, and a document
that calls home when a colleague opens it is worse than the bug it would
report. `oku build` prints `kit <old> → <new>` instead, at the one moment
both numbers are in the same process. **The command is kept out of the
committed stub** — `_init_time_manifest` pops `build` because
`docs/index.html` is a source file and the command holds a path from the
author's machine (collapsed to `~`, so it names a layout and not an
account). Held by `test_build_provenance.py`, both halves.

A layout is still something the page hands to everyone it reaches, so a
project that ships pages off the machine sets `"rebuild_command": false`
in `kit.json` and the command goes, taking the button with it — the
footer already draws nothing when `cmd` is absent, so there is no
disabled state to explain. Everything that is about the ARTIFACT rather
than about where it was made stays: version, kit stamp, build age, drift
warning. On by default, and that is the load-bearing half — the defect
this whole mechanism exists for is a page that could not say how old it
was, and `cmd` is the only field that names a machine.

The footer's `KIT_VERSION` constant is gone with it. It was told to track
`pyproject.toml` "in lockstep" and read `v0.4.0` against a `0.6.5`
package for however long nobody put the two side by side — a second copy
of a fact with no authority rule. The version now comes from the manifest
and the stamp is read out of chrome.js by the build, so neither is
hand-maintained.

<a id="front-matter-is-title-summary"></a>

**Front-matter is `title` + `summary`.** Plus `order` / `parent` for
tree placement. `accent` and `audience` are tree-wide in `docs/kit.json`;
`read_time` and `updated` are derived at build time (220 wpm; the git
commit date, never the mtime — a fresh clone would stamp the whole tree
as updated today). An authored value always wins and every derived key
is listed in `m._derived`. **`page_to_md` must skip that set** — without
it, one `oku migrate` writes every derived value back into the source
and freezes it stale.

<a id="presentation-rules-live-in-oku-check-not-in-prose"></a>

**Presentation rules live in `oku check`, not in prose.** A style rule
written in the skill briefing decays because nothing fails when it is
ignored. `redundant-meta`, `hand-set-derivable`, `prose-only-section`,
`island-hand-styled`, `accent-divergence`, `group-of-one` and
`figure-restates-headings` are the decidable half. Anything needing a
reader's judgement stays out — a check that guesses trains authors to
ignore checks. The repo's own tree must stay clean under
`oku check --strict`; `test_check.py::test_project_docs_pass_check_strict`
enforces it.

<a id="visuals-are-ranked-and-the-ranking-is-in-the-briefing"></a>

**Visuals are ranked, and the ranking is in the briefing.** Prefer the
figure that shows the whole at a glance, encodes values into a small
space, and lands without the reader stopping to work it out: charts
with a real axis, small multiples, mermaid topology, before/after on
one scale. Tables, step flows and compare grids are legitimate with a
lower ceiling — the reader still has to read every cell. KPI tiles,
status pills, coloured callouts and icon rows encode nothing; they are
decoration wearing a chart's clothes. Only two parts of this are
decidable, and those two are checks: `group-of-one` (a primitive whose
job is the relationship between members, used with one member) and
`figure-restates-headings` (a diagram whose boxes are the page's own
section titles). The rest is the author's judgement, and belongs in
`skill/SKILL.md`.


<a id="a-file-the-page-points-at-travels-with-the-page"></a>

**A file the page points at travels with the page.** `![tiny](tiny.png)`
beside its `.md` built clean and shipped broken: the reference survived,
the file was copied nowhere, `oku check` passed and `oku build` printed
nothing. A preview served from the source directory resolves the image,
so only the handed-over artifact is missing it — a delivered page carried
a screenshot with `naturalWidth` 0. `collect_page_assets` finds all three
spellings (markdown `![alt]()`, an island attribute, an `image` block's
`src`), keyed by the href AS AUTHORED. `dist/site` copies the file at the
path the href names; a standalone page inlines it as a `data:` URI up to
`MAX_INLINE_ASSET_BYTES` (2 MB) and past that copies it beside the page
and says so, because the page has stopped being one file. Rewriting skips
code spans and fences — a page documenting figures shows the markdown for
one — and a missing file is left to `unresolved-link` rather than reported
twice. Held by `test_build_carries_assets.py` and
`browser/test_image_delivery.py`.

<a id="and-it-travels-only-as-far-as-the-project-owns-it"></a>

**And it travels only as far as the project owns it.** "Above the tree
being built" and "outside the project" are two questions, and the build
only ever asked the first — so `![x](../../other-repo/shot.png)` was
base64'd into a standalone page in silence, past a clean `oku check`. A
standalone page carries BYTES, which is what makes an image above the
docs root legitimate (`../shots/x.png` in a repo that keeps screenshots
beside its docs) and what makes one past the project fence a file handed
to whoever the page is sent to. `asset_within_project` is the same fence
`#f/` answers to — nearest `.git`, else `kit.json` — asked through the
same `_asset_hrefs` scanner the build carries with, so the check reports
exactly what the build would publish rather than approximating it with a
second set of regexes. `oku check` says `image-outside`; the build says
so on the line where it declines; and the reference stays in the page,
because losing what the author wrote is never the better failure. Held
by the fence section of `test_build_carries_assets.py`.

<a id="and-a-code-the-check-emits-is-a-code-docs-cli-md-explains"></a>

**And a code the check emits is a code `docs/cli.md` explains.** The
severity table is the eighth source of the kind
`test_authority_agreement.py` exists for — three copies of one list
(the CLI, `cli.md`, `cli.tr.md`), none able to see the others. Both
directions are held: a code missing from the table is a warning whose
only explanation is the message that fired, and a code in the table that
nothing emits is a reader looking for behaviour that was renamed out
from under them. Four call shapes reach an issue list (`add(...)`, a
`(severity, code, ...)` tuple, the chart rule's local `bad(...)`, and a
dict literal), and the reverse direction is what found the last two —
a scan seeing only the first two reported `chart-*`, `json-parse-failed`
and `shadowed-source` as documented-but-dead.


<a id="oku-build-runs-the-checks-oku-check-runs-it-did-not-and-the-"></a>

**`oku build` runs the checks `oku check` runs — it did not, and the
gap was the whole point of one of them.** `find_unparseable_json`
exists because `find_json_pages` catches `JSONDecodeError` and moves
on, so a page whose JSON stops parsing disappears from discovery
without a word. Only `cmd_check` ever called it. `cmd_build` called
`check_pages` over whatever discovery RETURNED — which is the set that
parsed — under a comment saying it "runs the same checks as `oku check`
so the build never produces a doctree that the standalone linter would
have rejected". Reproduced: a legacy page JSON with a trailing comma,
its own `.html` stub sitting beside it, and `oku build` printed
`✓ Doctree check: 1 page(s) clean`, exited 0, and wrote a site with the
page gone from the tree, the manifest and the search index. The refusal
path was already there and had nothing to refuse. Both surfaces call
`unparseable_json_issues` now, so there is one scan rather than two
lists that can disagree.

<a id="and-its-severity-follows-what-can-be-known-which-is-the-reas"></a>

**And its severity follows what can be known, which is the reason it
could not just be switched on.** Every unparseable `.json` was an
`error`, and a real tree is full of `.json` that was never a page:
measured on a research tree of 73 markdown pages, 104 of them, three
being saved HTTP error responses an author had deliberately kept as
evidence and annotated as such. Honouring the scan in the build without
touching the severity would have refused to build that site over files
that are not in it. A file that will not parse cannot be shape-tested,
and shape is what `_is_page` decides page-ness by — so two facts
survive and the rest is a warning: **`kit.json`**, where the NAME is
the contract and a malformed one silently reverts the accent, the
domains, the languages and the placeholders for a whole tree; and **an
`.html` stub of the same stem**, which is the authoring pairing the kit
documents, so the file IS a page and the message says which page went.
A warning is printed by default and `--strict` still fails on it.

The severity and the code lead each branch as literals, which is the
convention `test_authority_agreement` needs — it reads emitted codes
out of the source, and a code reached only through a variable is one
the docs table is then told nothing emits. Held by
`test_check.py::TestAJsonThatWillNotParse`, six cases: the stub case
errors, the unclaimed case warns, `--strict` fails on the warning,
`kit.json` errors by its name, the build refuses and the page is
absent, and the build still ships over a `.json` that is not a page.

<a id="a-project-may-declare-gitignore-its-skip-list-and-must-ask-f"></a>

**A project may declare .gitignore its skip list, and must ask for
it.** `kit.json`'s `skip_gitignored: true` adds everything git ignores to
the walk's prune set — one `git ls-files -o -i --exclude-standard
--directory` per root, cached, `--directory` collapsing a wholly-ignored
subtree to one entry so the walk prunes instead of stat-ing it. It exists
because `SKIP_DIRS` can only list the names somebody remembered, and the
names that matter differ per project: `tmp`, `build`, `out`, `target`, a
recovered dataset, a scratch copy of the file being edited. One of those
is how it was found — a backup of `CLAUDE.md` under `tmp/` was walked,
turned into a page, and reported as fifteen `unresolved-link` warnings
against links that are correct where the original sits.

<a id="off-by-default-and-that-is-the-load-bearing-part"></a>

**Off by default, and that is the load-bearing part.** Gitignore is a
version-control policy; this is a publication policy. Plenty of projects
gitignore generated pages they fully intend to publish, and with the flag
on, editing `.gitignore` silently changes what the site contains — action
at a distance from a file nobody thinks of as build configuration. A
project that says nothing gets exactly the old walk, and `skip_dirs`
remains the direct way to say it, needing no git at all.

Switched on, the failure it introduces is a page that should build going
missing in silence, so: it stands down where it cannot know better (no
git, no repository, or a root that is ITSELF ignored — git answers `./`
there and everything below would look like junk), and it names itself
where it acts, one line counting what git pruned and listing only paths
the other rules would have walked. `dist` and `.idea` in that line would
be noise, and a line that is mostly noise is one nobody reads when it
finally matters. Held by `test_gitignored_walk.py`, whose first two cases
are the default path.

<a id="a-word-a-reader-might-also-write-cannot-be-a-string-table-ke"></a>

**A word a reader might also write cannot be a string-table key.** The
localize walk matches a key against the leaf text of every descendant of
an `.okt-*` host, and author content lives there too. The comment used to
say author prose was "unreachable twice over"; it is not. Measured on
this repo's own docs, the single word `Charts` as a key would rewrite 18
places — a page title in the tree, an `<h2>`, a `<tspan>` inside a
diagram. So the rail's landmark words (`Chart`, `Table`, `Section`,
`Figure`, …) go in under a `rail:` prefix that no author writes, reached
through `railKind()`, which falls back to the English word rather than to
the key. `test_i18n_coverage.py` derives the required set from
`RAIL_FIGURES` itself — a new rail figure fails on the day it is added,
not the day someone remembers — and asserts no bare rail word is a key;
`test_i18n_runtime.py` injects those words into author content, runs the
pass by hand, and requires them to come through unchanged.

Until then the rail was English on every page: `tipKind` was interpolated
raw into `Jump to {0} in {1}`, so a Turkish page read `Chart` inside a
Turkish sentence, and the tooltip is built on hover — after the one-shot
localize pass has already run, which is why the DOM walk was never going
to reach it.

<a id="a-path-in-a-document-is-a-thing-the-reader-can-look-inside"></a>

**A path in a document is a thing the reader can look inside.**
`[label](#f/<path>)` renders a chip: hover for a preview, click for the
whole file, copy button for the path. It exists because a path in a code
span is a dead end — the reader leaves the page, finds the file, comes
back — and that is what every document does with the paths it mentions.


<a id="the-build-carries-what-the-carried-files-reference"></a>

**The build carries what the carried files reference.**
`collect_file_closure` walks every carried markdown file breadth-first,
under `MAX_FILE_CLOSURE_BYTES` (4 MB, furthest first to go), and carries
each further file in `m._files_more` keyed by `rel` — its path from the
project root — because a path as authored inside a viewed file is
relative to THAT file and the page's own keys cannot answer it. The
references are found by making the carrier a page dict and walking its
strings, the way its own page would: a scan of the raw markdown found
one of the eleven references on the measured page, because the rest sat
in a table fence and `_strip_code` blanks fences with the code. A chip
inside a viewed file looks itself up by place
(`[data-oku-file-base]` + `__okuFileStore.lookup`, the build's two bases
from the file's own directory) and never by the page's keys — the same
string can name a different file. Measured on the research tree: 0
dead chips, and the standalone tree 1.8% larger.

<a id="and-the-images-a-carried-file-shows-travel-by-its-place-too"></a>

**And the images a carried file shows travel by its place too.** A
note a chip carries wrote `![x](img/dot.svg)`, and the build read it as
the page's own: `_asset_hrefs` and `_rewrite_assets` walked the whole
page dict, carried text included, and resolved the href against the
PAGE's directory. Measured on a two-file tree where the page and the
note each hold an `img/dot.svg`: the standalone build rewrote the note's
text with the page's picture as a data: URI, so the viewer's Source view
showed a file that is not on disk, and in all three delivery modes the
viewer showed the page's 10 px picture where the note's 30 px one
belonged; an image beside a file the note names, above the docs tree,
loaded in none. `_CARRIED_KEYS` keeps the page's own scan and rewrite
out of `_files`, `_files_more` and `_file_assets`. `collect_file_assets`
resolves each carried markdown file's images from that file's place and
carries them in `m._file_assets` as data: URIs, keyed by the path the
href NAMES from there (the runtime has only that string), inside the
project, each under `MAX_INLINE_ASSET_BYTES` and all under
`MAX_FILE_ASSET_BYTES` (4 MB, nearest files first). The viewer hands
`renderMarkdownInto` an `asset` lookup (`__okuFileStore.asset`) that
runs before the rebase, for `src`, `poster` and `srcset`, the spellings
the build scans. It never tries the root as a second base, as a chip's
`lookup` does, because a browser resolves an image from one place.
`srcset` is read the way the HTML parser reads it, since a split on
commas cuts a data: URI in two. A carried file with no image spelling
is not parsed (`_may_show_an_image`, a superset of the scanner): on a
page carrying 754 KB of markdown in 18 files the parse added 47 ms to
every conversion, which an editor's preview pays per keystroke; the
check adds 2.8. Held by `test_viewed_file_images.py` and
`browser/test_viewed_file_images.py`, in all three delivery modes.

<a id="and-a-viewed-file-s-md-link-is-that-file-s-not-the-page-s"></a>

**And a viewed file's `.md` link is that file's, not the page's.**
`linkHref` made `[sib](sib.md)` in a viewed note `sib.html`, resolved
against the page: measured on a note outside the tree, a click left the
page for the page's own `sib.html`, or for Chrome's error page and a 404
where there was none. In a document drawn with `viewed` the link stays
as written; the click resolves it from `data-oku-file-base`, opens a
page of the tree (manifest `source`, `__okuFileStore.pageUrl`) as that
page and anything else in the viewer, looked up by place and never in
`__oku_local_docs__`, which is keyed by the page's hrefs. The closure
carries those files by place, from the file's own directory only, as a
browser resolves a link, and `collect_local_docs` no longer reads
carried text as the page's. See
[the .md link rule](../PRESENTATION-RULES.md#a-link-to-a-md-file-opens-the-kit-s-viewer-not-t).

<a id="the-full-path-is-derived-never-shipped"></a>

**The full path is derived, never shipped.** A built page works out the
docs root from its own URL (`…/dist/standalone/<page>.html`) and the
project root from `m._rel`, the page's own place in the project; both
directions occur, a docs tree inside its project and a build run above
it. Under `oku serve` the server puts `root_abs` in the manifest, and
only while bound to loopback — `--host 0.0.0.0` publishes the server
and the path must not go with it. A deployed site knows neither and
shows the project path. That keeps the artifact naming a layout and
never an account, which is the rule the rebuild command already
follows. **Open file** opens a markdown file that is a page of the tree
as that page, and any other file as itself over `file://`; a served page
cannot hand the browser a `file://` URL, so there it is not offered
rather than offered broken. Held by `browser/test_file_viewer.py`,
whose behaviour cases all fail against the kit without this change, and
`test_file_closure.py`.

<a id="a-shared-page-carries-only-itself-and-what-it-reaches"></a>

**A shared page carries only itself, and what it reaches.** `oku build`
publishes a tree, so one report sent out of `atolye/raporlar` took the
titles of fifty others with it (manifest, llms.txt, Pagefind), its
carried notes kept their `/Users/...` paths, and its PDF chips opened
nothing because a PDF is named, never carried. `oku pack` is the shape
for sending: the named pages, the pages of the same project their prose
`.md` links reach (one past the fence goes only when it is named on the
command line), every file any of them names as a real file (a chip's payload gets the
file's relative `url`, which is what makes a PDF chip open it in a tab),
under the common root of all of it, with the site tree, manifest and
llms.txt built from those pages alone. No Pagefind (its worker and wasm
would loosen a host's CSP; `_pack.json` carries each page's plain text
instead) and no rebuild command. The leak check runs on the BUILT
package, before the swap into `--out`, and reports each hit against the
markdown that carried it, at its line; there is no flag to skip it,
because the fix is in the source. It reads what a recipient can open, not
only the bytes: a PDF's compressed streams and UTF-16 title, a zip's
members, a base64 image inside the page JSON (`_readable`), and a load in
any spelling HTML has (`_html_refs`). Held by `test_pack.py` and
`browser/test_pack_under_a_prefix.py`, which serves the package under
`/d/x/` behind the strict CSP a host would send.

<a id="a-host-with-many-packages-serves-one-kit-oku-kit-export-oku-"></a>

**A host with many packages serves one kit: `oku kit export` + `oku pack
--kit <export> --kit-url /k/`.** chrome.js found both the docs root and the kit by
the `_oku/` in its own tags, so a stub naming `/k/<id>/` lost both — the
root fell back to the page's directory and every lazy load (mermaid,
Prism, i18n, the registries) went to an `_oku/` the package lacks. The
stub now names them: `oku-docs-root` (relative, so prefixes still work)
and `oku-kit-base`, which `__okuKitBase` reads; every kit-relative URL in
chrome.js goes through `__okuKitBase`, never `__okuDocsRoot + '_oku/'`.
The export is addressed by its content, so it carries every grammar of
the pinned Prism (cached in `~/.cache/oku/`), not the vendor directory's
grammars, which grow with every project's build. The export is five
layers named for their content (`core-`, `fonts-`, `mermaid-`, `prism-`,
`katex-` + 16 hex, `layer_id` in pack.py; pano checks every name with the same
rule), so a release that changes only oku's code renames only the core
and readers keep mermaid and the fonts cached. The stub names each
vendor layer (`oku-vendor-<name>`), which `__okuVendorPath(part)` reads;
a vendor load that skips it still works and quietly loses that. Held by
`browser/test_pack_shared_kit.py`, which watches each lazy load arrive
from its own layer, since a load that never happens fails nothing.


<a id="print-is-looked-at-sheet-by-sheet"></a>

**Print is looked at, sheet by sheet.** The print rules were written and
tested as text, and the first PDF anyone looked at had one letter of code
per line (docs/charts.md came to 447 pages, 88 after). Three traps, all in
chrome.css's `@media print`. A grid cell taken out with `display: none`
moves the next one into its column: the fold marker was the second of a
code line's three, so the code names its column. A repeated `<thead>`
paints its cells and not a button inside them, so the sort button is
`display: contents` there. And a transition starts when the media flips,
so the sheet is taken with the screen's colours: transitions are off in
print. Held by `browser/test_pdf.py`, which reads the text, its size in
points and the sheet it is on out of the PDF.

<a id="mermaid-and-prism-are-fetched-once-not-per-page"></a>

**mermaid and Prism are fetched once, not per page.** Both were loaded
from a CDN at runtime, so a built page with no network drew no diagrams
and highlighted no code. `oku vendor` fetches them into
`kit/vendor/` (gitignored, not in the wheel — it is a cache), `oku build`
does it automatically the first time, and the build copies one shared
`_oku/vendor/` beside the output. Every loader tries that copy and falls
back to the CDN, so a page that travels away from its vendor directory
still works with a network.

<a id="mermaid-is-one-release-named-by-its-bytes"></a>

**mermaid is one release, named by its bytes.** `_MERMAID_VERSION` was
`"10"`, a range, and the fetch skipped any file that existed, so a copy
vendored once stayed for good: this checkout still served 10.9.8, whose
bundled KaTeX has GHSA-238p-pmpm-9mq7, after the pin said 12. The pin is
now a release plus its SRI digest (`_MERMAID_SRI`): other bytes are
refused, a vendored copy with another digest is deleted and refetched,
and chrome.js's CDN fallback names the same release with the digest as
`integrity`. Moving the pin means moving both, which
`test_vendor_pins.py` holds. The kit sets `securityLevel: 'strict'` and
`suppressErrorRendering: true` itself (`browser/test_mermaid_security.py`),
and `look: 'classic'` plus `layout: 'dagre'` for the graph types,
because 12.x defaults them to ELK and the shaded 'neo' look, which
ignore the kit's spacing and shade under its palette.

<a id="a-page-asks-for-the-grammars-it-uses-and-only-for-those"></a>

**A page asks for the grammars it uses, and only for those.** The
autoloader takes ONE base, so once Prism is served locally a component
that is not in the vendor directory cannot fall back to the CDN — it
404s and the block renders as plain text, with the reader's console the
only place that says so. Two halves, because there were two failures.

<a id="the-tree-says-which-grammars-it-needs"></a>

**The tree says which grammars it needs.** `_PRISM_LANGS` is a hand
list, so it holds the languages somebody thought of; an author writing
an `hcl` fence got a failed request and an unhighlighted block past a clean
`oku check`. `oku build` now collects the languages its pages actually
use — through `_code_langs`, the one scanner the check also reads, so
the warning and the fetch cannot disagree — and fetches the missing ones
into the shared cache before the check runs. `oku vendor` does the same
for the tree it is run in, when the cwd is one. The baseline itself is
resolved through the catalog on the way out: it named `php` and not
`markup-templating`, which php requires, so an offline page with a PHP
block loaded neither — a hand list cannot be dependency-complete and is
no longer asked to be.

<a id="the-kit-stops-asking-for-what-it-cannot-serve"></a>

**The kit stops asking for what it cannot serve.** `oku vendor` writes
`vendor/prism/carried.js` — the directory declaring its own contents,
loaded with a script tag because a standalone page is opened over
`file://` where fetch is refused before a request is made — and the
loader refuses any name outside it. That used to be declined for want
of an alias list, and the note said so; the list exists now. A refusal
loses nothing, because the request it replaces returns 404: measured on
this repo's own docs, 16 `text` fences at one failed request each,
plus one per grammar the baseline had not thought of. Two things keep it
honest — it applies only when the core was served locally, since from
the CDN every grammar is reachable, and it resolves aliases the way the
autoloader does (`rb` is ruby, `adoc` is asciidoc), because a rule
reading ids alone refuses every alias of a language it is carrying.

<a id="src-oku-prism-catalog-json-is-what-makes-both-decidable"></a>

**`src/oku/prism_catalog.json` is what makes both decidable**, generated
from Prism's own components.json by `tools/prism_catalog.py` and
committed so `oku check` answers the same on a fresh clone with no
vendor directory and no network. It carries the three facts the
directory cannot: which names are grammars (`hcl` is, `text` is not, and
only the first is worth a warning), what an alias resolves to, and what
each grammar requires. `code-lang-missing` is the warning; it stands
down entirely where no Prism is vendored, because then every component
comes from the CDN and nothing is missing. Held by
`test_prism_catalog.py`, the `TestACodeFenceNamesAGrammarTheKitCarries`
section of `test_check.py`, and `browser/test_code_language_carried.py`
in both delivery modes.

Four spellings reach Prism and `_code_langs` reads all four: a fence's
info string, a `code` / `annotated-code` / `live-snippet` block's `lang`,
and an HTML island writing `class="language-x"` — that last one is
highlighted by the same page-level sweep, so it needs the same grammar.
It is judged on the text with fences and code spans blanked, which is
where every SAMPLE of that attribute lives; a page documenting islands
shows it inside a fence and the rule never sees that one.

<a id="an-unclosed-code-fence-takes-the-rest-of-the-page-with-it-an"></a>

**An unclosed code fence takes the rest of the page with it, and now
says so.** A fence opener has to start its line, so a ``` run named
mid-sentence is nothing — which is what makes the slip easy: wrap a
paragraph so the next line BEGINS with one and CommonMark opens a block
that runs to the end of the document. Every heading, paragraph and
figure after it is inside a code block and the ids they carried are gone
from the page. It happened while writing the vendor paragraph on
`docs/cli.md`: `## oku migrate` disappeared, the page built, `oku check`
was clean, and the only thing that fired was `translation-anchor-drift`
on the OTHER language, because the two files stopped agreeing about
which ids exist — on a monolingual page nothing would have said
anything. `_split_md_fences` records whether each fence closed (the
record was emitted either way before, so no reader of that function
could tell) and `fence-unclosed` is an error, for the reason
`island-unclosed` is one: the content after it is not mis-styled, it is
gone. Held by `TestAFenceThatNeverCloses` in `test_check.py`.

<a id="they-are-deliberately-not-inlined"></a>

**They are deliberately NOT inlined.** mermaid is 5.8 MB against a 1.5 MB
standalone page, and a tree would carry one copy per page that draws
anything. Offline does not require a single file — it requires the bytes
to be reachable, which one shared directory achieves at 1/38th the cost
here. `test_vendor_offline.py` blocks every origin and asserts the
diagram draws, the code is coloured, and nothing reached a CDN; the last
one matters because the fallback would otherwise mask a broken local
copy. It also asserts the page did NOT grow, which is what catches
someone "fixing" offline support by inlining.

<a id="the-typefaces-are-vendored-too-and-they-have-no-cdn-behind-t"></a>

**The typefaces are vendored too, and they have no CDN behind them.**
`chrome.css` used to open with an `@import` of fonts.googleapis.com, so
every page of every built tree fetched two families from a third party
on load — measured on a standalone page opened over `file://`: three
requests, one to fonts.googleapis.com and two to fonts.gstatic.com. That
is the kit telling Google who is reading a document it was handed, which
is the exact thing the rebuild button refuses to do for its own build
stamp. `oku vendor` fetches eight variable woff2 (Atkinson Hyperlegible
Next in both styles, Bricolage Grotesque and JetBrains Mono, latin +
latin-ext) into `vendor/fonts/`, and the `@font-face` rules name
them relative to chrome.css — so serve and `dist/site` resolve them with
nothing injected, and `build_standalone` repoints them at its own
`_oku/vendor/` copy through `_retarget_font_urls`.

Three parts of that are decisions. **latin-ext is not optional**: `ş` and
`ğ` live there, so shipping only latin changes typeface in the middle of
a Turkish word. **No file, no rule** — when the fonts were never fetched
both builds DROP the `@font-face` blocks rather than shipping a URL to a
file they did not carry, because a failed request per page buys nothing
the font-family fallbacks do not already give. And **a missing face
counts as none at all** (`vendor_fonts_present` is all-or-nothing), since
half a set renders one alphabet in Inter and the other in the system
stack, which reads as a rendering bug. Held by
`test_fonts_are_local.py`, which loads both delivered trees with every
non-local origin refused, asserts the route actually fired, and asserts
Turkish letters resolve to a loaded face.

<a id="okuvendorpath-is-a-function-window-okuvendorbase-is-a-string"></a>

**`__okuVendorPath()` is a function; `window.__okuVendorBase` is a
string.** The names differ deliberately. A top-level
`function __okuVendorBase()` and the injected
`window.__okuVendorBase = "../_oku/vendor/"` share one global binding,
and whichever loads second wins — which presented as every dependency
failing to load, including the line numbers that had nothing to do with
the change.

<a id="seven-sources-decide-what-a-block-kind-is-and-they-cannot-se"></a>

**Seven sources decide what a block kind is, and they cannot see each
other.** `_FENCE_KINDS` (cli) and `FENCE_KINDS` (renderer.js) say what
lifts; `$defs` says what validates; the `case` dispatch says what draws;
`_KNOWN_BLOCK_KINDS` says what the lint accepts; `examples.json` says
what `oku spec` can answer for; and the `required` map at the foot of
renderer.js mirrors the schema's own `required` arrays. A kind in some
and not the others is never a crash — it is a fence that lifts into a
block nothing validates, or a linter rejecting a page the kit draws.
Both have shipped: `oku-chart-grid` (rejected by the lint, drawn by the
renderer) and `oku-tldr` (documented fence, validated by nothing).

`test_authority_agreement.py` holds them against each other, and
`test_block_contract.py` covers the required-field mirror. The rule:
**anything an author can write must validate, draw, and be printable by
`oku spec`.** Adding a primitive means adding it in all of them — the
tests name which one you missed.

A ninth source is the interactivity table in `docs/roadmap.md`, and it
had already rotted: 28 variants recorded against a kit shipping 53, so a
reader who took it for the catalog saw about half of one, with three
stale footnotes under it. A hand-maintained list beside a growing enum
never fails on its own. Only ROW COVERAGE is held by a test — the rows
must be the chart types the kit ships, and the two language files must
carry the same marks — because that is a set comparison and it is the
half that rots. The CELL values are a browser measurement and come from
`tools/chart_capabilities.py`, which is committed for exactly that
reason: a number nobody can reproduce is a number nobody should trust.
Two things about that script are load-bearing and were both learned by
getting them wrong. **One chart per page and one page LOAD per chart** —
measuring on a shared 53-chart page returns different answers on
different runs, because an earlier hover, pin or focus is still in
effect. And **a detector must match what the kit draws, not what one
helper happens to use**: reading only `.okc-generic-cursor` and
`.okc-cartesian-cursor`, two of the seven cursor classes that exist,
reported ridgeline, sparkline, gauge and the DIV bar charts as having no
cursor — the very charts the old footnote called the sweep-axis ones,
which is what made the error visible.

A tenth is `kit/schema/project-kit.schema.json`, which is the strangest
of them: it ships in the wheel, an editor autocompletes from the URL a
`kit.json` names in its first line, and until now **nothing in this tool
ever opened it**. It said `additionalProperties: false` over eleven
properties while `cli.py` read five more — `languages`,
`defaultLanguage`, `skip_dirs`, `skip_gitignored`, `rebuild_command` —
so the published contract refused three keys this repo's OWN
`docs/kit.json` sets, and the file naming the contract was invalid
against it.

The drift is only half of it. Every reader of a `kit.json` is a
`data.get("key")` with a default behind it, which is the right shape for
a file whose keys are all optional and the wrong shape for one nobody
validates: `personalisation` for `personalization` is not an error
anywhere — not in the CLI, not in the browser console, not under
`oku check --strict` — it is every reader placeholder in the tree
silently going unfilled. `oku check` reads the file now
(`kit-invalid`, warning, with the nearest key it does know), a malformed
one is an error rather than a silent revert to defaults (it came off
`find_unparseable_json`'s exclusion list, which exists so a stray
`package.json` cannot break a build and had taken the kit's own config
with it), and `oku spec kit` prints the keys — because raising a
complaint without somewhere to look up the answer is nagging. Both
directions are held by `test_kit_config.py`, and the forward one is
derived from the AST rather than listed: a hand-written list is exactly
what the schema was.

<a id="the-check-resolves-a-registry-reference-the-way-the-runtime-"></a>

**The check resolves a registry reference the way the runtime does, or
it is checking a different page.** `resolveGlossary` walks
`kit.domains` — the list `kit.json` activates, empty when it activates
nothing — and searches the central file for each plus the project's own
entries merged over it. `oku check` used to index every file under
`kit/glossary/` and never open `kit.json`, which was wrong in both
directions at once: the documented way to add a project term
(`"glossary": {"web": {"OurInternalTerm": …}}`, the example
`docs/glossary.md` prints) was reported `unresolved-glossary` and failed
`--strict`, while a term from a domain the project never activated
passed and rendered as an unknown-entry card on hover. A project with
no `kit.json` at all resolves NOTHING at runtime, and the check said
every reference was fine. `_active_registry` cuts the slice the lookup
would see, and the message says which of three things happened — no
domains declared, the entry lives in a domain you did not activate
(named, so the author adds a domain rather than respelling a reference
that is spelled right), or it is nowhere. Held by the glossary section
of `test_check.py`; the runtime's own four documented rules — domain
order, `lang` then `lang_fallback` then any, local-over-central, the
same for ext-refs — are held in both delivery modes by
`browser/test_registry_resolution.py`, and the two modes are required to
agree.

The element form is the second half of the same rule. The link form
carries the id alone, so a QUALIFIED reference — `in="…"` to pin one
domain — is written as `<glossary-term term="…" in="…">` inside an HTML
island, which is what `docs/glossary.md` shows and the only way to write
it. The check read the link form and nothing else, so an island naming
a term that exists nowhere, or restricting the lookup to a domain the
project never activated, passed `--strict` and rendered as an
unknown-entry card in both delivery modes. `_lint_md_string` collects
the element form on island lines — on the MASKED line, so a tag inside a
code span is the tag being named, and never inside a raw-text body,
where it is a sample — and returns it beside the link-form lists, with
the line it was on. `in` is mirrored the way the runtime reads it:
`kit.glossary[in]` holds the central file if the domain is active plus
the project's local entries whatever `domains` says, so an `in` naming
a domain reachable by neither is reported as that, not as "not found".
And the severity + code lead each row of the table that drives the
loop, because `test_authority_agreement` reads emitted codes out of the
source — a code reached only through a loop variable is one the docs
table is then told nothing emits.

<a id="info-tip-is-a-fence-now"></a>

**`info-tip` is a fence now.** It was drawn by the renderer, documented
in the briefing as the canonical wrong-but-valid example, and reachable
from nowhere: no fence, no `$defs`, and the v1 shim turns legacy ones
into markdown. `docs/reference.md` demonstrated it with a `> [!TIP]`
admonition standing in for the real thing. It has a schema entry and a
fence, so the primitive the renderer implements is one an author can
actually write.
