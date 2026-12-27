"""The hover highlight and the chart reading agree on what a mark is.

`_wireMarkHighlight` in chrome.js highlights a mark the pointer is on and
quietens the rest. What counts as a mark is `OKU_HL_MARKS`, and it has to
be the set the reading is wired to: every `rich('<selector>')` call plus
the Cartesian `.okc-dot`. A selector added to `rich()` and not to the
list is a chart type that answers the pointer and never highlights; one
in the list and not in `rich()` is a highlight on something that reads
nothing. chrome.css repeats the list inside its `.okc-hl-on` rule,
because the stylesheet cannot read a JavaScript string, so that copy is
held too. Three copies, none able to see the others.
"""

from __future__ import annotations

import re
from pathlib import Path

KIT = Path(__file__).resolve().parents[2] / "kit"
JS = (KIT / "chrome.js").read_text(encoding="utf-8")
CSS = (KIT / "chrome.css").read_text(encoding="utf-8")


def _split(selectors: str) -> set[str]:
    return {s.strip() for s in selectors.split(",") if s.strip()}


def _js_marks() -> set[str]:
    m = re.search(r"^var OKU_HL_MARKS = '([^']+)';", JS, re.M)
    assert m, "OKU_HL_MARKS is not declared in chrome.js"
    return _split(m.group(1))


def test_the_marks_are_what_the_reading_is_wired_to() -> None:
    wired = set(re.findall(r"\brich\('([^']+)'", JS))
    assert wired, "found no rich() call: the pattern no longer matches the source"
    assert _js_marks() == wired | {".okc-dot"}


def test_the_stylesheet_fades_the_same_marks() -> None:
    # Two selectors carry the list: marks that quieten as units, and, in a
    # chart of one series (`.okc-hl-one`), the marks among themselves. A
    # line's quiet dots are the line's own and are not faded one by one.
    css = CSS.replace(".okc-dot:not(.okc-dot-quiet)", ".okc-dot")
    many = re.search(
        r"oku-chart\.okc-hl-on :is\(.*?:is\(([^()]*)\):not\(\.okc-series \*.*?\):not\(\.okc-hl\)", css, re.S
    )
    one = re.search(r"oku-chart\.okc-hl-one :is\(([^()]*)\):not\(\.okc-hl\)\s*\{", css)
    assert many and one, "the highlight rule is missing from chrome.css"
    assert _split(many.group(1)) == _split(one.group(1)) == _js_marks()


def test_the_highlight_is_wired_where_the_reading_is() -> None:
    # A mechanism nothing calls is the failure this guards: the method
    # must run at the end of every `_wireInteractivity`.
    body = JS[JS.index("  _wireInteractivity() {") : JS.index("  _wireMarkHighlight() {")]
    assert "this._wireMarkHighlight();" in body
