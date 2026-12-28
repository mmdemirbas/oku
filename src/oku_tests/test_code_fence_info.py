"""What a code fence's info string says after the language."""

from __future__ import annotations

import pytest

from oku import cli
from oku.pack import page_search_sections


@pytest.mark.parametrize(
    ("line", "want"),
    [
        ('```python title="src/app.py" {3-5}', ("src/app.py", "", "3-5")),
        ("```python {1, 4 - 6} title='a b.py'", ("a b.py", "", "1,4-6")),
        ("```diff lang=python title=src/app.py", ("src/app.py", "python", "")),
        ('```js title="{3}"', ("{3}", "", "")),
        ("```math {#eq-x}", ("", "", "")),
        ("```", ("", "", "")),
        ('```title="notes.txt"', ("notes.txt", "", "")),
    ],
)
def test_the_info_string_is_read(line, want):
    said = cli.fence_info(line)
    assert (said["title"], said["lang"], said["marks"]) == want


def test_a_diff_asks_for_the_grammar_of_its_language():
    src = "```diff lang=kotlin\n+a\n```\n\n```diff\n+a\n```\n\n```diff title=x\n+a\n```"
    assert [lang for lang, _line in cli._code_langs(src)] == ["kotlin", "diff"]


def test_the_info_string_survives_a_round_trip():
    text = '---\ntitle: T\n---\n\n```python title="a.py" {1}\nx = 1\n```\n'
    assert cli.page_to_md(cli.md_to_v2_page(text)) == text


def _found(tmp_path, body: str) -> list[str]:
    (tmp_path / "p.md").write_text(f"---\ntitle: T\nsummary: S\n---\n\n{body}\n", encoding="utf-8")
    issues = cli.check_pages(cli.find_json_pages(tmp_path), root=tmp_path)
    assert not [i for i in issues if i["severity"] == "error"], issues
    return [i["message"] for i in issues if i["code"] == "code-info"]


NOTE = '```oku-annotated-code\n{"src":"a\\nb","annotations":[{"id":1,"content":"x"%s}]%s}\n```'


@pytest.mark.parametrize(
    ("body", "says"),
    [
        ("```python {1-2}\na\nb\n```", ""),
        ("```python {3}\na\nb\n```", "past the end"),
        ("```python {2-1}\na\nb\n```", "ends before it starts"),
        ("```python {0}\na\nb\n```", "count from 1"),
        ("```diff lang=python\n+a\n b\n```", ""),
        ("```diff lang=python\na\nb\n```", "nothing is marked"),
        ("```diff\na\nb\n```", ""),
        ("```python lang=python\na\n```", "belongs on a ```diff"),
        ("```python titel=x.py\na\n```", "Did you mean `title=`"),
        # Another tool's key is not a misspelling of ours.
        ('```python linenums="1" hl_lines="2 3"\na\n```', ""),
        (NOTE % (',"lines":"2"', ',"notes":"under"'), ""),
        (NOTE % (',"lines":"3"', ""), "past the end"),
        (NOTE % (',"match":"c"', ""), "not in the code"),
        (NOTE % ("", ',"notes":"under"'), "stands under no line"),
        (NOTE % ("", ""), ""),
    ],
)
def test_the_check_names_a_line_that_is_not_there(tmp_path, body, says):
    found = _found(tmp_path, body)
    assert (len(found) == 1 and says in found[0]) if says else not found, found


@pytest.mark.parametrize(
    ("diff", "kinds"),
    [
        (" a\n-b\n+c", " -+"),
        ("--- a/x\n+++ b/x\n@@ -1 +1 @@\n-b\n+c\n\\ No newline at end of file", "@@@-+@"),
        # A removed SQL comment, not a file header.
        ("--- old\n+-- new\n select 1", "-+ "),
    ],
)
def test_a_header_is_told_from_a_changed_line(diff, kinds):
    assert cli._diff_kinds(diff) == kinds


def test_the_file_name_is_found_by_search():
    page = cli.md_to_v2_page('---\ntitle: T\n---\n\n## A\n\n```python title="src/rooms.py"\nx = 1\n```\n')
    assert "src/rooms.py x = 1" in page_search_sections(page)[-1].lines
