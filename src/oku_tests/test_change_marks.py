"""`oku build --changes-since <rev>`: which blocks differ, carried in the page.

The block identity is the contract (src/oku/changes.py): a block is a run
of lines between blank lines, a fence one run, and its identity its text
with whitespace collapsed. Reflowing is not a change; an edit is. The
marks are drawn by the renderer from the line spans (browser/
test_change_marks.py); this file holds the spans and the plumbing that
puts them in the page only when asked.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path

import pytest

from oku import changes, cli

OLD = """---
title: C
summary: before
---

## One {#one}

First stays.

Second paragraph
is reflowed.

Third will change.

```python
x = 1

y = 2
```

Gone later.
"""

NEW = """---
title: C
summary: after
---

## One {#one}

First stays.

Second paragraph is reflowed.

Third has changed.

```python
x = 1

y = 2
```

A new paragraph.
"""


def test_an_edit_and_an_addition_are_changes_and_a_reflow_is_not() -> None:
    ranges, removed = changes.changed_ranges(OLD, NEW)
    lines = NEW.split("\n")
    assert [lines[a - 1] for a, _b in ranges] == ["Third has changed.", "A new paragraph."]
    assert removed == 2  # "Third will change." and "Gone later."


def test_a_fence_with_blank_lines_is_one_block() -> None:
    spans = [(a, b) for a, b, _ in changes.blocks(NEW)]
    lines = NEW.split("\n")
    fence = [s for s in spans if lines[s[0] - 1] == "```python"]
    assert fence and lines[fence[0][1] - 1] == "```"


def test_front_matter_is_not_a_block() -> None:
    assert changes.changed_ranges(OLD.replace("before", "x"), OLD) == ([], 0)


def test_a_file_new_since_the_revision_is_all_change() -> None:
    ranges, removed = changes.changed_ranges(None, NEW)
    assert len(ranges) == len(changes.blocks(NEW)) and removed == 0


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.email=a@b.c", "-c", "user.name=t", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    docs = tmp_path / "docs"
    docs.mkdir()
    _git(tmp_path, "init", "-q")
    (docs / "c.md").write_text(OLD, encoding="utf-8")
    (docs / "c.html").write_text(cli._stub_for("C"), encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "one")
    (docs / "c.md").write_text(NEW, encoding="utf-8")
    return docs


def _build(docs: Path, **kw) -> int:
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        return cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True, **kw))
    finally:
        os.chdir(cwd)


def test_the_build_carries_the_spans_in_both_trees(repo: Path) -> None:
    assert _build(repo, changes_since="HEAD") == 0
    site = json.loads((repo / "dist" / "site" / "c.json").read_text(encoding="utf-8"))["m"]
    ch = site["_changes"]
    assert ch["ranges"] == changes.changed_ranges(OLD, NEW)[0] and ch["removed"] == 2
    assert len(ch["since"]) >= 7 and ch["date"]
    assert site["_lines"] and all(isinstance(x, int) for x in site["_lines"])
    inlined = (repo / "dist" / "standalone" / "c.html").read_text(encoding="utf-8")
    assert '"_changes"' in inlined and '"_lines"' in inlined
    # Nothing outlives the build that asked for it.
    assert cli._CHANGES_SINCE is None


def test_a_plain_build_carries_nothing(repo: Path) -> None:
    assert _build(repo) == 0
    meta = json.loads((repo / "dist" / "site" / "c.json").read_text(encoding="utf-8"))["m"]
    assert "_changes" not in meta and "_lines" not in meta


def test_a_revision_that_is_not_a_commit_stops_the_build(repo: Path, capsys) -> None:
    assert _build(repo, changes_since="no-such-rev") == 2
    assert "not a commit" in capsys.readouterr().err
    assert not (repo / "dist").exists()


def test_outside_a_repository_it_says_so(tmp_path: Path, capsys) -> None:
    (tmp_path / "c.md").write_text(NEW, encoding="utf-8")
    assert _build(tmp_path, changes_since="HEAD") == 2
    assert "not inside a git repository" in capsys.readouterr().err


def test_migration_writes_none_of_it_back(repo: Path) -> None:
    page = {"k": "page", "t": "C", "m": {"_changes": {"ranges": [[1, 2]]}, "_lines": [6]}, "b": ["x"]}
    assert "_changes" not in cli.page_to_md(page) and "_lines" not in cli.page_to_md(page)


def test_a_git_that_does_not_answer_is_said_not_thrown(tmp_path: Path) -> None:
    def slow(args, *, cwd=None, timeout):
        raise subprocess.TimeoutExpired(["git", *args], timeout)

    assert "git" in changes.resolve("HEAD", tmp_path, slow)
    page = tmp_path / "c.md"
    page.write_text(NEW, encoding="utf-8")
    since = changes.Since("a" * 40, "aaaaaaa", "2026-01-01", tmp_path)
    data: dict = {"b": []}
    assert changes.annotate(data, page, since, {}, slow) is False and data == {"b": []}


def test_a_table_whose_file_changed_is_marked(repo: Path) -> None:
    """The rows are in a file and the fence only names it, so new numbers
    left the page's own text as it was and the table came out unmarked."""
    fence = '```oku-table\n{"src":"%s"}\n```\n'
    page = (
        "---\ntitle: C\n---\n\n## One {#one}\n\n" + fence % "a.csv" + "\n" + fence % "b%20c.csv" + "\nEnd.\n"
    )
    (repo / "c.md").write_text(page, encoding="utf-8")
    for name in ("a.csv", "b c.csv"):
        (repo / name).write_text("k,v\nx,1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "two")
    (repo / "b c.csv").write_text("k,v\nx,2\n", encoding="utf-8")
    assert _build(repo, changes_since="HEAD") == 0
    changed = json.loads((repo / "dist" / "site" / "c.json").read_text(encoding="utf-8"))["m"]["_changes"]
    assert changed["ranges"] == [[11, 11]] and changed["removed"] == 0
