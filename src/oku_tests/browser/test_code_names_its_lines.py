"""A code block that says which file it is, which lines matter, what
changed, and what a reviewer said about a line."""

from __future__ import annotations

import json

import pytest

from oku import cli

from ._trees import built, tree_url
from ._wait import page_quiet

pytestmark = pytest.mark.browser

LONG = "src/a/path/that/goes/on/whatever/the/screen/is/a_file_with_a_name_that_has_no_place_to_break_in_it.py"
DIFF = """ def book(room, night):
-    if room.taken(night):
-        raise Taken('old
+    with lock(room.no, night):
+        if room.taken(night):
+            raise Taken(room.no)
     return Booking(room.no)
+# end"""
AFTER = """def book(room, night):
    with lock(room.no, night):
        if room.taken(night):
            raise Taken(room.no)
    return Booking(room.no)
# end"""
NOTED = {
    "lang": "python",
    "diff": True,
    "title": "src/rooms.py",
    "notes": "under",
    "src": DIFF,
    "annotations": [
        {
            "id": 1,
            "lines": "4-5",
            "title": "Close",
            "tone": "warning",
            "content": "Taken <code>first</code>.",
        },
        {"id": 2, "match": "Booking", "content": "Kept."},
    ],
}
PLAIN = {
    "lang": "python",
    "notes": "under",
    "marks": "2",
    "src": "with lock:  # (1)\n    write(key)",
    "annotations": [{"id": 1, "content": "Held."}],
}
BODY = f"""## A

```python title="{LONG}" {{2,4-5}}
def book(room, night):
    with lock(room.no, night):
        if room.taken(night):
            raise Taken(room.no)
        return Booking(room.no, night)
```

```diff lang=python title="src/rooms.py"
{DIFF}
```

```diff
 a
-b
+c
```

```diff lang=sql
@@ -10,2 +20,3 @@ part
 select 1
--- old
+-- new
+, 2
```

```oku-annotated-code
{json.dumps(NOTED)}
```

```oku-annotated-code
{json.dumps(PLAIN)}
```

```title="notes.txt"
plain
```
"""


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("code"), BODY, "lang: tr\n")


READ = """() => [...document.querySelectorAll('main pre')].map(pre => {
  const bar = pre.parentElement.querySelector('.okt-code-bar'), box = e => e && e.offsetWidth ? e.textContent : null;
  const lines = [...pre.querySelectorAll('code > .okt-code-line')];
  return {
    file: box(bar.querySelector('.okt-code-file')), count: box(bar.querySelector('.okt-code-count')), pill: !!bar.querySelector('.okt-code-lang')?.offsetWidth,
    text: pre.querySelector('code').textContent,
    lines: lines.map(l => { const c = l.lastChild, s = getComputedStyle(l); return {
      kind: (l.className.match(/okt-diff-(\\w+)/) || [])[1] || '', mark: l.classList.contains('okt-line-mark'), ln: l.firstChild.dataset.ln,
      tokens: c.querySelectorAll('.token').length, sign: getComputedStyle(c, '::before').content, bg: s.backgroundColor,
      strings: [...c.querySelectorAll('.token.string')].map(t => t.textContent) }; }),
    notes: [...pre.querySelectorAll('.okt-code-note')].map(n => { const l = n.parentElement.previousElementSibling; return [l.dataset.line, n.dataset.tone, n.innerText.trim()]; }),
    wide: pre.scrollWidth - pre.clientWidth, list: pre.closest('oku-annotated-code')?.querySelectorAll('.okc-anno-list, .okc-anno-marker').length || 0 }; })"""


def _page(browser, url: str, **more):
    page = browser.new_page(**more)
    page.goto(url)
    page_quiet(page)
    return page


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_what_each_block_says(browser, dist, mode):
    with tree_url(dist, mode) as url:
        page = _page(browser, url.format("p"))
        named, change, patch, hunk, noted, plain, text = page.evaluate(READ)
        page.close()
    assert named["file"] == LONG and not named["pill"] and named["count"] is None
    assert [n + 1 for n, line in enumerate(named["lines"]) if line["mark"]] == [2, 4, 5]
    marked = {line["bg"] for line in named["lines"] if line["mark"]}
    assert len(marked) == 1 and marked != {named["lines"][0]["bg"]}

    assert change["file"] == "src/rooms.py" and change["count"] == "+4\u22122"
    kinds = [line["kind"] for line in change["lines"]]
    assert kinds == ["same", "del", "del", "add", "add", "add", "same", "add"]
    assert [line["ln"] for line in change["lines"]] == ["1", "2", "3", "2", "3", "4", "5", "6"]
    assert [line["sign"] for line in change["lines"]][:4] == ["none", '"\u2212"', '"\u2212"', '"+"']
    assert all(line["tokens"] for line in change["lines"]), "every line keeps its language's colours"
    # The old version's open string ends with the old version.
    assert not [s for line in change["lines"][3:] for s in line["strings"]]
    assert change["text"] == "\n".join(line[1:] for line in DIFF.split("\n")), "the signs are in no text"

    assert (
        patch["text"] == " a\n-b\n+c" and patch["file"] is None and patch["count"] is None and patch["pill"]
    )
    assert hunk["pill"] and hunk["count"] == "+2\u22121"
    assert [(line["kind"], line["ln"]) for line in hunk["lines"]] == [
        ("at", ""),
        ("same", "20"),
        ("del", "11"),
        ("add", "21"),
        ("add", "22"),
    ]

    assert noted["notes"] == [["5", "warning", "Close\nTaken first."], ["7", "note", "Kept."]]
    assert noted["count"] == "+4\u22122" and noted["list"] == 0
    assert plain["notes"] == [["1", "note", "Held."]] and [line["mark"] for line in plain["lines"]] == [
        False,
        True,
    ]
    assert text["file"] == "notes.txt" and not text["pill"]


def test_the_copy_button_gives_code_and_nothing_else(browser, dist):
    page = _page(browser, (dist / "standalone" / "p.html").as_uri())
    page.evaluate(
        "() => { window.__got = []; navigator.clipboard.writeText = t => { window.__got.push(t); return Promise.resolve(); }; }"
    )
    for button in page.locator("main .copy-btn").all():
        button.click()
    got = page.evaluate("window.__got")
    names = page.eval_on_selector_all("main .copy-btn", "n => n.map(b => b.getAttribute('aria-label'))")
    page.close()
    assert len(got) == 7
    assert got[1] == AFTER and got[2] == " a\n-b\n+c"
    assert got[3] == "select 1\n-- new\n, 2"
    assert got[4] == AFTER and got[5] == "with lock:\n    write(key)"
    assert names[1] == names[4] == "Değişiklikten sonraki kodu kopyala" != names[2]


def test_a_second_highlight_changes_nothing(browser, dist):
    page = _page(browser, (dist / "standalone" / "p.html").as_uri())
    before = page.evaluate(READ)
    page.evaluate("() => __prismLoader.highlightAll()")
    page.wait_for_timeout(500)
    after = page.evaluate(READ)
    page.close()
    assert after == before


@pytest.mark.parametrize("style", [s["name"] for s in cli.kit_styles()])
@pytest.mark.parametrize("width", [320, 390, 1280])
def test_nothing_runs_off_the_block(browser, dist, width, style):
    page = browser.new_page(viewport={"width": width, "height": 700})
    page.add_init_script(
        f"localStorage.setItem('oku-style', '{style}'); localStorage.setItem('oku-text-scale', '1.25')"
    )
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    scroll = page.evaluate("document.documentElement.scrollWidth - innerWidth")
    rows = page.evaluate(
        """() => [...document.querySelectorAll('.okt-code-bar')].map(b => { const r = b.getBoundingClientRect();
        const kids = [...b.children].filter(k => k.offsetWidth).map(k => k.getBoundingClientRect());
        return Math.max(...kids.map(k => k.right)) <= r.right + 0.5 && kids.every((k, i) => !i || k.left >= kids[i - 1].right - 0.5); })"""
    )
    wide = [b["wide"] for b in page.evaluate(READ)]
    page.close()
    assert scroll <= 0 and all(rows) and max(wide) <= 1, (rows, wide)


def test_paper_keeps_the_name_the_count_and_the_notes(browser, dist):
    page = _page(browser, (dist / "standalone" / "p.html").as_uri())
    page.emulate_media(media="print")
    got = page.evaluate(READ)
    buttons = page.eval_on_selector_all(
        ".copy-btn, .okt-wrap-btn", "n => n.filter(b => b.offsetWidth).length"
    )
    widths = page.eval_on_selector_all(".okt-code-content", "n => Math.min(...n.map(c => c.offsetWidth))")
    page.close()
    assert got[0]["file"] == LONG and got[1]["count"] == "+4\u22122" and got[2]["file"] is None
    assert len(got[4]["notes"]) == 2 and buttons == 0 and widths > 200


DIFFS = [
    DIFF,
    "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-b\n+c\n\\ No newline at end of file",
    "--- old\n+-- new\n select 1",
    "diff --git a/x b/x\nindex 1..2\n--- a/x\n+++ b/x\n@@ -1,2 +1 @@\n a\n-b\ndiff --git a/y b/y\n--- a/y\n+++ b/y\n@@ -1 +1 @@\n-c\n+d",
]


def test_the_check_and_the_page_read_a_diff_the_same_way(browser, dist):
    page = _page(browser, (dist / "standalone" / "p.html").as_uri())
    drawn = page.evaluate("d => d.map(t => okuDiffRows(t).rows.map(r => r.kind).join(''))", DIFFS)
    page.close()
    assert drawn == [cli._diff_kinds(d) for d in DIFFS]
