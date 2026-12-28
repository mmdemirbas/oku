"""A code block's controls never cover the code.

> "Mobilde code block köşelerindeki butonlar altındaki yazıyı kapatıyor
> okunmuyor. Desktopta da böyle olabilir bu problem" (the owner, 2026-12-08)

The copy and wrap buttons were laid over the block's top-right corner, 30px
tall from 8px down, and the `<pre>`'s top padding that was meant to hold them
is 30px: the first line of code starts inside the buttons' box. On a touch
screen they are always drawn, so that line could not be read at all; at the
desk they come with the pointer, which is when the block is being read.

They take a row of their own above the block now, outside its scroll box,
with the language label at the row's start. The label is drawn from
`data-language` by `::before`, so it is no part of the document's text: not
in a selection, not in find, not in what a copy of the page hands over.

Every case measures each control's box against every line box of the code's
text (Range client rects, clipped to what the block shows), with the premise
that the first line reaches under the controls' column, so a block too short
to reach the corner cannot pass by accident.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pytest

from oku import cli

from ._wait import measured, page_quiet, until

pytestmark = pytest.mark.browser

COMMAND = (
    "uv tool install --force --no-cache 'oku[search,verify]' && oku --version && "
    "oku build --strict && oku verify --site dist/site --standalone dist/standalone && echo built"
)
# No spaces: a wrapped line breaks at the box edge (`overflow-wrap:
# anywhere`), so the first row always runs under the controls' column and
# the premise below cannot fail by where a word break happens to fall.
LONG = "print(" + ",".join(f"'column_{i}'" for i in range(40)) + ")"

PAGE_MD = f"""---
title: Code controls
summary: A code block's controls never cover its code.
---

## Command {{#command}}

```sh
{COMMAND}
echo second line
```

## Unwrapped {{#unwrapped}}

<pre class="okt-nowrap"><code class="language-python">{LONG}
{LONG}
</code></pre>

## No language {{#plain}}

```
{COMMAND}
```

## File {{#file}}

The file: [`long.py`](#f/../src/long.py).
"""

# (width, scheme, touch)
VIEWS = [
    (1440, "light", False),
    (1440, "dark", False),
    (390, "light", True),
    (390, "dark", True),
]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("code-controls") / "proj"
    (root / ".git").mkdir(parents=True)
    (root / "src").mkdir()
    (root / "src" / "long.py").write_text("\n".join([LONG] * 30) + "\n", encoding="utf-8")
    docs = root / "docs"
    docs.mkdir()
    (docs / "kit.json").write_text('{"rebuild_command": false}', encoding="utf-8")
    (docs / "page.md").write_text(PAGE_MD, encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist" / "standalone" / "page.html"


def open_page(browser, built, width: int, scheme: str, touch: bool):
    context = browser.new_context(
        viewport={"width": width, "height": 900}, color_scheme=scheme, has_touch=touch
    )
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    page = context.new_page()
    if touch:
        # Headless chromium reports a mouse whatever the context says; the
        # kit's touch rules key off these two media features.
        context.new_cdp_session(page).send(
            "Emulation.setEmulatedMedia",
            {
                "features": [
                    {"name": "hover", "value": "none"},
                    {"name": "any-hover", "value": "none"},
                    {"name": "pointer", "value": "coarse"},
                    {"name": "any-pointer", "value": "coarse"},
                ]
            },
        )
    page.goto(built.as_uri(), wait_until="load")
    page_quiet(page)
    until(page, "() => document.querySelectorAll('.okt-code-lang').length >= 2", what="the labels drawn")
    until(page, "() => document.querySelectorAll('.okt-wrap-btn').length >= 3", what="the buttons drawn")
    return context, page


@pytest.fixture(params=VIEWS, ids=lambda v: f"{v[0]}-{v[1]}-{'touch' if v[2] else 'desk'}")
def view(request, built, browser):
    width, scheme, touch = request.param
    context, page = open_page(browser, built, width, scheme, touch)
    if touch:
        assert page.evaluate("() => matchMedia('(hover: none) and (pointer: coarse)').matches"), (
            "the touch emulation did not take; this view would assert nothing about a phone"
        )
    yield page, touch
    context.close()


def _pre(anchor: str) -> str:
    return f"document.getElementById({anchor!r}).closest('section').querySelector('pre')"


# Every control drawn for the block (buttons and the language label,
# wherever they are) against every line box of its code, clipped to the
# part of the block that shows text (its padding box).
MEASURE = """(pre) => {
  const host = pre.closest('.okt-pre-host') || pre;
  const code = pre.querySelector('code') || pre;
  const shown = (e) => {
    const s = getComputedStyle(e), r = e.getBoundingClientRect();
    return s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > 0.05 && r.width > 0 && r.height > 0;
  };
  const box = (r) => ({ l: r.left, t: r.top, r: r.right, b: r.bottom });
  const controls = [...host.querySelectorAll('button, .okt-code-lang')]
    .filter((e) => !code.contains(e) && shown(e))
    .map((e) => ({ cls: e.className, ...box(e.getBoundingClientRect()),
                   w: e.getBoundingClientRect().width, h: e.getBoundingClientRect().height }));
  const p = pre.getBoundingClientRect();
  const clip = { l: p.left + pre.clientLeft, t: p.top + pre.clientTop,
                 r: p.left + pre.clientLeft + pre.clientWidth, b: p.top + pre.clientTop + pre.clientHeight };
  const lines = [];
  const walk = document.createTreeWalker(code, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!/\\S/.test(n.data)) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    for (const r of range.getClientRects()) {
      const c = { l: Math.max(r.left, clip.l), t: Math.max(r.top, clip.t),
                  r: Math.min(r.right, clip.r), b: Math.min(r.bottom, clip.b) };
      if (c.r - c.l > 0.5 && c.b - c.t > 0.5) lines.push(c);
    }
  }
  const hit = (a, b) => a.l < b.r - 0.5 && b.l < a.r - 0.5 && a.t < b.b - 0.5 && b.t < a.b - 0.5;
  const overlaps = [];
  for (const c of controls) for (const l of lines) if (hit(c, l)) overlaps.push({ control: c.cls, at: [c.l, c.t, c.r, c.b].map(Math.round), line: [l.l, l.t, l.r, l.b].map(Math.round) });
  const buttons = controls.filter((c) => c.cls.includes('btn'));
  const top = lines.length ? Math.min(...lines.map((l) => l.t)) : null;
  const firstRow = lines.filter((l) => l.t < top + 2);
  return { controls, lines: lines.length, overlaps,
           reach: firstRow.length ? Math.max(...firstRow.map((l) => l.r)) : null,
           column: buttons.length ? Math.min(...buttons.map((c) => c.l)) : null };
}"""


def _show_controls(page, touch: bool, anchor: str) -> None:
    """At the desk the buttons come with the pointer, so put it on the block."""
    pre = page.locator(f"#{anchor}").locator("xpath=ancestor-or-self::section").locator("pre").first
    pre.scroll_into_view_if_needed()
    if not touch:
        pre.hover()
        until(
            page,
            f"() => [...({_pre(anchor)}).closest('.okt-pre-host').querySelectorAll('.copy-btn, .okt-wrap-btn')]"
            ".every((b) => +getComputedStyle(b).opacity > 0.99)",
            what="the buttons shown on hover",
        )


@pytest.mark.parametrize("anchor", ["command", "unwrapped", "plain"])
def test_no_control_covers_a_line_of_code(view, anchor):
    page, touch = view
    _show_controls(page, touch, anchor)
    got = measured(page, f"() => ({MEASURE})({_pre(anchor)})")
    assert got["lines"], f"{anchor}: no line of code measured"
    assert len([c for c in got["controls"] if "btn" in c["cls"]]) == 2, got["controls"]
    # Premise: the block's first line runs under the buttons' column, or a
    # short line would pass whatever the controls do.
    # With a pointer, a block with no language keeps its buttons in a column
    # of their own, which no line can reach whatever its length.
    if anchor != "plain" or touch:
        assert got["reach"] >= got["column"], f"{anchor}: the first line stops short of the controls: {got}"
    assert not got["overlaps"], f"{anchor}: controls cover code: {got['overlaps'][:4]}"


def test_no_control_covers_code_once_wrapped(view):
    """Wrapping reflows the unwrapped block's lines to the full width."""
    page, touch = view
    _show_controls(page, touch, "unwrapped")
    page.evaluate(
        f"() => ({_pre('unwrapped')}).closest('.okt-pre-host').querySelector('.okt-wrap-btn').click()"
    )
    until(page, f"() => ({_pre('unwrapped')}).classList.contains('okt-wrap')", what="the block wrapped")
    got = measured(page, f"() => ({MEASURE})({_pre('unwrapped')})")
    assert got["reach"] >= got["column"], got
    assert not got["overlaps"], f"controls cover wrapped code: {got['overlaps'][:4]}"


def test_no_control_covers_code_in_the_file_viewer(view):
    page, touch = view
    page.locator("main .okt-fp .okt-fp-label", has_text="long.py").first.click()
    until(page, "() => !!document.querySelector('.okt-mdview pre .okt-code-line')", what="the file opened")
    until(
        page,
        "() => !!document.querySelector('.okt-mdview pre').closest('.okt-pre-host')?.querySelector('.okt-wrap-btn')",
        what="the viewer's block got its buttons",
    )
    if not touch:
        page.locator(".okt-mdview pre").first.hover()
    got = measured(page, f"() => ({MEASURE})(document.querySelector('.okt-mdview pre'))")
    assert got["reach"] >= got["column"], got
    assert not got["overlaps"], f"controls cover code in the viewer: {got['overlaps'][:4]}"


def test_the_label_is_drawn_and_adds_no_text(view):
    """The label says the language, and none of the row's words is the
    document's: a selection across the block, find in page and a copy of
    the page read the code and nothing in front of it."""
    page, _ = view
    got = measured(
        page,
        f"""() => {{
          const pre = {_pre("command")}, host = pre.closest('.okt-pre-host');
          const label = host.querySelector('.okt-code-lang');
          const sel = getSelection(); sel.selectAllChildren(host);
          const selected = sel.toString(); sel.removeAllRanges();
          return {{ drawn: getComputedStyle(label, '::before').content,
                    extra: host.textContent.replace(pre.textContent, ''),
                    selected: selected.trimStart().slice(0, 12) }};
        }}""",
    )
    assert got["drawn"] == '"sh"', f"the label draws {got['drawn']!r}"
    assert got["extra"] == "", f"the block's controls add text: {got['extra']!r}"
    assert got["selected"].startswith("uv tool"), f"a selection starts with {got['selected']!r}"


def test_touch_targets_take_a_finger(view):
    page, touch = view
    if not touch:
        pytest.skip("a desk view")
    got = measured(page, f"() => ({MEASURE})({_pre('command')})")
    buttons = [c for c in got["controls"] if "btn" in c["cls"]]
    assert len(buttons) == 2, got["controls"]
    small = [(c["cls"], round(c["w"]), round(c["h"])) for c in buttons if c["w"] < 44 or c["h"] < 44]
    assert not small, f"touch targets under 44px: {small}"


def test_the_pointer_bringing_the_buttons_moves_nothing(view):
    page, touch = view
    if touch:
        pytest.skip("no pointer on a phone")
    boxes = f"""() => {{ const pre = {_pre("command")}, host = pre.closest('.okt-pre-host');
      return [pre, host].map((e) => {{ const r = e.getBoundingClientRect();
        return [r.left, r.top + scrollY, r.width, r.height].map(Math.round); }}); }}"""
    page.locator("#command").scroll_into_view_if_needed()
    page.mouse.move(2, 2)
    before = measured(page, boxes)
    _show_controls(page, touch, "command")
    after = measured(page, boxes)
    assert before == after, f"hover moved the block: {before} -> {after}"


def test_wrap_and_copy_work_from_the_keyboard(view):
    page, _ = view
    host = f"({_pre('unwrapped')}).closest('.okt-pre-host')"
    page.evaluate(f"() => {host}.querySelector('.okt-wrap-btn').focus()")
    page.keyboard.press("Enter")
    until(page, f"() => ({_pre('unwrapped')}).classList.contains('okt-wrap')", what="Enter wrapped the block")
    assert (
        page.evaluate(f"() => {host}.querySelector('.okt-wrap-btn').getAttribute('aria-pressed')") == "true"
    )
    until(
        page,
        f"() => +getComputedStyle({host}.querySelector('.okt-wrap-btn')).opacity > 0.99",
        what="the focused button shown",
    )
    page.evaluate(f"() => {host}.querySelector('.copy-btn').focus()")
    page.keyboard.press("Space")
    until(page, f"() => {host}.querySelector('.copy-btn').classList.contains('copied')", what="Space copied")
    copied = page.evaluate("() => navigator.clipboard.readText()")
    assert copied.startswith(LONG), copied[:80]
    assert "python" not in copied.split("print(")[0], copied[:80]
