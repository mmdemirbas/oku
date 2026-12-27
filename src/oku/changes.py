"""Change marks: which blocks of a page differ from an earlier revision.

`oku build --changes-since <rev>` asks for them. They are computed here,
at build time, because the history is only here: a built page is opened
over file:// or from a host that knows nothing of git, and the kit never
asks the network for anything. So the answer travels inside the page,
in `m._changes`, and the reader can only show or hide it.

**Block identity.** A block is a run of source lines between blank
lines, a fenced block counting as one run whatever blank lines it holds.
Its identity is its text with every run of whitespace collapsed to one
space: a reflowed paragraph, a re-padded table row or a re-indented list
is the same block. A block of the current file is unchanged when a block
with the same identity exists in the old file (each old block matched at
most once, so a paragraph pasted twice is one change); everything else
is changed. What reaches the page is the source LINE SPANS of the
changed blocks, and the renderer marks every unit whose own span holds
one of those lines — it already knows each unit's first line (`m._lines`,
the mapping `oku preview` uses), and a line span is the same on every
build of the same file.

Removed blocks have no place in the current page to be marked at, so
they are counted (`removed`) rather than drawn.
"""

from __future__ import annotations

import collections
import re
import subprocess
from collections.abc import Iterable
from pathlib import Path

_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_WS_RE = re.compile(r"\s+")


def _front_matter_lines(lines: list[str]) -> int:
    """How many leading lines are YAML front matter (0 when none).
    Front matter is not a block: a changed `summary` is not a change to
    anything the reader sees in the body."""
    if not lines or lines[0].strip() != "---":
        return 0
    for i in range(1, len(lines)):
        if lines[i].strip() in ("---", "..."):
            return i + 1
    return 0


def blocks(text: str) -> list[tuple[int, int, str]]:
    """(first line, last line, identity) of every block, lines 1-based in
    the file as written."""
    lines = text.split("\n")
    i = _front_matter_lines(lines)
    out: list[tuple[int, int, str]] = []
    start: int | None = None
    buf: list[str] = []
    fence: str | None = None

    def close(end: int) -> None:
        nonlocal start, buf
        if start is not None and buf:
            ident = _WS_RE.sub(" ", "\n".join(buf)).strip()
            if ident:
                out.append((start + 1, end + 1, ident))
        start, buf = None, []

    while i < len(lines):
        line = lines[i]
        if fence is not None:
            buf.append(line)
            if line.strip().startswith(fence[0] * len(fence)) and not line.strip().strip(fence[0]):
                fence = None
            i += 1
            continue
        m = _FENCE_OPEN_RE.match(line)
        if m:
            if start is None:
                start = i
            fence = m.group(1)
            buf.append(line)
        elif not line.strip():
            close(i - 1)
        else:
            if start is None:
                start = i
            buf.append(line)
        i += 1
    close(len(lines) - 1)
    return out


def changed_ranges(old: str | None, new: str) -> tuple[list[list[int]], int]:
    """([first, last] line spans of the blocks of `new` not in `old`,
    how many blocks of `old` are not in `new`). `old` None: the file did
    not exist at that revision, so every block is new."""
    current = blocks(new)
    if old is None:
        return [[a, b] for a, b, _ in current], 0
    before = collections.Counter(ident for _a, _b, ident in blocks(old))
    ranges: list[list[int]] = []
    for a, b, ident in current:
        if before[ident] > 0:
            before[ident] -= 1
        else:
            ranges.append([a, b])
    return ranges, sum(before.values())


class Since:
    """The revision a build compares against, resolved once."""

    def __init__(self, rev: str, short: str, date: str, toplevel: Path) -> None:
        self.rev = rev
        self.short = short
        self.date = date
        self.toplevel = toplevel


def resolve(rev: str, cwd: Path, git) -> Since | str:
    """A `Since`, or the sentence saying why the revision cannot be used.
    `git` is the CLI's own runner, so the repository is the one around
    `cwd` and never one an environment variable names."""
    try:
        top = git(["rev-parse", "--show-toplevel"], cwd=cwd, timeout=5)
        if top.returncode != 0:
            return f"{cwd} is not inside a git repository, so there is no earlier version to compare with."
        info = git(["log", "-1", "--format=%H %h %cs", rev, "--"], cwd=cwd, timeout=5)
    except OSError as e:
        return f"git could not be run ({e})."
    except subprocess.TimeoutExpired as e:
        return f"git did not answer within {e.timeout:g} s."
    parts = info.stdout.split() if info.returncode == 0 else []
    if len(parts) != 3:
        return f"`{rev}` is not a commit in this repository."
    return Since(parts[0], parts[1], parts[2], Path(top.stdout.strip()))


def annotate(
    page: dict,
    source: Path,
    since: Since,
    block_lines: dict[int, int],
    git,
    data_files: Iterable[tuple[int, Path]] = (),
) -> bool:
    """Put the change marks for `source` into `page`. False, and the page
    untouched, when the file is outside the repository or git cannot
    read it — the feature stands down for that page, quietly.

    `data_files` is (block index, file) for every table and chart reading
    its rows from a file: new rows change the block though its own text
    stands still. A file git does not track has no earlier version to
    differ from, and marks nothing."""
    try:
        rel = source.resolve().relative_to(since.toplevel.resolve()).as_posix()
    except ValueError:
        return False
    try:
        new = source.read_text(encoding="utf-8")
        shown = git(["show", f"{since.rev}:{rel}"], cwd=since.toplevel, timeout=10)
        differ = [
            block_lines[i]
            for i, path in data_files
            if i in block_lines
            and git(
                ["diff", "--quiet", since.rev, "--", str(path)], cwd=since.toplevel, timeout=10
            ).returncode
            == 1
        ]
    except (OSError, UnicodeDecodeError, subprocess.TimeoutExpired):
        return False
    old = shown.stdout if shown.returncode == 0 else None
    ranges, removed = changed_ranges(old, new)
    ranges += [[n, n] for n in dict.fromkeys(differ) if not any(a <= n <= b for a, b in ranges)]
    ranges.sort()
    meta = page.setdefault("m", {})
    meta["_changes"] = {"since": since.short, "date": since.date, "ranges": ranges, "removed": removed}
    meta["_lines"] = [block_lines.get(i) for i in range(len(page.get("b") or []))]
    return True
