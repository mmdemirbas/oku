# oku

An HTML kit plus a Python CLI (`oku`): an author writes a markdown page, the kit renders it in the
browser with Custom Elements. Every page ships as HTML; `.md` is what the author types (`.json` is the
older source format and keeps rendering).

## Where things are

| Path | Owns |
|---|---|
| `kit/chrome.js` | Custom Elements, page controls, figures, viewer, lightbox |
| `kit/chrome.css`, `kit/styles/` | Tokens and layout; one override layer per style |
| `kit/renderer.js` | Page dict to DOM |
| `kit/schema/page.schema.json` | The page contract; its chart `type` enum is the one list of chart types |
| `src/oku/cli.py` | Every command, the markdown converter, the lint |
| `src/oku/pack.py` | `oku pack`, `oku kit export` |
| `docs/` | The kit's own documentation, written with the kit |
| `ide/intellij/` | The preview plugin |

More on the page format, the build outputs and the install: `kit-rules/layout.md`.

## Commands

`./ctl --list` prints them all.

- `./ctl check`: schema and structural lint. Run it after any change to a page.
- `./ctl test <file>` or `-k`: the tests of what you changed. Browser tests are in `src/oku_tests/browser/`.
- `./ctl verify`: what CI runs. Once, at the end.
- `./ctl deploy`: reinstalls the global `oku` and compares kit stamps. Other projects build with that
  copy, so a kit change reaches them only after this. Never hand anyone the raw `uv tool install` line:
  without `--no-cache` it reports success and keeps the old kit.
- `./ctl deploy ide`: the IntelliJ plugin.

## Always

- Every fix lands with a test that fails without it; where it goes: `kit-rules/layout.md`.
  pytest alone does not show browser behaviour: open
  the page, reload hard (the browser keeps the old `chrome.js`), and use the control you changed.
- A layout rule is a number a test can assert (a bounding box, a computed style), not "looks right".
- A presentation rule for authors goes into `oku check`, not into prose.
- A new chart type or block kind must validate, draw and print; the schema, the renderer and the check
  each keep a list.
- Demos go into `docs/reference.md`. No `docs/<thing>-demo` page.
- No history in `docs/` ("round 3", "used to"). Count badges carry numbers only, no English words.
- The two-pane sidebar, the right-side contents list and the mid-edge collapse tab were removed on
  purpose. Do not bring them back.
- Look for the rule that wins before adding `!important`.

## Where the rules are

Files in `.claude/rules/` load when you touch what they cover. Each line there is one rule, the test
that holds it and a link to its reason. Read the reason before changing what the line covers.

| Touching | Loads |
|---|---|
| `kit/*.css`, `kit/*.js`, `kit/styles/` | `kit-page.md`, and `figures.md` for the two scripts |
| `src/oku/`, `kit/schema/`, `skill/` | `cli-and-format.md` |
| `ide/`, `src/oku/cli.py` | `editor-preview.md` |

The reasons are in `kit-rules/*.md` and `PRESENTATION-RULES.md`.

## Adding to these files

A fix does not add a paragraph here. When it leaves a rule the test cannot tell by itself, add one line
to the matching file in `.claude/rules/` and the reason to `kit-rules/`. A rule that a test or
`oku check` already enforces, with a message that says what to do, needs no line. This file stays under
6,000 characters.
