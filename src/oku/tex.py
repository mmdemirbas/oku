"""Math: where a formula is in a page, and what KaTeX will refuse in it.

A formula is written two ways. A ```math fence is a display formula and
lifts to a typed `math` block. Inside prose, `$…$` is an inline formula
and `$$…$$` a display one; renderer.js draws both through KaTeX.

The inline form is the one with a hazard: prose is full of `$` that is
money. The rule is pandoc's, which GitHub's own math follows closely: the
opening `$` is followed by a non-space, the closing `$` is preceded by a
non-space and NOT followed by a digit, and `\\$` is a dollar sign. So
`$5 and $10`, `$10-$20` and `US$5/US$6` stay prose, and `$x$` is math.

Two more refusals than pandoc, both measured on 1,052 delivered research
pages, where pandoc's rule alone misread three: a `$` followed by
punctuation (`10–120 $, kabaca … ₺/$` — Turkish puts the sign after the
number) and `${` (`${Prefix}/${K}`, the interpolation of every shell and
template language). A formula never opens with `,` `.` `;` `:` `!` `?`
`)` `]` `}`, and one that opens with `{` can be written without it.

And no formula holds a backtick. The renderer scans left to right, so a
`$` in prose and a `$` inside a later code span would otherwise pair up
across the span's opening backtick — measured on ``$10-$20, and `$x$` ``,
where the page drew a formula the check, which blanks code spans first,
never saw. A backtick ends the search, so the code span keeps its `$`.

`INLINE_MATH_SOURCE` is the pattern renderer.js splices into its inline
regex. It is written once here and held against the renderer's copy by
`test_math.py`, because the check and the page must agree about which
`$` opened a formula — otherwise the check reports a formula the reader
sees as prose, or says nothing about one the reader sees broken.

Python cannot run KaTeX, so `math_issues` checks what can be decided
without it: braces that balance, environments that close, `\\left` met by
`\\right`, and every command a name KaTeX defines (`katex_catalog.json`,
generated from the pinned release by tools/katex_catalog.py). What it
cannot decide — an argument of the wrong shape — KaTeX reports in the
page, as an in-place error and a warning in the indicator.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

# Groups: 1 display body (`$$…$$`), 2 inline body (`$…$`).
INLINE_MATH_SOURCE = (
    r"\$\$((?:[^$\\`]|\\[\s\S])+?)\$\$"
    r"|\$(?![{,.;:!?)\]}])((?:[^\s$\\`]|\\[\s\S])(?:(?:[^$\\`]|\\[\s\S])*?(?:[^\s$\\`]|\\[\s\S]))?)\$(?![0-9])"
)

# The renderer's escape group runs first, so `\$` is consumed before a
# `$` could open anything. The same alternation here, for the same reason.
_ESCAPE = r"\\[\\`*_{}\[\]()#+\-.!|~<>&\"'$]"
_SCAN_RE = re.compile(_ESCAPE + "|" + INLINE_MATH_SOURCE)


def inline_math_spans(text: str) -> list[tuple[int, str, bool]]:
    """(offset, tex, display) for every formula in a stretch of prose.

    The caller blanks code spans and fences first, keeping offsets — a
    `$` inside a code span is text, as it is on the page."""
    out: list[tuple[int, str, bool]] = []
    for m in _SCAN_RE.finditer(text):
        if m.group(1) is not None:
            out.append((m.start(), m.group(1), True))
        elif m.group(2) is not None:
            out.append((m.start(), m.group(2), False))
    return out


_catalog: frozenset[str] | None = None


def katex_commands() -> frozenset[str]:
    global _catalog
    if _catalog is None:
        try:
            data = json.loads(
                (Path(__file__).resolve().parent / "katex_catalog.json").read_text(encoding="utf-8")
            )
            _catalog = frozenset(data.get("commands") or [])
        except (OSError, json.JSONDecodeError):
            _catalog = frozenset()
    return _catalog


# A control word, a control symbol (`\{`, `\\`, `\,`), a brace, or a
# comment to the end of the line — the four things the walk below counts.
_TOKEN_RE = re.compile(r"\\([A-Za-z]+)\*?|\\[\s\S]|[{}]|%[^\n]*")
_DEFINED_RE = re.compile(
    r"\\(?:def|gdef|edef|xdef|let|global\\def)\s*\\([A-Za-z]+)"
    r"|\\(?:newcommand|renewcommand|providecommand)\*?\s*\{?\s*\\([A-Za-z]+)"
)
_ENV_RE = re.compile(r"\s*\{([A-Za-z*]+)\}")


def math_issues(tex: str) -> list[tuple[str, str, str]]:
    """(severity, code, message) for what KaTeX would refuse in `tex`.

    `math-invalid` is an error: the formula does not draw at all. A
    command outside the catalog is `math-unknown-command`, a warning,
    because the catalog is read out of the release and a name it misses
    would otherwise refuse a page KaTeX draws."""
    if not tex.strip():
        return [("error", "math-invalid", "the formula is empty, so nothing draws.")]
    out: list[tuple[str, str, str]] = []
    depth = 0
    envs: list[str] = []
    lefts = 0
    unknown: list[str] = []
    known = katex_commands()
    defined = {a or b for a, b in _DEFINED_RE.findall(tex)}
    for m in _TOKEN_RE.finditer(tex):
        tok = m.group(0)
        name = m.group(1)
        if tok == "{":
            depth += 1
        elif tok == "}":
            depth -= 1
            if depth < 0:
                out.append(("error", "math-invalid", "a `}` closes a group that was never opened."))
                depth = 0
        elif name in ("begin", "end"):
            env = _ENV_RE.match(tex, m.end())
            if not env:
                out.append(("error", "math-invalid", f"`\\{name}` needs an environment name in braces."))
                continue
            if name == "begin":
                envs.append(env.group(1))
            elif not envs or envs[-1] != env.group(1):
                expect = f"`\\end{{{envs[-1]}}}`" if envs else "nothing"
                out.append(("error", "math-invalid", f"`\\end{{{env.group(1)}}}` where {expect} was open."))
                # One mistake, one report: the `\end` closes what was open
                # (or, when it names an outer environment, everything
                # inside it), so the walk does not report it again at the end.
                if env.group(1) in envs:
                    del envs[envs.index(env.group(1)) :]
                elif envs:
                    envs.pop()
            else:
                envs.pop()
        elif name == "left":
            lefts += 1
        elif name == "right":
            lefts -= 1
            if lefts < 0:
                out.append(("error", "math-invalid", "a `\\right` with no `\\left` before it."))
                lefts = 0
        elif name and known and name not in known and name not in defined and name not in unknown:
            unknown.append(name)
    if depth > 0:
        out.append(("error", "math-invalid", f"{depth} `{{` never closed."))
    for env in envs:
        out.append(("error", "math-invalid", f"`\\begin{{{env}}}` is never ended."))
    if lefts > 0:
        out.append(("error", "math-invalid", f"{lefts} `\\left` without a `\\right`."))
    if unknown:
        names = ", ".join(f"`\\{n}`" for n in unknown[:4])
        out.append(
            (
                "warning",
                "math-unknown-command",
                f"{names} {'is' if len(unknown) == 1 else 'are'} not a KaTeX command, so the formula "
                "draws as an error. Define it in the formula with `\\newcommand`, or write it with "
                "commands KaTeX has (https://katex.org/docs/supported).",
            )
        )
    return out
