"""A comment that held only markers leaves nothing behind.

`# (1)` became a chip and a bare `#`, on the page; the copy button gave the
marker itself. The comment sign goes where nothing else is in the comment,
and stays where the author wrote something, or where it is no comment.
"""

from __future__ import annotations

import json

import pytest

from ._trees import built, tree_url
from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

CASES = {
    "python": (
        "with lock(key):  # (1)\n    half = n // 2  # keep (2)\n    save(key)  # (1) (2)",
        "with lock(key):\n    half = n // 2  # keep (2)\n    save(key)",
        "with lock(key):\n    half = n // 2  # keep \n    save(key)",
    ),
    "javascript": (
        "const a = 1; // (1)\nrun(a); /* (2) */\nstop();",
        "const a = 1;\nrun(a);\nstop();",
        "const a = 1;\nrun(a);\nstop();",
    ),
    "sql": ("SELECT 1 -- (1)\nFROM t -- (2)", "SELECT 1\nFROM t", "SELECT 1\nFROM t"),
    "html": ("<b>x</b> <!-- (1) -->\n<i>y</i> <!-- (2) -->", "<b>x</b>\n<i>y</i>", "<b>x</b>\n<i>y</i>"),
}
NOTES = [{"id": 1, "content": "First."}, {"id": 2, "content": "Second."}]
BODY = "".join(
    f"## {lang} {{#{lang}}}\n\nWords.\n\n```oku-annotated-code\n"
    + json.dumps({"lang": lang, "src": src, "annotations": NOTES})
    + "\n```\n\n"
    for lang, (src, *_) in CASES.items()
)


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("t"), BODY)


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_the_sign_goes_with_its_marker(browser, dist, mode):
    context = browser.new_context(permissions=["clipboard-read", "clipboard-write"])
    page = context.new_page()
    with tree_url(dist, mode) as url:
        page.goto(url.format("p"))
        page_quiet(page)
        until(
            page,
            f"() => document.querySelectorAll('.okc-anno-marker').length >= {len(CASES) * 2}",
            what="the chips placed",
        )
        for lang, (_, copied, drawn) in CASES.items():
            host = f"document.getElementById('{lang}').closest('section').querySelector('oku-annotated-code')"
            seen = page.evaluate(
                f"""() => [...{host}.querySelectorAll('.okt-code-content')].map((l) => {{
                  const c = l.cloneNode(true); c.querySelectorAll('.okc-anno-marker, .okc-anno-tip').forEach((e) => e.remove());
                  return c.textContent.trimEnd(); }})"""
            )
            assert seen == [line.rstrip() for line in drawn.split("\n")], (mode, lang)
            chips = page.evaluate(
                f"() => [...{host}.querySelectorAll('.okc-anno-marker')].map((c) => c.textContent)"
            )
            assert set(chips) == {"1", "2"}, (mode, lang, chips)
            page.evaluate(f"() => {host}.querySelector('.copy-btn').click()")
            until(
                page, f"() => {host}.querySelector('.copy-btn').classList.contains('copied')", what="copied"
            )
            assert page.evaluate("() => navigator.clipboard.readText()") == copied, (mode, lang)
    context.close()
