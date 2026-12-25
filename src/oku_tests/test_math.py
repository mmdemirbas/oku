"""Math: a ```math fence and `$…$` in a sentence, drawn by KaTeX.

Three things have to agree and none can see the others: the pattern the
renderer uses to find a formula in prose, the pattern the check uses to
find the same formula, and the list of commands the check believes KaTeX
has. Each is held here. The renderer's half — that KaTeX loads only on a
page with a formula, offline, and draws it — is in
`browser/test_math_renders.py`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from oku import cli, tex

ROOT = Path(__file__).resolve().parents[2]
RENDERER = (ROOT / "kit" / "renderer.js").read_text(encoding="utf-8")


def test_the_renderer_finds_a_formula_with_the_checks_pattern() -> None:
    m = re.search(r"const INLINE_MATH_SOURCE = /(.*)/\.source;", RENDERER)
    assert m, "INLINE_MATH_SOURCE moved in renderer.js — this test cannot see it any more"
    assert m.group(1) == tex.INLINE_MATH_SOURCE
    # And the escape group that runs before it takes `$`, so `\$` is a
    # dollar sign on the page as it is to the check.
    assert "&\"'$])|(`+)" in RENDERER, "the escape group lost `$`"


@pytest.mark.parametrize(
    "prose",
    [
        "It costs $5 and $10 a month.",
        "Between $10-$20 per seat.",
        "US$5/US$6 at the door.",
        "Reklam ayda ~10–120 $, kabaca 6 ₺/$ eder.",
        "A path `${HOME}/bin` and ${Prefix}/${K} in prose.",
        r"Escaped \$x\$ is two dollar signs.",
        "A code span `$x$` is code.",
        "Price $ 5 $ with spaces inside.",
    ],
)
def test_money_and_code_are_not_formulas(prose: str) -> None:
    assert tex.inline_math_spans(cli._mask_code_spans(prose)) == []


@pytest.mark.parametrize(
    ("prose", "found"),
    [
        ("The energy is $E = mc^2$.", [("E = mc^2", False)]),
        ("Both $a$ and $b_1$.", [("a", False), ("b_1", False)]),
        ("Display $$\\sum_i x_i$$ inline.", [("\\sum_i x_i", True)]),
        ("$$\n\\int_0^1 f\n$$", [("\n\\int_0^1 f\n", True)]),
        ("Costs $5, and $x$ is math.", [("x", False)]),
        ("A formula with a dollar $\\$5 + y$.", [("\\$5 + y", False)]),
    ],
)
def test_a_formula_is_found(prose: str, found: list[tuple[str, bool]]) -> None:
    assert [(t, d) for _o, t, d in tex.inline_math_spans(prose)] == found


def test_a_math_fence_lifts_and_migrates_back() -> None:
    src = "---\ntitle: T\n---\n\n```math\n\\frac{a}{b}\n```\n\nText with $x$.\n"
    page = cli.md_to_v2_page(src)
    assert page["b"] == [{"k": "math", "tex": "\\frac{a}{b}"}, "Text with $x$."]
    assert cli.md_to_v2_page(cli.page_to_md(page)) == page


def test_oku_spec_says_how_to_write_math() -> None:
    entry = cli._spec_entry("math")
    assert entry and entry["fence"] is None
    assert "```math" in entry["markdown"] and "$E = mc^2$" in entry["markdown"]
    assert "```math" in cli._MARKDOWN_FORM_OF["math"]


def _check(tmp_path: Path, body: str) -> list[dict]:
    (tmp_path / ".git").mkdir(exist_ok=True)
    (tmp_path / "kit.json").write_text('{"name": "t"}', encoding="utf-8")
    (tmp_path / "a.md").write_text(f"---\ntitle: A\nsummary: a\n---\n\n{body}", encoding="utf-8")
    return [
        i for i in cli.check_pages(cli.find_json_pages(tmp_path), tmp_path) if i["code"].startswith("math-")
    ]


def test_a_formula_that_will_not_draw_is_an_error_at_its_line(tmp_path: Path) -> None:
    issues = _check(tmp_path, "## A\n\nFirst.\n\n```math\n\\frac{a}{b\n```\n\nSecond, $\\left( x$ here.\n")
    got = sorted((i["code"], i["severity"], i.get("line")) for i in issues)
    assert got == [("math-invalid", "error", 10), ("math-invalid", "error", 14)], issues


def test_a_command_katex_lacks_is_named(tmp_path: Path) -> None:
    issues = _check(tmp_path, "Text.\n\nThe rationals $\\Q$ and $\\eqref{x}$.\n")
    assert [(i["code"], i["severity"], i.get("line")) for i in issues] == [
        ("math-unknown-command", "warning", 8),
        ("math-unknown-command", "warning", 8),
    ], issues
    assert "`\\Q`" in issues[0]["message"]


def test_a_command_the_formula_defines_is_known(tmp_path: Path) -> None:
    assert tex.math_issues(r"\newcommand{\Q}{\mathbb{Q}} \Q") == []
    assert tex.math_issues(r"\def\R{\mathbb{R}} x \in \R") == []


def test_clean_formulas_say_nothing(tmp_path: Path) -> None:
    body = (
        "```math\n\\begin{pmatrix} a & b \\\\ c & d \\end{pmatrix}\\left[\\frac{1}{2}\\right]\n```\n\n"
        "Inline $\\sum_{i=1}^{n} i = \\frac{n(n+1)}{2}$, a set $\\{x \\mid x > 0\\}$, money $5.\n"
    )
    assert _check(tmp_path, body) == []


def test_a_formula_inside_a_payload_is_checked(tmp_path: Path) -> None:
    body = '```oku-table\n{"headers":["f"],"rows":[["$\\\\frac{1}{$"]]}\n```\n'
    assert [i["code"] for i in _check(tmp_path, body)] == ["math-invalid"]


def test_the_catalog_is_the_pinned_release() -> None:
    data = json.loads((ROOT / "src" / "oku" / "katex_catalog.json").read_text(encoding="utf-8"))
    assert data["katex"] == cli._KATEX_VERSION
    names = set(data["commands"])
    for common in ("frac", "sum", "int", "mathbb", "begin", "left", "text", "operatorname", "R", "neq"):
        assert common in names, common
    # Not KaTeX's: the check must name these rather than bless them.
    assert not {"Q", "eqref", "ce"} & names


def test_the_catalog_matches_the_vendored_copy() -> None:
    js = cli.vendor_dir() / "katex" / "katex.min.js"
    if not js.exists() or cli._sri(js.read_bytes()) != cli._KATEX_FILES["katex.min.js"]:
        pytest.skip("no vendored KaTeX of the pinned release")
    import importlib.util

    spec = importlib.util.spec_from_file_location("katex_catalog", ROOT / "tools" / "katex_catalog.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    data = json.loads((ROOT / "src" / "oku" / "katex_catalog.json").read_text(encoding="utf-8"))
    assert mod.commands(js.read_text(encoding="utf-8")) == data["commands"]
