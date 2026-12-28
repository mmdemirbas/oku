"""The sources that decide what a block kind IS must agree.

Six places encode that answer, and none of them can see the others:

| source | answers |
|---|---|
| `_FENCE_KINDS` (cli) | which ```oku-… fences the converter lifts |
| `FENCE_KINDS` (renderer.js) | the same question, in the browser |
| `$defs` (page.schema.json) | which typed blocks validate |
| the `case` dispatch (renderer.js) | which typed blocks draw |
| `_KNOWN_BLOCK_KINDS` (cli) | which the structural lint accepts |
| `examples.json` | which `oku spec` can answer for |
| the `required` map (renderer.js) | which fields each must carry |

The last one has its own guard in `test_block_contract.py` — it caught
this file's author adding `info-tip` to the schema and not to it.

A kind present in some and absent from others is not a crash. It is a
fence that lifts into a block nothing validates, or a kind the linter
rejects that the renderer draws — and both have shipped here:

- `oku-chart-grid` was a documented fence, drawn by the renderer and
  blessed by the schema, that `oku check` rejected as an unknown kind.
- `oku-tldr` was a documented fence that lifted into a block with no
  `$defs` entry and no renderer case, so it failed validation and could
  never have drawn. Nothing in this repo used it, so nothing failed.

Both were found by hand. This is the check that finds the next one.

The rule enforced: **anything an author can write must validate, draw,
and be printable by `oku spec`.** Kinds reachable only from a v1/JSON
page are held to less — they are legacy, and the shim converts most of
them to markdown before the schema ever sees them.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from oku import cli


KIT = Path(__file__).resolve().parents[2] / "kit"
RENDERER = (KIT / "renderer.js").read_text(encoding="utf-8")
SCHEMA = json.loads((KIT / "schema" / "page.schema.json").read_text(encoding="utf-8"))

SCHEMA_KINDS = {
    ref.split("/")[-1] for ref in (x.get("$ref", "") for x in SCHEMA["$defs"]["block"]["oneOf"]) if ref
}
DISPATCH_KINDS = set(re.findall(r"case '([a-z-]+)':\s*el = this\._render", RENDERER))
EXAMPLE_KINDS = set(cli._load_examples()["blocks"])


def _renderer_fence_kinds() -> set[str]:
    m = re.search(r"const FENCE_KINDS = \[(.*?)\];", RENDERER, re.S)
    assert m, "FENCE_KINDS moved in renderer.js — this test cannot see it any more"
    return set(re.findall(r"'([a-z-]+)'", m.group(1)))


def test_both_lifters_agree_on_what_a_fence_is() -> None:
    """The CLI lifts fences at build time and renderer.js lifts them in
    the browser. A kind in one and not the other renders differently
    depending on how the page was opened."""
    assert cli._FENCE_KINDS == _renderer_fence_kinds()


@pytest.mark.parametrize("kind", sorted(cli._FENCE_KINDS))
def test_every_fence_kind_validates(kind: str) -> None:
    """`oku-tldr` lifted into a block the schema had no entry for, so a
    page using the documented fence failed `oku check`."""
    assert kind in SCHEMA_KINDS, (
        f"```oku-{kind} lifts to a typed block with no $defs entry — authoring it produces a schema error"
    )


@pytest.mark.parametrize("kind", sorted(cli._FENCE_KINDS))
def test_every_fence_kind_draws(kind: str) -> None:
    """The other half of the same bug: a block that validates and then
    reaches a renderer with no case for it."""
    assert kind in DISPATCH_KINDS, f"```oku-{kind} lifts to a typed block renderer.js does not draw"


@pytest.mark.parametrize("kind", sorted(cli._FENCE_KINDS))
def test_every_fence_kind_is_accepted_by_the_lint(kind: str) -> None:
    """`oku-chart-grid` was rejected as `unknown-kind` while the renderer
    drew it — the linter refusing a page the kit renders."""
    assert kind in cli._KNOWN_BLOCK_KINDS


@pytest.mark.parametrize("kind", sorted(cli._FENCE_KINDS))
def test_every_fence_kind_is_printable(kind: str) -> None:
    """An author who cannot get the payload from `oku spec` reads the
    schema instead, which is the cost the command exists to remove."""
    assert kind in EXAMPLE_KINDS
    entry = cli._spec_entry(kind)
    assert entry and entry["fence"] == f"oku-{kind}", entry


def test_a_kind_the_schema_validates_can_also_be_drawn() -> None:
    """Direction reversed: a `$defs` entry nothing renders is a payload
    the linter blesses and the reader never sees."""
    undrawn = sorted(SCHEMA_KINDS - DISPATCH_KINDS)
    assert undrawn == [], f"schema validates {undrawn}, renderer draws none of them"


def test_a_kind_with_no_fence_says_how_to_write_it() -> None:
    """The kinds that exist but are not fences are the ones an author
    guesses at. Each must have a stated markdown form, or the guess has
    no answer — `code`, `image` and `svg` are all real `$defs` entries
    with no fence, and `oku spec` printed an ```oku-code fence for one
    of them before this was noticed."""
    fenceless = (SCHEMA_KINDS | DISPATCH_KINDS) - cli._FENCE_KINDS
    missing = sorted(k for k in fenceless if k not in cli._MARKDOWN_FORM_OF)
    assert missing == [], f"no stated markdown form for {missing}"


def test_the_two_html_tag_tables_agree() -> None:
    """Where an island ENDS is decided twice: renderer.js walks the
    tags to know which element the next block goes inside, and the lint
    walks them to know whether one is left open. Both need the same two
    tables — an element that takes no closing tag, and one whose body is
    text rather than markup. A tag in one table and not the other is a
    lint that reports an island the renderer closed, or the reverse."""
    void_js = re.search(r"const VOID_HTML_TAGS = \[(.*?)\];", RENDERER, re.S)
    assert void_js, "VOID_HTML_TAGS moved in renderer.js — this test cannot see it any more"
    assert set(re.findall(r"'([a-z]+)'", void_js.group(1))) == cli._VOID_HTML_TAGS

    raw_js = re.search(
        r"tag === 'script' \|\| tag === 'style' \|\| tag === 'pre' \|\| tag === 'textarea'",
        RENDERER,
    )
    assert raw_js, "the raw-text tag test moved in renderer.js"
    assert cli._RAW_TEXT_TAGS == {"script", "style", "pre", "textarea"}


def test_the_two_inline_tag_tables_agree() -> None:
    """The other half of the same question: which tag at column 0 does
    NOT open an island. A paragraph beginning `<code>bin/oku</code>` is
    prose in the browser and must be prose to the lint too."""
    m = re.search(r"const INLINE_HTML_TAGS = \[(.*?)\];", RENDERER, re.S)
    assert m, "INLINE_HTML_TAGS moved in renderer.js — this test cannot see it any more"
    assert set(re.findall(r"'([a-z]+)'", m.group(1))) == cli._INLINE_HTML_TAGS


def test_the_tag_the_lint_calls_inline_is_the_tag_the_parser_renders() -> None:
    """The third authority, and the one nothing held. Declaring a tag
    inline says a paragraph carrying it stays prose; it does not say the
    prose renderer will draw it. `a`, `code`, `em` and `strong` were
    declared and not drawn, so a page carrying one printed its own tags
    — measured on a delivered document, past a clean
    `oku check --strict`. The pattern is now spliced from the list, and
    this holds the splice: every inline tag except the void `<br>`, which
    has its own branch, must reach the pass-through."""
    m = re.search(r"<\(__TAGS__\)", RENDERER)
    assert m, "the inline-HTML branch no longer splices INLINE_HTML_TAGS into the pattern"

    paired = re.search(
        r"const INLINE_HTML_PAIRED = INLINE_HTML_TAGS\s*\.filter\(function \(t\) \{ return t !== '(\w+)'; \}\)",
        RENDERER,
    )
    assert paired, "INLINE_HTML_PAIRED moved in renderer.js — this test cannot see it any more"
    assert paired.group(1) == "br", "only the void <br> may be held out of the pass-through"

    # `<br>` is held out because a void element has no body to parse, not
    # because it is unsupported — its own branch must still be there.
    assert re.search(r"<br\\s\*\\/\?>", RENDERER), "the <br> branch left the inline pattern"


def test_every_inline_prefix_the_renderer_dispatches_is_a_named_kind() -> None:
    """The link-shaped primitives are decided in three places too:
    renderer.js dispatches on the href prefix, the lint collects the
    same prefixes as foreign hrefs, and `oku spec` has to be able to
    name them. `filepath` shipped with the first two and neither the
    third nor an entry in examples.json, so the one command that ships
    in the wheel and exists to answer "what can I write here" listed 70
    primitives and not that one."""
    prefixes = set(re.findall(r"href\.startsWith\('(#[a-z]/)'\)", RENDERER))
    assert prefixes, "the inline-prefix dispatch moved in renderer.js"
    assert set(cli._INLINE_KINDS.values()) == prefixes

    cli_src = Path(cli.__file__).read_text(encoding="utf-8")
    foreign = re.search(r"_FOREIGN_HREF_RE = re\.compile\((.*?)\)\n", cli_src, re.S)
    assert foreign, "the foreign-href pattern moved in cli.py"
    for prefix in prefixes:
        assert prefix in foreign.group(1), f"{prefix} is not treated as a foreign href by the lint"

    examples = json.loads((KIT / "schema" / "examples.json").read_text(encoding="utf-8"))
    assert set(examples.get("inline") or {}) == set(cli._INLINE_KINDS)
    for name in cli._INLINE_KINDS:
        entry = cli._spec_entry(name)
        assert entry and entry.get("inline"), name
        # The syntax alone answers "how". An author reaching for a
        # primitive is asking "when", which is the half that decides
        # whether it gets used at all.
        assert cli._INLINE_KINDS[name] in (entry["markdown"] or ""), name
        assert (entry.get("note") or "").strip(), f"{name} has no note saying when to use it"


# ---------- issue codes ----------
#
# An eighth source with the same shape. `oku check` emits a code per
# issue and `docs/cli.md` prints the table a reader consults to find out
# what one means — in two languages, so three copies of one list. A code
# missing from the table is a warning whose only explanation is the
# message that fired; a code IN the table that nothing emits is a reader
# looking for behaviour that was renamed out from under them.
#
# Codes are read out of the source rather than provoked, because there
# is no page that triggers all of them at once. The count is asserted so
# a pattern that stops matching fails here instead of passing with an
# empty set — the failure mode of every source-scraping check.

# The check's own module and the two it hands a block to: `oku check`
# reports what tex.py and diagram_steps.py find, so those codes are the
# table's business too.
CLI_SRC = "".join(
    Path(module.__file__).read_text(encoding="utf-8") for module in (cli, cli._tex, cli._diagram_steps)
)
DOCS = Path(__file__).resolve().parents[2] / "docs"


# Four call shapes reach an issue list, and the reverse direction of the
# test below is what found the fourth: a scan that saw only two reported
# `chart-*`, `json-parse-failed` and `shadowed-source` as documented-but-
# dead, when all three are emitted through a helper or a dict literal.
_EMIT_PATTERNS = (
    r'add\(\s*\w+,\s*"[a-z]+",\s*"([a-z0-9-]+)"',  # add(p, severity, code, …)
    r'\(\s*"(?:error|warning|info)",\s*\n?\s*"([a-z0-9-]+)",',  # (severity, code, …) tuples
    r'\bbad\(\s*\n?\s*"([a-z0-9-]+)"',  # the chart rule's local helper
    # An issue built as a dict. Anchored on the severity above it: a
    # bare `"code": "…"` also matches a docstring showing the shape of
    # the `languages` key, and `tr` is not an issue code.
    r'"severity":\s*"[a-z]+",\s*\n\s*"code":\s*"([a-z0-9-]+)"',
)


def _emitted_codes() -> set[str]:
    codes: set[str] = set()
    for pattern in _EMIT_PATTERNS:
        codes |= set(re.findall(pattern, CLI_SRC))
    return codes


def _documented_codes(page: str) -> set[str]:
    """The code column of the severity table, not every backtick on the
    page — the prose around it names flags and keys in the same way."""
    text = (DOCS / page).read_text(encoding="utf-8")
    out: set[str] = set()
    for line in text.split("\n"):
        if not line.startswith('{"headers":['):
            continue
        table = json.loads(line)
        rows = table.get("rows") or []
        if not any(isinstance(r[1], str) and "`schema`" in r[1] for r in rows):
            continue
        for row in rows:
            out |= set(re.findall(r"`([a-z][a-z0-9-]*\*?)`", row[1]))
    return out


@pytest.mark.parametrize("page", ["cli.md", "cli.tr.md"])
def test_every_issue_code_is_in_the_table_a_reader_consults(page: str) -> None:
    emitted = _emitted_codes()
    assert len(emitted) >= 40, f"only {len(emitted)} codes found in cli.py — the scan broke"
    documented = _documented_codes(page)
    assert documented, f"no severity table found in docs/{page}"
    wildcards = {c[:-1] for c in documented if c.endswith("*")}
    missing = sorted(
        c for c in emitted if c not in documented and not any(c.startswith(w) for w in wildcards)
    )
    assert not missing, f"{page} does not explain: {missing}"


@pytest.mark.parametrize("page", ["cli.md", "cli.tr.md"])
def test_the_table_names_no_code_that_nothing_emits(page: str) -> None:
    emitted = _emitted_codes()
    stale = sorted(
        c
        for c in _documented_codes(page)
        if c not in emitted and not (c.endswith("*") and any(e.startswith(c[:-1]) for e in emitted))
    )
    assert not stale, f"{page} documents codes `oku check` no longer emits: {stale}"


# ---------------------------------------------------------------- accents

# Three lists say which accent tokens exist, and none of them can see the
# others: the palette map in `_applyAccent`, `_KIT_ACCENTS` in cli.py
# (which decides what `oku check` calls a typo), and the schema's own
# description, which is what `oku spec front-matter` prints at an author.
# They disagreed — the schema named seven, the map held three — and the
# four that fell through reached Mermaid as an unresolvable colour. Every
# diagram on a page with `accent: rose` became an error card while
# `oku check --strict` called the page clean.
_ACCENT_MAP_RE = re.compile(r"const palettes = \{(.*?)\n      \};", re.S)
_ACCENT_KEY_RE = re.compile(r"^\s*([a-z]+):\s*\{", re.M)
_SCHEMA_ACCENT_RE = re.compile(r"Kit color token \(([^)]+)\)")


def _renderer_accents() -> list[str]:
    body = _ACCENT_MAP_RE.search(RENDERER)
    assert body, "no palette map in renderer.js — the pattern moved"
    return _ACCENT_KEY_RE.findall(body.group(1))


def _schema_accents() -> list[str]:
    desc = SCHEMA["$defs"]["meta"]["properties"]["accent"]["description"]
    m = _SCHEMA_ACCENT_RE.search(desc)
    assert m, f"the accent description no longer names its tokens: {desc}"
    return m.group(1).split("/")


def test_the_renderer_tunes_every_accent_the_schema_documents() -> None:
    assert _renderer_accents() == _schema_accents()


def test_the_check_knows_every_accent_the_renderer_tunes() -> None:
    assert list(cli._KIT_ACCENTS) == _renderer_accents()


def test_no_kit_accent_is_left_to_the_browser_to_recognise() -> None:
    """A kit token that happens to also be a CSS colour name would work
    by coincidence — `violet` and `green` did, with a mismatched soft and
    strong and no dark variant, which is how the disagreement hid."""
    tuned = set(_renderer_accents())
    assert tuned == set(cli._KIT_ACCENTS), tuned ^ set(cli._KIT_ACCENTS)


# ---------------------------------------------------------------------
# The interactivity table and the chart types the kit actually ships.
#
# A ninth source of the kind this file exists for, and it had already
# drifted: the table recorded 28 variants against a kit shipping 53, so
# a reader who took it for the catalog saw about half of one. Nothing
# failed — a hand-maintained table beside a growing enum never does.
#
# Only ROW COVERAGE is held here, deliberately. Whether a given chart
# fades its siblings on hover is a browser measurement and belongs in
# the browser suite; whether the table has a row for every chart the kit
# draws is a set comparison, and it is the half that actually rotted.
# ---------------------------------------------------------------------

_TABLE_RE = re.compile(r'\{"headers":\["(?:Variant|Tür)".*?\]\]\}', re.S)


def _interactivity_rows(page: str) -> list[list]:
    src = (DOCS / page).read_text(encoding="utf-8")
    m = _TABLE_RE.search(src)
    assert m, f"{page} no longer carries an interactivity table"
    return json.loads(m.group(0))["rows"]


@pytest.mark.parametrize("page", ["roadmap.md", "roadmap.tr.md"])
def test_the_interactivity_table_records_every_chart_the_kit_draws(page: str) -> None:
    listed = [r[0] for r in _interactivity_rows(page)]
    shipped = sorted(json.loads((KIT / "schema" / "examples.json").read_text(encoding="utf-8"))["charts"])
    assert listed == shipped, {
        "missing from the table": sorted(set(shipped) - set(listed)),
        "in the table and not shipped": sorted(set(listed) - set(shipped)),
    }


def test_both_languages_record_the_same_capabilities() -> None:
    """The rows carry marks, not prose, so a translation has nothing to
    translate in them — which makes divergence pure drift. Only the
    headers differ, and those are compared by shape rather than by
    text."""
    en = _interactivity_rows("roadmap.md")
    tr = _interactivity_rows("roadmap.tr.md")
    assert en == tr, [(a[0], a[2:], b[2:]) for a, b in zip(en, tr, strict=True) if a != b]


# The five tones an author may name. Three places spell them and none
# can see the others: the schema's enum (what validates), renderer.js's
# TOKEN_COLORS (which tones the bar family draws as a class), and
# chrome.js's __okuChartPalette (what every SVG renderer paints). The
# CSS side — a fill rule and a swatch rule per tone — is a rendering
# question and is held in the browser by test_bar_tone_matches_its_swatch.
CHROME = (KIT / "chrome.js").read_text(encoding="utf-8")


def _schema_tones() -> set[str]:
    enums = set()

    def walk(o, key=""):
        if isinstance(o, dict):
            if key == "color" and "enum" in o:
                enums.add(tuple(o["enum"]))
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v, key)

    walk(SCHEMA["$defs"]["chart"])
    assert len(enums) == 1, f"the chart schema spells its colour tones {len(enums)} ways: {enums}"
    return set(next(iter(enums)))


def test_the_three_tone_lists_agree() -> None:
    m = re.search(r"var __okuChartPalette = \{([^}]*)\}", CHROME)
    assert m, "chrome.js no longer declares __okuChartPalette"
    palette = set(re.findall(r"(\w+):\s*'var\(", m.group(1)))
    t = re.search(r"const TOKEN_COLORS = \[([^\]]*)\]", RENDERER)
    assert t, "renderer.js no longer declares TOKEN_COLORS"
    tokens = set(re.findall(r"'(\w+)'", t.group(1)))
    schema = _schema_tones()
    assert palette == schema == tokens, {"palette": palette, "schema": schema, "TOKEN_COLORS": tokens}


def test_the_tone_table_is_written_once() -> None:
    """Thirty renderers carried their own copy of the table and two had
    lost `muted`. A copy is how a tone goes missing in one chart type."""
    copies = re.findall(r"success:\s*'var\(--success\)'", CHROME)
    assert len(copies) == 1, f"{len(copies)} copies of the tone table in chrome.js"


def test_the_kit_and_verify_call_the_same_text_too_small() -> None:
    """The kit turns a phone's flowchart at the size `oku verify` reports a
    diagram's text at. Verify keeps its own copy because it judges pages
    older kits built, so the two numbers are held here."""
    kit = re.search(r"var OKU_LEGIBLE_PX = ([\d.]+);", (KIT / "chrome.js").read_text(encoding="utf-8"))
    verify = re.search(r"const LEGIBLE_PX = ([\d.]+);", cli._VERIFY_PROBE)
    assert kit and verify and float(kit[1]) == float(verify[1])


def test_the_check_and_the_kit_walk_the_same_diagram_types() -> None:
    """A type only one of them knows is a page the check passes and the
    kit draws as a plain list, or the reverse."""
    block = re.search(
        r"var OKU_STEP_KINDS = \{(.*?)\};", (KIT / "chrome.js").read_text(encoding="utf-8"), re.S
    )
    assert block
    drawn = set(re.findall(r"'[\w-]+': '([\w-]+)'", block.group(1)))
    assert drawn == set(cli._diagram_steps.STEP_KINDS.values()) == set(cli._diagram_steps._READERS)
