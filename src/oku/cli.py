"""
oku · CLI for the shared HTML chrome kit.

This module is the canonical CLI implementation. Two ways to invoke:

- `./ctl deploy` installs `oku` on PATH with its extras; subsequent
  `oku serve` etc. just work from anywhere.
- `bin/oku serve` (the PEP 723-annotated shim) runs `main()` from
  here without any install — handy for in-tree work.

Commands:
  oku init    — create an _oku symlink to the kit in the current directory
  oku build   — build all HTMLs in current dir into
                     dist/{standalone,site,markdown}/
  oku clean   — remove dist/ from the current project
  oku serve   — start a local HTTP server in the project root so symlinked
                     kit assets load (file:// has browser-specific restrictions)

All commands take zero flags. Output paths are printed with file:// or http://
prefix for click-to-open.
"""

import argparse
import base64
import bisect
import collections
import contextlib
import datetime
import difflib
import errno
import hashlib
import html as html_lib
import http.server
import io
import ipaddress
import itertools
import json
import math
import mimetypes
import os
import posixpath
import queue
import re
import unicodedata
import shlex
import shutil
import subprocess
import sys
import textwrap
import threading
import time
import webbrowser
from collections.abc import Callable, Iterable
from html import unescape
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote

from oku import changes as _changes
from oku import diagram_steps as _diagram_steps
from oku import tex as _tex


try:  # installed distribution
    from importlib.metadata import PackageNotFoundError, version as _dist_version

    try:
        _PKG_VERSION = _dist_version("oku")
    except PackageNotFoundError:  # running from a checkout
        _PKG_VERSION = "0.4.6+source"
except ImportError:  # pragma: no cover — Python < 3.8
    _PKG_VERSION = "0.4.6+source"


def _kit_assets_dir() -> Path:
    """Locate the kit's asset directory.

    Two layouts are valid:

    - **Installed** (uv tool install / pip install): hatchling's
      force-include packs everything into
      ``<site-packages>/oku/assets/`` — chrome.{css,js},
      chrome-boot.js, renderer.js, plus schema/, glossary/, extrefs/.
    - **Development** (cloned repo, no install): the same shape lives
      at ``<repo>/kit/``. Walk up from ``cli.py`` until we find a
      directory containing ``kit/chrome.css`` AND ``kit/schema``.
    """
    here = Path(__file__).resolve()
    pkg_assets = here.parent / "assets"
    if (pkg_assets / "chrome.css").exists():
        return pkg_assets
    for ancestor in [here.parent, *here.parents]:
        if (ancestor / "kit" / "chrome.css").exists() and (ancestor / "kit" / "schema").exists():
            return ancestor / "kit"
    raise RuntimeError(
        "Could not locate kit assets — expected kit/chrome.css + kit/schema "
        "at the repo root, or oku/assets/ from a wheel install."
    )


KIT_DIR = _kit_assets_dir()


def _stable_kit_link() -> Path:
    """The one path projects link `_oku` to: `$XDG_DATA_HOME/oku/kit`,
    by default `~/.local/share/oku/kit`. The installed tool keeps it
    pointing at its own assets, whose path names a Python version."""
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "oku" / "kit"


def _running_installed() -> bool:
    """Whether the kit in use ships inside the installed package, as
    opposed to a checkout's `kit/` reached through `uv run` or `bin/oku`."""
    return KIT_DIR.resolve().parent == Path(__file__).resolve().parent


def _refresh_stable_kit_link() -> Path | None:
    """Point the stable link at this tool's assets; return it, or None
    where it does not apply.

    Only an installed tool moves it. A checkout moving it would point
    every project on the machine at an uncommitted working copy, which is
    the opposite of what a project linked to "the installed kit" means.
    Swapped in with a rename, so no reader sees it missing."""
    if not _running_installed():
        return None
    link, target = _stable_kit_link(), KIT_DIR.resolve()
    try:
        if link.is_symlink() and os.readlink(link) == str(target):
            return link
        link.parent.mkdir(parents=True, exist_ok=True)
        tmp = link.with_name(f".{link.name}.{os.getpid()}")
        tmp.unlink(missing_ok=True)
        tmp.symlink_to(target, target_is_directory=True)
        os.replace(tmp, link)
        return link
    except OSError:
        return None


KIT_FILES = ["chrome.css", "chrome.js", "chrome-boot.js", "renderer.js"]

# What every build ships of those four: the hand-edited source with its
# whitespace and comments taken out, at the output step the site tree, the
# standalone pages, `oku pack` and `oku kit export` already have. The kit
# itself gets no build step (docs/architecture.md), and `oku serve` keeps
# serving the source. Gzipped, the four went from 428 KB to 176 KB
# (2026-10-18, kit r130).
#
# rjsmin and rcssmin rename and reorder nothing, so the stamp regexes, the
# font-URL rewrites and every global name hold on the output. Both are
# pinned exactly in pyproject.toml: the bytes are an address once a host
# serves the kit by its content, and another release could give the same
# source other bytes, and every reader a second download.
#
# rjsmin handles only unnested template literals; inside a nested one it
# collapses the whitespace of the TEXT. The kit has none, and
# test_kit_minify.py compares token streams through a real parser so that
# the first one fails a test rather than a page.
_shipped: dict[tuple, str] = {}


def kit_file_text(name: str) -> str:
    """One of KIT_FILES as every build ships it: minified."""
    key = tuple((str(f), f.stat().st_mtime_ns, f.stat().st_size) for f in _kit_parts(name))
    if key not in _shipped:
        import rcssmin
        import rjsmin

        src = kit_source(name)
        _shipped[key] = rcssmin.cssmin(src) if name.endswith(".css") else rjsmin.jsmin(src)
    return _shipped[key]


def kit_source(name: str) -> str:
    """One of KIT_FILES as written. The stylesheet carries every style's
    layer under it, so whichever one the author or the reader picks is
    already on the page: nothing to fetch, nothing to repaint, and no
    delivery mode has a file of its own to remember."""
    return "\n".join(f.read_text(encoding="utf-8") for f in _kit_parts(name))


def _kit_parts(name: str) -> list[Path]:
    path = KIT_DIR / name
    if name != "chrome.css":
        return [path]
    return [path, *(KIT_DIR / "styles" / f"{style['name']}.css" for style in kit_styles()[1:])]


_STYLES_RE = re.compile(r"window\.__okuStyles\s*=\s*(\[.*?\]);", re.S)


def kit_styles() -> list[dict]:
    """The styles a page can be drawn in, `{"name", "label"}` each, read out
    of chrome-boot.js: the registry has to be in the page before its first
    paint, and a second copy here would be one to keep in step. The first
    is chrome.css itself; every other is a layer over it in
    `kit/styles/<name>.css`."""
    boot = (KIT_DIR / "chrome-boot.js").read_text(encoding="utf-8")
    m = _STYLES_RE.search(boot)
    assert m, "chrome-boot.js names no styles; kit_styles() reads window.__okuStyles by shape"
    return json.loads(m.group(1))


_DEFAULT_STUB_BODY_RE = re.compile(r"<body\s*>\s*</body>", re.IGNORECASE)


def _is_default_shaped_stub(content: str) -> bool:
    """True if the stub looks like one we generated — empty <body>.

    `oku init` re-writes default-shaped stubs to refresh the kit
    cache-buster. Anything an author has added inside <body> counts as
    customisation and means the stub stays untouched.
    """
    return bool(_DEFAULT_STUB_BODY_RE.search(content))


def _kit_version() -> int:
    """Integer mtime of the most recently modified kit asset.

    Used as a cache-buster in per-page stub URLs (?v=<n>): static file
    servers (IntelliJ's :63342, plain http.server, file://) don't send
    revalidation headers we control, so without this the browser caches
    chrome.js/chrome.css/renderer.js indefinitely and changes to the kit
    don't take effect until the reader hard-reloads. The query string
    forces a fresh fetch the moment any kit file is touched.
    """
    latest = 0.0
    for p in (part for name in KIT_FILES for part in _kit_parts(name)):
        try:
            mt = p.stat().st_mtime
        except OSError:
            continue
        if mt > latest:
            latest = mt
    return int(latest)


SKIP_DIRS = {
    # `_kit` kept alongside `_oku` so legacy projects still skip the symlink dir.
    "dist",
    "_oku",
    "_kit",
    "node_modules",
    ".git",
    "venv",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".idea",
    # templates/ ships the starter pair for `oku init` (now under
    # src/oku/templates/). Walking it earlier produced stray
    # starter.{md,html} pages in every build.
    "templates",
    # _internal/ holds session / scratch docs the user explicitly keeps
    # out of the published site.
    "_internal",
}


_project_skip_cache: dict[str, frozenset[str]] = {}


def _kit_build_stamp() -> str:
    """The kit's own build stamp (__okuKitBuild in chrome.js).

    A globally installed `oku` carries a COPY of the kit, so the stamp is
    the only way to tell whether the tool a project builds with is the
    kit you just edited. `uv tool install --force` reuses the cached
    wheel when the version string has not changed, which makes a stale
    tool look freshly installed — this is how that shows up.
    """
    try:
        text = (_kit_assets_dir() / "chrome.js").read_text(encoding="utf-8")
    except OSError:
        return "unknown"
    m = re.search(r"__okuKitBuild\s*=\s*'([^']+)'", text)
    return m.group(1) if m else "unknown"


def _rebuild_command(root: Path) -> str:
    """The command that rebuilds this tree, run from anywhere.

    It carries the absolute source directory on purpose: the reader is
    looking at an artifact, which says nothing about where its source
    sits, and a bare ``oku build`` only works from one directory they
    would have to already know.

    Collapsed to ``~`` when the tree sits under $HOME. The artifact
    travels to other people, and a home-relative path is the whole
    instruction to the one person who can act on it without carrying
    their account name to everyone else. The tilde stays OUTSIDE any
    quoting `shlex` adds, because a quoted ``~`` is a literal directory
    name to the shell rather than the home expansion.
    """
    resolved = root.resolve()
    try:
        home_rel = resolved.relative_to(Path.home()).as_posix()
    except ValueError:
        shown = shlex.quote(resolved.as_posix())
    else:
        shown = "~/" + shlex.quote(home_rel)
    return f"cd {shown} && oku build"


def _artifact_kit_stamp(dist: Path) -> str | None:
    """The kit stamp a previous build left in ``dist/``, or None.

    Read before the build overwrites it, because this process is the
    only place both numbers exist at once. The artifact cannot learn the
    installed stamp — it would have to reach the network to ask, and a
    document that calls home when a teammate opens it is a worse defect
    than the one this reports. The installed tool, for its part, does
    not know an artifact exists until it is asked to replace one.

    One file answers it: every page in a tree is built from the same kit
    in the same pass, so the shared copy under ``dist/site`` settles it,
    and a standalone page is the fallback for a tree built without one.
    """
    shared = dist / "site" / "_oku" / "chrome.js"
    probes = [shared] if shared.exists() else sorted((dist / "standalone").rglob("*.html"))[:1]
    for probe in probes:
        try:
            text = probe.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        m = re.search(r"__okuKitBuild\s*=\s*'([^']+)'", text)
        if m:
            return m.group(1)
    return None


class _VersionAction(argparse.Action):
    """Print `--version` verbatim, on one line.

    argparse's built-in version action runs the text through
    HelpFormatter, which wraps it at terminal width. `./ctl deploy`
    reads the `kit` and `src` fields back out of this line with sed to
    decide whether the global tool is stale, so a wrap landing mid-field
    would silently break the staleness gate — the exact failure the
    digest was added to close. Adding the `src` field moved the wrap onto
    the space before the assets path and did break it, which is how this
    was found.
    """

    def __init__(self, option_strings, dest, version: str = "", help: str | None = None) -> None:
        super().__init__(option_strings, dest, nargs=0, help=help)
        self.version = version

    def __call__(self, parser, namespace, values, option_string=None) -> None:
        print(self.version)
        parser.exit()


def _tool_digest() -> str:
    """A content digest over everything the wheel ships.

    The kit stamp above is hand-bumped and lives in chrome.js, so it
    answers one question: did the *kit* change. It cannot answer "is the
    installed tool running this repo's code", because a change to cli.py
    moves neither the stamp nor the version string — and `uv tool install`
    reuses its cached wheel when the version has not changed.

    That combination has already produced a silent wrong answer: the
    global tool reported the same version and the same kit stamp as the
    repo while running a cli.py without a check that had been added to
    it, so `oku check --strict` called a tree clean that the repo source
    warns about. A verify gate that reports success from stale code is
    worse than a slow one.

    Derived rather than declared, so it cannot be forgotten on the day it
    matters.

    The `sha256:` prefix is part of the value, not decoration. Printed
    bare it is twelve hex characters in a version line, which is what an
    abbreviated git commit looks like — a reader holding a rendering
    defect ran `git cat-file -t 8cd13843bf28`, got "Not a valid object
    name", and had no way to tell whether the tool that built their page
    predated the fix. A digest answers "same or different", never "older
    or newer", and the prefix says so at the one place anyone reads it.
    """
    h = hashlib.sha256()
    for f in _tool_files():
        try:
            h.update(f.name.encode())
            h.update(f.read_bytes())
        except OSError:
            return "unknown"
    return "sha256:" + h.hexdigest()[:12]


def _tool_files() -> list[Path]:
    """Every file the digest and the date are computed over.

    One list rather than two, because a date covering a different set
    than the digest is a version line whose two halves can disagree
    about which build they describe.
    """
    package = Path(__file__).parent
    assets = _kit_assets_dir()
    # The package's own files — cli.py, the Prism catalog, the starter
    # templates — first, ordered by their path inside the package, which
    # is the same in a checkout and in the wheel. `assets/` exists inside
    # the package only in the wheel and is counted below either way.
    files = sorted(
        (p for p in package.rglob("*") if p.is_file() and _counts(p.relative_to(package), skip=("assets",))),
        key=lambda p: (p != Path(__file__), p.relative_to(package).as_posix()),
    )
    # `vendor/` is a fetched cache that deliberately does not ship, so a
    # populated one made the repo's digest differ from the installed
    # tool's forever. A staleness gate that always fires is one nobody
    # reads — the failure this digest exists to prevent, wearing the
    # opposite sign. Judged on the path INSIDE the kit: a checkout under
    # any directory called `vendor` otherwise dropped every asset.
    files += sorted(
        (p for p in assets.rglob("*") if p.is_file() and _counts(p.relative_to(assets), skip=("vendor",))),
        key=lambda p: p.relative_to(assets).as_posix(),
    )
    return files


def _counts(rel: Path, *, skip: tuple[str, ...]) -> bool:
    return (
        "__pycache__" not in rel.parts
        and rel.suffix != ".pyc"
        and (not rel.parts or rel.parts[0] not in skip)
    )


def _tool_dated() -> str:
    """When this build's files were laid down, to the minute.

    The half of the staleness question a digest cannot answer. A digest
    compares; it does not order, so a reader who cannot run this repo's
    `./ctl status` — which is everyone using the installed tool from
    another project — can see that their build differs from something
    and not whether it is the older one. A date orders against the date
    a fix landed, which is the question actually being asked.

    Derived from the files rather than stamped at build time, so it
    needs neither git nor a build hook and cannot go stale on its own.
    `uv tool install` writes every file at the moment it installs, so
    for an installed tool this is the install time; for a checkout it is
    the last edit. Both are "the code as of", which is why the version
    line says exactly that and not "built".
    """
    newest = 0.0
    for f in _tool_files():
        try:
            newest = max(newest, f.stat().st_mtime)
        except OSError:
            return "unknown"
    if not newest:
        return "unknown"
    return datetime.datetime.fromtimestamp(newest).strftime("%Y-%m-%d %H:%M")


def find_kit_json(root: Path) -> Path | None:
    """Return the first existing kit.json under root, preferring the
    docs root over the project root.

    Lookup order:
      1. ``root/docs/kit.json`` — canonical (schema description says
         "Lives at docs/kit.json (or wherever the project's docs root
         is)"). Authors who keep pages under docs/ get this for free.
      2. ``root/kit.json`` — fallback for projects where the project
         root *is* the docs root (no docs/ subdir).

    Returns None if neither exists. The build copies the result, when
    present, into the dist site's docs root so chrome.js's runtime
    fetch (``__okuDocsRoot + 'kit.json'``) resolves.
    """
    candidates = (root / "docs" / "kit.json", root / "kit.json")
    for c in candidates:
        if c.exists():
            return c
    return None


def project_skip_dirs(root: Path) -> frozenset[str]:
    """Read kit.json's optional ``skip_dirs`` array. Cached per (resolved)
    root so repeated find_* calls don't re-parse kit.json.

    Example kit.json fragment::

        {
          "name": "lakelab",
          "skip_dirs": ["logs", "build", "tmp", "target"]
        }

    Authors use this to extend the always-skipped set for project-specific
    junk dirs (build artefacts, log dumps, large datasets) that don't fit
    the auto-skip rule (dot-dirs).
    """
    key = str(root.resolve())
    cached = _project_skip_cache.get(key)
    if cached is not None:
        return cached
    extras: set[str] = set()
    kit_json = find_kit_json(root)
    if kit_json is not None:
        try:
            data = json.loads(kit_json.read_text(encoding="utf-8"))
            raw = data.get("skip_dirs") if isinstance(data, dict) else None
            if isinstance(raw, list):
                extras.update(str(x) for x in raw if isinstance(x, str))
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            pass
    result = frozenset(extras)
    _project_skip_cache[key] = result
    return result


_git_ignored_cache: dict[str, frozenset[str]] = {}
_git_ignores_cache: dict[tuple[Path, Path], bool] = {}


def project_skips_gitignored(root: Path) -> bool:
    """kit.json's optional ``skip_gitignored`` flag. Off by default.

    Off because gitignore is a VERSION-CONTROL policy and this is a
    PUBLICATION policy, and they are not the same question. Plenty of
    projects gitignore generated pages they fully intend to publish, and
    with the flag on, editing ``.gitignore`` would silently change what
    the site contains — action at a distance, from a file nobody thinks
    of as build configuration.

    Where the two policies DO coincide the flag says so explicitly, and
    then the answer is worth having: ``SKIP_DIRS`` can only ever list
    the names somebody remembered, and .gitignore is a list the project
    already maintains.

        {"name": "lakelab", "skip_gitignored": true}

    ``skip_dirs`` remains the direct way to say it, and needs no git.
    """
    kit_json = find_kit_json(root)
    if kit_json is None:
        return False
    try:
        data = json.loads(kit_json.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return False
    return isinstance(data, dict) and data.get("skip_gitignored") is True


def project_shows_rebuild_command(root: Path) -> bool:
    """kit.json's optional ``rebuild_command`` flag. On by default.

        {"name": "lakelab", "rebuild_command": false}

    A built page says what it was built from, and the Rebuild button
    carries the one fact a reader cannot derive from the artifact: where
    the source lives. That path names a directory on the author's
    machine — collapsed to ``~`` when it sits under $HOME, so it names a
    layout rather than an account, but a layout is still something a
    page hands to everyone it reaches.

    Off, the page keeps every fact that does not identify a machine: the
    tool version, the kit stamp, how old the build is, and the drift
    warning when a site tree's `_oku/` no longer matches its pages. Only
    the command goes, and with it the button — the runtime already draws
    nothing when `cmd` is absent, so there is no disabled state to
    explain.

    On by default because the defect this exists for is the opposite
    one: a delivered report was opened, a rendering bug was reported
    against it, and the bug had been fixed three stamps earlier with
    nothing on the file to say it was old. A page that cannot say how to
    remake itself is the common failure; a page that should not say
    where it came from is the exception, and an exception is a thing a
    project asks for.
    """
    kit_json = find_kit_json(root)
    if kit_json is None:
        return True
    try:
        data = json.loads(kit_json.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return True
    return not (isinstance(data, dict) and data.get("rebuild_command") is False)


def git_ignored_paths(root: Path) -> frozenset[str]:
    """Absolute paths under ``root`` that git is told to ignore, when the
    project has opted in with ``skip_gitignored``. Empty otherwise, which
    is the default and the behaviour every existing project keeps.

    One subprocess per root, cached. ``--directory`` collapses a
    wholly-ignored directory to one entry, so the walker prunes the
    subtree instead of stat-ing everything under it.

    Empty also means "no opinion", not "nothing is ignored": when git is
    absent, when ``root`` is not in a repository, or when ``root`` is
    ITSELF ignored. Git answers ``./`` in that last case and everything
    below would look like junk, so a project that gitignores its own
    docs directory keeps building even with the flag on.
    """
    key = str(root.resolve())
    cached = _git_ignored_cache.get(key)
    if cached is not None:
        return cached
    lines: list[str] = []
    if project_skips_gitignored(root):
        try:
            out = _git(
                ["-C", str(root), "ls-files", "-o", "-i", "--exclude-standard", "--directory"], timeout=20
            )
            if out.returncode == 0:
                lines = [ln for ln in out.stdout.splitlines() if ln.strip()]
        except (OSError, subprocess.SubprocessError):
            lines = []
        if any(ln.strip().rstrip("/") in ("", ".") for ln in lines):
            lines = []
    result = frozenset(os.path.abspath(os.path.join(str(root), ln.rstrip("/"))) for ln in lines)
    _git_ignored_cache[key] = result
    return result


def iter_repo_files(root: Path, suffixes: tuple[str, ...], *, extra_skip: frozenset[str] | None = None):
    """Yield Path objects under `root` whose name ends with one of `suffixes`,
    pruning at the directory level so we never descend into junk subtrees.

    What gets skipped:

    - Names in ``SKIP_DIRS`` (the hard-coded set: ``dist``, ``_kit``,
      ``node_modules``, ``__pycache__``, etc.).
    - Names in ``extra_skip`` (caller-supplied — typically the kit.json
      ``skip_dirs`` list resolved via ``project_skip_dirs(root)``).
    - Any directory whose name starts with ``.`` — covers ``.git`` /
      ``.venv`` / ``.cache`` / ``.run`` / ``.claude`` / ``.scratch`` /
      ``.playwright-mcp`` without each having to be enumerated. Hidden
      dirs are almost never docs.
    - Anything git is told to ignore — ONLY when kit.json opts in with
      ``skip_gitignored`` (``git_ignored_paths``). Off by default: what
      a project keeps out of version control and what it keeps out of
      its site are two different questions.

    Path.rglob has no equivalent prune hook — it walks every subdirectory
    and forces the caller to filter post-hoc. That's the dominant cost of
    `oku init` on trees with build artefacts (lakelab: 4.6 GB of
    tasks/<id>/.run/ subtrees got fully walked even though only a handful
    of .md / .json files were docs). os.walk lets us mutate ``dirnames[:]``
    in place to skip those subtrees entirely. Symlinks intentionally NOT
    followed — would re-enter the repo via ``_kit`` → kit/ → … and walk
    twice.
    """
    skip = SKIP_DIRS | (extra_skip or frozenset())
    ignored = git_ignored_paths(root)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        # In-place mutation is the documented way to prune os.walk.
        dirnames[:] = [
            d
            for d in dirnames
            if d not in skip
            and not d.startswith(".")
            and os.path.abspath(os.path.join(dirpath, d)) not in ignored
        ]
        for fn in filenames:
            for suf in suffixes:
                if fn.endswith(suf):
                    if os.path.abspath(os.path.join(dirpath, fn)) in ignored:
                        break
                    yield Path(dirpath) / fn
                    break


try:
    import jsonschema as _jsonschema  # type: ignore

    _HAS_JSONSCHEMA = True
except ImportError:
    _HAS_JSONSCHEMA = False

# What every check surface says when it cannot validate. jsonschema is a hard
# dependency, so this is a broken install (or `python3 bin/oku` on a Python
# without it), and a check that reports what it did not do as clean is the
# failure: it once printed a tick for a page the renderer could not read.
_NO_JSONSCHEMA = (
    "schema validation did not run — jsonschema is missing from this install. "
    "Only the structural checks ran, and they cannot see a malformed block payload. "
    "Reinstall the tool: `./ctl deploy` in the oku repository."
)


# ---------- file:// printer ----------
def file_url(p: Path) -> str:
    return f"file://{p.resolve()}"


def report(label: str, path: Path) -> None:
    print(f"  {label:<14} {file_url(path)}")


def _kit_starter_md() -> str | None:
    """The starter markdown shipped with the package, with the
    placeholder tokens left in place — they read as a form to fill in."""
    for base in (Path(__file__).parent / "templates", _kit_assets_dir() / "templates"):
        candidate = base / "starter.md"
        if candidate.exists():
            try:
                return candidate.read_text(encoding="utf-8")
            except OSError:
                return None
    return None


# ---------- init ----------
def cmd_init(args: argparse.Namespace) -> int:
    """Idempotently scaffold the CURRENT directory as a docs root.

    Creates two things in cwd if missing:

    - ``_oku`` → KIT_DIR symlink (kit JS/CSS + schema/glossary/extrefs).
      If a stale symlink already points somewhere else, it is replaced;
      a non-symlink path of the same name is left alone with an error.
    - ``index.html`` — entry stub. A single on-disk stub at the docs
      root is what makes IDE-served workflows work (IntelliJ's built-in
      HTTP server, Live Server, etc.); deeper pages stay source-only and
      rely on the dev server's in-memory synthesis.
    - ``index.md`` — starter page, ONLY in a directory that holds no
      page source yet. An empty docs root that renders nothing is a bad
      first minute; a filled-in front-matter block and a TL;DR is a page
      an author can start typing into.

    Run this in whichever directory you treat as your docs root —
    typically ``cd docs && oku init``. The command never creates
    or descends into a "docs" subdir; cwd IS the docs root.
    """
    root = Path.cwd()
    kit_link = root / "_oku"
    # An installed tool links projects through the stable path, so a
    # reinstall under another Python does not strand them; a checkout
    # links its own kit directly.
    stable = _refresh_stable_kit_link()
    target = stable or KIT_DIR

    if kit_link.is_symlink():
        # Through the stable link, the literal target is the test: the
        # old direct link resolves to the same directory today and
        # dangles after the next reinstall. A checkout compares resolved
        # paths — the link may be relative (e.g. "../kit").
        current = os.readlink(kit_link) == str(target) if stable else kit_link.resolve() == KIT_DIR.resolve()
        if current:
            print(f"✓ Already linked: {kit_link} -> {os.readlink(kit_link)}")
        else:
            # Stale symlink — replace it. Symlinks are cheap; refreshing
            # avoids "the kit moved, init won't fix it" surprises.
            old = os.readlink(kit_link)
            kit_link.unlink()
            kit_link.symlink_to(target)
            print(f"✓ Refreshed {kit_link} -> {target} (was -> {old})")
    elif kit_link.exists():
        print(f"✗ {kit_link} exists and is not a symlink — refusing to overwrite", file=sys.stderr)
        return 1
    else:
        kit_link.symlink_to(target)
        print(f"✓ Linked {kit_link} -> {target}")

    # `oku init` deliberately does NOT generate .json twins of .md files.
    # The source of truth stays the .md (or hand-authored .json) — no
    # duplication on disk. `oku serve` synthesises the .json view in
    # memory; `oku build` emits dist/ artifacts. IDE static servers
    # need either oku serve OR a build artifact to render .md pages.
    index_html = root / "index.html"
    title = "Documentation"
    index_json = root / "index.json"
    if index_json.exists():
        try:
            data = json.loads(index_json.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("title"), str):
                title = data["title"]
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            pass
    # Starter page — only when the TREE holds no page at all, so
    # re-running init in a real docs tree never adds a stray index.md.
    # The tree, not this directory's own files: a docs root that keeps
    # every page in subfolders is not empty. The manifest is the
    # question asked the way the build asks it.
    index_md = root / "index.md"
    manifest = _init_time_manifest(root)
    if not manifest.get("pages"):
        template = _kit_starter_md()
        if template is not None:
            index_md.write_text(template, encoding="utf-8")
            print(f"✓ Created {index_md} (starter page — fill in the front-matter)")
            manifest = _init_time_manifest(root)

    # The shell says the tree's language and name before a script runs:
    # the first layout is the one that hyphenates, and a served shell is
    # handed over as it is on disk.
    fresh = _stub_for(
        manifest.get("name") or title, inline_manifest=manifest, lang=manifest.get("lang", "en")
    )
    if index_html.exists():
        existing = index_html.read_text(encoding="utf-8")
        if existing == fresh:
            print(f"✓ Already present: {index_html}")
        elif _is_default_shaped_stub(existing):
            # Default-shaped (empty <body>): safe to rewrite so the
            # cache-buster + embedded site manifest stay current. Any
            # author customisation lives outside this shape and would be
            # preserved by the elif above.
            index_html.write_text(fresh, encoding="utf-8")
            print(f"✓ Refreshed {index_html} (kit cache-buster + page list updated)")
        else:
            print(f"✓ Already present: {index_html} (custom content, untouched)")
    else:
        index_html.write_text(fresh, encoding="utf-8")
        print(f"✓ Created {index_html}")
    print()
    print("  Author pages as <name>.md next to index.html (JSON still works).")
    print("  Open index.html in your IDE, or run `oku serve` from the")
    print("  project root for a live-reloading dev server.")
    return 0


# ---------- build ----------
# The href/src may carry an optional ?v=<n> cache-buster — match it
# greedily so the standalone-build inliner can swap the tag whether or
# not the stub generator stamped a version on it.
LINK_TO_KIT_CSS = re.compile(r'<link\s+rel="stylesheet"\s+href="_oku/chrome\.css(?:\?[^"]*)?"\s*/?>', re.I)
SCRIPT_TO_KIT_BOOT = re.compile(r'<script\s+src="_oku/chrome-boot\.js(?:\?[^"]*)?"\s*></script>', re.I)
SCRIPT_TO_KIT_MAIN = re.compile(r'<script\s+src="_oku/chrome\.js(?:\?[^"]*)?"\s+defer\s*></script>', re.I)
SCRIPT_TO_KIT_RENDERER = re.compile(
    r'<script\s+src="_oku/renderer\.js(?:\?[^"]*)?"\s+defer\s*></script>', re.I
)


def find_html_files(root: Path):
    """Find kit-rendered HTML files under root, skipping generated dirs.

    Files that don't reference the kit boot or renderer (scratch pages,
    foreign HTML) are skipped — processing them would overwrite real
    pages in the dist output.
    """
    out = []
    extra = project_skip_dirs(root)
    for p in iter_repo_files(root, (".html",), extra_skip=extra):
        if not p.is_file():
            continue
        try:
            # 64K, not 2K: `oku init` writes the entry stub with an inline
            # window.__okuManifest, which on a site of any size pushes the
            # kit <script> past a small sniff window. The stub then reads
            # as foreign HTML and the build silently ignores whatever the
            # author customised in it.
            head = p.read_text(encoding="utf-8", errors="ignore")[:65536]
        except OSError:
            continue
        if "_oku/chrome.js" not in head and "_oku/chrome-boot.js" not in head:
            continue
        out.append(p)
    return sorted(out, key=lambda x: str(x).lower())


def iter_page_stubs(root: Path, json_pages: list | None = None):
    """Yield (html_path, html_text, page_data) for every page in root.

    Combines two source styles into one iterable for the build / preview
    code path (D5):

    - On-disk ``page.html`` stubs paired with their ``page.json`` —
      authored as a pair, kit-loaded the usual way. page_data is None;
      downstream re-reads the json sibling.
    - Synthesized stubs for ``page.json`` (or ``page.md``) pages with
      no on-disk ``page.html`` sibling. page_data is the parsed page
      dict so downstream can write the json into dist (for md cases
      where the json isn't on disk) and inject pagefind keywords.

    The path always uses the .html suffix and reflects where the page
    source actually lives on disk; for synthesized stubs the file may
    not exist. On-disk stubs win when both forms describe the same
    path, so authors can override the default stub.
    """
    stubs: dict[Path, tuple[str, dict | None]] = {}
    for p in find_html_files(root):
        stubs[p.resolve()] = (p.read_text(encoding="utf-8"), None)
    pages_iter = json_pages if json_pages is not None else find_json_pages(root)
    for json_path, page in pages_iter:
        stub_path = json_path.with_suffix(".html").resolve()
        if stub_path in stubs:
            # An authored stub keeps its own HTML — but it must still
            # carry its page data. Dropping it here left the standalone
            # build with nothing to inline, so the artifact fell back to
            # fetching `<page>.json`, which a file:// origin blocks: the
            # documented authoring shape (`page.md` + a thin `page.html`)
            # produced a standalone file that renders BLANK when opened
            # off disk. It also kept the page out of the Pagefind index,
            # since build_site only injects a body when it has the page.
            existing_html, existing_page = stubs[stub_path]
            if existing_page is None:
                stubs[stub_path] = (existing_html, page)
            continue
        title = page.get("title") or json_path.stem
        stubs[stub_path] = (_stub_for(title, lang=_lang_of_page(page)), page)
    return sorted(
        [(p, h, d) for p, (h, d) in stubs.items()],
        key=lambda x: str(x[0]).lower(),
    )


# ---------- JSON pages + site manifest ----------
# ---------- Markdown → page-JSON ----------
#
# Minimal markdown subset converter. Supports the common cases an
# existing .md doc would use: ATX headings, paragraphs with inline
# formatting (**bold**, *italic*, `code`, [text](url)), fenced code
# blocks (incl. ``` mermaid → diagram), unordered + ordered lists,
# blockquotes (→ callout), GFM-style pipe tables, horizontal rules.
#
# Not a full CommonMark parser, but covers everything an author would
# reach for. Supported (P4 closed): nested lists, footnotes, definition
# lists, reference-style links, sanitised inline HTML, YAML
# front-matter. If the author writes something exotic outside this
# vocabulary the converter passes it through as text rather than
# producing invalid kit JSON.


# The accent tokens the kit hand-tunes, in the order the schema names
# them. `_applyAccent` in kit/renderer.js is the implementation and
# `test_authority_agreement.py` holds the three lists — this one, the
# palette map's keys, and the schema's own description — against each
# other. They disagreed once, and the page that found it rendered every
# diagram as an "Unsupported color format" card.
_KIT_ACCENTS = ("teal", "amber", "indigo", "rose", "violet", "green", "slate")

# The CSS named colours, so a bare word that is neither a kit token nor
# one of these can be reported as a typo at build time instead of being
# swallowed by a browser. Only bare words are judged: `#hex`, `rgb(...)`,
# `color-mix(...)` and every other function form are the browser's to
# parse, and a check that guesses at those is one authors learn to
# ignore.
_CSS_NAMED_COLOURS = frozenset(
    """
aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond
blue blueviolet brown burlywood cadetblue chartreuse chocolate coral
cornflowerblue cornsilk crimson cyan darkblue darkcyan darkgoldenrod darkgray
darkgreen darkgrey darkkhaki darkmagenta darkolivegreen darkorange darkorchid
darkred darksalmon darkseagreen darkslateblue darkslategray darkslategrey
darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue
firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod
gray grey greenyellow honeydew hotpink indianred indigo ivory khaki lavender
lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan
lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon
lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue
lightyellow lime limegreen linen magenta maroon mediumaquamarine mediumblue
mediumorchid mediumpurple mediumseagreen mediumslateblue mediumspringgreen
mediumturquoise mediumvioletred midnightblue mintcream mistyrose moccasin
navajowhite navy oldlace olive olivedrab orange orangered orchid palegoldenrod
palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum
powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon
sandybrown seagreen seashell sienna silver skyblue slateblue slategray
slategrey snow springgreen steelblue tan thistle tomato turquoise violet wheat
white whitesmoke yellow yellowgreen transparent currentcolor
""".split()
)


def _md_slug(text: str) -> str:
    """ATX-heading style id: lowercase, punctuation dropped, spaces → '-'.

    The body of this function is mirrored EXACTLY by `slugify` in
    kit/renderer.js and in kit/chrome.js, and `test_heading_slug.py`
    holds the three against each other. The reason is one defect wearing
    three hats: `oku check` validates a page's `#fragment` links against
    THIS answer, the renderer writes the id the reader actually lands on,
    and chrome.js names the h3s under a section. When they disagreed, a
    Turkish `## Özet` got the id `zet`, a Chinese heading got a
    positional `sec-3` that moves when a section is inserted above it,
    and `[Özet](#özet)` passed the check and landed nowhere.

    Composed first, then marks dropped. NFC is what makes the same title
    give the same id whichever normalisation form it was typed in — a
    decomposed `é` is `e` plus an acute, and without the compose step it
    would slug as `e` while the composed one slugs as `é`. Marks that
    survive composition are then dropped, which is what turns a
    lowercased `İ` — `i` plus a combining dot — into the plain `i` a
    Turkish author would type into a link.

    An empty result is the CALLER's decision — the check wants a name it
    can report, the renderer wants a positional id that cannot collide.

    Not identical to GitHub's slugger, which keeps runs of hyphens: a
    heading `A - B` is `a-b` here and `a---b` there. That difference
    predates this and changing it would move every existing id.
    """
    s = re.sub(r"[^\w\s-]", "", unicodedata.normalize("NFC", text.lower())).strip()
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-+", "-", s)
    return s.strip("-")


def _strip_md_front_matter(text: str) -> tuple[str, dict]:
    """Pull a leading ``---\\n...\\n---\\n`` YAML block off the front of a
    markdown source and return ``(remaining_text, meta_dict)``.

    The parser handles ``key: value`` lines plus **continuation lines** —
    an indented line after a key continues that key's value, joined with
    a single space, which is how a `summary:` too long for one line is
    written. Nested mappings and flow style still fall through as raw
    strings.

    A line inside the block that is none of those — not a key, not a
    continuation, not blank, not a `#` comment — means this is not
    front-matter, and the whole text is returned untouched with
    ``_front_matter_error`` in the meta for `oku check` to report.

    Both rules exist because the scanner used to stop at the NEXT ``---``
    wherever it was, and silently discard every line it had passed over.
    A page whose front-matter was missing its closing delimiter lost the
    paragraphs above the first thematic break in the body, and
    `oku check --strict` was clean, because the deleted text never
    reached any pass that could see it. The folded `summary:` in this
    repo's own `docs/format-comparison.md` lost its second and third
    lines that way, and the truncated sentence — cut mid-clause at
    "converter weight and" — shipped in `site-manifest.json`, in
    `llms.txt` and on the page's cover.
    """
    # A UTF-8 BOM is not whitespace to `str.strip()`, so a file saved by
    # Notepad or written by PowerShell redirection failed the `---` test
    # below, kept its front-matter as body text, and — having no title —
    # was tagged `_materialised_by: oku-init`, which turns the prose lint
    # off. The whole page silently changed category because of one
    # invisible character.
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return text, {}
    meta: dict = {}
    order: list[str] = []
    j = 1
    last_key: str | None = None
    # `facts` may be a block, one fact to a line, so its lines are kept.
    fact_lines: list[str] | None = None
    while j < len(lines) and lines[j].strip() != "---":
        line = lines[j]
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", line)
        if m:
            key, raw = m.group(1), m.group(2)
            meta[key] = raw.strip()
            order.append(key)
            last_key = key
            if key == "facts":
                fact_lines = None if raw.strip() else []
        elif (last_key is not None and line[:1] in (" ", "\t") and line.strip()) or (
            last_key == "facts" and line.startswith("- ")
        ):
            meta[last_key] = (str(meta[last_key]) + " " + line.strip()).strip()
            if last_key == "facts" and fact_lines is not None:
                fact_lines.append(line.strip())
        elif not line.strip() or line.lstrip().startswith("#"):
            pass
        else:
            # Not front-matter. Give the text back whole rather than
            # discarding the lines this loop has already walked past.
            return text, {"_front_matter_error": (j + 1, line.strip()[:60])}
        j += 1
    if j >= len(lines):
        # Unterminated front-matter — back off and keep the text intact.
        return text, {}
    for key in order:
        meta[key] = _coerce_front_matter_value(str(meta[key]))
    if fact_lines:
        block = _facts_block(fact_lines)
        if block is not None:
            meta["facts"] = block
    return "\n".join(lines[j + 1 :]), meta


# One `label: value` line of a `facts:` block. A label holding `=` is the
# one-line form wrapped onto its own line, not a mapping.
_FACT_MAP_RE = re.compile(r"""^("[^"]*"|'[^']*'|[^:="'][^:=]*?)\s*:\s+(\S.*)$""")


def _unquoted(s: str) -> str:
    return s[1:-1] if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'" else s


def _facts_block(lines: list[str]) -> dict | list | None:
    """The lines under `facts:` as a mapping or a list, or None where they
    are neither. Mirrored by `factsOfFrontMatter` in renderer.js, for a
    file opened in the viewer."""
    rows = [ln for ln in lines if not ln.startswith("#")]
    if rows and all(ln.startswith("- ") for ln in rows):
        return [_unquoted(ln[2:].strip()) for ln in rows]
    found = [_FACT_MAP_RE.match(ln) for ln in rows]
    if rows and all(found):
        return {_unquoted(m.group(1)): _unquoted(m.group(2).strip()) for m in found if m}
    return None


# The most a cover's one quiet line holds.
MAX_FACTS = 5


def cover_facts(value: object) -> tuple[list[tuple[str, str]], list[str]]:
    """`(facts, unread)` of a page's `facts`: label and value pairs in the
    order written, and the pieces that are not a pair. Three spellings:
    `Status=Solved; Length=3 h`, a mapping, a list of `Status=Solved`.
    Mirrored by `coverFacts` in renderer.js."""
    facts: list[tuple[str, str]] = []
    unread: list[str] = []
    if isinstance(value, dict):
        for label, v in value.items():
            said = str(v).strip() if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""
            (facts.append((str(label).strip(), said)) if said else unread.append(str(label)))
        return facts, unread
    pieces = value if isinstance(value, list) else str("" if value is None else value).split(";")
    for piece in pieces:
        text = str(piece).strip()
        if not text:
            continue
        label, sep, said = text.partition("=")
        if not sep and isinstance(value, list):
            label, sep, said = text.partition(": ")
        if sep and label.strip() and said.strip():
            facts.append((label.strip(), said.strip()))
        else:
            unread.append(text)
    return facts, unread


def facts_line(meta: dict) -> str:
    """A page's facts as one line of text, for llms.txt and the search index."""
    return "; ".join(f"{label}: {said}" for label, said in cover_facts(meta.get("facts"))[0])


def _coerce_front_matter_value(raw: str):
    """Quotes off, then a best-effort number or bool.

    Kept separate from the scanner so a continuation line is joined
    BEFORE coercion — otherwise `summary: 42` on one line and its
    continuation on the next would have coerced to an int and then
    concatenated onto one.
    """
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        # Quotes are how the emitter says "this one is a string" — an
        # `order: "007"` that came back as the int 7, or a `flag: "true"`
        # that came back as a bool, made the quoting decorative and the
        # round trip lossy at the one moment `oku migrate` was about to
        # delete the source.
        return raw[1:-1]
    if raw.lower() in {"true", "false"}:
        return raw.lower() == "true"
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        return raw


# A fence opens with three or more backticks OR tildes; the closing run
# must be the same character and at least as long. Tilde fences are the
# GFM way to show a backtick-fenced sample verbatim, so the CLI has to
# agree with the renderer on them.
# A first word that ends in `=` is a key (```title="x.txt"), not a language.
_FENCE_OPEN_RE = re.compile(r"^([`~]{3,})\s*((?:[\w-]+(?![\w=-]))?)([^\n]*)$")
# `{#id}` in the rest of an info string: ```` ```math {#eq-energy} ```` is
# an equation a `[](#eq-energy)` names. Mirrors renderer.js.
_FENCE_INFO_ID_RE = re.compile(r"\{#([^\s{}]+)\}")


# What a code fence's info string may say after the language. Mirrors
# `fenceInfo` in renderer.js.
_FENCE_ATTR_RE = re.compile(r"""(^|\s)(title|lang)=(?:"([^"]*)"|'([^']*)'|([^\s{}"']+))""")
_FENCE_MARKS_RE = re.compile(r"\{([\d\s,-]+)\}")


def fence_info(line: str) -> dict[str, str]:
    """`title`, `lang` and `marks` of a fence's opening line:
    ```` ```python title="src/app.py" {3-5} ````."""
    m = _FENCE_OPEN_RE.match(line)
    info = (m.group(3) or "") if m else ""
    out = {"title": "", "lang": "", "marks": ""}
    for a in _FENCE_ATTR_RE.finditer(info):
        out[a.group(2)] = (a.group(3) or a.group(4) or a.group(5) or "").strip()
    marks = _FENCE_MARKS_RE.search(_FENCE_ATTR_RE.sub(r"\1", info))
    if marks:
        out["marks"] = re.sub(r"\s+", "", marks.group(1))
    return out


def _fence_close_re(opener: str) -> re.Pattern[str]:
    return re.compile(r"^" + re.escape(opener[0]) + r"{" + str(len(opener)) + r",}\s*$")


# `*Caption*` after a diagram fence, optionally `*Caption* {#id}` — the id
# is what a `[](#id)` cross-reference names. Mirrors the renderer's copy.
_CAPTIONED_FENCES = ("diagram", "chart", "chart-grid", "table")
_MD_FENCE_CAPTION_RE = re.compile(r"^\*([^*].*?)\*\s*(?:\{#([^\s{}]+)\})?\s*$")

# Fence tags that lift into typed v2 blocks: ```oku-<kind> with a JSON
# object body. ```mermaid is the one non-namespaced tag — GitHub and
# friends render it natively, so the source stays portable.
_FENCE_KINDS = {
    "chart",
    "chart-grid",
    "table",
    "kpi-grid",
    "step-flow",
    "timeline",
    "compare-grid",
    "insight",
    "example",
    "live-snippet",
    "annotated-code",
    "diagram",
    "info-tip",
    "copy",
    "references",
    # NOT "tldr": the fence lifts to a block that no v2 renderer case
    # draws and no `$defs` entry validates. `> [!TLDR]` is the one way.
}


def _browser_json(text: str) -> object:
    """`json.loads`, refusing what a browser's `JSON.parse` refuses.

    Python reads `NaN`, `Infinity` and a number too large for a float, and
    `json.dumps` writes them back as `NaN` and `Infinity`. A page reaches
    the reader as JSON, so one such value in one chart left the whole page
    blank, past a clean check. Raised as the parse error it is for the
    reader, so every caller's own handler reports it."""

    def refuse(token: str) -> float:
        raise json.JSONDecodeError(
            f"`{token}` is not a number JSON can carry", text, max(text.find(token), 0)
        )

    def number(token: str) -> float:
        value = float(token)
        return value if math.isfinite(value) else refuse(token)

    return json.loads(text, parse_constant=refuse, parse_float=number)


def _lift_fence_block(lang: str, body: str) -> dict | None:
    """Map a typed fence to its v2 block, or None when not liftable.

    Not-liftable (bad JSON, non-object payload, unknown kind) is NOT an
    exception path — the fence stays verbatim in the markdown string so
    the page still renders as a code block; `oku check` reports it.
    """
    if lang == "mermaid":
        return {"k": "diagram", "src": body}
    if lang == "math":
        # GitHub draws ```math natively too, so the source stays portable.
        return {"k": "math", "tex": body}
    kind = lang[len("oku-") :]
    if kind not in _FENCE_KINDS:
        return None
    try:
        payload = _browser_json(body)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    payload.pop("k", None)
    shown = payload.get("output") if kind == "example" else payload
    if isinstance(shown, dict) and (kind == "table" or shown.get("k") == "table"):
        _stringify_table_numbers(shown)
    return {"k": kind, **payload}


def _stringify_table_numbers(payload: dict) -> None:
    """A table cell is text, and a number written as a JSON number is the
    same text: `412` and `"412"` draw the same cell, sort the same way and
    filter the same way. The schema takes only the string, so an author
    pasting a dataset row as `["Aldmoor", "North", 412, 8.1]` was refused
    once per row — measured on a 40-row data page, a schema error per row
    and an extra round of edits for a spelling the reader cannot see.
    Only plain numbers: a boolean or null in a cell is more likely a
    mistake than a value, and the schema still says so."""

    def text(v: object) -> object:
        return json.dumps(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v

    if isinstance(payload.get("headers"), list):
        payload["headers"] = [text(h) for h in payload["headers"]]

    def rows(rs: object) -> object:
        return (
            [[text(c) for c in r] if isinstance(r, list) else r for r in rs] if isinstance(rs, list) else rs
        )

    payload["rows"] = rows(payload.get("rows"))
    if payload["rows"] is None:
        del payload["rows"]
    for group in payload.get("groups") or []:
        if isinstance(group, dict) and "rows" in group:
            group["rows"] = rows(group["rows"])


def md_to_v2_page(
    text: str,
    default_title: str = "Untitled",
    *,
    block_lines: dict[int, int] | None = None,
) -> dict:
    """Convert a markdown (v3) page source into a v2 page dict.

    Pass ``block_lines`` to receive ``{index in b[]: 1-based line in the
    ORIGINAL file}`` for every lifted fence. `oku check` reports failures
    by block index, and an index is not a location: an author told that
    ``b[5]`` is wrong has to count typed fences through their own page to
    find it. With the line, the message points at the fence.

    The body is preserved as VERBATIM markdown strings in ``b[]`` — the
    kit renderer owns markdown parsing, and migration round-trips
    byte-for-byte. Only typed fences are lifted out of the text:

    - ``` ```oku-<kind> ``` with a JSON object body → ``{"k": <kind>, …}``
    - ``` ```mermaid ``` → ``{"k": "diagram", "src": …}``

    An italic-only line after a lifted diagram fence (blank lines
    allowed between, must be followed by a blank line or EOF) becomes
    the diagram ``caption``. YAML front-matter populates ``m`` and may
    hoist ``title`` → ``t``. Raw HTML islands and every other markdown
    construct pass through untouched inside the strings.
    """
    original = text
    text, front_meta = _strip_md_front_matter(text)
    title = default_title
    if isinstance(front_meta.get("title"), str) and front_meta["title"].strip():
        title = front_meta["title"].strip()
    else:
        # No front-matter title (README and friends): hoist a leading
        # `# H1` into the page title so the cover doesn't double it.
        m = re.match(r"\s*#\s+(.+?)\s*(?:\{#[\w-]+\})?\s*\n", text + "\n")
        if m:
            title = m.group(1).strip()
            text = text[m.end() :]

    # Front-matter and a hoisted H1 are removed above, so a line index into
    # `lines` is not a line in the file the author edits. Both removals are
    # prefixes, so the difference in line count is the offset.
    line_offset = original.count("\n") - text.count("\n") if block_lines is not None else 0

    lines = text.split("\n")
    n = len(lines)
    blocks: list = []
    buf: list[str] = []

    def flush() -> None:
        chunk = "\n".join(buf)
        if chunk.strip():
            if block_lines is not None:
                # `strip("\n")` drops leading blank lines, so the block's
                # first real line is that many past where the buffer began.
                lead = len(chunk) - len(chunk.lstrip("\n"))
                block_lines[len(blocks)] = buf_start + lead + 1 + line_offset
            blocks.append(chunk.strip("\n"))
        buf.clear()

    i = 0
    buf_start = 0
    plain_fence_close: re.Pattern | None = None
    while i < n:
        line = lines[i]
        if not buf:
            buf_start = i
        if plain_fence_close is not None:
            buf.append(line)
            if plain_fence_close.match(line):
                plain_fence_close = None
            i += 1
            continue
        m = _FENCE_OPEN_RE.match(line)
        if m:
            ticks, lang = m.group(1), (m.group(2) or "").lower()
            if lang in ("mermaid", "math") or lang.startswith("oku-"):
                close_re = _fence_close_re(ticks)
                body_lines: list[str] = []
                j = i + 1
                while j < n and not close_re.match(lines[j]):
                    body_lines.append(lines[j])
                    j += 1
                block = _lift_fence_block(lang, "\n".join(body_lines))
                if block is not None and lang == "math":
                    eq_id = _FENCE_INFO_ID_RE.search(m.group(3) or "")
                    if eq_id:
                        block["id"] = eq_id.group(1)
                if block is None:
                    buf.append(line)
                    buf.extend(body_lines)
                    if j < n:
                        buf.append(lines[j])
                    i = j + 1
                    continue
                # Italic caption convention. An image has the same one,
                # in renderer.js: it stays in the markdown string.
                # A caption in the payload wins, and so does its id.
                if block.get("k") in _CAPTIONED_FENCES and "caption" not in block:
                    k = j + 1
                    while k < n and not lines[k].strip():
                        k += 1
                    cap = _MD_FENCE_CAPTION_RE.match(lines[k]) if k < n else None
                    if cap and (k + 1 >= n or not lines[k + 1].strip()):
                        block["caption"] = cap.group(1).strip()
                        if cap.group(2):
                            block.setdefault("id", cap.group(2))
                        j = k
                flush()
                if block_lines is not None:
                    # The fence's opening line, in the ORIGINAL file: `lines`
                    # here is the body after front-matter (and possibly a
                    # hoisted H1) was removed, so the offset is what makes
                    # the number match what the author's editor shows.
                    block_lines[len(blocks)] = i + 1 + line_offset
                blocks.append(block)
                i = j + 1
                continue
            plain_fence_close = _fence_close_re(ticks)
        buf.append(line)
        i += 1
    flush()

    page: dict = {"k": "page", "t": title, "b": blocks}
    meta = {k: v for k, v in front_meta.items() if k != "title"}
    if meta:
        page["m"] = meta
    return page


# A markdown page is reported under a `.json` path that does not exist on
# disk — `_synth_json_path` invents it so downstream `with_suffix(".html")`
# keeps working. That is fine inside the pipeline and wrong in a message:
# an author (or an agent) told that `notes/plan.json` has an error opens
# it and finds nothing there. These two registries are what let `oku check`
# name the file that was actually written, and the line inside it.
_PAGE_SOURCE_OF: dict[Path, Path] = {}
_PAGE_BLOCK_LINES: dict[Path, dict[int, int]] = {}


def _remember_source(virtual: Path, source: Path, block_lines: dict[int, int]) -> None:
    _PAGE_SOURCE_OF[virtual] = source
    if block_lines:
        _PAGE_BLOCK_LINES[virtual] = block_lines


def _locate(path: Path, block_index: int | None) -> tuple[Path, int | None]:
    """Map a reported page path (possibly virtual) to the real file, plus
    the source line of a block index when one is known."""
    source = _PAGE_SOURCE_OF.get(path, path)
    line = None
    if block_index is not None:
        line = (_PAGE_BLOCK_LINES.get(path) or {}).get(block_index)
    return source, line


# The alerts a `> [!TYPE]` blockquote can name, as the renderer draws
# them (`ADM_CLASS` in renderer.js; test_authority_agreement holds the two
# together), and what each is for, which is what an editor shows beside
# the name. Any other type renders as NOTE.
_ADMONITION_TYPES = {
    "TLDR": "The page in one line plus up to three points. The opener; one per page.",
    "NOTE": "Something the reader should know while reading this part.",
    "TIP": "A better way to do what the text describes.",
    "IMPORTANT": "Something the reader needs in order to succeed.",
    "WARNING": "Something that can go wrong and needs attention now.",
    "CAUTION": "A risk or a consequence of an action.",
    "DANGER": "Data loss, a security hole, an outage: drawn in red.",
    "INFO": "Background the reader may skip.",
    "SUCCESS": "A result that worked, or the state the reader should reach.",
    "NEUTRAL": "A remark with no urgency either way.",
    "WARN": "A short form of WARNING, drawn the same way.",
}

# A kind an author may reasonably reach for as `oku-<kind>`, and the one
# form that actually works. Every entry here is a place the kit offers
# two spellings of one idea — which is the shape that makes an author
# guess. The fence is refused and this names the survivor.
_MARKDOWN_FORM_OF = {
    "tldr": "a `> [!TLDR]` blockquote",
    "callout": "a GFM admonition — `> [!NOTE]`, `> [!TIP]`, `> [!WARNING]`, …",
    "note": "a `> [!NOTE]` blockquote",
    "tip": "a `> [!TIP]` blockquote",
    "warning": "a `> [!WARNING]` blockquote",
    "code": "a plain fenced code block with a language, e.g. ```python",
    "image": "`![alt](src.png)`",
    "svg": "an HTML island — the `<svg>` tag at column 0",
    "math": "a ```math fence for a display formula, or `$…$` inside a sentence",
    "heading": "a `##` / `###` markdown heading",
    "paragraph": "plain markdown prose",
    "list": "a markdown list",
    "section": "a `##` heading, which opens a section",
}


def _known_meta_keys() -> list[str]:
    """Front-matter keys the kit reads, from the schema rather than a
    second list that would drift from it. `title` is included because an
    author writes it in front-matter even though it is hoisted to `t`
    and never lands in `m`."""
    schema = _load_schema()
    props = ((schema.get("$defs") or {}).get("meta") or {}).get("properties") or {}
    return sorted(set(props) | {"title"})


def _did_you_mean(needle: str, haystack, limit: int = 3) -> str:
    """` Did you mean: a, b?` — or nothing when nothing is close.

    Every unresolved-reference check already holds the set of valid
    values at the point it rejects one, and printed the rejection
    without them. That leaves the author knowing a name is wrong and not
    what the right one is, which is answered by opening the page or the
    registry — a file read to recover a string the checker had in hand.

    Deliberately silent below the cutoff: a wrong suggestion is worse
    than none, because it gets applied.
    """
    near = difflib.get_close_matches(
        str(needle).lower(), sorted({str(h).lower() for h in haystack}), n=limit, cutoff=0.6
    )
    return f" Did you mean: {', '.join(near)}?" if near else ""


_BLOCK_INDEX_RE = re.compile(r"\bb[.\[](\d+)")


def _block_index_in(where: str, message: str) -> int | None:
    """Pull the `b[5]` / `b.5` index out of a locator or a message."""
    for text in (where, message):
        m = _BLOCK_INDEX_RE.search(text or "")
        if m:
            return int(m.group(1))
    return None


# The revision `oku build --changes-since` compares against, for the length
# of that one build (cmd_build sets and clears it). Module state because
# every page of the build is read through `_page_from_source_file`, from
# several call sites, and threading a flag through all of them would put
# a parameter on functions that `oku serve`, `oku check` and `oku preview`
# share and must never see set.
_CHANGES_SINCE: _changes.Since | None = None


def _page_from_source_file(p: Path, *, carry: bool = True, tree: Path | None = None) -> dict | None:
    """Read + convert one page source (any registered format); None
    when unreadable or not a recognised source.

    A source whose front-matter carries a `title` is a hand-authored
    kit page and gets the full lint. Markdown WITHOUT a front-matter
    title (README, CHANGELOG, CLAUDE, SKILL.md and friends) gets the
    `_materialised_by` tag so the linter's prose rules skip
    author-owned repo prose.

    `carry=False` leaves the `#f/` files out (carry_file_refs), for a
    caller that reads only the page's metadata. `tree` is the directory
    being built or served, which decides what a `.md` link may name.
    """
    parser = _source_parser_for(p)
    if parser is None:
        return None
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        # Reported by unparseable_json_issues as `source-not-utf8`.
        return None
    if parser is md_to_v2_page:
        block_lines: dict[int, int] = {}
        page = page_from_markdown(p, text, block_lines=block_lines, carry=carry, tree=tree)
        _remember_source(_synth_json_path(p), p, block_lines)
        if _CHANGES_SINCE is not None and carry:
            rows_from = [
                (i, _data_target(blk["src"], p))
                for i, block in enumerate(page.get("b") or [])
                for blk in _data_blocks(block)
                if isinstance(blk["src"], str)
            ]
            _changes.annotate(page, p, _CHANGES_SINCE, block_lines, _git, rows_from)
        return page
    page = parser(text, default_title=_source_stem_path(p).name)
    _apply_meta_defaults(page, p)
    if carry:
        carry_file_refs(page, p, tree)
    return page


def page_from_markdown(
    p: Path,
    text: str,
    *,
    block_lines: dict[int, int] | None = None,
    carry: bool = True,
    tree: Path | None = None,
) -> dict:
    """The page dict for markdown `text` that sits at `p`.

    `text` need not be what is on disk: `oku preview` hands in an
    editor's unsaved buffer. The path still decides everything that is
    not in the text — the kit.json in force, the page's language from
    its filename, git's date, and where `#f/` references resolve — so
    one function serves the build and the preview, and the preview
    cannot drift from what the build ships.
    """
    page = md_to_v2_page(text, default_title=_source_stem_path(p).name, block_lines=block_lines)
    _, front_meta = _strip_md_front_matter(text)
    if not front_meta.get("title"):
        page.setdefault("m", {}).setdefault("_materialised_by", "oku-init")
    _apply_meta_defaults(page, p)
    if carry:
        carry_file_refs(page, p, tree)
    return page


# A relative `.md` link names a page: the renderer makes it `.html`
# (linkHref in renderer.js), because a page of the tree being built sits
# beside it as `.html` in both built trees. A note OUTSIDE that tree is
# built by nobody, so the link went nowhere in either tree, and nothing
# said so: a report in atolye/raporlar linking its research notes under
# ../arastirma/ opened Chrome's error page (2026-10-18). Built or served,
# such a link is a `#f/` file instead, which is what PRESENTATION-RULES.md
# promises for "any .md that is not a page here": the note opens in the
# viewer over the page, its bytes carried like any chip's. A link inside
# the tree, one to a missing file or past the project, and anything in
# code are left as written. `oku pack` reads pages with no tree, and keeps
# making a linked note a page of the package.
_PROSE_MD_LINK_RE = re.compile(r"\]\((?!\w+:|//|#|/)([^)\s]+?\.md)(?:#[^)\s]*)?\)", re.I)


def _md_links_outside_tree_as_files(page: dict, p: Path, tree: Path) -> None:
    tree = tree.resolve()
    root = project_root_for(p.parent).resolve()

    def as_file(m: re.Match) -> str:
        target = (p.parent / unquote(m.group(1))).resolve()
        if target == tree or tree in target.parents or not target.is_file() or root not in target.parents:
            return m.group(0)
        return f"](#f/{m.group(1)})"

    def prose(text: str) -> str:
        if ".md" not in text:
            return text
        code: list[str] = []

        def hold(m: re.Match) -> str:
            code.append(m.group(0))
            return f"\x00{len(code) - 1}\x00"

        held = _INLINE_CODE_RE.sub(hold, _FENCE_RE.sub(hold, text))
        return re.sub(r"\x00(\d+)\x00", lambda m: code[int(m.group(1))], _PROSE_MD_LINK_RE.sub(as_file, held))

    def walk(node) -> None:
        items = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
        for key, value in list(items):
            if isinstance(value, str):
                node[key] = prose(value)
            else:
                walk(value)

    walk(page)


def carry_file_refs(page: dict, p: Path, tree: Path | None = None) -> dict:
    """Put the files this page's `#f/` references name into the page.

    No delivery mode can fetch them when the reader clicks, so the bytes
    travel in the page dict, which all three modes already carry. Every
    page goes through here — a `.md` source as it is converted, a page
    that is JSON on disk as it is read — because a JSON page that skipped
    it rendered every chip with nothing behind it.

    A v1 page writes a link as an inline object rather than as markdown,
    so it is read through the v1 shim; its files go in `meta`, which the
    shim (here and in renderer.js) carries over as `m` whole. Returns the
    page for chaining; the dict is changed in place.

    With `tree`, a `.md` link to a note outside it becomes a `#f/` file
    first (_md_links_outside_tree_as_files).
    """
    if tree is not None:
        _md_links_outside_tree_as_files(page, p, tree)
    carry_data_files(page, p)
    v1 = page.get("kind") == "page" and page.get("k") != "page"
    meta = page.setdefault("meta" if v1 else "m", {})
    # The page's own place in the project: the one fact the runtime needs
    # to turn a `rel` into a path on this machine — every carried file's,
    # and a `.md` link's too. Every page, not only one that carries files:
    # set only beside `_files`, a page with no `#f/` chip knew no full path,
    # so its `.md` links never reached an editor's host and its viewer
    # showed no path and no editor.
    try:
        meta["_rel"] = p.resolve().relative_to(project_root_for(p.parent)).as_posix()
    except ValueError:
        pass
    refs = collect_file_refs(_v1_to_v2(page) if v1 else page, p)
    if not refs:
        return page
    meta["_files"] = refs
    more = collect_file_closure(refs, p)
    if more:
        meta["_files_more"] = more
    assets = collect_file_assets([*refs.values(), *more.values()], project_root_for(p.parent))
    if assets:
        meta["_file_assets"] = assets
    file_data = collect_file_data([*refs.values(), *more.values()], project_root_for(p.parent))
    if file_data:
        meta["_file_data"] = file_data
    return page


# ---------- table and chart data from a file ----------
#
# A 300-row table written as one JSON line in a fence costs tokens, is
# unreadable in a diff and breaks on one stray quote. `{"src": "x.csv"}`
# in an `oku-table` or `oku-chart` payload names the file instead; the
# page dict gets the rows inlined as it is made (carry_file_refs calls
# this), so serve, check, preview and both build trees all see one
# answer and the delivered page needs no fetch. The file is resolved
# beside the page, as an image is, and answers to the project fence,
# because its bytes are published with the page.
#
# A table takes the file's first row as its headers and the rest as
# rows, every cell a string, as typed. A chart's records fill one array
# field: `src_field`, by default `data` when the payload uses the
# marks/encoding grammar and `rows` otherwise. A column becomes numbers
# when every non-empty cell parses as one, except where the schema says
# the field is a string (a bar's `label` of years stays text).

_DATA_KINDS = ("table", "chart")
_DATA_SUFFIXES = (".csv", ".tsv", ".json")
_DATA_NUMBER_RE = re.compile(r"-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?")


def _is_data_number(cell: str) -> bool:
    return bool(_DATA_NUMBER_RE.fullmatch(cell)) and math.isfinite(float(cell))


def _data_target(src: str, p: Path) -> Path:
    return (p.parent / unquote(src)).resolve()


def _data_chart_field(blk: dict) -> str:
    field = blk.get("src_field")
    if isinstance(field, str) and field:
        return field
    return "data" if ("marks" in blk or "encoding" in blk) else "rows"


def _read_data_file(target: Path) -> tuple[object, list[str]]:
    """The file's rows, and where each one is in it for a message.

    A list of lists for CSV/TSV, the parsed value for JSON. Raises
    ValueError with a sentence an author can act on.

    A `.csv` whose header holds `;` and no `,` is separated by `;`: that is
    what a spreadsheet saves where the comma is the decimal mark. Read as
    commas it was one column named `Ay;Tutar`, and `2,5` was cut in two."""
    import csv

    try:
        text = target.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as err:
        raise ValueError("it is not UTF-8 text") from err
    if target.suffix.lower() == ".json":
        try:
            value = _browser_json(text)
        except json.JSONDecodeError as err:
            raise ValueError(f"it is not JSON ({err.msg} at line {err.lineno})") from err
        count = len(value) if isinstance(value, list) else 0
        return value, [f"item {i + 1}" for i in range(count)]
    header = next((line for line in text.split("\n") if line.strip()), "")
    if target.suffix.lower() == ".tsv":
        delimiter = "\t"
    else:
        delimiter = ";" if ";" in header and "," not in header else ","
    rows: list[list[str]] = []
    places: list[str] = []
    reader = csv.reader(io.StringIO(text), delimiter=delimiter, strict=True)
    start = 1
    try:
        for row in reader:
            if any(c.strip() for c in row):
                rows.append(row)
                places.append(f"line {start}")
            start = reader.line_num + 1
    except csv.Error as err:
        raise ValueError(f"it does not parse as {target.suffix[1:].upper()} ({err})") from err
    return rows, places


def _data_cell(value: object) -> str:
    """A JSON value as the text of a table cell: a string as it is, null as
    an empty cell, anything else as JSON writes it."""
    if value is None:
        return ""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _data_string_fields(field: str) -> set[str]:
    items = (((_load_schema().get("$defs") or {}).get("chart") or {}).get("properties") or {}).get(
        field
    ) or {}
    props = (items.get("items") or {}).get("properties") or {}
    return {k for k, v in props.items() if isinstance(v, dict) and v.get("type") == "string"}


def load_block_data(blk: dict, p: Path) -> tuple[dict, list[tuple[str, str, str]]]:
    """What a table or chart block's `src` fills in, and what went wrong.

    Returns (fill, issues). `fill` maps payload keys to the values read
    from the file — empty when nothing could be read. Each issue is
    (severity, code, message), reported by `oku check` against the block.
    One function for both, so the carried rows and the check cannot
    disagree about what the file holds.
    """
    src = blk.get("src")
    kind = blk.get("k")
    if kind not in _DATA_KINDS or not isinstance(src, str) or not src.strip():
        return {}, []
    target = _data_target(src, p)
    if not target.is_file():
        return {}, [("error", "data-missing", f"No file at '{src}' beside this page ({target}).")]
    if not asset_within_project(target, p):
        return {}, [
            (
                "error",
                "data-outside",
                f"'{src}' resolves to {target}, outside the project root ({project_root_for(p.parent)}). "
                "The page would publish the file's contents to whoever it is sent to; copy the "
                "file into the project and point at it there.",
            )
        ]
    if target.suffix.lower() not in _DATA_SUFFIXES:
        return {}, [
            (
                "error",
                "data-unreadable",
                f"'{src}' is not a .csv, .tsv or .json file, the three formats a table or chart reads.",
            )
        ]
    size = target.stat().st_size
    if size > MAX_INLINE_ASSET_BYTES:
        return {}, [
            (
                "error",
                "data-over-cap",
                f"'{src}' is {size} bytes, over the {MAX_INLINE_ASSET_BYTES}-byte cap for data "
                "travelling inside a page. Every delivered page would carry it whole; cut it to "
                "what the figure shows.",
            )
        ]
    try:
        raw, places = _read_data_file(target)
    except (OSError, ValueError) as err:
        return {}, [("error", "data-unreadable", f"'{src}' could not be read: {err}.")]
    issues: list[tuple[str, str, str]] = []
    is_json = target.suffix.lower() == ".json"
    if kind == "table":
        if is_json and isinstance(raw, list) and raw and all(isinstance(r, dict) for r in raw):
            # Every key any record has, in the order they first appear: the
            # first record alone lost a column that starts further down.
            head = list(dict.fromkeys(k for r in raw for k in r))
            grid = [head, *([_data_cell(r.get(h)) for h in head] for r in raw)]
            places = ["", *places]
        elif isinstance(raw, list) and all(isinstance(r, list) for r in raw):
            grid = [[_data_cell(c) for c in r] for r in raw]
        else:
            return {}, [
                (
                    "error",
                    "data-unreadable",
                    f"'{src}' holds no table: JSON for a table is a list of rows or a list of objects.",
                )
            ]
        if not grid:
            return {}, [("error", "data-unreadable", f"'{src}' is empty: a table needs a header row.")]
        head, body = grid[0], grid[1:]
        width = len(blk["headers"]) if isinstance(blk.get("headers"), list) else len(head)
        if isinstance(blk.get("headers"), list) and len(blk["headers"]) != len(head):
            issues.append(
                (
                    "warning",
                    "data-shape",
                    f"The payload names {len(blk['headers'])} header(s) and '{src}' has {len(head)} "
                    "column(s); the payload's headers are drawn over the file's columns.",
                )
            )
        ragged = [place for place, r in zip(places[1:], body, strict=True) if len(r) != width]
        if ragged:
            issues.append(
                (
                    "warning",
                    "data-shape",
                    f"{len(ragged)} row(s) of '{src}' do not have {width} cell(s), first at "
                    f"{ragged[0]}; a short row draws empty cells and a long one loses its tail.",
                )
            )
        fill: dict = {"rows": [(r + [""] * width)[:width] for r in body]}
        if not isinstance(blk.get("headers"), list):
            fill["headers"] = head
        return fill, issues
    field = _data_chart_field(blk)
    if is_json:
        if not (isinstance(raw, list) and all(isinstance(r, dict) for r in raw)):
            return {}, [
                (
                    "error",
                    "data-unreadable",
                    f"'{src}' holds no records: JSON for a chart is a list of objects.",
                )
            ]
        return {field: raw}, issues
    if not raw:
        return {}, [("error", "data-unreadable", f"'{src}' is empty: a chart's file needs a header row.")]
    head, body = raw[0], raw[1:]
    keep = _data_string_fields(field)
    numeric = {
        i
        for i, name in enumerate(head)
        if name not in keep
        and any(i < len(r) and r[i].strip() for r in body)
        and all(_is_data_number(r[i].strip()) for r in body if i < len(r) and r[i].strip())
    }
    records = []
    for r in body:
        rec: dict = {}
        for i, name in enumerate(head):
            cell = r[i].strip() if i < len(r) else ""
            if cell:
                rec[name] = json.loads(cell) if i in numeric else cell
        records.append(rec)
    if any(len(r) != len(head) for r in body):
        issues.append(
            (
                "warning",
                "data-shape",
                f"Some rows of '{src}' do not have {len(head)} cell(s); missing cells are left out.",
            )
        )
    return {field: records}, issues


def _data_blocks(node):
    """Every table or chart dict naming a `src`, at any depth — an
    `example` block's output is a block too."""
    if isinstance(node, dict):
        if node.get("k") in _DATA_KINDS and "src" in node:
            yield node
        for key, value in node.items():
            if key not in _CARRIED_KEYS:
                yield from _data_blocks(value)
    elif isinstance(node, list):
        for item in node:
            yield from _data_blocks(item)


def _page_carries(page: dict) -> bool:
    """Whether a JSON page holds something its file on disk does not: the
    files its chips name, or the rows of a table or chart that names one.
    Asked where the file itself could be handed over instead."""
    meta = _page_meta(page)
    return (
        any(meta.get(k) for k in _CARRIED_KEYS) or next(_data_blocks(page.get("b") or []), None) is not None
    )


def carry_data_files(page: dict, p: Path) -> None:
    """Inline every table and chart `src` file into the block that names
    it. `src` stays on the block, which is how the check finds it again.
    A field the author also wrote inline is left alone; the check says
    the payload has it twice."""
    for blk in list(_data_blocks(page.get("b") or [])):
        fill, _ = load_block_data(blk, p)
        if any(key in blk for key in fill if key != "headers"):
            continue
        blk.update(fill)


# ---------- metadata the author should not have to write ----------
#
# Every field an author fills in before writing a sentence is formatting
# work, and the eleven pages in this repo's own docs tree showed most of
# it being answered the same way every time: `accent` teal on 8 of 11,
# `audience` "Author" on 7, `read_time` hand-counted prose that goes
# stale on the next edit, `updated` a second hand-maintained date that
# already matched `date` on one page and had drifted on two others.
#
# What is derivable is derived, what is constant across a tree comes
# from kit.json, and either can still be overridden per page — an
# authored value always wins. Derived keys are listed in `m._derived`
# so `oku check` can tell "the author wrote this" from "we worked it
# out", and the leading underscore keeps them out of `page_to_md`, so a
# migrate round-trip never writes them back into the source.

_WORDS_PER_MINUTE = 220
# Below this a reading estimate is not information — it takes longer to
# read the estimate than to skim the page.
_MIN_READ_MINUTES = 2

_tree_kit_cache: dict[Path, dict] = {}
_git_date_cache: dict[tuple[str, int], str | None] = {}
# One `git log` per directory instead of one per page. `None` marks a
# directory git could not answer for, so the per-file path is tried
# there and only there.
_git_dir_dates: dict[str, dict[str, str] | None] = {}
# Per tree root: the HEAD it was read at, and every directory's answer
# under it, from one `git log` (_prime_git_dates). Not dropped by
# _forget_tree_state, because only a commit changes a date: a save
# changes the tree and not HEAD.
_git_tree_dates: dict[str, tuple[str, dict[str, dict[str, str]]]] = {}


def _nearest_kit_data(source: Path) -> dict:
    """The kit.json in force for a page, as data.

    Walks up from the page. A kit.json is one file for a whole tree —
    the runtime says so by fetching `__okuDocsRoot + 'kit.json'` once
    per site — so a page three directories down is governed by the one
    at the top, exactly as it is for `accent`.
    """
    start = source.parent if source.is_file() else source
    for d in (start, *start.parents):
        cached = _tree_kit_cache.get(d)
        if cached is not None:
            return cached
        kit_json = d / "kit.json"
        if not kit_json.is_file():
            continue
        try:
            data = json.loads(kit_json.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        _tree_kit_cache[d] = data
        return data
    return {}


def _tree_defaults(source: Path) -> dict:
    """Tree-wide meta defaults from the nearest kit.json.

    kit.json already carries what is true of a docs tree rather than of
    one page (name, description, domains, lang). A colour and a reader
    are the same kind of fact: a tree with a different accent on every
    page is not a design, and `oku check` warns about exactly that.

    `lazy_figures` is the same kind again — whether figures wait for the
    reader is a choice about a tree's pages, settable per page. It is a
    boolean, and `false` is a value: a tree may turn it off.
    """
    data = _nearest_kit_data(source)
    out = {k: data[k] for k in ("accent", "audience", "style") if isinstance(data.get(k), str)}
    if isinstance(data.get("lazy_figures"), bool):
        out["lazy_figures"] = data["lazy_figures"]
    return out


def _page_style(meta: dict | None, source: Path) -> str:
    """The style a page is drawn in: its own `style`, else its tree's, else
    the kit's default. A name the kit does not have is passed over here
    and reported by `oku check` (`style-unknown`); the runtime answers the
    same way (`__okuStyle` in chrome-boot.js)."""
    names = [style["name"] for style in kit_styles()]
    for asked in ((meta or {}).get("style"), _tree_defaults(source).get("style")):
        if asked in names:
            return asked
    return names[0]


def _language_codes(data: dict) -> list[str]:
    """The codes a kit.json's `languages` lists, each a string or an object
    with a `code`. Any other shape lists none; the check reports it."""
    raw = data.get("languages")
    codes = (
        [item.get("code") if isinstance(item, dict) else item for item in raw if item]
        if isinstance(raw, list)
        else []
    )
    return [c for c in codes if isinstance(c, str) and c]


def _tree_languages(source: Path) -> tuple[list[str], str]:
    """The language codes in force for a page, and the default.

    The same walk `accent` takes, for the same reason, and it was the
    one thing reading kit.json that did NOT take it: `_page_language`
    asked `declared_languages(source.parent)`, which only ever looks in
    the page's own directory. Measured on a research tree of 73 Turkish
    pages with a kit.json at its root: the 17 beside it built in the
    declared language and the 56 in subfolders were stamped
    `<html lang="en">` — English hyphenation breaking Turkish words
    mid-syllable, on pages whose tree says plainly which language it is
    written in. Nothing failed; the pages built.

    `declared_languages(root)` stays for the manifest, which is handed
    the build root and should read the config AT it rather than the
    nearest one above some page.
    """
    data = _nearest_kit_data(source)
    codes = _language_codes(data)
    if len(codes) < 2:
        return [], ""
    default = data.get("defaultLanguage") or codes[0]
    return codes, (default if default in codes else codes[0])


# The one derived value that is WORDS rather than a number or a date,
# so it is the one that reads as a mistake on a translated page: a
# Turkish cover carrying "~17 min read" under a Turkish title. A code
# with no entry falls back to English rather than guessing.
_READ_TIME_PHRASE = {
    "en": "~{n} min read",
    "tr": "~{n} dakikalık okuma",
}


# A language tag, loosely: two or three letters and any number of
# subtags. Anything else is not a code, and `<html lang="Turkish">` is
# worse than no declaration — the schema refuses it there so the author
# is told rather than silently left in English.
_LANG_CODE_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")


def _page_language(source: Path, meta: dict | None = None) -> str:
    """The language a page is written in.

    Front-matter first, then the filename. The filename answers for a
    TRANSLATION — `reference.tr.md` beside `reference.md` — and it can
    only answer where `kit.json` declares the codes, so a project with
    one language and no kit.json had no way to say which language that
    was. Measured on a delivered document: a 134 KB Turkish page built
    with `<html lang="en">`, an English reading estimate over Turkish
    prose, English chrome, and English hyphenation patterns breaking
    Turkish words mid-syllable. `lang:` in front-matter is the sentence
    the author can write, and it wins over the filename because it is
    the explicit one.

    Only a code the tree DECLARES counts on the filename path, so
    `format-comparison.md` is not read as language `comparison`.
    """
    if meta:
        declared = meta.get("lang")
        if isinstance(declared, str) and _LANG_CODE_RE.match(declared.strip()):
            return declared.strip()
    codes, default = _tree_languages(source)
    if not codes:
        return _sole_language(_nearest_kit_data(source)) or "en"
    _, lang = split_language_suffix(source.stem, codes)
    return lang or default


def _sole_language(data: dict) -> str | None:
    """The language a kit.json listing ONE code says its tree is written in.

    `languages` is "the codes this tree is authored in". With fewer than
    two there is nothing to pair, so the translation machinery stays off
    (`_tree_languages`, `declared_languages`) — but one code is still a
    statement about the language, and reading it as nothing built a tree
    declaring `["tr"]` as `<html lang="en">`: English hyphenation, English
    chrome, `min read` over Turkish prose.
    """
    codes = [c for c in _language_codes(data) if _LANG_CODE_RE.match(c)]
    return codes[0] if len(codes) == 1 else None


_HTML_OPEN_RE = re.compile(r"<html\b[^>]*>", re.I)
_HTML_LANG_ATTR_RE = re.compile(r"""\blang\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""", re.I)
_HTML_STYLE_ATTR_RE = re.compile(r"""\bdata-oku-style\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""", re.I)


def _lang_of_page(page) -> str:
    """The language a built page dict declares, defaulting to English.

    v1 pages keep their meta under `meta`; both shapes are read here so
    the three writers of a page's HTML ask one question once.
    """
    if not isinstance(page, dict):
        return "en"
    meta = page.get("m") if isinstance(page.get("m"), dict) else page.get("meta")
    lang = (meta or {}).get("lang") if isinstance(meta, dict) else None
    return lang if isinstance(lang, str) and _LANG_CODE_RE.match(lang) else "en"


def _built_language(page_data: dict | None, manifest: dict | None) -> str:
    """The language a built page is written in: its own, and for a front
    door — a shell with no page — the tree's (`_front_door`). Asking the
    page alone answered `en` for every front door, so a Turkish tree's
    opened under `<html lang="en">` with the English string table."""
    if page_data is None and manifest is not None and isinstance(manifest.get("lang"), str):
        return manifest["lang"]
    return _lang_of_page(page_data)


def _with_html_lang(html: str, lang: str) -> str:
    """Stamp the page's language on its `<html>` element.

    At BUILD time rather than only at runtime. The renderer already
    assigns `document.documentElement.lang` from `m.lang` and that line
    had never run, because nothing set `m.lang`; even once it does, the
    first layout is the one that hyphenates, and a language arriving
    after it re-breaks every paragraph on the page. The stub is written
    once and copied into both trees, so the rewrite happens where each
    tree writes its page.
    """
    if not lang or not _LANG_CODE_RE.match(lang):
        return html
    return _with_html_attr(html, _HTML_LANG_ATTR_RE, f'lang="{lang}"')


def _with_html_style(html: str, style: str) -> str:
    """Stamp the page's style on its `<html>` element, beside its language
    and for the same reason: the first paint has to be the right one."""
    return _with_html_attr(html, _HTML_STYLE_ATTR_RE, f'data-oku-style="{style}"')


def _with_html_attr(html: str, attr_re: re.Pattern, attr: str) -> str:
    def sub(m: re.Match) -> str:
        tag = m.group(0)
        if attr_re.search(tag):
            return attr_re.sub(attr, tag, count=1)
        return f"{tag[:-1].rstrip()} {attr}>"

    return _HTML_OPEN_RE.sub(sub, html, count=1)


_HTML_LAZY_ATTR_RE = re.compile(
    r"""\s*\bdata-oku-lazy-figures(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?""", re.I
)


def _with_html_lazy_figures(html: str, page) -> str:
    """Stamp the page's `lazy_figures` (front matter, else kit.json) on
    `<html>` as `data-oku-lazy-figures="true"` or `"false"`.

    Left alone when neither says, so the runtime's default applies and a
    hand-written attribute in a custom stub survives. Stamped at build
    time as well as read from `m` by the renderer, because the attribute
    is what a figure asks the moment it is connected, and a page whose
    `<html>` already says is one a script or a test can read without
    knowing the page dict.
    """
    meta = page.get("m") if isinstance(page, dict) and isinstance(page.get("m"), dict) else None
    value = (meta or {}).get("lazy_figures")
    if not isinstance(value, bool):
        return html
    word = "true" if value else "false"

    def sub(m: re.Match) -> str:
        tag = _HTML_LAZY_ATTR_RE.sub("", m.group(0))
        return tag[:-1].rstrip() + f' data-oku-lazy-figures="{word}">'

    return _HTML_OPEN_RE.sub(sub, html, count=1)


def _read_time_for(page: dict, lang: str = "en") -> str | None:
    """A reading estimate from the body, or None when the page is short
    enough that the estimate says nothing."""
    words = 0
    for blk in page.get("b") or []:
        if isinstance(blk, str):
            words += len(blk.split())
        elif isinstance(blk, dict):
            # Typed blocks are read by looking, not by reading. Count
            # their prose at a discount rather than not at all.
            words += len(json.dumps(blk, ensure_ascii=False).split()) // 2
    minutes = round(words / _WORDS_PER_MINUTE)
    if minutes < _MIN_READ_MINUTES:
        return None
    phrase = _READ_TIME_PHRASE.get(lang, _READ_TIME_PHRASE["en"])
    return phrase.format(n=minutes)


def _git_last_modified(p: Path) -> str | None:
    """The file's last commit date as YYYY-MM-DD, or None.

    Deliberately NOT the filesystem mtime: a fresh clone stamps every
    file with the checkout time, which would render the whole tree as
    "updated today" — worse than showing nothing, because it looks like
    information.
    """
    try:
        key = (str(p.resolve()), int(p.stat().st_mtime))
    except OSError:
        return None
    if key in _git_date_cache:
        return _git_date_cache[key]
    dates = _git_dates_in(p.parent)
    if dates is not None:
        # The directory's whole history is in hand: a file missing from
        # it is one git has never seen, and asking again per file is how
        # the newest pages became the most expensive ones — `git log`
        # walks the entire history before returning empty.
        out = dates.get(unicodedata.normalize("NFC", p.name))
    else:
        out = _git_date_one(p)
    _git_date_cache[key] = out
    return out


def _prime_git_dates(root: Path) -> None:
    """Answer `_git_dates_in` for every directory under `root` from ONE
    `git log`, and keep the answers while the repository's HEAD holds.

    One log per directory was one walk of the whole history per
    directory: a 126-directory tree ran 126 of them at ~0.1 s, 12.9 s of
    a 15.6 s manifest, where one log at the root takes 0.46 s. And every
    save in a served tree dropped them all (_forget_tree_state), so the
    next request paid it again. A directory the log does not mention — a
    new one, or a nested repository — is left to `_git_dates_in`.
    """
    key = str(root)
    try:
        head = _git(["rev-parse", "HEAD"], cwd=root, timeout=5)
        if head.returncode != 0:
            return
        held = _git_tree_dates.get(key)
        if held is None or held[0] != head.stdout.strip():
            r = _git(["log", "--format=%cs", "--name-only", "--relative", "--", "."], cwd=root, timeout=60)
            if r.returncode != 0:
                return
            dirs: dict[str, dict[str, str]] = {}
            current = ""
            for line in r.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}", line):
                    current = line
                    continue
                rel_dir, _, name = unicodedata.normalize("NFC", line).rpartition("/")
                names = dirs.setdefault(str(root / rel_dir) if rel_dir else key, {})
                if current and name not in names:
                    names[name] = current
            held = (head.stdout.strip(), dirs)
            _git_tree_dates[key] = held
    except (OSError, subprocess.SubprocessError):
        return
    for directory, names in held[1].items():
        _git_dir_dates.setdefault(directory, names)


def _git_dates_in(directory: Path) -> dict[str, str] | None:
    """Last commit date per file in one directory, from ONE `git log`.

    Profiled on a 100-page tree: `_git_last_modified` was 9.0s of a
    12.9s build (70%), 100 subprocesses at 78-90ms each, because the
    cache key is per (path, mtime) and nothing batched. One
    `git log --name-only` covering every page in this repo takes 0.09s.

    `--relative` makes the paths relative to `cwd`, so the directory is
    both the scope and the key. Newest-first, so the first sighting of a
    name is its answer. None means git could not answer for this
    directory at all — not a repository, or git is absent — and the
    caller falls back to asking per file.
    """
    key = str(directory)
    if key in _git_dir_dates:
        return _git_dir_dates[key]
    result: dict[str, str] | None = None
    try:
        r = _git(["log", "--format=%cs", "--name-only", "--relative", "--", "."], cwd=directory, timeout=30)
        if r.returncode == 0:
            result = {}
            current = ""
            for line in r.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}", line):
                    current = line
                else:
                    line = unicodedata.normalize("NFC", line)
                    if current and line not in result:
                        result[line] = current
    except (OSError, subprocess.SubprocessError):
        result = None
    _git_dir_dates[key] = result
    return result


# Where a repository is, git takes from these before it looks at cwd. A
# hook exports GIT_DIR, often as the relative `.git`, and every call here
# runs from a page's directory, where that path names nothing.
_GIT_LOCATION_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")


def _git(args: list[str], *, cwd: Path | None = None, timeout: float) -> subprocess.CompletedProcess:
    """Run git for the kit's own questions. Paths come back verbatim
    (core.quotePath off) — quoted, a non-ASCII name matched no file —
    and the repository is the one around `cwd`, never an inherited one."""
    env = {k: v for k, v in os.environ.items() if k not in _GIT_LOCATION_VARS}
    return subprocess.run(
        ["git", "-c", "core.quotePath=false", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def _git_date_one(p: Path) -> str | None:
    """The single-file question, for a directory git has no answer for."""
    try:
        r = _git(["log", "-1", "--format=%cs", "--", p.name], cwd=p.parent, timeout=5)
        if r.returncode == 0 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.stdout.strip()):
            return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def _apply_meta_defaults(page: dict, source: Path) -> None:
    """Fill the meta an author should not have to write. Authored values
    always win; every filled key is recorded in `m._derived`."""
    if not isinstance(page, dict) or page.get("k") != "page":
        return
    meta = page.get("m")
    if meta is None:
        meta = {}
    derived: list[str] = []

    for key, value in _tree_defaults(source).items():
        if meta.get(key) is None or meta.get(key) == "":
            meta[key] = value
            derived.append(key)

    # One reading of the language, used for both the words below and the
    # `lang` the page carries into `<html>`. Recorded in `m` even when it
    # is the default, because that attribute is what decides hyphenation
    # and casing, and "en" stated is the same fact as "en" assumed.
    page_lang = _page_language(source, meta)
    if not meta.get("lang"):
        meta["lang"] = page_lang
        derived.append("lang")

    if not meta.get("read_time"):
        rt = _read_time_for(page, page_lang)
        if rt:
            meta["read_time"] = rt
            derived.append("read_time")

    if not meta.get("updated"):
        when = _git_last_modified(source)
        if when:
            meta["updated"] = when
            derived.append("updated")

    if derived:
        meta["_derived"] = derived
    if meta:
        page["m"] = meta


def _front_matter_value(v) -> str:
    """Render one front-matter value the minimal parser reads back."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        # A real number needs no quotes — and must not get them, or it
        # comes back a string. Only a STRING that looks like a number
        # does, which is the test two lines down.
        return str(v)
    s = str(v)
    # The reader strips wrapping quotes; quote only when the raw form
    # would coerce or trim differently than intended.
    if s != s.strip() or s.lower() in {"true", "false"} or _looks_numeric(s) or not s:
        return '"' + s + '"'
    return s


def _facts_front_matter(v: dict | list) -> list[str]:
    """A `facts` mapping or list as the block `_facts_block` reads back."""
    if isinstance(v, list):
        return ["facts:", *(f"  - {_front_matter_value(item)}" for item in v)] if v else []
    rows = []
    for label, said in v.items():
        name = str(label)
        if not _FACT_MAP_RE.match(f"{name}: x") or name.startswith(("#", "- ")):
            name = f'"{name}"'
        rows.append(f"  {name}: {_front_matter_value(said)}")
    return ["facts:", *rows] if rows else []


def _looks_numeric(s: str) -> bool:
    """Whether the reader would hand this back as a number.

    A version string (`order: "1.10"`) and a zero-padded id
    (`ref: "007"`) are the cases: both are strings the author wrote and
    both come back changed unless the emitter quotes them.
    """
    try:
        int(s)
        return True
    except ValueError:
        pass
    try:
        float(s)
        return True
    except ValueError:
        return False


def page_to_md(page: dict) -> str:
    """Emit a v3 markdown source from a page dict — the inverse of
    md_to_v2_page. v1 pages are shimmed to v2 first. Markdown strings
    land verbatim; typed blocks become ```oku-<kind> fences with a
    compact JSON body; diagrams become ```mermaid fences with the
    italic caption line. md_to_v2_page(page_to_md(p)) round-trips."""
    if page.get("kind") == "page" and "k" not in page:
        page = _v1_to_v2(page)
    meta = page.get("m") or {}
    # Values the build worked out (tree accent, reading estimate, commit
    # date) must never be written back into a source — one migrate would
    # re-introduce every field the derivation exists to remove, and the
    # next edit would leave the frozen copy silently stale.
    derived = set(meta.get("_derived") or ())
    fm: list[str] = ["---", f"title: {_front_matter_value(page.get('t', ''))}"]
    for key, v in meta.items():
        if key.startswith("_") or key in derived or "\n" in str(v):
            continue
        if key == "facts" and isinstance(v, (dict, list)):
            fm += _facts_front_matter(v)
            continue
        fm.append(f"{key}: {_front_matter_value(v)}")
    fm.append("---")
    parts: list[str] = ["\n".join(fm)]
    for blk in page.get("b") or []:
        if isinstance(blk, str):
            parts.append(blk.strip("\n"))
            continue
        if not isinstance(blk, dict):
            continue
        kind = blk.get("k")
        if (
            kind == "diagram"
            and isinstance(blk.get("src"), str)
            and set(blk) <= {"k", "src", "caption", "id"}
            and (blk.get("caption") or "id" not in blk)
        ):
            seg = "```mermaid\n" + blk["src"] + "\n```"
            if blk.get("caption"):
                seg += "\n\n*" + str(blk["caption"]) + "*"
                if blk.get("id"):
                    seg += " {#" + str(blk["id"]) + "}"
            parts.append(seg)
            continue
        if kind == "math" and isinstance(blk.get("tex"), str) and set(blk) <= {"k", "tex", "id"}:
            eq_id = blk.get("id")
            info = f" {{#{eq_id}}}" if isinstance(eq_id, str) and eq_id else ""
            parts.append("```math" + info + "\n" + blk["tex"] + "\n```")
            continue
        payload = {kk: v for kk, v in blk.items() if kk != "k"}
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        parts.append(f"```oku-{kind}\n{body}\n```")
    return "\n\n".join(parts) + "\n"


# ---------------- source registry ----------------

# Two source formats, and the registry stays because the SECOND one is
# not going anywhere: `.json` is how every v1/v2 page written before the
# markdown format existed still renders. `.md` is what an author writes.
#
# HTML is not in this table and never was in the way it looks — it is
# the OUTPUT. Every page, whatever its source, is delivered as HTML by
# `oku build`. `.src.html` was a third thing: authoring the *source* in
# HTML, which is a different question from delivering HTML, and one the
# format comparison answered against. An author who wants raw HTML in a
# page uses an island; that is the escape hatch and it has no limits.
_PAGE_SOURCE_PARSERS = {
    ".md": md_to_v2_page,
}
_PAGE_SOURCE_EMITTERS = {
    "md": page_to_md,
}
_SOURCE_SUFFIXES = (".md",)


def _source_parser_for(p: Path):
    """Parser callable for a page-source path, or None."""
    return _PAGE_SOURCE_PARSERS.get(p.suffix)


def _source_stem_path(p: Path) -> Path:
    """The path minus its SOURCE suffix."""
    return p.with_suffix("")


def _source_sibling(p: Path) -> Path:
    """The `.md` source a virtual `.json`/`.html` page path came from.

    `notes/index.tr.json` → `notes/index.tr.md`. Same trap as
    `_synth_json_path` in the other direction: `with_suffix` on the stem
    `index.tr` yields `index.md`, so a translation resolved to its
    original and every page whose name carries a dot served the wrong
    file.
    """
    return p.with_name(p.name[: -len(p.suffix)] + ".md")


def _synth_json_path(p: Path) -> Path:
    """`notes/index.tr.md` → `notes/index.tr.json`.

    Deliberately not `p.with_suffix("").with_suffix(".json")`.
    `with_suffix` replaces the LAST dotted part, so the stem `index.tr`
    becomes `index.json` — the same virtual path `index.md` produces.
    The walker's dedupe then drops one of the two, and a page vanishes
    from the site with nothing said. That was true of any `a.b.md`
    before a language ever entered the picture: `api.v2.md` and
    `notes.2026-08.md` collided with `api.md` and `notes.md`.
    """
    return p.with_name(p.name[: -len(p.suffix)] + ".json")


def find_markdown_pages(root: Path) -> list[tuple[Path, dict]]:
    """Walk *.md files under root, return (md_path, synthesized_page_dict).

    Skips SKIP_DIRS. Every .md the walker reaches becomes a page —
    including repo-root files (README, CHANGELOG, CLAUDE, …) which
    earlier revisions filtered out as "project meta". Files that fail
    to convert are silently omitted (the converter is permissive —
    only an unreadable file would trigger this).
    """
    out: list[tuple[Path, dict]] = []
    extra = project_skip_dirs(root)
    for p in iter_repo_files(root, _SOURCE_SUFFIXES, extra_skip=extra):
        page = _page_from_source_file(p)
        if page is not None:
            out.append((p, page))
    return sorted(out, key=lambda x: str(x[0]).lower())


def _stub_for(title: str, *, inline_manifest: dict | None = None, lang: str = "en") -> str:
    """Minimal HTML stub for a page. Authored on disk by `oku init`
    (for the entry stub), synthesized in-memory by the dev server, and
    written to dist/ by the build.

    Everything the page needs at runtime — fonts, the body skeleton
    (page-chrome + layout + nav + main + toc), and the autoBoot call
    — is owned by the kit's CSS and JS. The stub stays small so
    authors who customise it have little to read or maintain.

    When ``inline_manifest`` is supplied, the dict is embedded as a
    ``window.__okuManifest`` script before the kit loads — so the
    site-tree sidebar populates even when the page is opened via a
    static file server (IDE, file://) that can't reach the dev-time
    manifest synthesis.
    """
    v = _kit_version()
    manifest_block = ""
    if inline_manifest is not None:
        manifest_json = json.dumps(inline_manifest, ensure_ascii=False, separators=(",", ":"))
        manifest_block = f"<script>window.__okuManifest={manifest_json};</script>\n"
    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{html_escape(lang)}">\n<head>\n'
        '<meta charset="UTF-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f"<title>{html_escape(title)}</title>\n"
        f"{manifest_block}"
        f'<script src="_oku/chrome-boot.js?v={v}"></script>\n'
        f'<link rel="stylesheet" href="_oku/chrome.css?v={v}">\n'
        f'<script src="_oku/chrome.js?v={v}" defer></script>\n'
        f'<script src="_oku/renderer.js?v={v}" defer></script>\n'
        "</head>\n<body></body>\n</html>\n"
    )


def _init_time_manifest(root: Path) -> dict:
    """Manifest snapshot for the init-time stub.

    Drops ``generated_at`` (which would otherwise differ on every run
    and trigger a needless re-write) and trims to the fields the
    runtime sidebar actually consumes. The result is what gets
    embedded as window.__okuManifest in docs/index.html.

    ``build`` goes with it, for a second reason on top of the churn: it
    holds a path on the author's machine and this stub is a SOURCE file
    that gets committed. The build metadata belongs in the artifacts,
    which is where `build_standalone` and the dist/site manifest put it.
    """
    manifest = compute_manifest(root)
    manifest.pop("generated_at", None)
    manifest.pop("build", None)
    return manifest


def html_escape(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


_KIT_URL_RE = re.compile(r'((?:src|href)=")(_oku/)', re.I)


def _retarget_kit_urls(html: str, depth: int) -> str:
    """Rewrite ``_oku/`` URLs in a stub for a page nested ``depth``
    levels deep (depth 0 = top-level dist page).

    Pages at e.g. dist/site/examples/storage/iceberg-detail.html need
    `_oku/chrome.js` to resolve to `dist/site/_oku/chrome.js` —
    that's two levels up. This rewriter prefixes the kit URL with the
    right number of `../`.
    """
    if depth <= 0:
        return html
    prefix = "../" * depth
    return _KIT_URL_RE.sub(lambda m: m.group(1) + prefix + m.group(2), html)


_FONT_FACE_RE = re.compile(r"@font-face\s*\{[^}]*vendor/fonts/[^}]*\}\s*", re.S)
_FONT_URL_RE = re.compile(r'url\("vendor/fonts/')
_FONT_FILE_RE = re.compile(r'url\("vendor/fonts/([\w-]+\.woff2)"\)')


def _retarget_font_urls(css: str, vendor_base: str) -> str:
    """Point chrome.css's @font-face rules at a copy the page can reach.

    Two callers, two answers. Served or copied, the stylesheet is a file
    and `vendor/fonts/x.woff2` resolves beside it — nothing to do. Inlined
    into a standalone page, the same string resolves against the PAGE, so
    it names a directory that does not exist and the reader silently gets
    the system font stack.

    A family that was never fetched whole loses its rules instead. A
    shipped @font-face whose file is absent costs a failed request per
    page for a fallback the font-family declarations already provide —
    and the point of vendoring was that a delivered page reaches for
    nothing.
    """
    absent = _absent_font_families()

    def face(m: re.Match) -> str:
        if _font_family_of(_FONT_FILE_RE.search(m.group(0)).group(1)) in absent:
            return ""
        return _FONT_URL_RE.sub(f'url("{vendor_base}fonts/', m.group(0))

    return _FONT_FACE_RE.sub(face, css)


def _is_page(data) -> bool:
    """True for either v1 ({kind:'page'}) or v2 ({k:'page'}) shape."""
    return isinstance(data, dict) and (data.get("k") == "page" or data.get("kind") == "page")


def _page_title(data: dict) -> str:
    return data.get("t") or data.get("title") or ""


def _page_meta(data: dict) -> dict:
    m = data.get("m") if data.get("m") is not None else data.get("meta")
    return m if isinstance(m, dict) else {}


def _page_blocks(data: dict) -> list:
    b = data.get("b") if data.get("b") is not None else data.get("blocks")
    return b if isinstance(b, list) else []


# ---------------------------------------------------------------------------
# v1 → v2 conversion
#
# Pages on disk authored against the v1 schema (kind/title/blocks/section/
# paragraph/heading/list/callout/tldr/info-tip/rich-strings) are converted
# into the compact v2 shape (k/t/m/b with markdown strings inside b[]).
# The kit's renderer.js carries the same logic so unmigrated pages still
# render. `oku migrate` runs this on disk so the source becomes v2 too.
# ---------------------------------------------------------------------------


def _rich_to_md(rich) -> str:
    if rich is None:
        return ""
    if isinstance(rich, str):
        return rich
    if not isinstance(rich, list):
        return ""
    out: list[str] = []
    for seg in rich:
        if isinstance(seg, str):
            out.append(seg)
            continue
        if not isinstance(seg, dict):
            continue
        k = seg.get("kind")
        text = seg.get("text") or ""
        if k == "em":
            out.append(f"*{text}*")
        elif k == "strong":
            out.append(f"**{text}**")
        elif k == "code":
            out.append(f"`{text}`")
        elif k == "link":
            out.append(f"[{text or seg.get('href', '')}]({seg.get('href', '')})")
        elif k == "glossary-term":
            term = seg.get("term") or ""
            out.append(f"[{text or term}](#g/{term})")
        elif k == "ext-ref":
            name = seg.get("name") or ""
            out.append(f"[{text or name}](#x/{name})")
        elif k == "html":
            out.append(text)
    return "".join(out)


def _v1_to_v2_th(h):
    if isinstance(h, dict) and not isinstance(h, list) and "label" in h:
        out = dict(h)
        out["label"] = _rich_to_md(h["label"])
        return out
    return _rich_to_md(h)


def _v1_to_v2_tc(c):
    if isinstance(c, list) and c and all(isinstance(n, (int, float)) for n in c):
        return c  # a line cell
    if isinstance(c, dict) and not isinstance(c, list) and isinstance(c.get("values"), list):
        out = dict(c)
        if "value" in c:
            out["value"] = _rich_to_md(c["value"])
        return out
    return _rich_to_md(c)


def _v1_to_v2_tr(r):
    if isinstance(r, list):
        return [_v1_to_v2_tc(c) for c in r]
    if isinstance(r, dict) and "cells" in r:
        out = dict(r)
        out["cells"] = [_v1_to_v2_tc(c) for c in r["cells"]]
        return out
    return r


def _v1_to_v2_block(blk):
    """Convert one v1 content-block into either a markdown string or a v2 typed block dict."""
    if not isinstance(blk, dict):
        return None
    k = blk.get("kind")
    if k == "paragraph":
        return _rich_to_md(blk.get("content"))
    if k == "heading":
        lvl = max(3, min(6, blk.get("level") or 3))
        out = "#" * lvl + " " + (blk.get("title") or "")
        if blk.get("id"):
            out += " {#" + blk["id"] + "}"
        return out
    if k == "list":
        style = blk.get("style") or "bullet"
        items = blk.get("items") or []
        lines = []
        for i, it in enumerate(items):
            marker = f"{i + 1}." if style == "numbered" else "-"
            lines.append(f"{marker} {_rich_to_md(it)}")
        return "\n".join(lines)
    if k == "callout":
        typ = (blk.get("type") or "note").upper()
        title = blk.get("title") or ""
        body = ""
        if blk.get("content") is not None:
            md = _rich_to_md(blk["content"])
            if md:
                body = "\n" + "\n".join("> " + ln for ln in md.split("\n"))
        return f"> [!{typ}]" + (f" {title}" if title else "") + body
    if k == "tldr":
        body = ""
        if blk.get("summary"):
            body += "\n> " + _rich_to_md(blk["summary"])
        if isinstance(blk.get("bullets"), list) and blk["bullets"]:
            body += "\n>"
            for bl in blk["bullets"]:
                body += "\n> - " + _rich_to_md(bl)
        title = blk.get("title") or ""
        return "> [!TLDR]" + (f" {title}" if title else "") + body
    if k == "info-tip":
        parts: list[str] = []
        content = blk.get("content")
        # A v1 body may be one string rather than a block list. Iterated
        # as a list it is a run of characters, none of them a block.
        if isinstance(content, str):
            content = [{"kind": "paragraph", "content": content}]
        for sub in content or []:
            c = _v1_to_v2_block(sub)
            if isinstance(c, str):
                parts.append(c)
        body = ""
        if parts:
            chunks = "\n\n".join(parts)
            body = "\n" + "\n".join("> " + ln for ln in chunks.split("\n"))
        return "> [!TIP]" + (f" {blk.get('summary')}" if blk.get("summary") else "") + body
    if k == "insight":
        return {"k": "insight", "b": _rich_to_md(blk.get("content"))}
    if k == "code":
        lang = blk.get("language") or ""
        return f"```{lang}\n{blk.get('source') or ''}\n```"
    if k == "diagram":
        out_d = {"k": "diagram", "src": blk.get("source") or ""}
        if blk.get("caption"):
            out_d["caption"] = blk["caption"]
        return out_d
    if k == "image":
        out_img = {"k": "image", "src": blk.get("src") or ""}
        if blk.get("alt"):
            out_img["alt"] = blk["alt"]
        if blk.get("caption"):
            out_img["caption"] = blk["caption"]
        if blk.get("width") is not None:
            out_img["width"] = blk["width"]
        return out_img
    if k == "svg":
        out_svg = {"k": "svg", "src": blk.get("source") or ""}
        if blk.get("caption"):
            out_svg["caption"] = blk["caption"]
        if blk.get("label"):
            out_svg["label"] = blk["label"]
        return out_svg
    if k == "live-snippet":
        out_l = {"k": "live-snippet", "src": blk.get("source") or ""}
        if blk.get("language"):
            out_l["lang"] = blk["language"]
        if blk.get("label"):
            out_l["label"] = blk["label"]
        return out_l
    if k == "annotated-code":
        out_a = {"k": "annotated-code", "src": blk.get("source") or ""}
        if blk.get("language"):
            out_a["lang"] = blk["language"]
        if blk.get("annotations"):
            out_a["annotations"] = blk["annotations"]
        return out_a
    if k == "table":
        out_t: dict = {"k": "table"}
        if blk.get("view"):
            out_t["view"] = blk["view"]
        if blk.get("headers"):
            out_t["headers"] = [_v1_to_v2_th(h) for h in blk["headers"]]
        if blk.get("rows"):
            out_t["rows"] = [_v1_to_v2_tr(r) for r in blk["rows"]]
        if blk.get("groups"):
            out_t["groups"] = [
                {
                    "t": _rich_to_md(g.get("title")) if g.get("title") else "",
                    "rows": [_v1_to_v2_tr(r) for r in (g.get("rows") or [])],
                }
                for g in blk["groups"]
            ]
        return out_t
    if k == "kpi-grid":
        return {"k": "kpi-grid", "tiles": blk.get("tiles") or []}
    if k == "step-flow":
        steps = []
        for s in blk.get("steps") or []:
            o = {"t": s.get("title") or ""}
            if s.get("content") is not None:
                o["b"] = _rich_to_md(s["content"])
            if s.get("meta"):
                o["meta"] = s["meta"]
            if s.get("href"):
                o["href"] = s["href"]
            steps.append(o)
        return {"k": "step-flow", "steps": steps}
    if k == "compare-grid":
        cards = []
        for c in blk.get("cards") or []:
            o = {"t": c.get("title") or ""}
            parts = []
            if c.get("content") is not None:
                parts.append(_rich_to_md(c["content"]))
            if c.get("items"):
                parts.append("\n".join(f"- {_rich_to_md(it)}" for it in c["items"]))
            if c.get("blocks"):
                for sub in c["blocks"]:
                    conv = _v1_to_v2_block(sub)
                    if isinstance(conv, str):
                        parts.append(conv)
            o["b"] = "\n\n".join(p for p in parts if p)
            if c.get("verdict"):
                o["verdict"] = c["verdict"]
            if c.get("accent"):
                o["accent"] = c["accent"]
            if c.get("href"):
                o["href"] = c["href"]
            cards.append(o)
        return {"k": "compare-grid", "cards": cards}
    if k == "chart":
        out_c = dict(blk)
        out_c.pop("kind", None)
        out_c["k"] = "chart"
        return out_c
    if k == "chart-grid":
        out_cg = dict(blk)
        out_cg.pop("kind", None)
        out_cg["k"] = "chart-grid"
        return out_cg
    if k == "example":
        o2: dict = {"k": "example"}
        if blk.get("title"):
            o2["t"] = blk["title"]
        if blk.get("code"):
            cc = blk["code"]
            o2["code"] = {"k": "code", "src": cc.get("source") or ""}
            if cc.get("language"):
                o2["code"]["lang"] = cc["language"]
        if blk.get("output"):
            o2["output"] = _v1_to_v2_block(blk["output"])
        return o2
    return None


def _v1_to_v2(data: dict) -> dict:
    """Convert a v1 page dict to v2 in-memory. Idempotent — v2 input passes through."""
    if not isinstance(data, dict):
        return data
    if data.get("k") == "page":
        return data
    if data.get("kind") != "page":
        return data
    out: dict = {"k": "page"}
    if data.get("title"):
        out["t"] = data["title"]
    meta = dict(data.get("meta") or {})
    if data.get("accent") and "accent" not in meta:
        meta["accent"] = data["accent"]
    # Drop materialised marker noise that came from md_to_page seeding.
    if meta:
        out["m"] = meta
    b: list = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            joined = "\n\n".join(x for x in buf if x.strip())
            if joined:
                b.append(joined)
            buf.clear()

    for top in data.get("blocks") or []:
        if not isinstance(top, dict):
            continue
        if top.get("kind") == "section":
            flush()
            head = "## " + (top.get("title") or "")
            if top.get("id"):
                head += " {#" + top["id"] + "}"
            buf.append(head)
            if top.get("lead"):
                buf.append(_rich_to_md(top["lead"]))
            for sub in top.get("blocks") or []:
                conv = _v1_to_v2_block(sub)
                if isinstance(conv, str):
                    buf.append(conv)
                elif conv is not None:
                    flush()
                    b.append(conv)
        else:
            conv = _v1_to_v2_block(top)
            if isinstance(conv, str):
                buf.append(conv)
            elif conv is not None:
                flush()
                b.append(conv)
    flush()
    out["b"] = b
    return out


def _v1_dropped_blocks(data: dict) -> list[str]:
    """Paths of the v1 blocks `_v1_to_v2` leaves out — a bare string, an
    unknown kind. The renderer's shim leaves out the same ones, so each is
    content in the source that the page does not show, and that a
    migration would delete with the .json."""
    if not isinstance(data, dict) or data.get("k") == "page" or data.get("kind") != "page":
        return []
    dropped: list[str] = []
    for i, top in enumerate(data.get("blocks") or []):
        if isinstance(top, dict) and top.get("kind") == "section":
            for j, sub in enumerate(top.get("blocks") or []):
                if _v1_to_v2_block(sub) is None:
                    dropped.append(f"blocks[{i}].blocks[{j}]")
        elif _v1_to_v2_block(top) is None:
            dropped.append(f"blocks[{i}]")
    return dropped


def find_json_pages(root: Path, *, carry: bool = True):
    """Recursively find *.json files where the root object has kind == 'page'.

    ALSO converts .md files into synthesized page dicts. The returned
    path uses a .json suffix (the in-memory virtual path) so downstream
    code that does `path.with_suffix(".html")` still works.

    Returns list of (path, parsed-data) tuples sorted by path.

    `carry=False` skips carrying each page's `#f/` files, which is most of
    the cost of reading a tree whose pages cite files, for a caller that
    reads only metadata (compute_manifest).
    """
    pages = []
    real_json: set[Path] = set()
    extra = project_skip_dirs(root)
    _prime_git_dates(root)
    # Two passes — JSON first so the MD pass can dedupe against real
    # JSON siblings regardless of os.walk traversal order. Both use the
    # pruned walker so SKIP_DIRS subtrees are never descended into.
    for p in iter_repo_files(root, (".json",), extra_skip=extra):
        if p.name in ("kit.json", "site-manifest.json", "package.json", "tsconfig.json"):
            continue
        try:
            data = _browser_json(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            continue
        if _is_page(data):
            pages.append((p, carry_file_refs(data, p, root) if carry else data))
            real_json.add(p)
    # Also walk .md files — convert each into a synthesized page dict
    # via md_to_page. The "path" returned uses .json so consumers that
    # do path.with_suffix(".html") still derive the right stub URL.
    # Every .md the walker reaches becomes a page — README, CHANGELOG,
    # CLAUDE.md, AGENTS.md and friends included. Authors who don't
    # want a given file in the site tree should put it under a
    # SKIP_DIRS-matching subdirectory.
    seen_stems: set = set()
    for p in iter_repo_files(root, _SOURCE_SUFFIXES, extra_skip=extra):
        synth_path = _synth_json_path(p)
        # Don't shadow a real .json sibling.
        if synth_path in real_json or synth_path in seen_stems:
            continue
        page = _page_from_source_file(p, carry=carry, tree=root)
        if page is None:
            continue
        seen_stems.add(synth_path)
        pages.append((synth_path, page))
    return sorted(pages, key=lambda x: str(x[0]).lower())


_schema_cache = None


def _load_schema():
    """Lazy-load and cache the page schema."""
    global _schema_cache
    if _schema_cache is not None:
        return _schema_cache
    _schema_cache = _read_shipped_schema(KIT_DIR / "schema" / "page.schema.json")
    return _schema_cache


def _read_shipped_schema(schema_path: Path) -> dict:
    """A schema the kit ships, or a stop. Falling back to `{}` made an
    unreadable file an empty schema, which accepts every page, and the
    check then reported a clean tree it had not validated."""
    try:
        return json.loads(schema_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as e:
        raise SystemExit(
            f"✗ cannot read {schema_path}: {e}\n"
            "  The install is broken, so no page can be validated. Reinstall the tool: "
            "`./ctl deploy` in the oku repository."
        ) from e


_kit_schema_cache = None


def _load_kit_schema() -> dict:
    """Lazy-load and cache the schema for a project's `kit.json`.

    Separate from `_load_schema`, which is the PAGE schema. They are two
    files describing two things, and the kit.json one had no reader at
    all until now: it shipped in the wheel, an editor pointed at it by
    the `$schema` key in a kit.json, and nothing in this tool ever
    opened it.
    """
    global _kit_schema_cache
    if _kit_schema_cache is not None:
        return _kit_schema_cache
    _kit_schema_cache = _read_shipped_schema(KIT_DIR / "schema" / "project-kit.schema.json")
    return _kit_schema_cache


def _known_kit_keys() -> list[str]:
    """The kit.json keys the kit reads, from the schema rather than a
    second list that would drift from it — which is the failure the
    schema itself had: it declared eleven keys and refused every other
    one (`additionalProperties: false`), while the tool read five more
    that were named nowhere in it. This repo's own `docs/kit.json` was
    invalid against the URL it carries in its first line."""
    return sorted(_load_kit_schema().get("properties") or {})


_validator_cache = None


def _get_validator():
    """Build (and cache) a jsonschema validator for the page schema.

    `jsonschema.validate(data, schema)` is the convenience entry point — but
    it runs `check_schema(schema)` on every call, which dominates validation
    time when batching many pages (16 pages × ~100ms = 1.6s wasted in
    `cmd_build`'s profile). Build the validator once, reuse for every page.
    """
    global _validator_cache
    if _validator_cache is not None:
        return _validator_cache
    schema = _load_schema()
    if not schema:
        return None
    try:
        validator_cls = _jsonschema.validators.validator_for(schema)
        validator_cls.check_schema(schema)
        _validator_cache = validator_cls(schema)
    except _jsonschema.SchemaError:
        _validator_cache = None
    return _validator_cache


_MAX_ECHO_CHARS = 160


def _focused_schema_message(err, schema: dict) -> str:
    """Name the fix instead of echoing the payload back.

    A malformed block fails `$defs/block`'s `anyOf`, and jsonschema words
    that failure as "<the entire instance> is not valid under any of the
    given schemas". The instance is the author's own JSON, handed back to
    them in place of the one sentence they needed, and it grows with the
    payload: on a 14-node sankey with `edges` written for `links`, the echo
    was 1235 of the 1372 bytes the run printed.

    A block says which shape it means — `k` — so re-validate it against that
    one `$defs` entry. The blanket rejection becomes `'links' is a required
    property` plus `Additional properties are not allowed ('edges' was
    unexpected)`, which is both shorter and the actual answer.
    """
    instance = err.instance
    kind = instance.get("k") if isinstance(instance, dict) else None
    defs = schema.get("$defs") or {}
    sub = defs.get(kind) if isinstance(kind, str) else None

    if sub is not None:
        try:
            validator_cls = _jsonschema.validators.validator_for(schema)
            focused = validator_cls({**sub, "$defs": defs})
            # Deduped and capped: one bad block can fail a dozen ways, and
            # printing all of them buries the page the same way the echo did.
            # Each with the field it is about: "3 is not of type 'array'"
            # alone does not say which of the block's fields holds the 3.
            msgs = list(
                dict.fromkeys(
                    f"{'.'.join(str(x) for x in e.absolute_path)}: {e.message}"
                    if e.absolute_path
                    else e.message
                    for e in focused.iter_errors(instance)
                )
            )
        except _jsonschema.SchemaError:
            msgs = []
        if msgs:
            shown = "; ".join(msgs[:3])
            more = f" (+{len(msgs) - 3} more)" if len(msgs) > 3 else ""
            return f"k={kind}: {shown}{more}"

    if err.validator in ("anyOf", "oneOf"):
        if not isinstance(kind, str):
            return "block matches no known kind — it has no `k` field."
        if kind not in defs:
            return f"k={kind!r} is not a known block kind."
        return f"k={kind}: does not match the schema for that kind."

    text = err.message
    return text if len(text) <= _MAX_ECHO_CHARS else text[:_MAX_ECHO_CHARS].rstrip() + "…"


def validate_pages(pages) -> list:
    """Validate each parsed page against the schema. Returns a list of
    (path, error_message) tuples. Empty list = clean.

    Soft-fails: if jsonschema isn't installed, returns [] without error.
    Hint printed once at module import time.
    """
    if not _HAS_JSONSCHEMA:
        return []
    validator = _get_validator()
    if validator is None:
        return []
    schema = _load_schema() or {}
    errors: list[tuple[Path, str]] = []
    for p, data in pages:
        # v1 pages still on disk validate against the v2 schema by
        # converting in-memory first. Migration to disk via `oku migrate`
        # is optional — this keeps `oku check` accurate for either shape.
        v2 = _v1_to_v2(data) if isinstance(data, dict) and data.get("k") != "page" else data
        for where in _v1_dropped_blocks(data):
            errors.append((p, f"{where}: a v1 block the kit cannot convert — it does not render"))
        # Every failing block, not the first. Stopping at one was called
        # "keeping the report focused"; in practice it meant a page with
        # three malformed blocks reported one, and an author who fixed
        # it and re-ran got the next — three rounds to learn what one
        # run could have said. One real page had a table, a KPI grid and
        # a step flow all wrong, and only the table was ever named.
        #
        # One error PER BLOCK, though: a block that fails `anyOf` emits a
        # sub-error for every branch it didn't match, and printing forty
        # of those for one bad table buries the page.
        seen_paths: set[str] = set()
        for err in validator.iter_errors(v2):
            field = ".".join(str(x) for x in err.absolute_path) or "(root)"
            block_path = ".".join(str(x) for x in list(err.absolute_path)[:2]) or "(root)"
            if block_path in seen_paths:
                continue
            seen_paths.add(block_path)
            errors.append((p, f"{field}: {_focused_schema_message(err, schema)}"))
    return errors


# ---------- oku check (doctree linter) ----------
#
# A single pass over every page-JSON the project owns, surfacing problems
# at three severities:
#
#   error    — broken in a way the renderer can't paper over (unknown
#              kind, missing required field, duplicate anchor, unresolved
#              glossary term, deprecated primitive). Exits non-zero.
#   warning  — works at runtime but indicates rot: missing language on a
#              code block, page with no meta.summary, forbidden process
#              language ("round-N", "v2 review") leaking into prose.
#              Exits zero unless --strict.
#   info     — opinion / quality nudges (no title on a chart, etc.).
#
# Output is human-readable by default; --json emits a machine-parseable
# stream for the oku skill's auto-verify step.
#
# The function is also the right entry point for tests: it returns the
# list of issues so unit tests can assert against shapes rather than
# parsing stdout.

# Deprecated block kinds the renderer no longer wires up. Listed here so
# that any old content still using these surfaces a clear migration
# pointer (instead of a generic "unknown block kind" warning).
_DEPRECATED_KINDS = {
    "bar-chart": "chart with type:bar (top-level rows[] preserved)",
    "scope-grid": "compare-grid with verdict in/out and items[] on each card",
}

# Block kinds the kit knows how to render. Cross-checked against the
# renderer's switch in kit/renderer.js — keep this list in sync when a
# kind is added or removed.
_KNOWN_BLOCK_KINDS = {
    "references",
    "section",
    "paragraph",
    "heading",
    "callout",
    "insight",
    "info-tip",
    "list",
    "code",
    "annotated-code",
    "table",
    "tldr",
    "kpi-grid",
    # `oku-chart-grid` is a documented fence tag, renderer.js lists it in
    # FENCE_KINDS and draws it in _renderChartGrid, and the schema has a
    # `$defs/chart-grid`. Only this set had missed it, so `oku check`
    # answered a correctly-authored small-multiples fence with
    # `unknown-kind` — the linter rejecting a page the renderer draws.
    "chart-grid",
    "step-flow",
    "timeline",
    "compare-grid",
    "chart",
    "diagram",
    "image",
    "svg",
    "live-snippet",
    "example",
    "copy",
    "math",
}

_KNOWN_INLINE_KINDS = {"glossary-term", "ext-ref", "code", "em", "strong", "link", "html"}

# Phrases that signal process / round breadcrumbs in prose — the kit
# documents current behaviour, never how it got there. Matched
# case-insensitively, word-boundary-anchored where it matters.
_FORBIDDEN_PROSE_PATTERNS = [
    re.compile(r"\bround[- ]\d+\b", re.IGNORECASE),
    re.compile(r"\bv\d+ review\b", re.IGNORECASE),
    re.compile(r"\bfixed in round\b", re.IGNORECASE),
    re.compile(r"\bsince round\b", re.IGNORECASE),
    re.compile(r"\b(?:from |in )earlier rounds?\b", re.IGNORECASE),
]


def _placeholder_message(hit: str) -> str:
    """Also two emitters. "Word-search for placeholders before
    delivering" was a step in the skill's manual checklist, which is the
    wrong place for anything a regex can do — a checklist step is
    skipped silently and a check is not.
    """
    return (
        f"Prose still carries the placeholder {hit!r}. Replace it or delete the sentence before delivering."
    )


def _process_breadcrumb_message(hit: str) -> str:
    """One message, two emitters — a b[] string and prose nested inside
    a typed payload both raise this, and the two copies had already
    drifted apart in punctuation.

    It names the escape because the author reading it is usually right:
    a report that corrects an earlier round has to be able to cite that
    round, and without a named way out the only way past `--strict` is
    to rewrite every citation into a date, which loses the reference.
    """
    return (
        f"Prose contains process/history reference {hit!r}; the kit documents "
        "current behaviour only. A page whose SUBJECT is a history — a report "
        "citing an earlier round, an audit, a changelog — declares "
        "`documents_history: true` in its front-matter and is exempt."
    )


def _load_registry(kit_dir: Path, kind: str) -> dict:
    """Load all glossary or extrefs JSON files under kit/{kind}/ and
    return a {term_key: {domain, langs}} index. Term keys are stored
    lowercase for case-insensitive matching."""
    out: dict = {}
    base = kit_dir / kind
    if not base.is_dir():
        return out
    for f in base.glob("*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            continue
        domain = data.get("domain") or f.stem
        for term, langs in (data.get("entries") or {}).items():
            key = term.lower()
            entry = out.setdefault(key, {"domain": domain, "term": term, "langs": set()})
            if isinstance(langs, dict):
                for lang in langs:
                    entry["langs"].add(lang)
    return out


def _active_registry(
    full: dict, kind: str, kit_json: Path | None, only: str | None = None
) -> tuple[dict, list[str] | None]:
    """The slice of a registry the RUNTIME would search for a page under
    `kit_json`, with the project's own additions merged in — as
    `(index, active_domains)`, `active_domains` being None when nothing
    is active.

    `only` is the element form's `in="…"`: the lookup visits that one
    domain and ignores `kit.domains`. What it finds there is the central
    file IF the domain is active (an inactive one was never fetched or
    bundled) plus the project's local entries for it, which the loader
    merges in whatever `domains` says. `(index, [only])` when either
    half exists, `({}, None)` when the domain is reachable by neither —
    the caller words that one differently, because "not found" is not
    what happened.

    `resolveGlossary` in chrome.js walks `kit.domains` and nothing else,
    and `kit.domains` is whatever kit.json declared — an empty list when
    it declared nothing. The check used to resolve against every file
    under kit/glossary/ and never opened kit.json, so it was wrong in
    both directions at once: a term the docs say to add locally
    (`"glossary": {"web": {"OurInternalTerm": …}}` in kit.json) was
    reported unresolved and failed `--strict`, while a term from a
    domain the project never activated passed and rendered as
    `Unknown term` on hover.

    A local entry in a domain the project does not activate is filtered
    out here for the same reason: the merge in chrome.js puts it into
    `kit.glossary[d]`, and the lookup never visits `d`.
    """
    data: dict = {}
    if kit_json is not None:
        try:
            loaded = json.loads(kit_json.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            data = {}
    domains = data.get("domains")
    if not isinstance(domains, list):
        domains = []
    local = data.get(kind)
    local = local if isinstance(local, dict) else {}
    if only is not None:
        if only not in domains and not isinstance(local.get(only), dict):
            return {}, None
        reach = [only] if only in domains else []
        visit = [only]
    else:
        if not domains:
            return {}, None
        reach = domains
        visit = domains
    active = {key: entry for key, entry in full.items() if entry["domain"] in reach}
    for domain, entries in local.items():
        if domain not in visit or not isinstance(entries, dict):
            continue
        for term, langs in entries.items():
            entry = active.setdefault(term.lower(), {"domain": domain, "term": term, "langs": set()})
            if isinstance(langs, dict):
                entry["langs"].update(langs)
    return active, [str(d) for d in visit]


def _why_unresolved(
    kind: str, name: str, full: dict, active_domains: list[str] | None, only: str | None = None
) -> str:
    """One sentence saying what the reader will see and what to change,
    for the three ways a registry reference misses: no registry is
    active at all, the entry exists in a domain the project does not
    activate, or it is nowhere.

    The middle one is the message worth having. `#g/ACID` in a project
    whose kit.json activates `web` is not a typo, and "not found"
    followed by "did you mean: acid?" sends the author to rename a
    reference that is spelled right.
    """
    noun = "Glossary term" if kind == "glossary" else "External reference"
    elsewhere = full.get(name.lower())
    if only is not None:
        if active_domains is None:
            return (
                f"{noun} '{name}': `in=\"{only}\"` restricts the lookup to a domain this project "
                f"neither activates nor adds entries to, so nothing can resolve there. Add `{only}` "
                "to `domains` in kit.json, or drop the qualifier."
            )
        where = (
            f" It is in the `{elsewhere['domain']}` registry."
            if elsewhere and elsewhere["domain"] != only
            else ""
        )
        return (
            f"{noun} '{name}' is not in the `{only}` registry, which `in=\"{only}\"` restricts the "
            f"lookup to.{where}"
        )
    if active_domains is None:
        where = f" It is in the `{elsewhere['domain']}` registry." if elsewhere else ""
        return (
            f"{noun} '{name}' cannot resolve: no kit.json declares `domains`, so no registry is "
            f"active and the reader sees an unknown-entry card on hover.{where} Declare `domains` in "
            "kit.json."
        )
    if elsewhere:
        return (
            f"{noun} '{name}' is in the `{elsewhere['domain']}` registry, which this project does "
            f"not activate (active: {', '.join(active_domains)}). Add it to `domains` in kit.json."
        )
    return f"{noun} '{name}' not found in any active registry (domains: {', '.join(active_domains)})."


_MD_HEADING_LINE_RE = re.compile(r"^(#{1,6})\s+(.*?)(?:\s*\{#([\w-]+)\})?\s*$")
# Elements the renderer already emits for every page. Written into an island
# they draw a second copy beside the kit's, which follows neither the theme
# nor the reader's settings: the briefing said "keep the chrome out of it" in
# prose, and nothing failed when a page ignored it.
_MD_HAND_CHROME_RE = re.compile(r"<(page-chrome|page-nav|page-toc|main|html|head|body)(?=[\s>/])", re.I)
# Media that starts on its own takes the reader's pace away from them.
# Over the whole island, since a tag may run across lines, and past quoted
# values, since `title="no autoplay"` starts nothing.
_MD_AUTOPLAY_RE = re.compile(r"""<(video|audio)\b(?:"[^"]*"|'[^']*'|[^>"'])*?\sautoplay(?=[\s=/>])""", re.I)
# Registry ids are human-readable keys, spaces included ("Iceberg paper",
# "Time travel") — a \w-only id silently skipped most real references,
# so unresolved ones were never reported.
_MD_GLOSS_REF_RE = re.compile(r"\]\(#g/([^)\n]+?)\)")
_MD_EXTREF_REF_RE = re.compile(r"\]\(#x/([^)\n]+?)\)")
# The element form, which is how a QUALIFIED reference is written — the
# link form carries the id alone, so `in="…"` (one domain) and
# `lang="…"` go on the element inside an HTML island, exactly as
# docs/glossary.md shows. The check read the link form and nothing
# else, so an island naming a term that exists nowhere, or restricting
# the lookup to a domain the project never activated, passed clean and
# rendered as an unknown-entry card.
_MD_ELEMENT_REF_RE = re.compile(r"<(glossary-term|ext-ref)\b([^>]*)>", re.I)
_HTML_ATTR_RE = re.compile(r"""([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
# Every inline-link destination, with the optional title dropped. Images
# share the syntax and are collected too: a src that resolves nowhere is
# the same defect wearing a different tag.
# A same-page link with no words: `[](#id)`. The fragment may be
# percent-encoded, as any href may.
_MD_XREF_RE = re.compile(r"(?<!!)\[\]\(#(?![gxf]/)([^)\s]+)\)")
_NUMBERED_KINDS = {"diagram", "image", "svg", "chart", "chart-grid", "table", "math"}
_MD_LINK_TARGET_RE = re.compile(r"\]\(\s*<?([^)\s<>]+?)>?(?:\s+[\"'(][^\n]*?)?\s*\)")
# A destination the kit does not own: another origin, a registry
# reference (checked separately), or a data URI.
_FOREIGN_HREF_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#g/|#x/|#f/)", re.I)
# The three primitives an author writes as a link rather than a fence.
# They were reachable from the skill briefing and from docs/reference.md,
# and from nothing that ships in the wheel — `oku spec` listed 17 block
# kinds and 53 chart types and did not know these existed. A primitive
# nobody can discover is the failure that command exists to fix, so the
# names live here, `oku spec` prints them from this table, and
# test_authority_agreement holds it against the prefixes renderer.js
# actually dispatches on.
_INLINE_KINDS = {"filepath": "#f/", "glossary-term": "#g/", "ext-ref": "#x/"}
_MD_SETEXT_EQ_RE = re.compile(r"^=+\s*$")
_MD_HR_RE = re.compile(r"^-{3,}\s*$")
# A list item's marker: indent, the marker, then the gap to its content.
_MD_LIST_ITEM_RE = re.compile(r"^( *)([-*+]|\d{1,9}[.)])( +|$)")
_MD_THEMATIC_RE = re.compile(r"^ {0,3}(?:[-*_] *){3,}$")
# A line that opens a block of its own rather than continuing a paragraph.
_MD_INTERRUPT_RE = re.compile(r"^(?:[-*+](?: |$)|\d{1,9}[.)](?: |$)|#{1,6}(?: |$)|```|~~~|(?:[-*_] *){3,}$)")
_MD_HTML_ISLAND_RE = re.compile(r"^</?([a-zA-Z][\w-]*)(?:[\s/>]|$)")
# Inline-level tags never open an island — mirrors INLINE_HTML_TAGS in
# renderer.js: a paragraph that starts with one of these stays prose,
# and parseInline renders it there. The two halves are one list because
# a tag in only one of them ships as visible angle brackets.
_INLINE_HTML_TAGS = {
    "a",
    "abbr",
    "b",
    "br",
    "cite",
    "code",
    "del",
    "em",
    "i",
    "ins",
    "kbd",
    "mark",
    "q",
    "s",
    "samp",
    "small",
    "span",
    "strong",
    "sub",
    "sup",
    "u",
    "var",
}
# A code span, bounded by the paragraph it sits in. The opening run is
# 1..10 backticks and the body takes anything that does not start that
# same run and does not cross a BLANK line — which is CommonMark's own
# rule, and the renderer's: `joinParagraph` glues a paragraph's lines
# before inline parsing, so a span may wrap across one newline and can
# never reach past the paragraph.
#
# It was defined twice — here, and `(`+)(?:.|\n)*?\1` two thousand lines
# below, which won at call time for BOTH. That one pairs any backtick run
# with the next equal run across ANY distance, so one stray backtick in
# prose swallowed everything up to the next code span on the page. The
# swallowed region is invisible to `collect_page_assets`, so an image in
# it was never copied into `dist/site` and never inlined into the
# standalone page — the reader got a broken image and the build said
# nothing — and invisible to the link scan that would have reported the
# same region's broken links.
#
# The 1..10 bound is what keeps it linear: the unbounded `(`+)` form
# backtracks over every run length at every position, and 8000
# consecutive backticks took 11.6 s to scan (the old cross-line form took
# 17 s at 4000). Bounded, the same input is under a millisecond. A span
# opened with more than ten backticks is not recognised, and that
# direction is the safe one — an unrecognised span means a link inside it
# is CHECKED rather than a real reference being dropped.
_INLINE_CODE_RE = re.compile(r"(`{1,10})(?:(?!\1)(?:[^\n]|\n(?![ \t]*\n)))*\1")


def _mask_code_spans(text: str) -> str:
    """Blank inline code spans, keeping every line break and every
    column.

    The other way to ignore a code span is to delete it, which is what
    the reference collectors do — they report no position. A rule that
    reports `file:line` cannot: dropping the span moves everything after
    it, so the locator names a line the author has to count to find.
    """
    return _INLINE_CODE_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def _md_island_tag(line: str) -> str | None:
    """Tag name when the line opens a block-level HTML island, else None."""
    m = _MD_HTML_ISLAND_RE.match(line)
    if not m:
        return None
    tag = m.group(1).lower()
    return None if tag in _INLINE_HTML_TAGS else tag


# Elements that never take a closing tag. Mirrors VOID_HTML_TAGS in
# renderer.js — an island holding one of these leaves nothing open.
_VOID_HTML_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
# Elements whose body is text, not markup — an island opened by one runs
# to its closing tag whatever blank lines are inside it.
_RAW_TEXT_TAGS = {"script", "style", "pre", "textarea"}
_HTML_TAG_RE = re.compile(r"<(/?)([a-zA-Z][\w-]*)([^>]*)>")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_HTML_RAW_TEXT_RE = re.compile(r"<(script|style|textarea)\b[^>]*>.*?</\1\s*>", re.I | re.S)
# Spliced from the set above rather than spelled again — a tag on one
# list and not the other is a <pre> whose body is read as prose.
_RAW_TEXT_OPEN_RE = re.compile(r"<(?:" + "|".join(sorted(_RAW_TEXT_TAGS)) + r")\b", re.I)
_RAW_TEXT_CLOSE_RE = re.compile(r"</(?:" + "|".join(sorted(_RAW_TEXT_TAGS)) + r")\s*>", re.I)
# A raw-text element that starts its line, body and all. Anchored to the line
# start so a tag merely named in a sentence opens nothing.
_RAW_TEXT_ELEMENT_RE = re.compile(
    r"^[ \t]*<(" + "|".join(sorted(_RAW_TEXT_TAGS)) + r")\b[^>]*>.*?</\1\s*>", re.I | re.S | re.M
)


def _island_balance(src: str, stack: list[tuple[str, int]], lineno: int = 0) -> None:
    """Apply one island line's tags to a stack of still-open elements.

    Mirrors ``islandPieces`` in renderer.js. A blank line ends an HTML
    *block*, never the element — so what an island leaves open takes the
    blocks that follow, and this is the same walk the renderer does to
    decide where they go. The stack is mutated in place; each entry is
    the tag and the line that opened it.
    """
    scan = _HTML_RAW_TEXT_RE.sub(lambda m: " " * len(m.group(0)), _HTML_COMMENT_RE.sub("", src))
    for m in _HTML_TAG_RE.finditer(scan):
        tag = m.group(2).lower()
        if tag in _VOID_HTML_TAGS:
            continue
        if m.group(1):
            opened = [i for i, (t, _) in enumerate(stack) if t == tag]
            if opened:
                del stack[opened[-1] :]
            elif stack:
                stack.pop()
        elif not m.group(3).rstrip().endswith("/"):
            stack.append((tag, lineno))


_PROSE_SKIP_KEYS = {"src", "source", "code", "k", "language", "lang"}


def _iter_block_strings(obj):
    """Yield every string nested anywhere inside a typed block payload."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, list):
        for x in obj:
            yield from _iter_block_strings(x)
    elif isinstance(obj, dict):
        for key, v in obj.items():
            # A chart's `source` is a sentence with links in it.
            if key in _PROSE_SKIP_KEYS and not (key == "source" and str(obj.get("k")).startswith("chart")):
                continue
            yield from _iter_block_strings(v)


def _iter_block_hrefs(obj):
    """Yield every `href` value nested anywhere inside a typed block.

    A compare-card, a step card and a table row can each carry one, and
    `compare-grid`'s preview mechanism depends on the href resolving to
    an in-page anchor — so an href that lands nowhere costs a figure,
    not just a click.
    """
    if isinstance(obj, list):
        for x in obj:
            yield from _iter_block_hrefs(x)
    elif isinstance(obj, dict):
        for key, v in obj.items():
            if key == "href" and isinstance(v, str):
                yield v
            else:
                yield from _iter_block_hrefs(v)


def _split_md_fences(text: str) -> tuple[list[tuple[int, str]], list[tuple[int, str, str, bool]]]:
    """Split a markdown string into prose lines and fence records.

    Returns (prose_lines, fences) where prose_lines is [(lineno, line)]
    OUTSIDE fenced code, and fences is [(lineno, lang, body, closed)]
    for every fenced block. Line numbers are 1-based within the string.

    `closed` is False for a fence that never met its closing run. That is
    legal CommonMark — the block simply runs to the end of the document —
    and it is almost always a stray ``` in prose, which swallows every
    heading, paragraph and figure after it into one code block. The
    record used to be emitted without saying which kind it was, so the
    swallowing was invisible to every reader of this function.
    """
    lines = text.split("\n")
    prose: list[tuple[int, str]] = []
    fences: list[tuple[int, str, str]] = []
    close_re: re.Pattern | None = None
    fence_start = 0
    fence_lang = ""
    fence_body: list[str] = []
    for i, line in enumerate(lines, start=1):
        if close_re is not None:
            if close_re.match(line):
                fences.append((fence_start, fence_lang, "\n".join(fence_body), True))
                close_re = None
                fence_body = []
            else:
                fence_body.append(line)
            continue
        m = _FENCE_OPEN_RE.match(line)
        if m:
            close_re = _fence_close_re(m.group(1))
            fence_start = i
            fence_lang = (m.group(2) or "").lower()
            continue
        prose.append((i, line))
    if close_re is not None:
        fences.append((fence_start, fence_lang, "\n".join(fence_body), False))
    return prose, fences


def _md_math_fence_ids(text: str) -> list[tuple[int, str]]:
    """`(line, id)` for every ```math {#id} fence left in a markdown
    string — a JSON page's string or an `example` block's output, which
    the renderer lifts and numbers in the browser. A fence inside another
    fence is a sample and lifts nothing, which `_split_md_fences` decides."""
    lines = text.split("\n")
    out: list[tuple[int, str]] = []
    for lineno, lang, _body, _closed in _split_md_fences(text)[1]:
        if lang != "math":
            continue
        m = _FENCE_OPEN_RE.match(lines[lineno - 1])
        found = _FENCE_INFO_ID_RE.search(m.group(3) or "") if m else None
        if found:
            out.append((lineno, found.group(1)))
    return out


# An image with its line to itself, or that inside a link. Mirrors
# `IMAGE_LINE_RE` in renderer.js.
_MD_IMAGE_LINE_RE = re.compile(
    r"^ {0,3}(?:{image}|\[{image}\]{to})\s*$".replace(
        "{image}", r"!\[(?:\\.|\[[^\[\]]*\]|[^\[\]\\])*\]{to}"
    ).replace("{to}", r"\((?:[^()]|\([^()]*\))*\)")
)


def _md_image_caption_ids(text: str) -> list[tuple[int, str]]:
    """`(line, id)` for every `*Caption* {#id}` under an image. The
    renderer makes the pair a numbered figure and puts the id on it
    (`imageFigure` in renderer.js), so it is an anchor of the page."""
    lines = _md_fence_mask(text).split("\n")
    out: list[tuple[int, str]] = []
    # A group of images takes its caption under its last line.
    group_ends = {start + len(items) - 1 for start, items in _md_image_runs(lines)}
    for i, line in enumerate(lines):
        if not _MD_IMAGE_LINE_RE.match(line) or (i and lines[i - 1].strip() and i not in group_ends):
            continue
        k = i + 1
        while k < len(lines) and not lines[k].strip():
            k += 1
        cap = _MD_FENCE_CAPTION_RE.match(lines[k]) if k < len(lines) else None
        if cap and cap.group(2) and (k + 1 >= len(lines) or not lines[k + 1].strip()):
            out.append((k + 1, cap.group(2)))
    return out


def _md_image_runs(lines: list[str]) -> list[tuple[int, list[tuple[str, str]]]]:
    """`(index of the first line, [(alt, src), …])` for every group of images
    on consecutive lines. Mirrors `imageRun` in renderer.js: an image inside
    a link, a hard break at a line's end, or words around the group leave
    it a paragraph."""

    def image(line: str) -> bool:
        return line.lstrip().startswith("!") and bool(_MD_IMAGE_LINE_RE.match(line))

    out: list[tuple[int, list[tuple[str, str]]]] = []
    i = 0
    while i < len(lines):
        if not image(lines[i]):
            i += 1
            continue
        j = i
        while j < len(lines) and image(lines[j]):
            j += 1
        opens = i == 0 or not lines[i - 1].strip() or bool(_MD_BLOCK_START_RE.match(lines[i - 1]))
        after = lines[j] if j < len(lines) else ""
        ends = not after.strip() or bool(_MD_BLOCK_START_RE.match(after) or _MD_FENCE_CAPTION_RE.match(after))
        if j - i >= 2 and opens and ends and not any(re.search(r"\s{2,}$", ln) for ln in lines[i : j - 1]):
            out.append((i, [_md_image_parts(ln) for ln in lines[i:j]]))
        i = j
    return out


# A line that opens or ends a block of its own, so an image beside it is
# not in its paragraph.
_MD_BLOCK_START_RE = re.compile(r"#{1,6}\s|>|```|~~~|<|:\s|\s*(?:[-*]|\d+[.)])\s")


def _md_image_parts(line: str) -> tuple[str, str]:
    """The alt text and the address of a line that is one image."""
    text = line.strip()
    src = _MD_IMAGE_RE.match(text)
    return text[2 : text.rfind("](")], src.group(1) if src else ""


_IMAGE_PAIR_WORDS = (
    ("before", "after"),
    ("önce", "sonra"),
    ("öncesi", "sonrası"),
    ("old", "new"),
    ("eski", "yeni"),
)


def _image_label(alt: str) -> tuple[str, bool] | None:
    """The label an image's alt text opens with, and whether it is marked by
    a double bar. Mirrors `imageLabel` in renderer.js."""
    m = re.match(r"\s*([^|]*[^|\s])\s*(\|\|?)(?!\|)", alt)
    if not m:
        return None
    word = unicodedata.normalize("NFC", m.group(1)).lower().replace("\u0307", "")
    own = m.group(2) == "||"
    return (word, own) if own or any(word in pair for pair in _IMAGE_PAIR_WORDS) else None


def _is_image_pair(a: tuple[str, bool] | None, b: tuple[str, bool] | None) -> bool:
    if a is None or b is None:
        return False
    return (a[1] and b[1]) or (a[0] != b[0] and any(a[0] in p and b[0] in p for p in _IMAGE_PAIR_WORDS))


def _image_size(path: Path) -> tuple[float, float] | None:
    """The drawn width and height of a PNG, GIF, JPEG or SVG, read from its
    head; None for anything else. A JPEG's rotation tag is not read."""
    try:
        with path.open("rb") as fh:
            head = fh.read(256 * 1024)
    except OSError:
        return None
    if head.startswith(b"\x89PNG") and len(head) >= 24:
        return float(int.from_bytes(head[16:20], "big")), float(int.from_bytes(head[20:24], "big"))
    if head.startswith(b"GIF8") and len(head) >= 10:
        return float(int.from_bytes(head[6:8], "little")), float(int.from_bytes(head[8:10], "little"))
    if head.startswith(b"\xff\xd8"):
        at = 2
        while at + 9 < len(head) and head[at] == 0xFF:
            if head[at + 1] in range(0xC0, 0xD0) and head[at + 1] not in (0xC4, 0xC8, 0xCC):
                high, wide = head[at + 5 : at + 7], head[at + 7 : at + 9]
                return float(int.from_bytes(wide, "big")), float(int.from_bytes(high, "big"))
            at += 2 + int.from_bytes(head[at + 2 : at + 4], "big")
        return None
    svg = re.search(r"<svg\b[^>]*>", head.decode("utf-8", "replace"))
    if svg:
        sides = [
            re.search(rf"\s{name}\s*=\s*[\"']([\d.]+)(?:px)?[\"']", svg.group(0))
            for name in ("width", "height")
        ]
        if all(sides):
            return float(sides[0].group(1)), float(sides[1].group(1))  # type: ignore[union-attr] - both matched
        box = re.search(r"\bviewBox\s*=\s*[\"']\s*\S+[\s,]+\S+[\s,]+([\d.]+)[\s,]+([\d.]+)", svg.group(0))
        if box:
            return float(box.group(1)), float(box.group(2))
    return None


def _marks_problem(spec: str, count: int) -> str:
    """What is wrong with a line spec for a block of `count` lines, or ""."""
    for part in spec.split(","):
        m = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+)\s*)?", part)
        if not m:
            return f"`{part.strip()}` is not a line or a range of lines"
        first, last = int(m.group(1)), int(m.group(2) or m.group(1))
        if first < 1:
            return "lines count from 1"
        if last < first:
            return f"the range `{part.strip()}` ends before it starts"
        if last > count:
            return f"line {last} is past the end, the block has {count}"
    return ""


def _diff_kinds(text: str) -> str:
    """One character per line of a diff: `+`, `-`, a space, or `@` for a
    hunk or file header. Mirrors `okuDiffRows` in chrome.js."""
    lines = re.sub(r"\n$", "", text).split("\n")
    out, hunk = "", False
    for i, line in enumerate(lines):
        after = [*lines[i + 1 : i + 3], "", ""]
        before = lines[i - 1] if i else ""
        if re.match(r"@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@", line):
            hunk = True
            out += "@"
        elif hunk and line.startswith("diff "):
            hunk = False
            out += "@"
        elif line.startswith("\\") or (
            not hunk
            and (
                re.match(r"diff |index |new file|deleted file|similarity |rename ", line)
                or (line.startswith("--- ") and after[0].startswith("+++ ") and after[1].startswith("@@ "))
                or (line.startswith("+++ ") and before.startswith("--- ") and after[0].startswith("@@ "))
            )
        ):
            out += "@"
        else:
            out += line[:1] if line[:1] in ("-", "+") else " "
    return out


def _code_issues(src: str, *, lang: str, marks: str, diff: bool) -> list[str]:
    """What is wrong with what a code block says about its own lines."""
    out = []
    if marks and (problem := _marks_problem(marks, len(re.sub(r"\n$", "", src).split("\n")))):
        out.append(f"The marked lines `{marks}` do not fit the code: {problem}.")
    if diff and not set(_diff_kinds(src)) & {"+", "-"}:
        out.append(
            f"This is a diff{f' of {lang}' if lang else ''} and no line in it opens with `+` or `-`, so "
            "nothing is marked as changed."
        )
    return out


def _code_fence_issues(text: str) -> list[tuple[str, str, str, str]]:
    """A code fence whose info string names lines that are not there, a
    change with nothing changed, or a key one letter off."""
    lines = text.split("\n")
    out: list[tuple[str, str, str, str]] = []
    for lineno, lang, body, _closed in _split_md_fences(text)[1]:
        if lang in ("mermaid", "math") or lang.startswith("oku-"):
            continue
        said = fence_info(lines[lineno - 1])
        named = bool(said["lang"] or said["title"])
        found = _code_issues(body, lang=said["lang"], marks=said["marks"], diff=lang == "diff" and named)
        if said["lang"] and lang != "diff":
            found.append(
                f"`lang={said['lang']}` belongs on a ```diff fence, where it names the language the change is "
                f"in. Here the language is already `{lang or said['lang']}`."
            )
        rest = _FENCE_ATTR_RE.sub(" ", (_FENCE_OPEN_RE.match(lines[lineno - 1]) or [""] * 4)[3] or "")
        for key in re.findall(r"(?:^|\s)([A-Za-z_-]+)=", rest):
            if near := difflib.get_close_matches(key.lower(), ("title", "lang"), n=1, cutoff=0.6):
                found.append(f"`{key}=` is not a key a code fence reads. Did you mean `{near[0]}=`?")
        out.extend(("warning", "code-info", f"line {lineno}", message) for message in found)
    return out


def _annotated_code_issues(blk: dict) -> list[str]:
    """What a code block written as a payload says about lines it lacks."""
    src = blk.get("src") if isinstance(blk.get("src"), str) else ""
    out = _code_issues(
        src, lang=str(blk.get("lang") or ""), marks=str(blk.get("marks") or ""), diff=blk.get("diff") is True
    )
    count = len(src.rstrip("\n").split("\n"))
    for note in _items(blk.get("annotations")):
        if not isinstance(note, dict):
            continue
        name = f"Annotation {note.get('id')}"
        lines, match = note.get("lines"), note.get("match")
        if isinstance(lines, str) and (problem := _marks_problem(lines, count)):
            out.append(f"{name} points at `{lines}`: {problem}.")
        needles = [match] if isinstance(match, str) else match if isinstance(match, list) else []
        out.extend(f"{name} points at `{n}`, which is not in the code." for n in needles if str(n) not in src)
        if blk.get("notes") == "under" and not lines and not needles and f"({note.get('id')})" not in src:
            out.append(
                f"{name} stands under no line: give it `lines`, a `match`, or a `({note.get('id')})` in the code."
            )
    return out


def _image_pair_issues(text: str, folder: Path) -> list[tuple[str, str, str, str]]:
    """Labelled images that will not open as the before/after pair they are
    written as, and a pair whose shapes differ."""
    lines = _md_fence_mask(text).split("\n")
    runs = _md_image_runs(lines)
    out: list[tuple[str, str, str, str]] = []
    grouped = {start + n for start, items in runs for n in range(len(items))}
    for start, items in runs:
        labels = [_image_label(alt) for alt, _src in items]
        where = f"line {start + 1}"
        if len(items) == 2 and _is_image_pair(labels[0], labels[1]):
            sizes = [_image_size(folder / unquote(_asset_file_part(src))) for _alt, src in items]
            if sizes[0] and sizes[1] and all(min(s) > 0 for s in sizes if s):
                shapes = [w / h for w, h in (sizes[0], sizes[1])]
                if abs(shapes[0] / shapes[1] - 1) > 0.02:
                    out.append(
                        (
                            "warning",
                            "image-pair-shape",
                            where,
                            f"The two pictures of this pair have different shapes ({sizes[0][0]:g}x{sizes[0][1]:g} "
                            f"and {sizes[1][0]:g}x{sizes[1][1]:g}), so nothing in them lines up under the line the "
                            "reader drags. Crop both to one shape.",
                        )
                    )
        elif any(label is not None for label in labels):
            why = (
                f"{len(items)} images stand together, and a pair is two"
                if len(items) != 2
                else "only one of them has a label the kit reads, or the two labels are not a pair"
            )
            out.append(
                (
                    "warning",
                    "image-pair",
                    where,
                    f"These labelled images are drawn side by side, not as before/after: {why}. The words are "
                    "`Before |` / `After |` and `Önce |` / `Sonra |`; mark any other label with two bars on both "
                    "images, `2019 || The square`.",
                )
            )
    alone = [
        (i, label)
        for i, line in enumerate(lines)
        if i not in grouped and line.lstrip().startswith("!") and _MD_IMAGE_LINE_RE.match(line)
        for label in [_image_label(_md_image_parts(line)[0])]
    ]
    for (i, a), (j, b) in itertools.pairwise(alone):
        if _is_image_pair(a, b) and not any(ln.strip() for ln in lines[i + 1 : j]):
            out.append(
                (
                    "warning",
                    "image-pair",
                    f"line {i + 1}",
                    "A blank line parts this before/after pair, so the two pictures are drawn one under the "
                    "other. Write them on consecutive lines.",
                )
            )
    return out


def _math_string_issues(
    text: str, fences: list[tuple[int, str, str, bool]]
) -> list[tuple[str, str, str, str]]:
    """What KaTeX will refuse in one markdown string: a ```math fence
    the converter left in it (a JSON page's string, lifted in the
    browser) and every `$…$` / `$$…$$` in its prose.

    The prose is scanned with fences, code spans and raw-text elements
    blanked, keeping offsets: a `$` in any of those is text on the page,
    and the line reported has to be the line the author sees."""
    out: list[tuple[str, str, str, str]] = []
    for lineno, lang, body, _closed in fences:
        if lang == "math":
            out.extend(
                (sev, code, f"line {lineno}", f"```math: {msg}") for sev, code, msg in _tex.math_issues(body)
            )
    if "$" not in text:
        return out
    masked = _RAW_TEXT_ELEMENT_RE.sub(
        lambda m: re.sub(r"[^\n]", " ", m.group(0)), _mask_code_spans(_md_fence_mask(text))
    )
    for off, tex, display in _tex.inline_math_spans(masked):
        lineno = masked[:off].count("\n") + 1
        shown = ("$$" if display else "$") + (tex if len(tex) <= 40 else tex[:40] + "…")
        out.extend(
            (sev, code, f"line {lineno}", f"{shown}: {msg}") for sev, code, msg in _tex.math_issues(tex)
        )
    return out


def _lint_md_string(
    text: str,
    *,
    skip_prose: bool,
    skip_history: bool = False,
    open_els: list[tuple[str, int]] | None = None,
    abs_line: Callable[[int], int | None] | None = None,
) -> tuple[
    list[tuple[str, str, str, str]],
    list[tuple[int, str]],
    list[str],
    list[str],
    list[tuple[str, str, str | None, int]],
]:
    """Lint one markdown b[] string.

    Returns (issues, heading_ids, glossary_terms, extref_names) where
    issues are (severity, code, locator, message) tuples and
    heading_ids are (lineno, id) pairs for page-level duplicate checks.
    Locators are 1-based line numbers within the string.

    Covers the strict-GFM subset (setext headings, ambiguous `---`,
    indented code candidates, lazy blockquote continuation), the
    HTML-island audit, and oku-* fences that failed to lift.

    `skip_prose` turns off every prose rule, for a page materialised
    from repo markdown the kit does not own. `skip_history` turns off
    ONE of them. They are separate because a page that legitimately
    cites a prior round is still a page the author is writing, and a
    `TODO` left in it is still a `TODO` — folding the exemption into
    `skip_prose` would have taken `placeholder-text` with it.
    """
    issues: list[tuple[str, str, str, str]] = []
    heading_ids: list[tuple[int, str]] = []
    prose, fences = _split_md_fences(text)

    for lineno, lang, _body, closed in fences:
        if not closed:
            # Legal CommonMark and almost never what the author meant: a
            # stray ``` run in prose opens a block that takes every
            # heading, paragraph and figure after it. Measured while
            # writing this repo's own CLI page — one ```hcl in a
            # sentence swallowed the `## oku migrate` section whole, the
            # page built, and the only thing that fired was a
            # translation-anchor warning on the OTHER language, because
            # the two files stopped agreeing about which ids exist. With
            # one language, or with the same slip in both, nothing at
            # all would have said so.
            #
            # An error rather than a warning, for the reason
            # `island-unclosed` is one: the content after it is not
            # mis-styled, it is gone from the document as prose.
            issues.append(
                (
                    "error",
                    "fence-unclosed",
                    f"line {lineno}",
                    f"```{lang or '(no language)'} code fence is never closed, so everything after it on "
                    "this page is inside it. Close it, or write an inline ``` run as `` ``` ``.",
                )
            )
        if lang.startswith("oku-"):
            # A kind that has a markdown form is not a missing feature —
            # it is the same feature spelled the one way that works. Say
            # which, rather than making the author infer it from a list
            # that does not contain what they typed.
            kind = lang[4:]
            instead = _MARKDOWN_FORM_OF.get(kind)
            detail = (
                f" `{kind}` has no fence: write it as {instead}."
                if instead
                else f" The body must be a single JSON object and the kind one of {sorted(_FENCE_KINDS)}."
            )
            if kind in _FENCE_KINDS:
                try:
                    _browser_json(_body)
                except json.JSONDecodeError as err:
                    detail += f" {err.msg}, at line {err.lineno} column {err.colno} of the fence."
            issues.append(
                (
                    "error",
                    "fence-not-lifted",
                    f"line {lineno}",
                    f"```{lang} fence did not lift to a typed block.{detail}",
                )
            )
        elif not lang:
            issues.append(
                (
                    "info",
                    "code-no-language",
                    f"line {lineno}",
                    "Code fence has no language tag; Prism syntax highlighting and the language pill are skipped.",
                )
            )

    issues.extend(_math_string_issues(text, fences))
    issues.extend(_table_marker_issues(text, prose))
    if "autoplay" in text.lower():
        # Code spans, fences and raw-text bodies blanked, offsets kept: a tag
        # in one of those is a sample.
        shown = _RAW_TEXT_ELEMENT_RE.sub(
            lambda m: re.sub(r"[^\n]", " ", m.group(0)), _mask_code_spans(_md_fence_mask(text))
        )
        for m in _MD_AUTOPLAY_RE.finditer(shown):
            issues.append(
                (
                    "warning",
                    "autoplay",
                    f"line {shown.count(chr(10), 0, m.start()) + 1}",
                    f"<{m.group(1).lower()} autoplay> starts on its own and takes the reader's "
                    "pace away; drop `autoplay` and keep `controls`.",
                )
            )

    prev_nonblank: str | None = None
    prev_blank = True
    in_island = False
    raw_text_close: re.Pattern[str] | None = None
    # Elements an island opened and has not closed yet. The renderer
    # keeps writing into them, so one that never closes swallows the
    # rest of the section — the same defect the truncation used to be,
    # from the other side, and equally silent.
    #
    # Handed in by the caller when the page has more than one markdown
    # string, because a typed fence CUTS one document into several and
    # the tags do not care where the cut fell: an island opened before an
    # `oku-insight` fence is closed after it, in a different `b[]` entry.
    # Scanning each entry from empty reported that island as never
    # closed, at error severity, which refused to build every other page
    # in the tree as well. The renderer carries the same state across the
    # same boundary (`emitMarkdown`'s `carry`), and these two have to
    # agree or one of them is lying about a page the other draws.
    carried = open_els is not None
    open_els = open_els if open_els is not None else []

    def _open_line(lineno: int) -> int:
        # An entry outlives the block that pushed it, so a line number
        # relative to that block is meaningless by the time it is
        # reported. When the caller carries the stack it also knows how
        # to resolve a line against the whole page, and does it here —
        # once, at push time — rather than the caller re-resolving a
        # number whose origin block it can no longer identify.
        return (abs_line(lineno) or lineno) if abs_line else lineno

    def _report_unclosed(boundary: str) -> None:
        for tag, opened_at in open_els:
            issues.append(
                (
                    "error",
                    "island-unclosed",
                    f"line {opened_at}",
                    f"HTML island <{tag}> is never closed {boundary}. Everything after it is "
                    f"written inside it — add the matching </{tag}>.",
                )
            )
        open_els.clear()

    # A `TODO` in backticks is the token being NAMED — the kit's own
    # severity table has to spell the four it catches, and did, in a
    # payload the rule did not reach — while a bare TODO is one left
    # behind. Masked rather than stripped so `line {lineno}` still
    # points at the line the author sees.
    #
    # The breadcrumb rule deliberately does NOT mask. `round-5` in a
    # code span is still a citation of a round, which
    # `test_round_breadcrumb_in_inline_text_flagged` pins, and a page
    # whose subject IS that history has `documents_history` instead.
    masked = dict(
        zip(
            [ln for ln, _ in prose],
            _mask_code_spans("\n".join(line for _, line in prose)).split("\n"),
        )
    )

    in_raw_text = False
    list_cols: list[int] = []
    # (kind, id, in-domain or None, line) for every element-form
    # reference in an island. Kept apart from the link-form lists,
    # which carry no domain and no line of their own.
    element_refs: list[tuple[str, str, str | None, int]] = []
    for lineno, line in prose:
        stripped = line.strip()
        if not stripped:
            prev_nonblank = None
            prev_blank = True
            # A blank line ends the html BLOCK. The element stays open —
            # that is what lets an author put markdown inside an island —
            # so `open_els` is deliberately untouched here. A raw-text
            # element (<pre>, <script>) does not even end its block.
            if raw_text_close is None:
                in_island = False
            continue
        if raw_text_close is not None:
            if raw_text_close.search(line):
                _island_balance(line, open_els, _open_line(lineno))
                raw_text_close = None
                in_island = False
            prev_nonblank = line
            prev_blank = False
            continue
        island_tag = None if in_island else _md_island_tag(line)
        if island_tag:
            # One island, one note. A blank line inside an island starts
            # a second html block — `</div>` on its own line is one —
            # and reporting each of them names the same island twice.
            if not open_els:
                issues.append(
                    (
                        "info",
                        "html-island",
                        f"line {lineno}",
                        f"Raw HTML island <{island_tag}> — renders fully in the kit, stripped by external markdown viewers.",
                    )
                )
            in_island = True
            if island_tag in _RAW_TEXT_TAGS:
                closer = re.compile(r"</" + island_tag + r"\s*>", re.I)
                _island_balance(line, open_els, _open_line(lineno))
                if not closer.search(line):
                    raw_text_close = closer
                prev_nonblank = line
                prev_blank = False
                continue
        # An island is markup the reader sees THROUGH, so what is
        # written between its tags is prose. These two rules used to sit
        # at the foot of this loop, past three `continue`s, so a `TODO`
        # or a round citation inside a <div> was never looked at.
        #
        # A raw-text element is the exception, and NESTED raw text is
        # why this is tracked here rather than left to the branches
        # above: those arm only on an island's opening tag, so a <pre>
        # inside a <div> — the idiom the kit documents for multi-line
        # code in an island — is an ordinary island line to them. `//
        # TODO: implement` in a code sample is the sample.
        # Counted on the MASKED line, or a sentence ABOUT raw text arms
        # the suppression: this repo's own roadmap says "a `<pre>` inside
        # a `<div>`", which opened a raw-text element that never closed
        # and silenced both rules for every line after it in the block.
        # A real `<pre>` is never written inside a code span.
        code_line = masked.get(lineno, line)
        opens = len(_RAW_TEXT_OPEN_RE.findall(code_line))
        closes = len(_RAW_TEXT_CLOSE_RE.findall(code_line))
        line_is_code = in_raw_text or opens > 0
        if opens > closes:
            in_raw_text = True
        elif closes > opens:
            in_raw_text = False
        if not skip_prose and not line_is_code:
            if not skip_history:
                for pat in _FORBIDDEN_PROSE_PATTERNS:
                    m = pat.search(line)
                    if m:
                        issues.append(
                            (
                                "warning",
                                "process-breadcrumb",
                                f"line {lineno}",
                                _process_breadcrumb_message(m.group(0)),
                            )
                        )
                        break
            ph = _PLACEHOLDER_RE.search(masked.get(lineno, line))
            if ph:
                issues.append(
                    (
                        "warning",
                        "placeholder-text",
                        f"line {lineno}",
                        _placeholder_message(ph.group(0)),
                    )
                )

        if in_island:
            # Scanned on the masked line, so a `<glossary-term>` written
            # inside a code span is the tag being NAMED — this repo's
            # own glossary page does that — and a raw-text body is a
            # sample.
            if not line_is_code:
                for m in _MD_HAND_CHROME_RE.finditer(code_line):
                    issues.append(
                        (
                            "warning",
                            "hand-written-chrome",
                            f"line {lineno}",
                            f"<{m.group(1).lower()}> in an island draws a second copy of what the kit "
                            "already renders for every page; delete it and keep the island to content.",
                        )
                    )
                for m in _MD_ELEMENT_REF_RE.finditer(code_line):
                    attrs = {
                        k.lower(): (v if v is not None else w)
                        for k, v, w in _HTML_ATTR_RE.findall(m.group(2))
                    }
                    kind = "glossary" if m.group(1).lower() == "glossary-term" else "extrefs"
                    ident = attrs.get("term" if kind == "glossary" else "name")
                    if ident:
                        element_refs.append((kind, ident, attrs.get("in") or None, lineno))
            _island_balance(line, open_els, _open_line(lineno))
            prev_nonblank = line
            prev_blank = False
            continue
        # A section boundary ends the run of blocks the renderer emits in
        # one pass, so an island still open here does not reach its own
        # closing tag either.
        hlevel = _MD_HEADING_LINE_RE.match(line)
        if hlevel and len(hlevel.group(1)) == 2 and open_els:
            _report_unclosed(f"before the `## {hlevel.group(2)}` heading")
        if hlevel and len(hlevel.group(1)) > 4 and not skip_prose:
            issues.append(
                (
                    "warning",
                    "heading-too-deep",
                    f"line {lineno}",
                    f"`{hlevel.group(1)}` heading: the outline stops at `####`. Fold this level into "
                    "its parent as a bold lead-in, or give the topic a `##` section of its own.",
                )
            )
        if _MD_SETEXT_EQ_RE.match(line) and prev_nonblank is not None:
            issues.append(
                (
                    "error",
                    "setext-heading",
                    f"line {lineno}",
                    "Setext heading (`===` underline) is outside the strict-GFM subset — use an ATX `#` heading.",
                )
            )
        elif (
            _MD_HR_RE.match(line)
            and prev_nonblank is not None
            and not prev_nonblank.lstrip().startswith(("|", "-", "#", ">"))
        ):
            issues.append(
                (
                    "warning",
                    "ambiguous-hr",
                    f"line {lineno}",
                    "`---` directly under a text line is a setext heading in CommonMark but an <hr> in the kit — insert a blank line before it.",
                )
            )
        # The list items this line can still belong to, as content
        # columns. After a blank line an item continues only at its own
        # column, and a new item closes every item it is not inside.
        indent = len(line) - len(line.lstrip(" "))
        item = None if _MD_THEMATIC_RE.match(line) else _MD_LIST_ITEM_RE.match(line)
        if hlevel:
            list_cols.clear()
        elif prev_blank or item:
            while list_cols and list_cols[-1] > indent:
                list_cols.pop()
        in_item = bool(list_cols) and indent < list_cols[-1] + 4
        if item:
            gap = len(item.group(3))
            list_cols.append(len(item.group(1)) + len(item.group(2)) + (gap if 1 <= gap <= 4 else 1))
        if prev_blank and indent >= 4 and not in_item and not re.match(r"^([-*]|\d+\.|>)", stripped):
            issues.append(
                (
                    "warning",
                    "indented-code",
                    f"line {lineno}",
                    "Indented block after a blank line is an indented code block in CommonMark; the kit treats it as a paragraph. Use a ``` fence, or out-dent.",
                )
            )
        # A line that starts a block (an item, a heading, a fence, a
        # break) is not paragraph text, so nothing is lazily continued.
        if (
            prev_nonblank is not None
            and prev_nonblank.lstrip().startswith(">")
            and not stripped.startswith(">")
            and not _MD_INTERRUPT_RE.match(stripped)
        ):
            issues.append(
                (
                    "warning",
                    "lazy-continuation",
                    f"line {lineno}",
                    "Line continues a blockquote without a `>` marker (lazy continuation) — CommonMark keeps it in the quote, the kit does not. Prefix the line with `> `.",
                )
            )
        hm = _MD_HEADING_LINE_RE.match(line)
        if hm:
            heading_ids.append((lineno, hm.group(3) or _md_slug(hm.group(2)) or "section"))
        prev_nonblank = line
        prev_blank = False

    # The end of a string is not the end of the document when the
    # document was cut into several; the caller reports what is still
    # open once the last one has been walked.
    if not carried:
        _report_unclosed("in this page")

    # Inline code spans hold convention samples (`[label](#g/term-id)`)
    # — never real references. Blanked rather than removed: an offset in
    # the text is then still an offset on its line, so each reference
    # comes back with the line it is on (it used to come back with none,
    # and the finding sat on the block's first line — a heading, while the
    # link was further down); and a span between two halves can no longer
    # join them into a reference that is not there.
    joined = "\n".join(line for _, line in prose)
    prose_text = _INLINE_CODE_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), joined)

    def located(pattern: re.Pattern[str]) -> list[tuple[str, int]]:
        return [
            (m.group(1), prose[prose_text.count("\n", 0, m.start())][0]) for m in pattern.finditer(prose_text)
        ]

    return issues, heading_ids, located(_MD_GLOSS_REF_RE), located(_MD_EXTREF_REF_RE), element_refs


_MD_ONE_CODE_SPAN_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
# A link's words may hold balanced brackets (`[a **[b]**](c)`), two levels
# deep — the same label renderer.js's INLINE_RE_SOURCE accepts, or a code
# span inside such a label is judged as prose and rewritten into a link
# inside a link.
_MD_LINK_CONSTRUCT_RE = re.compile(r"\[(?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])*\]\([^)\n]*\)")


_MD_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def _md_fence_mask(md: str) -> str:
    """Blank every fenced code block, keeping the line count.

    A link, a `#f/` reference or a path inside a fence is a picture of
    markdown, not markdown — `docs/reference.md` shows the source of
    every primitive it draws, and this file's own briefing shows a page
    skeleton with `![images](path.png)` in it. Checking those reports
    the author for writing an example.

    Nothing here is new behaviour: `_INLINE_CODE_RE` used to run
    unbounded across newlines, so a fence's opening and closing
    backticks matched each other as ONE enormous code span and the body
    fell out of every scan by accident. Bounding that regex to a
    paragraph — which is what stops it backtracking for eleven seconds
    on a page with an odd backtick — took the accident away, so the
    exclusion is stated on purpose instead.

    CommonMark's closing rule, not a toggle: a closer is the same
    character, at least as long as the opener, and carries no info
    string. A toggle reads ```` ```oku-chart ```` as the END of an
    enclosing ```` ```markdown ```` block and everything after it
    inverts.
    """
    out: list[str] = []
    fence: tuple[str, int] | None = None
    for line in md.split("\n"):
        m = _MD_FENCE_OPEN_RE.match(line)
        if fence is None:
            if m:
                fence = (m.group(1)[0], len(m.group(1)))
                out.append("")
                continue
            out.append(line)
            continue
        if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= fence[1] and not m.group(2).strip():
            fence = None
        out.append("")
    return "\n".join(out)


def _md_code_spans(md: str):
    """Yield `(line, text)` for every inline code span outside a fence.

    The inverse of `_INLINE_CODE_RE`, which every other pass uses to
    throw code spans away. This one keeps them, because a path written
    in one is the thing `path-in-code-span` is looking for.

    Three exclusions. Two are about not reporting an author who already
    did the right thing: a fenced block is a program, not prose about a
    file, and a code span inside a link label is already clickable — the
    label of a `#f/` link sits inside the chip the nudge would
    recommend, and ``[`docs/charts.md`](charts.md)`` — a real line in
    this repo — points the reader at the rendered page, which is a
    better destination than a preview of its source.

    The third is about not reporting a span that is not one. Between an
    island's `<pre>` and its `</pre>` the renderer hands the region to
    the browser as markup, so a backtick there is a character the reader
    SEES and there is no span to convert; a chip could not render inside
    a `<pre>` either. `oku check --fix` declined to rewrite those from
    the day it landed, which left the check naming a warning with no
    remedy behind it — the shape that teaches an author to stop reading
    the report. Counted on the MASKED line, for the reason the island
    lint states beside the same two regexes: prose writes "a `<pre>`
    inside a `<div>`", and that sentence is not an open tag.
    """
    raw_depth = 0
    for lineno, line in enumerate(_md_fence_mask(md).splitlines(), 1):
        code_line = _mask_code_spans(_HTML_COMMENT_RE.sub("", line))
        opened = len(_RAW_TEXT_OPEN_RE.findall(code_line))
        closed = len(_RAW_TEXT_CLOSE_RE.findall(code_line))
        inside = raw_depth or opened > closed
        raw_depth = max(0, raw_depth + opened - closed)
        if inside:
            continue
        for m in _MD_ONE_CODE_SPAN_RE.finditer(_MD_LINK_CONSTRUCT_RE.sub("", line)):
            yield lineno, m.group(1).strip()


def _looks_like_a_path(text: str) -> bool:
    """Cheap gate before the filesystem is asked about a code span.

    A page carries hundreds of code spans and two or three of them name
    files; resolving every `--dry-run`, `k`, `title` and `SELECT *`
    against the disk would be one stat per span.

    A separator is required, and that is precision rather than economy.
    A bare `kit.json` in "add a kit.json to your project" names a file
    the READER is going to create; that this repo happens to have one of
    its own does not make it the file the sentence is about. Measured on
    this repo's docs, requiring a separator drops 8 of 12 notes and
    every one it drops is that case. A check that guesses trains authors
    to ignore checks, so the nudge takes the loss.
    """
    if not (2 <= len(text) <= 200) or any(c.isspace() for c in text):
        return False
    if text.startswith(("-", "#", "$", "@")) or "://" in text:
        return False
    return "/" in text


def _chippable_path(text: str) -> bool:
    """`_looks_like_a_path` decides whether to ASK the filesystem; this
    decides whether the answer can be written as a link.

    A `#f/` chip is `[`p`](#f/p)`, so a path holding a bracket or a
    paren would end the label or the target early and leave the reader
    with broken markdown where they had a working code span. Rare, and
    the check reports those anyway — the nudge is still right, it is
    only the mechanical rewrite that has to decline.
    """
    return not any(c in text for c in "[]()`")


def _chip_link(path: str) -> str:
    """The one spelling of a file reference, in one place.

    The check's message, the rewrite and the briefing all quote this
    form, and a second copy of it is how the message comes to recommend
    something the rewrite does not produce.
    """
    return f"[`{path}`](#f/{path})"


def _rewrite_code_span_paths(md: str, resolves) -> tuple[str, list[str]]:
    """Turn every certain code-span path in one markdown source into a
    chip, and say which paths moved.

    `resolves(text)` is the caller's — it owns the filesystem question,
    so this function is the same rewrite whether it is asked about a real
    tree or a fixture, and the check and the fix cannot disagree about
    which spans qualify by asking different questions.

    Four places a backtick appears that this must not touch:

    - **Front matter.** A backtick in a YAML scalar is not prose.
    - **A plain fence.** ```` ```bash ```` holds a program, and a path in
      a program is the program.
    - **A raw-text island region.** Between `<pre>` and `</pre>` the
      backticks are literal characters the reader sees, because the
      renderer hands that region to the browser as markup.
    - **A link construct.** The span is already clickable, and the label
      of a chip sits inside one.

    A TYPED fence is rewritten, and that is the case the whole thing is
    for: an `oku-table` cell is prose an author wrote, and a table is
    where a path most often ends up as a bare code span. The body is
    JSON and the rewrite is textual, which is safe for one reason worth
    stating — JSON's grammar has no backtick outside a string literal,
    so a matched span is inside one by construction, and the replacement
    introduces no character JSON escapes. The body is re-parsed anyway
    before it is kept: a fence that stops being JSON is reverted whole
    rather than written out broken.
    """
    lines = md.split("\n")
    out: list[str] = []
    rewritten: list[str] = []
    i = 0

    # Front matter, copied through untouched.
    if lines and lines[0].strip() == "---":
        out.append(lines[0])
        i = 1
        while i < len(lines) and lines[i].strip() != "---":
            out.append(lines[i])
            i += 1
        if i < len(lines):
            out.append(lines[i])
            i += 1

    def rewrite_line(line: str) -> str:
        blocked = [(m.start(), m.end()) for m in _MD_LINK_CONSTRUCT_RE.finditer(line)]
        pieces: list[str] = []
        last = 0
        for m in _MD_ONE_CODE_SPAN_RE.finditer(line):
            if any(a <= m.start() < b for a, b in blocked):
                continue
            text = m.group(1).strip()
            if not (_looks_like_a_path(text) and _chippable_path(text) and resolves(text)):
                continue
            pieces.append(line[last : m.start()])
            pieces.append(_chip_link(text))
            rewritten.append(text)
            last = m.end()
        if not pieces:
            return line
        pieces.append(line[last:])
        return "".join(pieces)

    fence: tuple[str, int, str] | None = None
    body_new: list[str] = []
    body_old: list[str] = []
    mark = 0
    raw_depth = 0
    for line in lines[i:]:
        m = _MD_FENCE_OPEN_RE.match(line)
        if fence is None:
            if m:
                info = m.group(2).strip()
                fence = (m.group(1)[0], len(m.group(1)), info)
                body_new, body_old, mark = [], [], len(rewritten)
                out.append(line)
                continue
            # A raw-text region inside an island is markup the reader
            # sees, so its backticks are characters and not a span.
            # Counted on the MASKED line, for the reason the island lint
            # states next to the same two regexes: this repo's own prose
            # writes "a `<pre>` inside a `<div>`", and counting that as
            # an opening tag armed a suppression that never lifted —
            # measured, it silenced 8 of the 10 rewrites on this repo's
            # own docs, every one of them on a line of ordinary prose.
            code_line = _mask_code_spans(_HTML_COMMENT_RE.sub("", line))
            opened = len(_RAW_TEXT_OPEN_RE.findall(code_line))
            closed = len(_RAW_TEXT_CLOSE_RE.findall(code_line))
            out.append(line if (raw_depth or opened > closed) else rewrite_line(line))
            raw_depth = max(0, raw_depth + opened - closed)
            continue
        closing = m and m.group(1)[0] == fence[0] and len(m.group(1)) >= fence[1] and not m.group(2).strip()
        if not closing:
            body_old.append(line)
            body_new.append(rewrite_line(line) if fence[2].startswith("oku-") else line)
            continue
        if body_new != body_old:
            try:
                json.loads("\n".join(body_new))
            except (ValueError, TypeError):
                # The rewrite broke the payload, which it should not be
                # able to do — so keep the fence the author wrote and
                # report nothing for it, rather than writing out a page
                # the renderer cannot read.
                body_new = body_old
                del rewritten[mark:]
        out.extend(body_new)
        out.append(line)
        fence = None
    if fence is not None:
        # An unclosed fence is a page `oku check` already refuses; leave
        # what the author wrote where the lint can name it.
        out.extend(body_old)
        del rewritten[mark:]
    return "\n".join(out), rewritten


_MD_FOOTNOTE_DEF_RE = re.compile(r"^ {0,3}\[\^([^\]]+)\]:")
_MD_FOOTNOTE_REF_RE = re.compile(r"\[\^([^\]]+?)\]")
_MD_LINK_DEF_RE = re.compile(r"^ {0,3}\[([^\]^][^\]]*)\]:\s*(\S+)")
_MD_LINK_REF_RE = re.compile(r"\[([^\]]+?)\]\[([^\]]*?)\]")


def _md_reference_definitions(strings: list[str]) -> tuple[set[str], set[str]]:
    """Collect footnote and link-reference definitions across every
    markdown string of one page — the scope the renderer resolves in."""
    fn_defs: set[str] = set()
    link_defs: set[str] = set()
    for text in strings:
        prose, _ = _split_md_fences(text)
        for _, line in prose:
            m = _MD_FOOTNOTE_DEF_RE.match(line)
            if m:
                fn_defs.add(m.group(1))
                continue
            m = _MD_LINK_DEF_RE.match(line)
            if m:
                link_defs.add(m.group(1).lower())
    return fn_defs, link_defs


def _lint_md_reference_forms(
    text: str, fn_defs: set[str], link_defs: set[str]
) -> list[tuple[str, str, str, str]]:
    """Report a footnote or reference link with no definition anywhere on
    the page. The renderer leaves it as literal source text, so nothing
    else in the pipeline tells the author it did not resolve."""
    issues: list[tuple[str, str, str, str]] = []
    # Program text is not markdown: `map[id][0]` in a fence (a list item's
    # indented one too), in a <script> or <pre>, or in a code span that wraps
    # onto a second line is no reference. All three are blanked over the whole
    # string, keeping every line break, so line numbers stay true.
    shown = _RAW_TEXT_ELEMENT_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), _md_fence_mask(text))
    for lineno, line in enumerate(_mask_code_spans(shown).split("\n"), start=1):
        if _MD_FOOTNOTE_DEF_RE.match(line) or _MD_LINK_DEF_RE.match(line):
            continue
        for fid in _MD_FOOTNOTE_REF_RE.findall(line):
            if fid not in fn_defs:
                issues.append(
                    (
                        "warning",
                        "undefined-footnote",
                        f"line {lineno}",
                        f"Footnote reference [^{fid}] has no [^{fid}]: definition on this page; it renders as literal text.",
                    )
                )
        for text, label in _MD_LINK_REF_RE.findall(line):
            key = (label or text).lower()
            if key not in link_defs:
                issues.append(
                    (
                        "warning",
                        "undefined-link-reference",
                        f"line {lineno}",
                        f"Reference link [{text}][{label}] has no [{key}]: definition on this page; it renders as literal text.",
                    )
                )
    return issues


# A citation, `[@id]` or `[@a; @b]`: the renderer's CITE_RE, which reads
# a shortcut reference's label. A `(` or `[` straight after makes it a
# link or a full reference instead, and a `\[` is an escaped bracket.
_CITE_KEY = r"[A-Za-z0-9_][A-Za-z0-9_:.#&+/-]*"
_MD_CITE_RE = re.compile(r"(?<!\\)\[(@" + _CITE_KEY + r"(?:\s*;\s*@" + _CITE_KEY + r")*)\](?![(\[])")


def _citation_issues(
    body: list, block_starts: dict, link_defs: Iterable[str] = ()
) -> list[tuple[str, str, str, str, int | None]]:
    """A citation to no source, a source cited nowhere, and one id given
    to two sources, across one page — the scope the renderer numbers in.

    Sources are the entries of every ```oku-references fence, lifted or
    left in a string the browser lifts. Citations are read with fences,
    code spans and raw-text elements blanked, as the renderer never
    parses those as prose. A label the page defines as a link
    (`link_defs`: `[@octocat]: https://…`) is that link, as it is to the
    renderer. Returns (severity, code, where, message, line).
    """
    defined: dict[str, str] = {}
    out: list[tuple[str, str, str, str, int | None]] = []

    def define(items: object, where: str, line: int | None) -> None:
        for it in items if isinstance(items, list) else []:
            rid = it.get("id") if isinstance(it, dict) else None
            if not isinstance(rid, str):
                continue
            if rid in defined:
                out.append(
                    (
                        "warning",
                        "reference-duplicate",
                        where,
                        f"Source id '{rid}' is defined twice on this page; citations and the list use the "
                        "first one. Give the second source another id.",
                        line,
                    )
                )
                continue
            defined[rid] = where

    cites: list[tuple[str, str, int | None]] = []

    def scan(text: str, where: str, base: int | None) -> None:
        if "[@" not in text:
            return
        shown = _RAW_TEXT_ELEMENT_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), _md_fence_mask(text))
        shown = _mask_code_spans(shown)
        for m in _MD_CITE_RE.finditer(shown):
            if m.group(1).lower() in link_defs:
                continue
            rel = shown[: m.start()].count("\n") + 1
            line = base + rel - 1 if base else None
            for part in m.group(1).split(";"):
                cites.append((part.strip()[1:], where, line))

    for idx, blk in enumerate(body):
        where = f"b[{idx}]"
        base = block_starts.get(idx)
        if isinstance(blk, str):
            for _lineno, lang, fbody, _closed in _split_md_fences(blk)[1]:
                if lang != "oku-references":
                    continue
                try:
                    payload = json.loads(fbody)
                except json.JSONDecodeError:
                    continue
                if isinstance(payload, dict):
                    define(payload.get("items"), where, base)
            scan(blk, where, base)
        elif isinstance(blk, dict):
            if blk.get("k") == "references":
                define(blk.get("items"), f"{where}:k=references", base)
                continue
            for text in _iter_block_strings(blk):
                scan(text, f"{where}:k={blk.get('k')}", base)

    used = set()
    for rid, where, line in cites:
        used.add(rid)
        if rid not in defined:
            out.append(
                (
                    "warning",
                    "citation-dangling",
                    f"{where} [@{rid}]",
                    f"Citation [@{rid}] names no source on this page, so it renders as literal text. "
                    "Add an entry with that id to an ```oku-references fence, or fix the id."
                    + _did_you_mean(rid, set(defined)),
                    line,
                )
            )
    for rid, where in defined.items():
        if rid not in used:
            out.append(
                (
                    "warning",
                    "reference-unused",
                    f"{where} {rid}",
                    f"Source '{rid}' is listed but no `[@{rid}]` cites it, so it has no number a sentence "
                    "points at. Cite it, or take it off the list.",
                    block_starts.get(int(where[2 : where.index("]")])),
                )
            )
    return out


def _md_heading_level_skips(body: list) -> list[tuple[str, int, str]]:
    """Find headings that jump more than one level down (## → ####).

    The outline is what a screen reader announces and what the on-page
    TOC nests by, so a skipped level is a structural defect, not a
    styling preference. Levels are tracked across the whole page: a
    typed fence opens a new b[] string mid-section, and the heading
    before it still counts.
    """
    out: list[tuple[str, int, str]] = []
    prev = 0
    for idx, blk in enumerate(body):
        if not isinstance(blk, str):
            continue
        prose, _ = _split_md_fences(blk)
        for lineno, line in prose:
            m = _MD_HEADING_LINE_RE.match(line)
            if not m:
                continue
            level = len(m.group(1))
            if prev and level > prev + 1:
                out.append((f"b[{idx}]", lineno, f"h{prev} → h{level}"))
            prev = level
    return out


def _known_chart_types() -> list[str]:
    """Chart `type` values, read from the schema enum — the single
    source of truth. Empty when the schema is unavailable; callers must
    treat empty as "unknown set", never as "nothing is valid"."""
    schema = _load_schema()
    if not isinstance(schema, dict):
        return []
    try:
        enum = schema["$defs"]["chart"]["properties"]["type"]["enum"]
    except (KeyError, TypeError):
        return []
    return [t for t in enum if isinstance(t, str)]


# Fields inside one row of a chart payload that carry an order. A pair
# written the wrong way round is a data error the author can fix, and it
# is not one a reader can see: the renderer orders the pair before it
# draws (`markSpan` in chrome.js), so a box-plot with q3 below q1 draws a
# perfectly ordinary box in the wrong place. Before that it drew nothing
# at all and logged `<rect> attribute width: A negative value is not
# valid` — which named the attribute and not the chart, so the report
# that arrived said the kit was broken.
#
# Equality passes throughout. A zero-width bin or a task that starts and
# ends in the same week is degenerate, not inverted, and a check that
# guesses at intent is one authors learn to ignore.
_CHART_ORDERED_PAIRS: dict[str, tuple[str, tuple[tuple[str, str], ...]]] = {
    "box-plot": ("boxes", (("min", "q1"), ("q1", "median"), ("median", "q3"), ("q3", "max"))),
    "range-bar": ("ranges", (("low", "mid"), ("mid", "high"), ("low", "high"))),
    "histogram": ("bins", (("lo", "hi"),)),
    "gantt": ("tasks", (("start", "end"),)),
    "candlestick": (
        "entries",
        (("low", "open"), ("low", "close"), ("open", "high"), ("close", "high"), ("low", "high")),
    ),
}


# Under this share of the shared value axis a panel's own movement is a few
# pixels of a 230px plot and reads as a straight line. Set between what was
# measured on sixteen real grids: the smallest panel of a grid in one unit
# used 5.8% or more, and of one that mixed units 1.1% or less.
_FLAT_PANEL_SHARE = 0.04


def _is_number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _flattened_panels(grid: dict) -> list[tuple[int, str, float]]:
    """`(index, label, share)` of each panel a shared scale draws flat: its
    own range against the range of every panel of its type. A grid that
    says `scales` has answered the question, and a panel with bounds of its
    own is not on the shared scale. Mirrors `_span` in chrome.js and
    `_barMax` in renderer.js."""
    if "scales" in grid:
        return []
    ends: dict[str, list[tuple[int, str, float, float]]] = {}
    for idx, panel in enumerate(_items(grid.get("panels"))):
        if not isinstance(panel, dict) or {"min", "max", "domain"} & set(panel):
            continue
        kind = str(panel.get("type") or grid.get("child_type") or "sparkline")
        series = [s for s in _items(panel.get("series")) if isinstance(s, dict)]
        if kind == "bar":
            found = [r.get("value") for r in _items(panel.get("rows")) if isinstance(r, dict)]
        elif kind == "grouped-bar":
            found = [v for s in series for v in _items(s.get("values"))]
        elif kind == "stacked-bar":
            lists = [[v if _is_number(v) else 0 for v in _items(s.get("values"))] for s in series]
            found = [sum(column) for column in itertools.zip_longest(*lists, fillvalue=0)]
        elif kind == "sparkline":
            found = _items(panel.get("values"))
        elif kind in ("line", "area", "scatter", "bubble"):
            found = [d.get("y") for s in series for d in _items(s.get("data")) if isinstance(d, dict)]
        else:
            continue
        values = [float(v) for v in found if _is_number(v)]
        if not values:
            continue
        # A bar and an area are lengths from zero.
        floor = [0.0] if kind.endswith("bar") or kind == "area" else []
        ends.setdefault(kind, []).append(
            (
                idx,
                str(panel.get("label") or panel.get("title") or idx),
                min(values + floor),
                max(values + floor),
            )
        )
    flat = []
    for panels in ends.values():
        whole = max(hi for *_, hi in panels) - min(lo for *_, lo, _hi in panels)
        flat += [
            (idx, label, (hi - lo) / whole)
            for idx, label, lo, hi in panels
            if hi > lo and (hi - lo) / whole < _FLAT_PANEL_SHARE
        ]
    return sorted(flat)


# What a table cell reads as a number: chrome.js's `OKU_CELL_NUMBER`, unit
# list and all. browser/test_table_columns.py holds the two together.
_CELL_UNITS = (
    "ns|µs|us|ms|sn|s|sec|dk|min|sa|h|hr|saat|gün|hafta|ay|yıl|d|day|days|week|weeks|month|months|year|years|"
    "B|KB|kB|MB|GB|TB|PB|KiB|MiB|GiB|TiB|kbps|Mbps|Gbps|bps|"
    "mg|g|gr|kg|t|ton|mm|cm|m|km|m²|m2|km²|ha|ml|mL|l|L|lt|"
    "px|pt|em|rem|fps|rpm|Hz|kHz|MHz|GHz|mW|W|kW|MW|Wh|kWh|MWh|mA|A|mV|V|°|°C|°F|K|"
    "x|×|k|M|Mn|mn|B|bn|bin|milyon|milyar|pp|bp|kcal|cal|adet|kişi|puan"
)
_CELL_MONEY = r"TL|TRY|USD|EUR|GBP|CHF|JPY|₺|\$|€|£|¥"
_CELL_NUMBER_RE = re.compile(
    r"(?:[~≈≤≥<>]\s?)?([+-])?\s?(" + _CELL_MONEY + r"|%)?\s?([+-])?"
    r"([0-9]{1,3}(?:([.,' ])[0-9]{3})(?:\5[0-9]{3})*(?:[.,][0-9]+)?|[0-9]+(?:[.,][0-9]+)?)"
    r"\s?(%|‰|" + _CELL_MONEY + "|" + _CELL_UNITS + ")?"
)
_CELL_BLANK_RE = re.compile(r"|[-–—−]|n/a|n\.a\.", re.I)
_LINE_NUMBER_RE = re.compile(r"-?[0-9]+(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?", re.I)


def _cell_number(text: str) -> str | None:
    """The unit of a cell that is a number ("" when it has none), or None
    for a cell that is not one."""
    s = re.sub(r"[\s\u00a0\u202f\u2009]+", " ", text)
    s = re.sub(r"[−–](?=\s?\S)", "-", s).replace("’", "'").strip()
    m = _CELL_NUMBER_RE.fullmatch(s)
    if not m or (m.group(1) and m.group(3)) or (m.group(2) and m.group(6)):
        return None
    if m.group(5) and not re.fullmatch(r"[0-9]{3}(?:[.,][0-9]+)?", m.group(4).split(m.group(5))[-1]):
        return None
    return m.group(2) or m.group(6) or ""


def _is_line_cell(cell: object) -> bool:
    """Whether a cell under `show: "line"` holds numbers: a list of them,
    or, from a file, their text (chrome.js, `__okuLineValues`)."""
    if isinstance(cell, list):
        return bool(cell) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in cell)
    s = str(cell).strip()
    listed = s.startswith("[") and s.endswith("]")
    toks = s[1:-1].split(",") if listed else re.split(r"[;\s]+|,\s+", s)
    toks = [re.sub("^[−–]", "-", t.strip().removesuffix(",")) for t in toks]
    toks = [t if listed else t.replace(",", ".", 1) for t in toks if t]
    return bool(toks) and all(_LINE_NUMBER_RE.fullmatch(t) for t in toks)


def _cell_plain(md: str) -> str:
    """A table cell's words, without the marks around them."""
    return re.sub(r"\\(?=\W)|[*`]", "", re.sub(r"!?\[((?:[^\[\]]|\[[^\]]*\])*)\]\([^)]*\)", r"\1", md))


def _table_show_issues(blk: dict) -> list[str]:
    """What a table's `show` columns cannot draw. The page keeps such a
    cell as text, so nothing on it says a bar is missing."""
    if blk.get("k") == "example":
        out = blk.get("output")
        return _table_show_issues(out) if isinstance(out, dict) else []
    if blk.get("k") != "table":
        return []
    rows = [*_items(blk.get("rows"))]
    for group in _items(blk.get("groups")):
        rows += _items(group.get("rows")) if isinstance(group, dict) else []
    grid = [_items(r.get("cells")) if isinstance(r, dict) else _items(r) for r in rows]
    heads = _items(blk.get("headers"))
    out_: list[str] = []
    for col in range(max([len(heads), *map(len, grid)], default=0)):
        head = heads[col] if col < len(heads) else ""
        show = head.get("show") if isinstance(head, dict) else None
        name = _cell_plain(str(head.get("label") if isinstance(head, dict) else head))
        cells = [r[col] for r in grid if col < len(r)]
        cells = [c.get("value") or "" if isinstance(c, dict) else c for c in cells]
        texts = [c if isinstance(c, list) else _cell_plain(str(c)).strip() for c in cells]
        full = [t for t in texts if isinstance(t, list) or not _CELL_BLANK_RE.fullmatch(t)]
        if show != "line" and any(isinstance(t, list) for t in full):
            out_.append(
                f"Column '{name}' holds a list of numbers and its header does not say how to draw it. "
                'Write the header as {"label": "…", "show": "line"}.'
            )
        elif show == "line":
            bad = [t for t in full if not _is_line_cell(t)]
            if bad:
                out_.append(
                    f"Column '{name}' is drawn as lines and {len(bad)} cell(s) hold no list of numbers, first "
                    f"{str(bad[0])[:40]!r}. Write the values as [352, 361, 412]."
                )
        elif show == "bar":
            units = [_cell_number(t) if isinstance(t, str) else None for t in full]
            bad = [t for t, u in zip(full, units, strict=True) if u is None]
            if bad:
                out_.append(
                    f"Column '{name}' is drawn as bars and {len(bad)} cell(s) are not a number, first "
                    f"{str(bad[0])[:40]!r}; they get no bar. A number with one unit is read (`12 kg`, `%40`)."
                )
            elif len(set(units)) > 1:
                shown = ", ".join(repr(u) if u else "none" for u in dict.fromkeys(units))
                out_.append(
                    f"Column '{name}' is drawn as bars and its numbers have different units ({shown}). Bars "
                    "share one scale, so only the commonest unit gets them; write every value in one unit."
                )
    return out_


# `<!-- oku-table: plain -->` above a pipe table (renderer.js, TABLE_PLAIN_RE).
_TABLE_MARKER_RE = re.compile(r"<!--\s*oku-table\b.*?-->")
_TABLE_PLAIN_RE = re.compile(r"<!--\s*oku-table:\s*plain\s*-->\s*")
_MD_TABLE_RULE_RE = re.compile(r"\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*")


def _table_marker_issues(text: str, prose: list) -> list[tuple[str, str, str, str]]:
    if "oku-table" not in text:
        return []
    lines = text.split("\n")
    issues = []
    for lineno, line in prose:
        if not _TABLE_MARKER_RE.search(_mask_code_spans(line)):
            continue
        below = next((i for i in range(lineno, len(lines)) if lines[i].strip()), len(lines))
        table = (
            below + 1 < len(lines) and "|" in lines[below] and _MD_TABLE_RULE_RE.fullmatch(lines[below + 1])
        )
        if _TABLE_PLAIN_RE.fullmatch(line) and table:
            continue
        issues.append(
            (
                "warning",
                "table-marker",
                f"line {lineno}",
                f"`{line.strip()[:60]}` does nothing here and shows on the page. The one marker is "
                "`<!-- oku-table: plain -->`, on its own line directly above a pipe table.",
            )
        )
    return issues




# A date an axis can stand on: `2025-09`, `2025-09-03`, or with a time.
# `OKU_DATE_RE` in chrome.js is the same pattern, and
# `test_chart_dates.py` holds the two together.
_CHART_DATE_RE = re.compile(
    r"^(\d{4})-(\d{2})(?:-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?)?$",
    re.ASCII,
)
_CARTESIAN = ("scatter", "line", "area", "bubble", "quadrant", "plot")


def _chart_date(value: object) -> float | None:
    """The point in time a chart reads `value` as, in ms since 1970 UTC, or
    None when it is not a date. Mirrors `okuDate` in chrome.js."""
    m = _CHART_DATE_RE.match(value.strip()) if isinstance(value, str) else None
    if m is None:
        return None
    try:
        at = datetime.datetime(
            int(m[1]), int(m[2]), int(m[3] or 1), int(m[4] or 0), int(m[5] or 0), int(m[6] or 0)
        )
    except ValueError:
        return None
    ms = (at - datetime.datetime(1970, 1, 1)).total_seconds() * 1000
    if m[7] and m[7] != "Z":
        ms -= (-1 if m[7][0] == "-" else 1) * (int(m[7][1:3]) * 60 + int(m[7][-2:])) * 60_000
    return ms


def _chart_points(blk: dict) -> list[dict]:
    """Every point of an x/y chart, as `{x, y, …}`, whichever form it was
    written in: `series[].data` or the records of `data` with `encoding`."""
    enc = blk.get("encoding") if isinstance(blk.get("encoding"), dict) else {}
    x, y = enc.get("x") or "x", enc.get("y") or "y"
    records = [r for r in _items(blk.get("data")) if isinstance(r, dict)]
    if records:
        return [{**r, "x": r.get(x), "y": r.get(y)} for r in records]
    series = [s for s in _items(blk.get("series")) if isinstance(s, dict)]
    return [p for s in series for p in _items(s.get("data")) if isinstance(p, dict)]


def _charts_in(blk: dict, where: str) -> list[tuple[str, dict]]:
    """The chart a block is, or the ones its grid's panels are, as the
    renderer builds them, each with where it is."""
    if blk.get("k") == "chart":
        return [(where, blk)]
    if blk.get("k") != "chart-grid":
        return []
    kind = blk.get("child_type") or "sparkline"
    return [
        (f"{where}.panels[{i}]", {"type": kind, "title": panel.get("label") or "", **panel})
        for i, panel in enumerate(_items(blk.get("panels")))
        if isinstance(panel, dict)
    ]


def _chart_axis_issues(blk: dict) -> list[tuple[str, str]]:
    """What an x/y chart's axes cannot take. (code, message) tuples, each an
    error: the figure would be drawn wrong or not at all."""
    out: list[tuple[str, str]] = []

    def bad(code: str, message: str) -> None:
        out.append((code, message))

    if blk.get("type") not in (*_CARTESIAN, "connected-scatter"):
        return out
    points = _chart_points(blk)
    words = [p["x"] for p in points if isinstance(p.get("x"), str)]
    if words:
        wrong = [w for w in words if _chart_date(w) is None]
        numbers = len(points) - len(words)
        if wrong or numbers:
            why = (
                f"{wrong[0]!r} is not one"
                if wrong
                else f"{numbers} of its {len(points)} points have a number instead"
            )
            bad(
                "chart-date-invalid",
                f"chart with type:{blk.get('type')} has dates as `x` and {why}, so no point can be "
                "placed. Write every x as `2025-09`, `2025-09-03` or `2025-09-03T14:30`; names "
                "belong in a bar chart's `label`.",
            )
    dated = bool(words)
    ctype = blk.get("type")
    drawn_as = _drawn_as(blk)
    if blk.get("y_scale") == "log" and drawn_as in _CARTESIAN:
        low = [v for p in points for v in (p.get("y"), p.get("lo")) if _is_number(v) and v <= 0]
        if low:
            bad(
                "chart-log-nonpositive",
                f"chart with type:{ctype} has y_scale:log and {len(low)} value(s) at or under zero "
                f"(the first is {low[0]:g}). A log axis has no place for them: the line breaks there. "
                "Leave `y_scale` out, or leave those points out.",
            )
    xs = [x for x in (_chart_place(p.get("x"), dated) for p in points) if x is not None]
    if "forecast_from" in blk and drawn_as in ("line", "area") and xs:
        start = _chart_place(blk["forecast_from"], dated)
        if start is None:
            kind = "a date" if dated else "a number"
            bad(
                "chart-forecast-invalid",
                f"`forecast_from` is {blk['forecast_from']!r}; this chart's x axis needs {kind} there.",
            )
        elif not min(xs) <= start < max(xs):
            bad(
                "chart-forecast-invalid",
                f"`forecast_from` {blk['forecast_from']!r} leaves nothing to dash: it is the last "
                "measured x, so points must stand on both sides of it.",
            )
    for p in points:
        ends = [k for k in ("lo", "hi") if p.get(k) is not None]
        if len(ends) == 1:
            bad(
                "chart-forecast-invalid",
                f"the point at x {p.get('x')!r} has `{ends[0]}` alone; a range needs both `lo` and `hi`.",
            )
            break
    crossed = [p for p in points if _is_number(p.get("lo")) and _is_number(p.get("hi")) and p["lo"] > p["hi"]]
    if crossed:
        bad(
            "chart-inverted-range",
            f"chart with type:{ctype} has a range written the wrong way round — x {crossed[0].get('x')!r}: "
            f"lo {crossed[0]['lo']} is above hi {crossed[0]['hi']}.",
        )
    return out


def _drawn_as(blk: dict) -> str:
    """The type a chart is drawn as, once its canonical form is resolved.
    Mirrors `_normaliseChartType` in renderer.js."""
    ctype, mode = str(blk.get("type") or "scatter"), blk.get("mode")
    if ctype == "plot":
        marks = _items(blk.get("marks"))
        return "area" if "area" in marks else "line" if "line" in marks else "scatter"
    if ctype == "arc":
        return "pie" if mode == "pie" else "donut"
    if ctype == "bar" and mode in ("stacked", "grouped"):
        return f"{mode}-bar"
    return ctype


def _chart_place(value: object, dated: bool) -> float | None:
    """`value` as a place on an x axis of dates or of numbers, or None.
    Mirrors `okuPlaceX` in chrome.js."""
    if dated:
        return _chart_date(value)
    return float(value) if _is_number(value) else None  # type: ignore[arg-type]  # _is_number narrows it


# The fields a chart takes beside its data, and the types that draw each.
# On any other type the field validates and nothing on the page shows it.
_STORY_TYPES: dict[str, tuple[str, ...]] = {
    "y_scale": ("line", "area", "scatter", "bubble", "quadrant"),
    "forecast_from": ("line", "area"),
    "annotate": ("line", "area", "scatter", "bubble", "quadrant", "bar", "stacked-bar", "grouped-bar"),
}
# Which things of a chart `highlight` can name: the payload field that
# holds them. `OKU_ITEM_FIELDS` in chrome.js is the same table; the x/y
# family, the radar and the bars are read below.
_HIGHLIGHT_FIELDS = {
    "donut": "slices",
    "pie": "slices",
    "waffle": "segments",
    "box-plot": "boxes",
    "bullet": "tracks",
    "slope": "items",
    "treemap": "tree",
    "sunburst": "tree",
    "ridgeline": "distributions",
    "violin": "distributions",
    "funnel": "stages",
    "sankey": "nodes",
    "network": "nodes",
    "arc-diagram": "nodes",
    "chord": "groups",
    "dot-plot": "rows",
    "lollipop": "rows",
    "pareto": "rows",
    "marimekko": "series",
    "stream": "series",
    "bump": "series",
    "horizon": "series",
    "polar-area": "sectors",
    "gantt": "tasks",
    "range-bar": "ranges",
    "population-pyramid": "sides",
}


def _highlight_names(blk: dict) -> list[str] | None:
    """Every name `highlight` could ask for on this chart, or None when its
    type has nothing to bring forward."""
    drawn_as = _drawn_as(blk)

    def names(items: object) -> list[str]:
        rows = [r for r in _items(items) if isinstance(r, dict)]
        return [str(r.get("label", r.get("id"))).strip() for r in rows if r.get("label", r.get("id"))]

    if drawn_as in ("stacked-bar", "grouped-bar"):
        return names(blk.get("series")) + [str(c).strip() for c in _items(blk.get("categories"))]
    if drawn_as == "bar":
        return names(blk.get("rows"))
    if drawn_as in (*_CARTESIAN, "connected-scatter", "radar"):
        found = names(blk.get("series"))
        if drawn_as == "radar":
            return found
        enc = blk.get("encoding") if isinstance(blk.get("encoding"), dict) else {}
        by = [enc.get("color"), enc.get("label")]
        found += [str(r[k]).strip() for r in _chart_points(blk) for k in by if k and r.get(k) is not None]
        return found if drawn_as == "connected-scatter" else found + names(_chart_points(blk))
    field = _HIGHLIGHT_FIELDS.get(drawn_as)
    if field is None:
        return None
    if field == "sides":
        return names([blk.get("left"), blk.get("right")])
    items = blk.get(field)
    return names(items.get("children") if isinstance(items, dict) else items)


def _annotate_issues(blk: dict) -> list[str]:
    """One message for each note with no place on this chart; the renderer
    leaves it out. Mirrors `okuNotes` in chrome.js."""
    drawn_as = _drawn_as(blk)
    if drawn_as not in _STORY_TYPES["annotate"]:
        return []
    bars = drawn_as.endswith("bar")
    out = []
    if bars:
        names = (
            [r.get("label") for r in _items(blk.get("rows")) if isinstance(r, dict)]
            if drawn_as == "bar"
            else _items(blk.get("categories"))
        )
        rows = {_fold_name(str(n)): i for i, n in enumerate(names)}
    points = [] if bars else _chart_points(blk)
    dated = bool(points) and all(_chart_date(p.get("x")) is not None for p in points)
    for i, note in enumerate(_items(blk.get("annotate"))):
        if not isinstance(note, dict):
            continue
        what = f"annotate[{i}] {str(note.get('text') or '')[:40]!r}"
        if note.get("x") is None and note.get("y") is None:
            out.append(f"{what} has neither `x` nor `y`, so it has no place and is not drawn.")
            continue
        places = note.get("x") if isinstance(note.get("x"), list) else [note.get("x")]
        for x in (x for x in places if x is not None):
            if bars:
                if _fold_name(str(x)) not in rows:
                    out.append(
                        f"{what} is at {x!r} and no bar has that label"
                        + (_did_you_mean(str(x), [str(n) for n in names]) or ".")
                        + " It is not drawn."
                    )
            elif _chart_place(x, dated) is None:
                kind = "a date, as the points are" if dated else "a number, as the points are"
                out.append(f"{what} is at x {x!r}; this axis needs {kind}. It is not drawn.")
        heights = note.get("y") if isinstance(note.get("y"), list) else [note.get("y")]
        if blk.get("y_scale") == "log" and any(_is_number(y) and y <= 0 for y in heights):
            out.append(f"{what} is at y {note.get('y')!r}, and a log axis has nothing at or under zero.")
    return out


def _fold_name(name: str) -> str:
    """A label as `highlight` and `annotate` compare it. The page's language
    decides whether `I` is a capital `i` or `ı`; either way it is no typo."""
    return name.strip().translate({0x130: "i", 0x131: "i"}).casefold()


def _highlight_issues(blk: dict) -> list[str]:
    """One message for each name in `highlight` that nothing carries."""
    known = _highlight_names(blk)
    if "highlight" not in blk or known is None:
        return []
    asked = blk["highlight"] if isinstance(blk["highlight"], list) else [blk["highlight"]]
    folded = {_fold_name(k) for k in known}
    return [
        f"`highlight` names {name!r} and nothing in the chart is called that."
        + (_did_you_mean(name, known) or f" It has: {', '.join(dict.fromkeys(known))}.")
        for name in asked
        if isinstance(name, str) and _fold_name(name) not in folded
    ]


def _chart_unused_fields(blk: dict) -> list[str]:
    """One message for each field this chart's type does not draw."""
    drawn_as = _drawn_as(blk)
    return [
        f"`{field}` does nothing on a chart with type:{blk.get('type')}; it is drawn on {', '.join(types)}."
        for field, types in _STORY_TYPES.items()
        if field in blk and drawn_as not in types
    ] + (
        [
            f"`highlight` does nothing on a chart with type:{blk.get('type')}: its colour is spent on an "
            "amount, or it has nothing named to choose between."
        ]
        if "highlight" in blk and _highlight_names(blk) is None
        else []
    )


def _chart_shape_issues(blk: dict) -> list[tuple[str, str]]:
    """Chart payload sanity by type — friendlier than the raw schema
    error. Returns (code, message) tuples."""
    out: list[tuple[str, str]] = []

    def bad(code: str, message: str) -> None:
        out.append((code, message))

    ctype = blk.get("type")
    known = _known_chart_types()
    if ctype is not None and known and ctype not in known:
        # A near match answers the question outright; without one the
        # author still needs the menu, and dropping it in favour of the
        # suggestion left them with less than before.
        near = _did_you_mean(ctype, known)
        menu = "" if near else f" Known: {', '.join(known)}."
        bad(
            "chart-unknown-type",
            f"chart type '{ctype}' is not supported.{near}{menu} "
            "`oku spec <type>` prints a payload for any of them.",
        )
        return out

    # Every chart needs data, and only 22 of the 53 types had a shape
    # check saying so. Measured by emptying each shipped example's main
    # data array: 12 types passed every gate, and dropping the key
    # entirely got 17 through — each rendering a box with nothing in it,
    # which is the one failure no linter was catching.
    #
    # One rule rather than 53: a chart with no populated collection
    # anywhere cannot draw, whatever its type. Scalars alone are never
    # enough — even a gauge carries `zones`.
    if ctype is not None and not any(
        isinstance(v, (list, dict)) and len(v) > 0 for k, v in blk.items() if k not in ("k", "type")
    ):
        bad(
            "chart-no-data",
            f"chart with type:{ctype} carries no data — every collection in it is empty or absent, "
            "so it renders as an empty box. `oku spec "
            f"{ctype}` prints a payload with the right shape.",
        )
    if ctype == "bar":
        if not blk.get("rows"):
            bad("chart-bar-missing-rows", "chart with type:bar requires a `rows` array.")
    elif ctype in ("scatter", "line", "area", "bubble", "quadrant"):
        if not blk.get("series") and not blk.get("data"):
            bad(
                "chart-cartesian-missing-series",
                f"chart with type:{ctype} requires a `series` array, or its points as `data`.",
            )
        if ctype == "quadrant" and not blk.get("quadrants"):
            bad(
                "chart-quadrant-missing-quadrants",
                "chart with type:quadrant requires a `quadrants` object ({x, y, labels?}).",
            )
    elif ctype in ("stacked-bar", "grouped-bar"):
        if not blk.get("categories"):
            bad(
                "chart-multi-bar-missing-categories",
                f"chart with type:{ctype} requires a `categories` array.",
            )
        if not blk.get("series"):
            bad("chart-multi-bar-missing-series", f"chart with type:{ctype} requires a `series` array.")
    elif ctype in ("donut", "pie"):
        if not blk.get("slices"):
            bad("chart-donut-missing-slices", f"chart with type:{ctype} requires a `slices` array.")
    elif ctype == "heatmap":
        if not blk.get("cells"):
            bad("chart-heatmap-missing-cells", "chart with type:heatmap requires a `cells` 2D array.")
    elif ctype == "sparkline":
        if not blk.get("values"):
            bad("chart-sparkline-missing-values", "chart with type:sparkline requires a `values` array.")
    elif ctype == "waffle":
        if not blk.get("segments"):
            bad("chart-waffle-missing-segments", "chart with type:waffle requires a `segments` array.")
    elif ctype == "gauge":
        if blk.get("value") is None or blk.get("max") is None:
            bad("chart-gauge-missing-fields", "chart with type:gauge requires `value` and `max`.")
    elif ctype == "radar":
        if not blk.get("axes") or not blk.get("series"):
            bad("chart-radar-missing-fields", "chart with type:radar requires `axes` and `series`.")
    elif ctype == "box-plot":
        if not blk.get("boxes"):
            bad("chart-boxplot-missing-boxes", "chart with type:box-plot requires a `boxes` array.")
    elif ctype == "bullet":
        if not blk.get("tracks"):
            bad("chart-bullet-missing-tracks", "chart with type:bullet requires a `tracks` array.")
    elif ctype == "slope":
        if not blk.get("items"):
            bad("chart-slope-missing-items", "chart with type:slope requires an `items` array.")
    elif ctype == "histogram":
        if not blk.get("bins"):
            bad(
                "chart-histogram-missing-bins",
                "chart with type:histogram requires a `bins` array of {lo, hi, count}.",
            )
    elif ctype == "calendar-heatmap":
        if not blk.get("date_values"):
            bad(
                "chart-calendar-missing-date-values",
                "chart with type:calendar-heatmap requires a `date_values` object (YYYY-MM-DD → number).",
            )
    elif ctype == "treemap":
        if not blk.get("tree"):
            bad(
                "chart-treemap-missing-tree",
                "chart with type:treemap requires a `tree` array of {label, value}.",
            )
    elif ctype == "ridgeline":
        if not blk.get("distributions"):
            bad(
                "chart-ridgeline-missing-distributions",
                "chart with type:ridgeline requires a `distributions` array.",
            )
    elif ctype == "funnel":
        if not blk.get("stages"):
            bad("chart-funnel-missing-stages", "chart with type:funnel requires a `stages` array.")
    elif ctype in ("sankey", "network"):
        if not blk.get("nodes") or not blk.get("links"):
            bad(
                "chart-graph-missing-payload",
                f"chart with type:{ctype} requires both `nodes` and `links` arrays.",
            )
    elif ctype in ("scatter-matrix", "parallel-coordinates"):
        if not blk.get("variables") or not blk.get("records"):
            bad(
                "chart-multivariate-missing-payload",
                f"chart with type:{ctype} requires both `variables` and `records` arrays.",
            )
    elif ctype == "chord":
        if not blk.get("groups") or not blk.get("matrix"):
            bad(
                "chart-chord-missing-payload",
                "chart with type:chord requires both `groups` and `matrix` (N×N flow matrix).",
            )
    elif ctype == "geo":
        if not blk.get("regions"):
            bad(
                "chart-geo-missing-regions",
                "chart with type:geo requires a `regions` array of {id, value, label?}.",
            )

    flipped: list[str] = []
    if ctype in _CHART_ORDERED_PAIRS:
        key, pairs = _CHART_ORDERED_PAIRS[ctype]
        for i, row in enumerate(_items(blk.get(key))):
            if not isinstance(row, dict):
                continue
            for lower, upper in pairs:
                a, b = row.get(lower), row.get(upper)
                if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a > b:
                    who = row.get("label") or row.get("date") or f"{key}[{i}]"
                    flipped.append(f"{who}: {lower} {a} is above {upper} {b}")
    elif ctype == "bullet":
        # A bullet's pairs sit one level down, in each track's zones.
        for i, track in enumerate(_items(blk.get("tracks"))):
            for j, zone in enumerate(_items(track.get("zones")) if isinstance(track, dict) else []):
                a, b = (zone.get("from"), zone.get("to")) if isinstance(zone, dict) else (None, None)
                if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a > b:
                    who = track.get("label") or f"tracks[{i}]"
                    flipped.append(f"{who} zones[{j}]: from {a} is above to {b}")
    if flipped:
        # One line per offending row would bury the page report under a
        # 900-bin histogram; the first two say what the mistake is and
        # the count says how far it goes.
        more = f" (+{len(flipped) - 2} more)" if len(flipped) > 2 else ""
        bad(
            "chart-inverted-range",
            f"chart with type:{ctype} has a range written the wrong way round — "
            f"{'; '.join(flipped[:2])}{more}. The kit draws the pair in order, "
            "so the figure looks right and reads wrong.",
        )
    return out


def _nearest_kit_json(start: Path, root: Path) -> Path | None:
    """The `kit.json` a page sitting in `start` reads, bounded by `root`.

    Bounded deliberately. `_tree_defaults` walks to the filesystem root
    because a page has to build wherever it sits, but a CHECK that
    reports a file above the tree it was pointed at is reporting on a
    project nobody asked it about — and on a machine where the home
    directory happens to carry one, on a file the author has never seen.
    """
    try:
        start = start.resolve()
        stop = root.resolve()
    except OSError:
        return None
    if start != stop and stop not in start.parents:
        here = start / "kit.json"
        return here if here.is_file() else None
    for d in (start, *start.parents):
        candidate = d / "kit.json"
        if candidate.is_file():
            return candidate
        if d == stop:
            break
    return None


def _unknown_style(asked: object) -> str | None:
    """What to say about a `style` the kit does not have, or None."""
    names = [style["name"] for style in kit_styles()]
    if asked is None or asked in names:
        return None
    return (
        f"style '{asked}' is not one the kit has.{_did_you_mean(str(asked).lower(), names)} "
        f"It is ignored: the page takes its tree's style, or {names[0]}. "
        f"The styles are {', '.join(names)}."
    )


def _kit_json_issues(path: Path) -> list[tuple[str, str]]:
    """Every way a `kit.json` disagrees with the schema describing it,
    as `(where, message)` pairs for the caller to file under one code.

    This is the one file in a tree that nothing validated. It is not a
    page, so the schema pass never reached it, and it sits on the
    exclusion list `find_json_pages` keeps so that a stray
    `package.json` beside a docs tree cannot break a build — an
    exclusion that took the kit's own config with it.

    What that costs is silence rather than a crash: every reader of this
    file in this module is a `data.get("key")` with a default behind it,
    so a misspelled key is not an error anywhere. `personalisation` for
    `personalization` leaves every `{{placeholder}}` on every page of
    the tree unfilled, and says nothing — not in the CLI, not in the
    browser console, not under `oku check --strict`.

    Unknown keys are reported here rather than left to the schema's own
    `additionalProperties: false`, because jsonschema words that as
    "Additional properties are not allowed ('personalisation' was
    unexpected)", which names the typo without naming the spelling that
    would have worked. Everything else IS left to the schema: a second
    hand-written set of type rules is a second authority waiting to
    disagree with the first.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        # `json-parse-failed` reports this one, at error severity, and
        # reporting it twice would put the same file on two lines under
        # two codes.
        return []
    if not isinstance(data, dict):
        return [
            (
                "(file)",
                f"kit.json holds a {type(data).__name__}, not an object. Every setting is read "
                "off a JSON object, so the whole file is ignored and the tree builds on "
                "defaults.",
            )
        ]

    known = _known_kit_keys()
    if not known:  # no schema in this install; nothing to check against
        return []
    out: list[tuple[str, str]] = []
    for key in sorted(data):
        if key in known:
            continue
        near = _did_you_mean(key, known)
        out.append(
            (
                key,
                f"kit.json key '{key}' is not one the kit reads.{near} Every key in this file "
                "is read with a default behind it, so a misspelling is not an error — it is "
                "the setting silently not applying. `oku spec kit` lists them.",
            )
        )

    try:
        import jsonschema as _js  # type: ignore
    except ImportError:
        return out  # same soft-fail as the page schema pass
    schema = _load_kit_schema()
    try:
        validator = _js.validators.validator_for(schema)(schema)
    except _js.SchemaError:
        return out
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
        if err.validator == "additionalProperties" and not err.path:
            continue  # named above, with the spelling that would have worked
        where = ".".join(str(part) for part in err.path) or "(file)"
        out.append(
            (
                where,
                f"kit.json: {err.message} The kit reads this key with a fallback behind it, so "
                "a value of the wrong shape is dropped in silence rather than refused.",
            )
        )
    return out


def _items(value: object) -> list:
    """`value` when it is a list, else nothing to walk. A field of the wrong
    type is the schema check's to report; a rule after it that iterates
    the field anyway crashed the whole check instead — `"rows": 3` in a
    table fence ended `oku check` with a TypeError and said nothing about
    the page, and an editor checking a half-typed fence lost every finding."""
    return value if isinstance(value, list) else []


def check_pages(
    pages: list, root: Path, kit_dir: Path | None = None, *, schema_for: set[Path] | None = None
) -> list[dict]:
    """Run the full lint pass and return a list of issue dicts.

    Each issue: {path: Path, severity: str, code: str, where: str, message: str}
    severity is one of 'error' | 'warning' | 'info'.

    `schema_for` limits schema validation to those pages (None: every
    page). Validation is per page and most of the cost — 1.55 of 1.97 s
    profiled over this repo's docs — so a caller that reports on one page
    validates that one, and still lints the rest for what the page's own
    findings depend on: the anchors its links land on, its original's
    anchors, the accents beside it.
    """
    if kit_dir is None:
        kit_dir = KIT_DIR
    issues: list[dict] = []

    def add(p: Path, severity: str, code: str, where: str, message: str, line: int | None = None) -> None:
        # `line` is for findings that sit at a point INSIDE a block — a
        # link halfway down a prose chunk. Without it the block's own
        # line is used, which is right for a typed fence and can be
        # hundreds of lines off for prose on a page with few fences.
        issues.append(
            {
                "path": p,
                "severity": severity,
                "code": code,
                "where": where,
                "message": message,
                "_line": line,
            }
        )

    # 1. Schema validation — surfaces shape errors before anything else.
    if _HAS_JSONSCHEMA:
        validated = pages if schema_for is None else [pg for pg in pages if pg[0] in schema_for]
        for p, err in validate_pages(validated):
            add(p, "error", "schema", "(root)", err)

    # Load glossary + extref registries once — every domain, which is
    # the haystack for "it is in a domain you did not activate". The
    # slice a page can actually reach is cut per kit.json below.
    glossary = _load_registry(kit_dir, "glossary")
    extrefs = _load_registry(kit_dir, "extrefs")
    # Whether a missing grammar is worth saying anything about. With no
    # vendored Prism the pages load every component from the CDN, so
    # nothing is missing and a rule reading the empty directory would
    # report every fence on the page — the same stand-down the gitignore
    # walk makes where it cannot know better.
    local_prism = (vendor_dir() / "prism" / "prism.min.js").exists()
    active_by_kit: dict[Path | None, tuple] = {}

    # 2. Stray demo pages — `<thing>-demo.{html,json}` is forbidden;
    # primitive examples live inline in reference.json.
    for p, _data in pages:
        stem = p.stem
        if stem.endswith("-demo") and stem != "markdown-demo":
            add(
                p,
                "error",
                "stray-demo",
                "(filename)",
                f"Demo page '{p.name}' is forbidden — fold the example into docs/primitives.json instead.",
            )

    # Anchors and link destinations are collected per page here and
    # resolved after the loop, because a link can cross pages and the
    # target's anchors are not known until every page has been read.
    anchors_by_page: dict[Path, set[str]] = {}
    links_by_page: dict[Path, list[tuple[str, str]]] = {}
    # (page, block index) of every table or chart whose `src` read nothing.
    data_failed: set[tuple[Path, int]] = set()

    # Per-page passes — every rule below reads the v2 shape (k/t/m/b).
    # Legacy v1 pages are shimmed through _v1_to_v2 first so the lint
    # surface is format-independent: a page authored as markdown, v2
    # JSON, or v1 JSON gets the same rules.
    for p, page in pages:
        if isinstance(page, dict) and page.get("kind") == "page" and "k" not in page:
            # Deprecated kinds exist only in the v1 vocabulary and the
            # shim silently drops them — flag BEFORE shimming.
            def _walk_v1(blocks, path):
                for i, blk in enumerate(blocks):
                    if not isinstance(blk, dict):
                        continue
                    kind = blk.get("kind")
                    here = f"{path}[{i}]:kind={kind}"
                    if kind in _DEPRECATED_KINDS:
                        add(
                            p,
                            "error",
                            "deprecated-kind",
                            here,
                            f"Block kind '{kind}' is no longer supported. Migrate to: {_DEPRECATED_KINDS[kind]}.",
                        )
                    if kind == "section":
                        _walk_v1(blk.get("blocks") or [], here + ".blocks")
                    elif kind == "info-tip":
                        _walk_v1(blk.get("content") or [], here + ".content")

            _walk_v1(page.get("blocks") or [], "blocks")
            page = _v1_to_v2(page)
        meta = page.get("m") if isinstance(page.get("m"), dict) else {}
        body = page.get("b") or []

        # Pages materialised from repo markdown without front-matter
        # (README, CHANGELOG, CLAUDE and friends) carry author-owned
        # prose verbatim; the process-breadcrumb rule is meant for
        # hand-authored kit pages, so it is skipped for those. All
        # structural rules still apply.
        is_materialised = meta.get("_materialised_by") == "oku-init"

        # And a page whose SUBJECT is a history says so. The rule above
        # scopes itself by who wrote the prose, which is the wrong
        # question for a hand-authored measurement report correcting an
        # earlier round: every citation of that round raised a warning,
        # `oku check --strict` exited 1, and the only way past it was to
        # rewrite each citation into a date — losing the reference the
        # reader needs. Observed at 29 warnings on one document, all on
        # correct prose.
        #
        # Narrow on purpose. It exempts this rule on this page, and
        # nothing else: `placeholder-text` still fires, and a tree-wide
        # switch was not added because it would silently exempt pages
        # written later, from a file nobody opens while writing prose.
        documents_history = meta.get("documents_history") is True

        seen_ids: dict[str, int] = {}
        # (where, id, line, `in` domain) — the last two are None for the
        # link form, which has no line of its own and cannot be qualified.
        gloss_refs: list[tuple[str, str, int | None, str | None]] = []
        file_refs: list[tuple[str, str, int | None]] = []
        code_spans: list[tuple[str, str, int | None]] = []
        extref_refs: list[tuple[str, str, int | None, str | None]] = []
        link_refs: list[tuple[str, str, int | None]] = []
        # `[](#id)`: a link with no words, which the renderer fills with
        # "Figure 3" or a section's title. Kept apart from link_refs
        # because a dangling one is not a dead link — it is a sentence
        # with a hole in it — and gets its own code.
        xref_refs: list[tuple[str, str, int | None]] = []
        asset_refs: list[tuple[str, str, int | None]] = []
        # The ones an island's own markup asks for. A markdown image is a
        # link to the pass below, a path inside a `<script>` is a string
        # being built, and a typed block's HTML is a sample.
        island_refs: set[tuple[str, str]] = set()
        # One island stack for the whole page, because a typed fence cuts
        # one markdown document into several `b[]` strings and an island
        # opened before the fence is closed after it. Scanning each string
        # from empty reported that island as never closed, at error
        # severity, which refused to build every other page in the tree
        # too. The renderer carries the same state across the same
        # boundary; these two describe one document and must agree.
        island_open: list[tuple[str, int]] = []
        # Footnote / link-reference definitions resolve page-wide, so they
        # are collected before any string is linted.
        fn_defs, link_defs = _md_reference_definitions([b for b in body if isinstance(b, str)])
        for where, lineno, jump in _md_heading_level_skips(body):
            add(
                p,
                "warning",
                "heading-level-skip",
                f"{where} line {lineno}",
                f"Heading jumps {jump} — a level was skipped, which breaks the document outline for "
                "screen readers and for the on-page TOC.",
            )

        block_starts = _PAGE_BLOCK_LINES.get(p) or {}
        for idx, blk in enumerate(body):
            where = f"b[{idx}]"
            # Every line number the string passes report is relative to
            # the START OF THE BLOCK, and a block boundary is invisible
            # in the source — the author sees one file. Printed raw, the
            # number looks precise and points somewhere else; on the
            # probe that found this, a fence on file line 10 was reported
            # as line 5. `base` is what converts them.
            base = block_starts.get(idx)

            def _abs(rel: int | None, _base: int | None = None) -> int | None:
                _base = base if _base is None else _base
                return _base + rel - 1 if (_base and rel) else None

            # Through `_asset_hrefs` rather than a second set of regexes,
            # so the check reports exactly what the build would publish.
            # A page-level scan would lose the block, and the block is
            # how an author finds the reference in a long file.
            if isinstance(blk, str):
                markup = _MD_IMAGE_RE.sub("", _SCRIPT_ELEMENT_RE.sub("", _strip_code(blk)))
                _sub_html_assets(markup, lambda h, _w=where: island_refs.add((_w, h)))
            for href in _asset_hrefs(blk):
                pos = blk.find(href) if isinstance(blk, str) else -1
                asset_refs.append((where, href, _abs(blk[:pos].count("\n") + 1) if pos >= 0 else None))

            # A table or chart reading its rows from a file. The carried
            # page already holds them; this asks the same loader again so
            # what it reports is what the build inlined.
            for data_blk in _data_blocks(blk):
                fill, data_issues = load_block_data(data_blk, p)
                if not fill:
                    data_failed.add((p, idx))
                here = f"{where} {data_blk.get('k')} src={data_blk.get('src')}"
                for _severity, code, message in data_issues:
                    if code == "data-missing":
                        add(p, "error", "data-missing", here, message, line=base)
                    elif code == "data-outside":
                        add(p, "error", "data-outside", here, message, line=base)
                    elif code == "data-unreadable":
                        add(p, "error", "data-unreadable", here, message, line=base)
                    elif code == "data-over-cap":
                        add(p, "error", "data-over-cap", here, message, line=base)
                    else:
                        add(p, "warning", "data-shape", here, message, line=base)
                twice = [key for key in fill if key in data_blk and data_blk[key] != fill[key]]
                if twice:
                    add(
                        p,
                        "error",
                        "data-twice",
                        here,
                        f"The payload writes {', '.join(twice)} inline and also names '{data_blk.get('src')}' "
                        "for it. One source per fact: keep the file and drop the inline rows, or drop src.",
                        line=base,
                    )

            # A grammar the kit does not carry is a failed request in the
            # reader's console and a block that renders as plain text —
            # the autoloader points at the vendored components and cannot
            # fall back to the CDN per language. Only a real Prism
            # grammar is reported: ```text asks for nothing the kit could
            # have carried, and a rule that named it would fire on
            # correct prose. The build fetches what it finds here, so
            # this fires where that could not happen — no network, or a
            # tree checked before it was built.
            for lang, rel in _code_langs(blk) if local_prism else []:
                missing = [i for i in prism_components_needed([lang]) if not prism_component_path(i).exists()]
                if not missing:
                    continue
                need = "" if missing == [lang.strip().lower()] else f" (needs {', '.join(missing)})"
                add(
                    p,
                    "warning",
                    "code-lang-missing",
                    f"{where} line {_abs(rel)}" if _abs(rel) else where,
                    f"```{lang} is a Prism grammar the kit does not carry{need}, so the block renders "
                    "as plain text. `oku build` or `oku vendor` fetches it once, with a network.",
                    line=_abs(rel),
                )

            if isinstance(blk, str):
                # 3. Markdown-string passes: strict-GFM subset, HTML
                # island audit, unlifted fences, process prose.
                str_issues, heading_ids, gloss, x_refs, element_refs = _lint_md_string(
                    blk,
                    skip_prose=is_materialised,
                    skip_history=documents_history,
                    open_els=island_open,
                    abs_line=_abs,
                )
                str_issues = str_issues + _lint_md_reference_forms(blk, fn_defs, link_defs)
                str_issues += _image_pair_issues(blk, p.parent) + _code_fence_issues(blk)
                for severity, code, loc, message in str_issues:
                    m_line = re.search(r"\bline (\d+)", loc or "")
                    if code == "island-unclosed":
                        # Already page-absolute. The island stack is
                        # carried across blocks, so the line a tag opened
                        # on belongs to whichever block that was, and it
                        # was resolved there — re-resolving it here would
                        # measure it from the wrong start.
                        absolute = int(m_line.group(1)) if m_line else None
                        shown = loc
                    else:
                        absolute = _abs(int(m_line.group(1))) if m_line else None
                        shown = re.sub(r"\bline \d+", f"line {absolute}", loc) if absolute else loc
                    add(p, severity, code, f"{where} {shown}", message, line=absolute)
                for lineno, hid in [*heading_ids, *_md_math_fence_ids(blk), *_md_image_caption_ids(blk)]:
                    if hid in seen_ids:
                        add(
                            p,
                            "error",
                            "duplicate-anchor",
                            f"{where} line {_abs(lineno) or lineno}",
                            f"Section / heading id '{hid}' already used in this page. Ids are "
                            "document-global, so the second one is unreachable — every link and "
                            "TOC entry lands on the first. Pin a distinct id with {#other-id}.",
                            line=_abs(lineno),
                        )
                    seen_ids[hid] = seen_ids.get(hid, 0) + 1
                gloss_refs.extend((where, t, _abs(lineno), None) for t, lineno in gloss)
                extref_refs.extend((where, x, _abs(lineno), None) for x, lineno in x_refs)
                for kind, ident, in_dom, lineno in element_refs:
                    (gloss_refs if kind == "glossary" else extref_refs).append(
                        (where, ident, _abs(lineno), in_dom)
                    )
                # Exact line per link: a prose block runs from one typed
                # fence to the next, so on a page with few fences it can
                # be the whole document, and the block's own line would
                # be hundreds of lines from the link that is wrong.
                scrubbed = _INLINE_CODE_RE.sub("", _md_fence_mask(blk))
                for m in _MD_LINK_TARGET_RE.finditer(scrubbed):
                    link_refs.append((where, m.group(1), _abs(scrubbed[: m.start()].count("\n") + 1)))
                # `[words][label]` goes where its definition says.
                for rel, line in enumerate(scrubbed.split("\n"), 1):
                    if defined := _MD_LINK_DEF_RE.match(line):
                        link_refs.append((where, defined.group(2), _abs(rel)))
                for m in _MD_XREF_RE.finditer(scrubbed):
                    xref_refs.append((where, m.group(1), _abs(scrubbed[: m.start()].count("\n") + 1)))
                for m in _MD_FILE_REF_RE.finditer(scrubbed):
                    file_refs.append((where, m.group(1).strip(), _abs(scrubbed[: m.start()].count("\n") + 1)))
                code_spans.extend((where, text, _abs(rel)) for rel, text in _md_code_spans(blk))
                continue
            if not isinstance(blk, dict):
                add(p, "error", "invalid-block", where, "Block must be a markdown string or a typed object.")
                continue

            kind = blk.get("k")
            where = f"{where}:k={kind}"

            # A figure's `id` is an anchor like a heading's, in the same
            # namespace — renderer.js puts it on the figure — so it lands
            # in the same set, and a clash with a heading is the same
            # defect a clash between two headings is.
            fid = blk.get("id")
            if kind in _NUMBERED_KINDS and isinstance(fid, str) and fid.strip():
                fid = fid.strip()
                if fid in seen_ids:
                    add(
                        p,
                        "error",
                        "duplicate-anchor",
                        where,
                        f"Figure id '{fid}' is already used on this page. Ids are document-global, so "
                        "every reference to it lands on the first one. Give this figure another id.",
                        line=base,
                    )
                seen_ids[fid] = seen_ids.get(fid, 0) + 1

            # 4. Deprecated / unknown kinds — flag with migration pointer.
            if kind in _DEPRECATED_KINDS:
                add(
                    p,
                    "error",
                    "deprecated-kind",
                    where,
                    f"Block kind '{kind}' is no longer supported. Migrate to: {_DEPRECATED_KINDS[kind]}.",
                )
            elif kind and kind not in _KNOWN_BLOCK_KINDS:
                add(
                    p,
                    "error",
                    "unknown-kind",
                    where,
                    f"Unknown block kind '{kind}'.{_did_you_mean(kind, _KNOWN_BLOCK_KINDS)} "
                    f"Known: {sorted(_KNOWN_BLOCK_KINDS)}. `oku spec <kind>` prints a payload.",
                )

            # 5. Code blocks should declare a language (Prism + the
            # language pill need it).
            if kind == "code" and not blk.get("language"):
                add(
                    p,
                    "info",
                    "code-no-language",
                    where,
                    "Code block has no `language` field; Prism syntax highlighting and the language pill are skipped.",
                )

            if kind in ("code", "annotated-code"):
                for message in _annotated_code_issues(blk):
                    add(p, "warning", "code-info", where, message, line=base)

            # 5b. A display formula KaTeX will refuse draws as an error
            # in place; say so here, at the fence's line.
            if kind == "math":
                tex = blk.get("tex")
                for severity, code, message in _tex.math_issues(tex if isinstance(tex, str) else ""):
                    add(p, severity, code, where, f"```math: {message}", line=base)

            # 5c. A step that names a box or an arrow the diagram does not
            # have lights nothing, and the page says nothing about it.
            if kind == "diagram":
                src = blk.get("src")
                found = _diagram_steps.step_issues(src if isinstance(src, str) else "", blk.get("steps"))
                for severity, code, message in found:
                    add(p, severity, code, where, message, line=base)

            # 6. Chart shape sanity by type.
            if kind == "chart":
                for code, message in _chart_shape_issues(blk):
                    add(p, "error", code, where, message)
            for here, one in _charts_in(blk, where):
                for code, message in _chart_axis_issues(one):
                    add(p, "error", code, here, message)
                for message in _chart_unused_fields(one):
                    add(p, "warning", "chart-field-unused", here, message)
                for message in _highlight_issues(one):
                    add(p, "error", "chart-highlight-unknown", here, message)
                for message in _annotate_issues(one):
                    add(p, "error", "chart-note-unplaced", here, message)

            # 6b. Layout primitives with an empty collection render to
            # nothing at all — zero height, no message, no console
            # warning. The author sees a gap and has to guess. Charts
            # are already covered by the shape checks above.
            for empty_kind, field in (
                ("kpi-grid", "tiles"),
                ("step-flow", "steps"),
                ("timeline", "events"),
                ("compare-grid", "cards"),
                # `panels`, not `charts`: it is what `$defs/chart-grid`
                # requires and what `_renderChartGrid` iterates. Keyed on
                # `charts`, this fired on every correctly-authored grid.
                ("chart-grid", "panels"),
            ):
                if kind == empty_kind and not blk.get(field):
                    add(
                        p,
                        "error",
                        f"empty-{empty_kind}",
                        where,
                        f"{empty_kind} has no `{field}`; it renders as a zero-height gap.",
                    )
            flat = _flattened_panels(blk) if kind == "chart-grid" else []
            if flat:
                add(
                    p,
                    "warning",
                    "chart-grid-flattened",
                    where,
                    "Drawn flat on the scale the panels share: "
                    + ", ".join(
                        f"panels[{idx}] {label!r} uses {share:.1%} of it" for idx, label, share in flat
                    )
                    + '. For panels in different units write `"scales":"separate"`; '
                    'if the flat panel is the point, write `"scales":"shared"`.',
                )
            for message in _table_show_issues(blk):
                add(p, "warning", "table-show", where, message, line=base)

            # A table carries its rows either in `rows` or under
            # `groups[].rows`, and counting only the first reported every
            # grouped table on the page as empty.
            if kind == "table":
                n_rows = len(_items(blk.get("rows")))
                for grp in _items(blk.get("groups")):
                    n_rows += len(_items(grp.get("rows"))) if isinstance(grp, dict) else 0
                if not n_rows and not blk.get("headers"):
                    # No columns and no rows: the renderer emits a
                    # `<table>` with nothing inside it. There is no empty
                    # state this could be — unlike the header-only case
                    # below, which is one.
                    add(
                        p,
                        "error",
                        "empty-table",
                        where,
                        "Table has neither `headers` nor rows; it renders as an empty table element.",
                    )
                elif not n_rows:
                    add(
                        p,
                        "info",
                        "empty-table",
                        where,
                        "Table has headers but no rows — intentional as an empty state, a mistake otherwise.",
                    )

            # Prose nested inside typed payloads (step bodies, card
            # bodies, table cells, …) is markdown too — same glossary /
            # ext-ref resolution and process-prose rules.
            link_refs.extend((where, h, None) for h in _iter_block_hrefs(blk))
            for s in _iter_block_strings(blk):
                for _lineno, eq_id in _md_math_fence_ids(s):
                    seen_ids[eq_id] = seen_ids.get(eq_id, 0) + 1
                s_refs = _INLINE_CODE_RE.sub("", s)
                gloss_refs.extend((where, t, None, None) for t in _MD_GLOSS_REF_RE.findall(s_refs))
                extref_refs.extend((where, x, None, None) for x in _MD_EXTREF_REF_RE.findall(s_refs))
                link_refs.extend((where, h, None) for h in _MD_LINK_TARGET_RE.findall(s_refs))
                xref_refs.extend((where, x, base) for x in _MD_XREF_RE.findall(s_refs))
                file_refs.extend((where, f, None) for f in _MD_FILE_REF_RE.findall(s_refs))
                code_spans.extend((where, text, None) for _rel, text in _md_code_spans(s))
                for _off, tex, _display in _tex.inline_math_spans(_mask_code_spans(s)) if "$" in s else []:
                    for severity, code, message in _tex.math_issues(tex):
                        add(p, severity, code, where, f"${tex[:40]}: {message}", line=base)
                if not is_materialised:
                    # `s_refs` already has the code spans out. Prose in a
                    # step body, a card, a KPI label or a table cell is
                    # prose an author writes and a reader reads, and it
                    # was reached by every content rule but this one — so
                    # a `TODO` left in a paragraph was reported and the
                    # same `TODO` left in the card beside it shipped.
                    ph = _PLACEHOLDER_RE.search(s_refs)
                    if ph:
                        add(p, "warning", "placeholder-text", where, _placeholder_message(ph.group(0)))
                if not is_materialised and not documents_history:
                    for pat in _FORBIDDEN_PROSE_PATTERNS:
                        m = pat.search(s)
                        if m:
                            add(
                                p,
                                "warning",
                                "process-breadcrumb",
                                where,
                                _process_breadcrumb_message(m.group(0)),
                            )
                            break

        # Every block walked: whatever an island still has open now is
        # open at the end of the document, which is the one place the
        # renderer cannot carry it any further either.
        for tag, opened_at in island_open:
            add(
                p,
                "error",
                "island-unclosed",
                f"b[0] line {opened_at}",
                f"HTML island <{tag}> is never closed in this page. Everything after it is "
                f"written inside it — add the matching </{tag}>.",
                line=opened_at,
            )
        island_open.clear()

        anchors_by_page[p] = set(seen_ids)
        dangling = set()
        for where, ident, ref_line in xref_refs:
            if unquote(ident) in seen_ids:
                continue
            dangling.add(ident)
            add(
                p,
                "error",
                "xref-dangling",
                f"{where} #{ident}",
                f"`[](#{ident})` refers to nothing on this page, so the sentence shows `#{ident}` where "
                'it meant to say "Figure N" or a section\'s title. Give the figure that id '
                '(`"id"` in its payload, `*Caption* {#id}` under a mermaid fence, or ```math {#id} on a '
                "formula), or fix the reference." + _did_you_mean(ident, set(seen_ids)),
                line=ref_line,
            )
        links_by_page[p] = [r for r in link_refs if not (r[1].startswith("#") and r[1][1:] in dangling)]

        for severity, code, cite_where, message, cite_line in _citation_issues(
            # A file nobody wrote as a kit page owes the kit no sources.
            [] if is_materialised else body,
            block_starts,
            link_defs,
        ):
            add(p, severity, code, cite_where, message, line=cite_line)

        # 8. Glossary + ext-ref resolution — every inline reference
        # must land on an entry the RUNTIME will find, which is the
        # project's active domains plus its own additions, not every
        # file under kit/glossary/. The same kit.json the standalone
        # bundle is built from (`find_kit_json`), unless a nearer one
        # sits above the page.
        page_kit = _nearest_kit_json(p.parent, root) or find_kit_json(root)
        if page_kit not in active_by_kit:
            active_by_kit[page_kit] = (
                _active_registry(glossary, "glossary", page_kit),
                _active_registry(extrefs, "extrefs", page_kit),
            )
        (active_gloss, gloss_domains), (active_x, x_domains) = active_by_kit[page_kit]
        # Severity and code lead each row, because that is the shape
        # `test_authority_agreement` reads an emitted code out of: a code
        # reached only through a loop variable is one the severity table
        # in docs/cli.md is then told nothing emits.
        for severity, code, kind, prefix, refs, full, unqualified in (
            (
                "warning",
                "unresolved-glossary",
                "glossary",
                "#g/",
                gloss_refs,
                glossary,
                (active_gloss, gloss_domains),
            ),
            ("warning", "unresolved-extref", "extrefs", "#x/", extref_refs, extrefs, (active_x, x_domains)),
        ):
            for where, ident, ref_line, in_dom in refs:
                index, domains = (
                    _active_registry(full, kind, page_kit, only=in_dom) if in_dom else unqualified
                )
                if ident.lower() in index:
                    continue
                add(
                    p,
                    severity,
                    code,
                    f"{where} {prefix}{ident}" + (f' in="{in_dom}"' if in_dom else ""),
                    _why_unresolved(kind, ident, full, domains, only=in_dom) + _did_you_mean(ident, index),
                    line=ref_line,
                )

        # 8b. File references. The chip renders and copies whatever
        # happens here — the point of the check is that a preview which
        # will not open is reported at build time rather than found by
        # a reader clicking it.
        for where, href, ref_line in file_refs:
            target, status, key, at_line, at_end = resolve_file_line(href, p)
            if status == "missing":
                add(
                    p,
                    "warning",
                    "filepath-missing",
                    f"{where} #f/{href}",
                    f"No file at '{href}' — tried it against this page's directory and against "
                    "the project root. The chip renders and copies the path; nothing opens.",
                    line=ref_line,
                )
                continue
            if status == "outside":
                add(
                    p,
                    "warning",
                    "filepath-outside",
                    f"{where} #f/{href}",
                    f"'{href}' resolves to {target}, outside the project root "
                    f"({project_root_for(p.parent)}). A page carries the bytes of the files it "
                    "previews, so a reference reaching past the project would publish them; "
                    "this one renders as a path to copy and nothing else.",
                    line=ref_line,
                )
                continue
            if target is not None and _SECRET_FILE_RE.match(target.name):
                add(
                    p,
                    "warning",
                    "filepath-secret",
                    f"{where} #f/{href}",
                    f"'{target.name}' is a name secrets are kept under, and a chip carries the file's "
                    "whole contents into every built page. Write the path in a code span instead.",
                    line=ref_line,
                )
            payload = _file_ref_payload(key, p)
            if at_line is not None:
                lines = payload.get("lines")
                why = None
                if at_end is not None and at_end < at_line:
                    why = f"the range ends at {at_end}, before it starts at {at_line}"
                elif payload.get("kind") not in ("text", "markdown"):
                    why = f"'{key}' is {payload.get('kind', 'not text')}, which has no lines"
                elif lines is not None and max(at_line, at_end or 0) > lines:
                    why = f"'{key}' has {lines} line(s)"
                elif at_line < 1:
                    why = "lines are counted from 1"
                if why:
                    add(
                        p,
                        "warning",
                        "filepath-line",
                        f"{where} #f/{href}",
                        f"'{href}' names line {at_line}{'-' + str(at_end) if at_end else ''}, and {why}. "
                        "The chip opens the file without marking a line.",
                        line=ref_line,
                    )
            if payload.get("status") == "over-cap":
                add(
                    p,
                    "info",
                    "filepath-not-carried",
                    f"{where} #f/{href}",
                    f"'{href}' is {payload.get('bytes')} bytes, over the "
                    f"{payload.get('cap')}-byte cap for content travelling inside a page. "
                    "The chip names the file and copies its path; there is no preview.",
                    line=ref_line,
                )

        # 8c. A path in a code span is a dead end. The reader who
        # wants to see the file leaves the page, finds it, and comes
        # back — which is what every document does with the paths it
        # mentions, and the reason the filepath chip exists. The nudge
        # is decidable, and only fires where it is certain: the span
        # names a file that is really there, inside the project, and
        # the author has not already made it a chip.
        #
        # A WARNING, so it is printed without --verbose and `--strict`
        # answers for it. It was an info note, and an info note is one
        # line of summary naming the code — which is how a primitive
        # ends up unused in the very pages that document it: this repo's
        # own reference page named `src/oku/cli.py` in a table cell, and
        # nothing that ran on every build ever said so out loud. Two
        # things make the raise honest rather than nagging. The gate is
        # already the certain case (`_looks_like_a_path` requires a
        # separator, and the file must resolve inside the project), and
        # `oku check --fix` does the rewrite, so the warning names a
        # remedy that is one command rather than an afternoon.
        #
        # A materialised page is exempt. A README or a CLAUDE.md renders
        # through the kit but is also read on GitHub, where `#f/…` is a
        # link to an anchor that does not exist — so this is the one
        # place the nudge would make the file worse.
        span_counts: dict[str, int] = {}
        span_first: dict[str, tuple[str, int | None]] = {}
        for where, text, span_line in code_spans:
            if is_materialised or not _looks_like_a_path(text):
                continue
            if text not in span_counts:
                if not offers_a_chip(text, p):
                    span_counts[text] = 0
                    continue
                span_first[text] = (where, span_line)
            if text in span_first:
                span_counts[text] = span_counts.get(text, 0) + 1
        for text, n in span_counts.items():
            if not n:
                continue
            where, span_line = span_first[text]
            # One note per distinct path, and it carries the count: ten
            # cells naming one file is one decision to make and ten
            # edits to make it with, and a reader of the report should
            # be told which number they are looking at.
            times = "" if n == 1 else f" ({n} times on this page)"
            add(
                p,
                "warning",
                "path-in-code-span",
                f"{where} `{text}`",
                f"'{text}' is a file that exists{times}. Written as {_chip_link(text)} the reader "
                "gets a preview on hover, the whole file on click and a button that copies the "
                "path — instead of a string they have to go and find. `oku check --fix` rewrites "
                "every one of these.",
                line=span_line,
            )

        # 8d. An image the project does not own. A standalone page
        # carries the BYTES of everything it shows, so a reference
        # reaching past the project publishes a file from outside it to
        # whoever the page is sent to — and the build did that in
        # silence, because "above the tree being built" is a different
        # question and a repo's `../screenshots/` is a legitimate
        # answer to it. Same fence as `#f/`, same reason.
        for where, href, ref_line in asset_refs:
            if re.match(r"^[a-z][a-z0-9+.-]*:|^//|^#", href, re.I):
                continue
            href_base = root if href.startswith("/") else p.parent
            target = (href_base / unquote(_asset_file_part(href).lstrip("/"))).resolve()
            if not target.is_file():
                if (where, href) in island_refs:
                    add(
                        p,
                        "warning",
                        "unresolved-link",
                        f"{where} {href}",
                        f"Image file '{_asset_file_part(href)}' does not exist relative to this page, so "
                        "the page is built with nothing in its place."
                        + _did_you_mean(href, [q.name for q in p.parent.glob("*") if q.is_file()]),
                        line=ref_line,
                    )
                continue
            if asset_within_project(target, p):
                continue
            add(
                p,
                "warning",
                "image-outside",
                f"{where} {href}",
                f"'{href}' resolves to {target}, outside the project root "
                f"({project_root_for(p.parent)}). A standalone page carries the bytes of every "
                "image it shows, so this one would hand a file from outside the project to "
                "whoever the page is sent to. It is left as a reference no delivered page "
                "resolves — copy the file into the project and point at it there.",
                line=ref_line,
            )

        # 9. Page-level metadata sanity. The no-summary nudge applies
        # only to hand-authored kit pages — materialised repo markdown
        # (README, CLAUDE, notes/ …) has no front-matter to carry one.
        meta = _page_meta(page)
        fm_err = meta.get("_front_matter_error")
        if fm_err:
            bad_line, snippet = fm_err
            add(
                p,
                "error",
                "front-matter-malformed",
                f"line {bad_line}",
                f"Front-matter opened with `---` but line {bad_line} is not `key: value`, "
                f"a continuation or a comment: `{snippet}`. The whole block is being read as "
                "body text. Close the front-matter above this line, indent it to continue the "
                "key above, or delete the opening `---`.",
                line=bad_line,
            )
        # `$defs/meta` is `additionalProperties: true` on purpose — a
        # project may carry its own keys — but that also means a typo is
        # accepted in silence. `sumary:` produced nothing beyond the
        # info-level no-summary nudge, which is hidden at default
        # verbosity, so the page shipped without a summary and the check
        # said nothing at all. Permissive about unknown keys, loud about
        # ones that look like a known key spelled wrong.
        if not is_materialised:
            known_meta = _known_meta_keys()
            for key in sorted(meta):
                if key in known_meta or key.startswith("_"):
                    continue
                near = _did_you_mean(key, known_meta)
                if near:
                    add(
                        p,
                        "warning",
                        "unknown-meta-key",
                        f"meta.{key}",
                        f"Front-matter key '{key}' is not one the kit reads.{near} "
                        "`oku spec front-matter` lists them.",
                    )
        if "style" not in (meta.get("_derived") or ()) and (said := _unknown_style(meta.get("style"))):
            add(p, "warning", "style-unknown", "meta.style", said)
        accent = meta.get("accent")
        if isinstance(accent, str) and accent.strip() and not is_materialised:
            token = accent.strip()
            # Letters only, so `#b45309`, `rgb(...)` and every other
            # function form fall to the browser — a check that guesses at
            # those is one authors learn to ignore. Unicode letters, not
            # ASCII: `rosé` is as unparseable as `rose` was, and a rule
            # that reads only ASCII is one that stops at the first
            # accented typo.
            if re.fullmatch(r"[^\W\d_]+", token) and token.lower() not in _CSS_NAMED_COLOURS:
                if token.lower() not in _KIT_ACCENTS:
                    near = _did_you_mean(token.lower(), list(_KIT_ACCENTS))
                    add(
                        p,
                        "warning",
                        "accent-unknown",
                        "meta.accent",
                        f"accent '{token}' is neither a kit token nor a CSS colour name.{near} "
                        f"The kit tunes {', '.join(_KIT_ACCENTS)}; anything else has to be a "
                        "colour the browser can parse (a hex, `rgb(...)`, `hsl(...)`). "
                        "The page will keep the default accent.",
                    )
        if not meta.get("summary") and not is_materialised:
            add(
                p,
                "info",
                "no-summary",
                "meta.summary",
                "Page has no meta.summary — site-manifest tooltips + llms.txt lose the one-line description.",
            )
        if not _page_title(page):
            add(
                p,
                "error",
                "no-title",
                "title",
                "Page has no title; the document <title> and cover <h1> will be empty.",
            )

        # 10. Presentation. Style advice written as prose in a briefing
        # decays, because nothing fails when it is ignored. The half of
        # it that a tool can decide without judgement lives here, so the
        # briefing can be about content.
        if not is_materialised:
            for issue in _presentation_issues(page, _tree_defaults(p), kit_dir):
                add(p, *issue)

    # 11. Link destinations. Glossary and ext-ref ids were resolved
    # above; every OTHER local destination was unchecked, so a heading
    # renamed on one page left a dead `#anchor` on another with nothing
    # to report it. Cross-page, because `guide.md#setup` needs the
    # target page's anchors and those are only known now.
    #
    # Warning rather than error: a page can legitimately link into a
    # tree this run was not pointed at, and a linter that blocks a build
    # over a link it cannot see is one authors switch off.
    # Keyed by the RESOLVED path: a page path and a path built from a
    # link are the same file by two routes, and on macOS the temp root
    # alone (/var vs /private/var) is enough to make them compare unequal
    # — which silently turned every cross-page anchor check into a
    # file-exists check.
    anchors_by_target = {k.resolve(): v for k, v in anchors_by_page.items()}
    for p, refs in links_by_page.items():
        for where, href, ref_line in refs:
            if not href or _FOREIGN_HREF_RE.match(href):
                continue
            file_part, _, frag = href.partition("#")
            file_part = file_part.split("?", 1)[0]  # a query is not part of the file's name
            if not file_part:
                if frag and frag not in anchors_by_page.get(p, set()):
                    add(
                        p,
                        "warning",
                        "unresolved-anchor",
                        f"{where} #{frag}",
                        f"Link points at '#{frag}', which is not a heading id on this page."
                        + _did_you_mean(frag, anchors_by_page.get(p, set())),
                        line=ref_line,
                    )
                continue
            if file_part.startswith("/"):
                continue  # root-absolute: relative to the served root, not to us
            # Percent-encoding is how a markdown link spells a space at all.
            target = (p.parent / unquote(file_part)).resolve()
            # `foo.md` and `foo.html` both name the page whose virtual
            # path is `foo.json`; renderLink rewrites the first to the
            # second, so both have to resolve to the same entry.
            page_key = target.with_suffix(".json")
            if page_key in anchors_by_target:
                if frag and frag not in anchors_by_target[page_key]:
                    add(
                        p,
                        "warning",
                        "unresolved-anchor",
                        f"{where} {href}",
                        f"Link points at '#{frag}' on {file_part}, which has no such heading id."
                        + _did_you_mean(frag, anchors_by_target[page_key]),
                        line=ref_line,
                    )
                continue
            # A `.html` that is not on disk yet may still be a page: it is
            # what the build will write beside a source this walk did not
            # reach. `oku check` from the repo root resolved these through
            # `anchors_by_target`; the same command from `docs/` reported
            # nine of them as broken, on links that build and open fine.
            # The walk root is a choice about scope, not about which links
            # exist, so the two runs have to agree.
            if not target.exists() and any(target.with_suffix(s).exists() for s in (".md", ".json")):
                continue
            if not target.exists():
                add(
                    p,
                    "warning",
                    "unresolved-link",
                    f"{where} {href}",
                    f"Link target '{file_part}' does not exist relative to this page."
                    + _did_you_mean(file_part, [q.name for q in p.parent.glob("*") if q.is_file()]),
                    line=ref_line,
                )

    # 12. Translation anchor parity. The language switch carries the
    # reader's `#fragment` across, so an id that exists on one side and
    # not the other drops them at the top of a page they were already
    # deep inside — and it does it silently, because both pages render
    # perfectly well on their own.
    #
    # This cannot be left to the slugifier: a translated heading has a
    # different title, so it never produces its original's id by
    # accident. The translated side has to pin `{#id}` by hand, which is
    # exactly the kind of manual step that is right on the day it is
    # written and wrong two edits later.
    for p, anchors in anchors_by_page.items():
        codes, default = _tree_languages(p)
        if not codes:
            continue  # monolingual tree: nothing to pair with
        base_stem, lang = split_language_suffix(p.stem, codes)
        if not lang or lang == default:
            continue
        base_path = p.parent / (base_stem + p.suffix)
        base_anchors = anchors_by_target.get(base_path.resolve())
        if base_anchors is None:
            # A page whose name merely ends in a language code, with no
            # original beside it. `_fold_language_variants` keeps it as
            # its own page for the same reason.
            continue
        missing = sorted(base_anchors - anchors)
        extra = sorted(anchors - base_anchors)
        if missing or extra:
            parts = []
            if missing:
                parts.append(f"absent here: {', '.join(missing)}")
            if extra:
                parts.append(f"absent from the original: {', '.join(extra)}")
            # A markdown page is checked under a virtual .json name; the
            # author has the .md.
            shown = base_path if base_path.exists() else _source_sibling(base_path)
            add(
                p,
                "warning",
                "translation-anchor-drift",
                "(page)",
                f"Heading ids differ from {shown.name} — {'; '.join(parts)}. "
                "The language switch carries the #fragment across, so a reader deep in one "
                "language lands at the top of the other. Pin the id with {#id} on both sides.",
            )

    # 13. Accent consistency, per tree. Cross-page, so it runs after the
    # per-page loop. A tree with a different accent on every page is not
    # a design; the fix is one line in kit.json.
    by_tree: dict[Path, dict[str, list[Path]]] = {}
    tree_size: dict[Path, int] = {}
    for p, page in pages:
        tree_size[p.parent] = tree_size.get(p.parent, 0) + 1
        if _tree_defaults(p).get("accent"):
            continue  # the tree HAS an answer; a page override is a choice
        meta = _page_meta(page)
        accent = meta.get("accent")
        if accent and "accent" not in (meta.get("_derived") or ()):
            by_tree.setdefault(p.parent, {}).setdefault(str(accent), []).append(p)
    for where, accents in by_tree.items():
        # Two pages disagreeing is a coincidence; it takes a third page
        # before "no convention" is distinguishable from "two pages".
        if len(accents) < 2 or tree_size.get(where, 0) < 3:
            continue
        names = ", ".join(sorted(accents))
        for paths in accents.values():
            for p in paths:
                add(
                    p,
                    "info",
                    "accent-divergence",
                    "meta.accent",
                    f"{len(accents)} different accents in this directory ({names}) and no default "
                    "in kit.json. Set the tree's accent once there and override only where a page "
                    "genuinely differs.",
                )

    # 14. kit.json itself. Cross-page like the accent rule above, and
    # checked once per distinct file rather than once per page under it:
    # a tree of forty pages sharing one config would otherwise print the
    # same typo forty times.
    seen_kits: list[Path] = []
    for p, _page in pages:
        kit_json = _nearest_kit_json(p.parent, root)
        if kit_json is not None and kit_json not in seen_kits:
            seen_kits.append(kit_json)
    for kit_json in seen_kits:
        for where, message in _kit_json_issues(kit_json):
            add(kit_json, "warning", "kit-invalid", where, message)
        if said := _unknown_style(_nearest_kit_data(kit_json).get("style")):
            add(kit_json, "warning", "style-unknown", "style", said)

    # A block whose data file could not be read has nothing in it, so
    # the schema, the chart-shape rules and chart-no-data each restate
    # the one finding that matters — four errors for one missing file,
    # the first of them a schema path. The data finding stays alone.
    if data_failed:
        issues[:] = [
            issue
            for issue in issues
            if issue["code"].startswith("data-")
            or (issue["path"], _block_index_in(issue.get("where", ""), issue["message"])) not in data_failed
        ]

    # Point every issue at the file the author edits, and at the line
    # inside it. Done once here rather than at each of the ~40 `add`
    # sites: the locator formats differ per check, the mapping does not.
    for issue in issues:
        source, line = _locate(issue["path"], _block_index_in(issue.get("where", ""), issue["message"]))
        issue["path"] = source
        exact = issue.pop("_line", None)
        if exact is not None:
            issue["line"] = exact
        elif line is not None:
            issue["line"] = line

    return issues


# Fields whose value the build can supply, and where from. Setting one
# by hand is allowed — the authored value always wins — but it is worth
# a note, because a hand-counted reading time is wrong after the next
# edit and nothing tells the author.
_DERIVABLE_META = {
    "read_time": "the body at 220 words per minute",
    "updated": "the file's last commit date",
}

# Placeholders that mean "not finished". Word-boundaried and
# case-sensitive for the acronyms, so prose about a TODO list or the
# word "todos" does not trip it; `{{ }}` catches an unfilled template.
_PLACEHOLDER_RE = re.compile(
    r"\{\{[^}]*\}\}|\b(?:TODO|TBD|FIXME|XXX)\b|\blorem ipsum\b",
    re.IGNORECASE if False else 0,
)

_ISLAND_STYLE_RE = re.compile(r"<style[\s>]|style\s*=\s*[\"'][^\"']*(?:#[0-9a-fA-F]{3,8}|rgb\()")
_HTML_ISLAND_RE = re.compile(r"^<[a-zA-Z][^\s>]*", re.MULTILINE)
# The lines of a mermaid source that carry colour. A hex anywhere else is
# part of a label ("#3 pick") and none of this rule's business.
_MERMAID_STYLE_LINE_RE = re.compile(r"^\s*(?:classDef|style|linkStyle)\s|^\s*%%\{")

# Three things mermaid cannot read as written, each measured against the
# vendored build in Chromium. A route as a flowchart label (`G[/giris]`):
# `[/` and `[\` open a slanted shape that must close with `/]` or `\]`.
# A `;` in sequence or timeline text: it ends the statement. A bare `#`
# in the same text: mermaid stops the text there and says nothing.
_MERMAID_ENTITY_RE = re.compile(r"#\w+;")
_MERMAID_SLANT_RE = re.compile(r"(?<!\[)\[([/\\])([^\]\n]*)\]")
_MERMAID_SEQ_STATEMENT_RE = re.compile(
    r"^(?:(?:[Nn]ote|participant|actor|loop|alt|else|opt|par|and|end|rect|activate|deactivate|"
    r"autonumber|critical|option|break|box|create|destroy|title)\b"
    r"|[^:]*?(?:->>|-->>|->|-->|-x|--x|-\)|--\))[^:]*:)"
)
_MERMAID_TRAP_FIX = {
    "slash": "`[/` and `[\\` open mermaid's slanted shape, which must close with `/]` or `\\]`, so "
    'the whole diagram fails to lex. Quote the label — `G["/giris"]` draws a plain box.',
    "semicolon": "a `;` ends the statement in a {kind}, and what follows is not one, so the whole "
    "diagram fails to parse. Write `,` or the entity `#59;`.",
    "hash": "mermaid ends {kind} text at a bare `#` and says nothing — the reader sees only what "
    "precedes it. Write the entity `#35;`.",
}


def _mermaid_syntax_traps(src: str) -> tuple[str, dict[str, list[tuple[int, str]]]]:
    """The diagram's kind, and its lines that will not draw as written, by trap."""
    lines = src.split("\n")
    kind, start = "", 0
    in_front = False
    for n, ln in enumerate(lines):
        t = ln.strip()
        if t == "---":
            in_front = not in_front
            continue
        if in_front or not t or t.startswith("%%"):
            continue
        kind, start = t.split()[0], n
        break
    found: dict[str, list[tuple[int, str]]] = {}
    for n in range(start + 1, len(lines)):
        ln = lines[n]
        if ln.strip().startswith("%%"):
            continue
        if kind in ("flowchart", "flowchart-elk", "graph"):
            bare = re.sub(r'"[^"]*"', '""', ln)
            if any(not m.group(2).endswith(("/", "\\")) for m in _MERMAID_SLANT_RE.finditer(bare)):
                found.setdefault("slash", []).append((n + 1, ln.strip()))
        elif kind in ("sequenceDiagram", "timeline"):
            bare = _MERMAID_ENTITY_RE.sub("_", ln)
            if "#" in bare:
                found.setdefault("hash", []).append((n + 1, ln.strip()))
            segments = bare.split(";")
            rest = [seg.strip() for seg in segments[1:]]
            broken = (
                len(segments) > 1
                if kind == "timeline"
                else any(seg and not _MERMAID_SEQ_STATEMENT_RE.match(seg) for seg in rest)
            )
            if broken:
                found.setdefault("semicolon", []).append((n + 1, ln.strip()))
    return kind, found


_RAW_COLOUR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(")


def _theme_bound_colour(line: str) -> bool:
    """A literal colour that looks different on the two themes. An alpha
    of zero (`#0000`, `#ffffff00`) draws nothing, so it is not one."""
    for m in _RAW_COLOUR_RE.finditer(line):
        hexd = m.group(0)[1:] if m.group(0).startswith("#") else ""
        if (len(hexd) == 4 and hexd[3] == "0") or (len(hexd) == 8 and hexd[6:] == "00"):
            continue
        return True
    return False


# Primitives whose whole job is the relationship BETWEEN their members.
# With one member there is no relationship left — what remains is a
# titled box with an accent on it, which is the "looks like a
# visualization" shape rather than a visualization.
_GROUP_PRIMITIVES = {
    "compare-grid": ("cards", "a second option to weigh it against"),
    "step-flow": ("steps", "a second stage to lead to"),
    "timeline": ("events", "a second moment to sit after"),
    "kpi-grid": ("tiles", "a second figure to sit beside"),
    "chart-grid": ("panels", "a second panel to compare against"),
}

# Mermaid node labels: the text inside [], (), {}, or their doubled
# forms, with optional quotes. Deliberately loose — it is only used to
# compare against headings, and a label this misses simply does not
# count toward the ratio.
_MERMAID_LABEL_RE = re.compile(r"[\[\(\{]{1,2}\s*\"?([^\"\[\]\(\)\{\}|]+?)\"?\s*[\]\)\}]{1,2}")


def _normalise_label(text: str) -> str:
    """Lowercased, punctuation-free, markup-free comparison key."""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[`*_#]", "", text)
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.lower().split())


def _page_headings(page: dict) -> set[str]:
    """Every `##` / `###` heading on the page, normalised."""
    out: set[str] = set()
    for blk in page.get("b") or []:
        if isinstance(blk, dict):
            if blk.get("k") == "heading" and blk.get("t"):
                out.add(_normalise_label(str(blk["t"])))
            continue
        if not isinstance(blk, str):
            continue
        for line in blk.split("\n"):
            m = re.match(r"\s{0,3}(#{2,4})\s+(.+?)\s*$", line)
            if m:
                title = re.sub(r"\s*\{#[\w-]+\}\s*$", "", m.group(2))
                out.add(_normalise_label(title))
    out.discard("")
    return out


_kit_token_cache: dict[str, frozenset[str]] = {}


def _kit_css_tokens(kit_dir: Path) -> frozenset[str]:
    """Every `--custom-property` the kit's own stylesheet defines.

    Read from the kit being CHECKED, not from this repo: a globally
    installed `oku` carries its own copy, and the whole point of the
    check below is to catch a page written against a newer kit than the
    tool holds.
    """
    key = str(kit_dir)
    if key not in _kit_token_cache:
        css = kit_dir / "chrome.css"
        try:
            text = css.read_text(encoding="utf-8")
        except OSError:
            text = ""
        _kit_token_cache[key] = frozenset(re.findall(r"(--[a-zA-Z0-9_-]+)\s*:", text))
    return _kit_token_cache[key]


def _presentation_issues(
    page: dict, tree_defaults: dict, kit_dir: Path | None = None
) -> list[tuple[str, str, str, str]]:
    """(severity, code, where, message) for the presentation rules.

    Each rule is decidable without judgement. Anything needing a reader
    — whether the diagram carries the point — stays out of here on
    purpose; a check that guesses trains authors to ignore checks.
    """
    out: list[tuple[str, str, str, str]] = []
    meta = _page_meta(page)
    derived = set(meta.get("_derived") or ())

    def authored(key: str):
        return meta.get(key) if key not in derived else None

    subtitle, summary = authored("subtitle"), meta.get("summary")
    if subtitle and summary and str(subtitle).strip() == str(summary).strip():
        out.append(
            (
                "warning",
                "redundant-meta",
                "meta.subtitle",
                "`subtitle` repeats `summary` verbatim. Drop it — the cover falls back to "
                "`summary` when no subtitle is set.",
            )
        )

    date, updated = authored("date"), authored("updated")
    if date and updated and str(date).strip() == str(updated).strip():
        out.append(
            (
                "warning",
                "redundant-meta",
                "meta.updated",
                "`updated` repeats `date`. Two hand-maintained dates drift; drop `updated` and "
                "the build supplies the last commit date.",
            )
        )

    for key, value in tree_defaults.items():
        if authored(key) is not None and str(meta.get(key)).strip() == str(value).strip():
            out.append(
                (
                    "info",
                    "redundant-meta",
                    f"meta.{key}",
                    f"`{key}` repeats the tree default in kit.json. Drop it.",
                )
            )

    for key, whence in _DERIVABLE_META.items():
        if authored(key) is not None:
            out.append(
                (
                    "info",
                    "hand-set-derivable",
                    f"meta.{key}",
                    f"`{key}` is set by hand where the build derives it from {whence}. "
                    "Keep it only when the derived value is wrong — a hand-set one goes stale silently.",
                )
            )

    out.extend(_facts_issues(meta))

    for title, paragraphs, visuals in _section_shapes(page):
        if paragraphs >= 3 and visuals == 0:
            out.append(
                (
                    "warning",
                    "prose-only-section",
                    f"section '{title}'",
                    f"{paragraphs} paragraphs and nothing for the eye — no table, chart, diagram, "
                    "image, card grid or code block. Either the figure is missing or the section is doing "
                    "two jobs.",
                )
            )

    headings = _page_headings(page)
    # A primitive used three or more times on one page is an index
    # element, and the relationship the reader is reading lives between
    # the instances rather than inside any one of them — docs/charts.md
    # indexes nine chart families that way, and one family happens to
    # have a single member. Exempt the series; keep the rule sharp on
    # the lone grid, which is the shape the rule is actually about.
    kinds = collections.Counter(
        str(b.get("k")) for b in (page.get("b") or []) if isinstance(b, dict) and b.get("k")
    )
    for i, blk in enumerate(page.get("b") or []):
        if not isinstance(blk, dict):
            continue
        kind = str(blk.get("k") or "")
        field, need = _GROUP_PRIMITIVES.get(kind, (None, None))
        if field is not None and kinds[kind] < 3:
            members = blk.get(field)
            if isinstance(members, list) and len(members) == 1:
                out.append(
                    (
                        "warning",
                        "group-of-one",
                        f"b[{i}] {kind}",
                        f"one entry in `{field}`. This primitive draws the relationship between "
                        f"its members, and there is no relationship without {need}. Add the "
                        "second member, or write the single point as prose.",
                    )
                )
        if kind == "diagram":
            hand = [
                ln.strip()
                for ln in str(blk.get("src") or "").split("\n")
                if _MERMAID_STYLE_LINE_RE.match(ln) and _theme_bound_colour(ln)
            ]
            if hand:
                out.append(
                    (
                        "warning",
                        "island-hand-styled",
                        f"b[{i}] diagram",
                        f"{len(hand)} mermaid style line(s) carry their own colours, starting "
                        f"`{hand[0][:60]}`. A hex freezes the figure to one theme, so the diagram "
                        "keeps light fills on a dark page. Use the kit's tokens — "
                        "fill:var(--series-N-soft), stroke:var(--series-N), color:var(--text), "
                        "with N in 1..10 — and the kit substitutes the computed value at every "
                        "hand-off, so the colours follow the theme. The -soft tokens exist for "
                        "this: Mermaid's grammar takes CSS values and not CSS functions, so "
                        "color-mix() will not parse.",
                    )
                )
        if kind == "diagram":
            # A `var(--x)` Mermaid can see is a diagram that does not
            # draw. `__okuResolveCssVars` substitutes the computed value
            # before Mermaid parses, and deliberately leaves a token that
            # resolves to nothing exactly as written — so an undefined
            # one reaches a grammar with no production for `(` and the
            # whole figure becomes a parse-error card. Reported here
            # because the browser's message names the punctuation and not
            # the token, and because the usual cause is a page written
            # against a newer kit than the installed tool carries.
            defined = _kit_css_tokens(kit_dir or KIT_DIR)
            if defined:
                used = sorted(
                    {
                        name
                        for ln in str(blk.get("src") or "").split("\n")
                        if _MERMAID_STYLE_LINE_RE.match(ln)
                        for name in re.findall(r"var\(\s*(--[a-zA-Z0-9_-]+)", ln)
                    }
                )
                missing = [name for name in used if name not in defined]
                if missing:
                    out.append(
                        (
                            "warning",
                            "diagram-unknown-token",
                            f"b[{i}] diagram",
                            f"mermaid style line(s) use {', '.join(missing)}, which this kit does "
                            "not define. The kit substitutes a token's computed value before "
                            "Mermaid parses and leaves an unresolvable one as written, so Mermaid "
                            "meets `var(` — a grammar with no production for it — and the diagram "
                            "renders as a parse-error card. Check `oku --version` against the kit "
                            "you wrote the page for; `./ctl deploy` in the kit repo updates it.",
                        )
                    )
        if kind == "diagram":
            # Mermaid fails these in the browser, after the build — `oku
            # verify` was the only thing that saw them. Each trap has its
            # own fix, so each is its own report.
            dkind, traps = _mermaid_syntax_traps(str(blk.get("src") or ""))
            for trap, hits in traps.items():
                at, text = hits[0]
                out.append(
                    (
                        "warning",
                        "diagram-syntax",
                        f"b[{i}] diagram",
                        f"{len(hits)} line(s) mermaid cannot read as written, starting at diagram "
                        f"line {at} `{text[:70]}`: "
                        + _MERMAID_TRAP_FIX[trap].format(
                            kind="sequence diagram" if dkind == "sequenceDiagram" else dkind
                        ),
                    )
                )
        if kind == "diagram" and headings:
            labels = {_normalise_label(x) for x in _MERMAID_LABEL_RE.findall(str(blk.get("src") or ""))}
            labels.discard("")
            hit = labels & headings
            if len(labels) >= 3 and len(hit) * 3 >= len(labels) * 2:
                out.append(
                    (
                        "warning",
                        "figure-restates-headings",
                        f"b[{i}] diagram",
                        f"{len(hit)} of {len(labels)} node labels are this page's own section "
                        f"titles ({', '.join(sorted(hit)[:3])}…). A figure has to add a relationship "
                        "the headings do not already show — otherwise it is the table of contents, "
                        "drawn.",
                    )
                )

    for i, blk in enumerate(page.get("b") or []):
        if not isinstance(blk, str):
            continue
        for chunk in _md_chunks(blk):
            if not _HTML_ISLAND_RE.match(chunk) or not _ISLAND_STYLE_RE.search(chunk):
                continue
            out.append(
                (
                    "warning",
                    "island-hand-styled",
                    f"b[{i}]",
                    "HTML island carries its own colours or a <style> block. Build on the kit's "
                    "classes and CSS variables (var(--accent), var(--surface), .okt-* ) so the "
                    "island follows the page accent and the light/dark theme. Drawing an SVG? "
                    "The vocabulary is .okt-diag-node / -edge / -arrow / -label / -group, each "
                    "with ok / warn / fail / accent / soft / mono modifiers, plus "
                    ".okt-diag-fill-1..10 for the chart ramp.",
                )
            )
            break

    return out


# What a fact is called when it says what the cover already works out.
_DERIVED_FACT_LABELS = {
    "read_time": ("read time", "reading time", "okuma süresi"),
    "updated": ("updated", "last updated", "güncellendi", "güncelleme", "son güncelleme"),
}


def _facts_issues(meta: dict) -> list[tuple[str, str, str, str]]:
    """What is wrong with a page's `facts`, in `_presentation_issues`' shape."""
    out: list[tuple[str, str, str, str]] = []
    facts, unread = cover_facts(meta.get("facts"))
    for piece in unread:
        out.append(
            (
                "warning",
                "facts-unreadable",
                "meta.facts",
                f"`{piece[:60]}` is not a label and a value, so the cover leaves it out. Write "
                "`facts: Status=Solved; Length=3 h`; a value holding `;` or `=` goes in a mapping, "
                "one `Label: value` to a line.",
            )
        )
    if len(facts) > MAX_FACTS:
        out.append(
            (
                "warning",
                "facts-too-many",
                "meta.facts",
                f"{len(facts)} facts; the cover's one quiet line holds {MAX_FACTS}. Keep what a reader "
                "asks first and put the rest in a table.",
            )
        )
    for label, said in facts:
        for key, names in _DERIVED_FACT_LABELS.items():
            shown = str(meta.get(key) or "").strip()
            if not shown:
                continue
            if _normalise_label(label) in names or _normalise_label(said) == _normalise_label(shown):
                out.append(
                    (
                        "warning",
                        "facts-repeat-cover",
                        "meta.facts",
                        f"`{label}={said}` repeats what the cover already says (`{key}`: {shown}, from "
                        f"{_DERIVABLE_META[key]}). Drop it.",
                    )
                )
                break
    return out


def _md_chunks(text: str) -> list[str]:
    """Blank-line-separated blocks, with fenced regions kept whole."""
    chunks: list[str] = []
    buf: list[str] = []
    fence: re.Pattern | None = None
    for line in text.split("\n"):
        if fence is not None:
            buf.append(line)
            if fence.match(line):
                fence = None
            continue
        m = _FENCE_OPEN_RE.match(line)
        if m:
            if buf and not "".join(buf).strip():
                buf = []
            fence = _fence_close_re(m.group(1))
            buf.append(line)
            continue
        if not line.strip():
            if any(x.strip() for x in buf):
                chunks.append("\n".join(buf).strip("\n"))
            buf = []
            continue
        buf.append(line)
    if any(x.strip() for x in buf):
        chunks.append("\n".join(buf).strip("\n"))
    return chunks


# A line that is nothing but images — `![alt](src)`, optionally wrapped in a
# link — is a figure, and a caption line under it does not change that.
# Counted as a paragraph, a section of screenshots read as prose-only.
_IMAGE_LINE_RE = re.compile(r"^(?:\[?!\[(?:[^\[\]]|\[[^\[\]]*\])*\]\([^)]*\)(?:\]\([^)]*\))?\s*)+$")


def _section_shapes(page: dict) -> list[tuple[str, int, int]]:
    """(section title, paragraph count, visual count) per `##` section.

    A callout is not a visual. That is the whole point of the rule: a
    coloured box around a paragraph reads as decorated text, and
    counting it would let a page pass by adding one. An image is one: a
    screenshot is the figure the rule asks for.
    """
    sections: list[list] = []

    def current() -> list:
        if not sections:
            sections.append(["(before the first heading)", 0, 0])
        return sections[-1]

    for blk in page.get("b") or []:
        if isinstance(blk, dict):
            # Every typed block is a visual except the text-shaped ones.
            if blk.get("k") not in ("insight", "tldr"):
                current()[2] += 1
            continue
        if not isinstance(blk, str):
            continue
        for chunk in _md_chunks(blk):
            head = chunk.lstrip()
            if head.startswith("## ") and not head.startswith("###"):
                title = re.sub(r"\s*\{#[\w-]+\}\s*$", "", head.split("\n", 1)[0][3:]).strip()
                sections.append([title, 0, 0])
                continue
            if head.startswith("#"):
                continue
            sec = current()
            if (
                head.startswith(("|", "```", "~~~"))
                or _HTML_ISLAND_RE.match(chunk)
                or _IMAGE_LINE_RE.match(head.split("\n", 1)[0])
            ):
                sec[2] += 1
            elif head.startswith((">", "-", "*", "+", ":")) or re.match(r"\d+[.)]\s", head):
                continue
            else:
                sec[1] += 1
    return [(str(t), int(p), int(v)) for t, p, v in sections]


def _format_issue(issue: dict, root: Path) -> str:
    """Single-line human-readable rendering of one issue."""
    try:
        rel = issue["path"].relative_to(root)
    except ValueError:
        rel = issue["path"]
    icon = {"error": "✗", "warning": "!", "info": "·"}.get(issue["severity"], "·")
    # `file:line` first, in the shape every editor and every tool that
    # reads compiler output already knows how to jump to. The block
    # locator stays after it — it is what the message talks about.
    line = f":{issue['line']}" if issue.get("line") else ""
    return f"  {icon} {rel}{line}:{issue['where']} [{issue['code']}] {issue['message']}"


def find_unparseable_json(root: Path) -> list[tuple[Path, str]]:
    """Scan every .json under root and return (path, parse-error)
    pairs for files that fail to parse. find_json_pages silently
    catches JSONDecodeError to avoid breaking the build on a stray
    `package.json` sibling — but for the lint surface, an authored
    page that no longer parses is exactly the bug to surface.

    Excludes the well-known sidecars find_json_pages excludes
    (site-manifest.json, package.json, tsconfig) but NOT kit.json — see
    the comment at the exclusion.
    """
    bad: list[tuple[Path, str]] = []
    extra = project_skip_dirs(root)
    for p in iter_repo_files(root, (".json",), extra_skip=extra):
        # `kit.json` is NOT excluded here, though `find_json_pages`
        # excludes it: the exclusion list exists so a stray sidecar
        # beside a docs tree cannot break a build, and the kit's own
        # config is not a stray sidecar. Every reader of it catches
        # JSONDecodeError and returns a default, so a trailing comma in
        # it silently reverts the accent, the domains, the languages and
        # the reader placeholders for the whole tree.
        if p.name in ("site-manifest.json", "package.json", "tsconfig.json"):
            continue
        try:
            _browser_json(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as err:
            bad.append((p, f"{err.msg} at line {err.lineno} col {err.colno}"))
        except UnicodeDecodeError as err:
            bad.append((p, f"not UTF-8 (byte {err.start}: {err.reason})"))
        except OSError as err:
            bad.append((p, f"read failed: {err}"))
    return bad


def tree_issues(pages: list, root: Path) -> list[dict]:
    """Everything `oku check` reports about a tree: its pages, the files
    that did not become pages, and the sources a page JSON hides.

    One function for check, build and done. Each had its own sum of these,
    and each sum was short somewhere: the build and `oku done` drew a page
    from a `.json` shadowing the `.md` that was edited and called it clean,
    and `oku check --fix` forgot a broken kit.json once it had rewritten
    anything."""
    return check_pages(pages, root) + unparseable_json_issues(root) + _shadowed_source_issues(pages)


def _shadowed_source_issues(pages: list) -> list[dict]:
    """A real .json page next to a .md source silently WINS in discovery
    and serving, so the rendered page stops following the source the author
    edits. This exact failure (a stale global `oku init` materialising v1
    .json shadows over every docs/*.md) once broke a whole review pass — it
    must never again be silent."""
    out = []
    for p, _data in pages:
        source = _source_sibling(p)
        if p.suffix == ".json" and p.exists() and source.exists():
            out.append(
                {
                    "path": p,
                    "severity": "error",
                    "code": "shadowed-source",
                    "where": "(file)",
                    "message": f"Real page-JSON shadows the {source.name} source — the rendered page "
                    f"ignores the source file. Delete the .json (it is derived) or the source.",
                }
            )
    return out


def unparseable_json_issues(root: Path) -> list[dict]:
    """`find_unparseable_json` as issue rows, for every surface.

    There were two surfaces and only one of them scanned. `oku check`
    called `find_unparseable_json`; `oku build` called `check_pages`
    over whatever `find_json_pages` returned, and `find_json_pages`
    catches JSONDecodeError and moves on. So a legacy page JSON with a
    trailing comma, with its own `.html` stub sitting beside it, was
    dropped from the site, the nav, the manifest and the search index,
    and the build printed `Doctree check: 1 page(s) clean` and exited
    0. The build's own comment said it "runs the same checks as
    `oku check` so the build never produces a doctree that the
    standalone linter would have rejected"; it did not run this one.

    Severity is decided by what can be KNOWN, which is the hard part:
    a file that will not parse cannot be shape-tested, and `_is_page`
    is the rule that decides page-ness. Two facts survive that:

      - `kit.json` is a page-ness question answered by the NAME. A
        malformed one silently reverts the accent, the domains, the
        languages and the reader placeholders for a whole tree, which
        is why it is already an error.
      - a sibling `.html` of the same stem is the authoring pairing the
        kit documents — the stub fetches exactly this `.json` — so the
        file IS a page and a broken one is an error.

    Everything else is a warning. A tree may hold any number of `.json`
    files that were never pages: measured on a research tree of 73
    markdown pages, 104 of them, three being saved HTTP error responses
    an author had deliberately kept as evidence. Calling those errors
    is the tool asserting something it cannot support, and it would
    refuse to build a site over files that are not in it. A warning is
    printed by default and `--strict` still fails on it.
    """
    out: list[dict] = []
    for path, err in find_unparseable_json(root):
        stub = path.with_suffix(".html")
        # The severity and the code lead each branch as literals, which
        # is the convention `test_authority_agreement` needs: it reads
        # emitted codes out of this source, and a code reached only
        # through a variable is one the docs table is then told nothing
        # emits.
        if path.name == "kit.json":
            sev, code, tail = (
                "error",
                "json-parse-failed",
                "the tree's accent, domains, languages and placeholders all fall back to defaults",
            )
        elif stub.is_file():
            sev, code, tail = (
                "error",
                "json-parse-failed",
                f"{stub.name} loads this page, so the page is missing from the build",
            )
        else:
            sev, code, tail = (
                "warning",
                "json-parse-failed",
                "not read as a page; if it is one, it is missing from the build",
            )
        out.append(
            {"path": path, "severity": sev, "code": code, "where": "(file)", "message": f"{err} — {tail}"}
        )
    # A page source that is not UTF-8 cannot be read at all, so the walk
    # drops it; before, the decode error escaped every reader as a
    # traceback and took the whole check or build with it.
    for p in iter_repo_files(root, _SOURCE_SUFFIXES, extra_skip=project_skip_dirs(root)):
        try:
            p.read_bytes().decode("utf-8")
        except UnicodeDecodeError as err:
            out.append(
                {
                    "path": p,
                    "severity": "warning",
                    "code": "source-not-utf8",
                    "where": "(file)",
                    "message": f"not UTF-8 (byte {err.start}: {err.reason}) — not read, so the page is missing from the build",
                }
            )
        except OSError:
            continue
    return out


def ignored_paths_note(root: Path) -> str | None:
    """One line naming what git kept out of the walk, or None.

    Only ever non-None for a project that opted in with
    ``skip_gitignored``. Even there the symptom of a wrong prune is a
    page missing from the build with nothing said about it — the failure
    this repo keeps writing rules about — so the mechanism names itself
    rather than going quiet. A count with two examples: a full list
    would be its own noise.
    """
    ignored = git_ignored_paths(root)
    if not ignored:
        return None
    # Only what git contributed. `.idea`, `.pytest_cache` and `dist` are
    # already skipped by the dot-prefix rule and SKIP_DIRS, so naming
    # them here says nothing about why a page is missing — and a line
    # that is mostly noise is one nobody reads when it finally matters.
    skip = SKIP_DIRS | project_skip_dirs(root)
    names = sorted(
        rel
        for rel in (os.path.relpath(x, str(root)) for x in ignored)
        if not any(part.startswith(".") or part in skip for part in Path(rel).parts)
    )
    if not names:
        return None
    shown = ", ".join(names[:2])
    more = f", +{len(names) - 2} more" if len(names) > 2 else ""
    return f"· {len(names)} path(s) not walked — git ignores them ({shown}{more})"


def apply_path_chip_fixes(issues: list[dict], root: Path) -> list[tuple[Path, list[str]]]:
    """Rewrite the sources `path-in-code-span` named, and say what moved.

    Defined as "apply what the check reported", not as a second walk of
    the tree: which pages qualify is a question with several answers
    already baked into the check — a materialised README is exempt, a
    reference reaching outside the project does not resolve, a page
    behind `skip_gitignored` was never walked — and a fix that asked
    those questions again is a fix that eventually answers one of them
    differently from the report the author is looking at.

    One file is read, rewritten and written once, however many issues it
    carried. Nothing is written when nothing changed, so a clean tree is
    not restamped.
    """
    fixed: list[tuple[Path, list[str]]] = []
    for page in sorted({i["path"] for i in issues if i["code"] == "path-in-code-span"}):
        src, _line = _locate(page, None)
        if src.suffix != ".md" or not src.is_file():
            continue
        try:
            # newline="" on both sides: the author's line endings are the
            # author's, and translating them turned a CRLF page into a
            # whole-file diff for a one-span fix.
            with src.open(encoding="utf-8", newline="") as fh:
                before = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
        after, moved = _rewrite_code_span_paths(before, lambda t: offers_a_chip(t, src))
        if not moved or after == before:
            continue
        _replace_file_text(src, after)
        fixed.append((src, moved))
    return fixed


def _replace_file_text(path: Path, text: str) -> None:
    """Rewrite an author's file without a window in which it is half
    written: a sibling temp file, then an atomic rename over it. The
    file's mode is carried across."""
    tmp = path.with_name(f".{path.name}.oku-{os.getpid()}.tmp")
    try:
        with tmp.open("w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def cmd_check(args: argparse.Namespace) -> int:
    """`oku check` — comprehensive doctree lint.

    Runs schema validation plus a suite of structural / content checks
    (deprecated kinds, duplicate anchors, glossary + ext-ref resolution,
    forbidden process language, chart shape sanity, …). Fast — designed
    to be the oku skill's auto-verify step.

    Exit codes:
      0 — clean (no errors; warnings allowed unless --strict).
      1 — at least one error (or any warning when --strict).
    """
    root = Path.cwd()
    pages = find_json_pages(root)
    if not pages:
        print(f"✗ No page-JSON files found under {root}", file=sys.stderr)
        return 1

    issues = tree_issues(pages, root)

    if getattr(args, "fix", False):
        # Rewrite first, then fall through and check the tree AS
        # REWRITTEN — the report an author reads after `--fix` is the
        # state of their files now, never the state that produced the
        # edits. A second pass is cheap and a stale report is not.
        moved = apply_path_chip_fixes(issues, root)
        if moved:
            total = sum(len(paths) for _src, paths in moved)
            print(f"✎ rewrote {total} path(s) into #f/ chips in {len(moved)} file(s):")
            for src, paths in moved:
                shown = ", ".join(sorted(set(paths))[:3])
                more = f", +{len(set(paths)) - 3} more" if len(set(paths)) > 3 else ""
                try:
                    rel = src.relative_to(root)
                except ValueError:
                    rel = src
                print(f"  ✎ {rel} — {shown}{more}")
            _PAGE_SOURCE_OF.clear()
            _PAGE_BLOCK_LINES.clear()
            pages = find_json_pages(root)
            issues = tree_issues(pages, root)
        else:
            print("✎ nothing to rewrite")

    if args.json:
        if not _HAS_JSONSCHEMA:
            # Not a JSON stream with an empty issue list: that is "clean".
            print(f"✗ {_NO_JSONSCHEMA}", file=sys.stderr)
            return 1
        # Emit a machine-parseable stream. Path is serialised relative
        # to root so consumers don't have to strip absolute prefixes.
        payload = []
        for it in issues:
            try:
                rel = str(it["path"].relative_to(root))
            except ValueError:
                rel = str(it["path"])
            entry = {
                "path": rel,
                "severity": it["severity"],
                "code": it["code"],
                "where": it["where"],
                "message": it["message"],
            }
            if it.get("line"):
                entry["line"] = it["line"]
            payload.append(entry)
        print(json.dumps({"page_count": len(pages), "issues": payload}, ensure_ascii=False, indent=2))
    else:
        # Group by severity for the terminal report.
        errors = [i for i in issues if i["severity"] == "error"]
        warnings = [i for i in issues if i["severity"] == "warning"]
        infos = [i for i in issues if i["severity"] == "info"]

        if errors:
            print(f"✗ {len(errors)} error(s):")
            for it in errors:
                print(_format_issue(it, root))
        if warnings and not args.errors_only:
            print(f"! {len(warnings)} warning(s):")
            for it in warnings:
                print(_format_issue(it, root))
        if infos and args.verbose:
            print(f"· {len(infos)} info note(s):")
            for it in infos:
                print(_format_issue(it, root))
        elif infos:
            # One line, not the notes themselves. An info note is a
            # suggestion, and a suggestion printed in full on every run
            # trains an author to stop reading the report — but a note
            # nothing ever mentions is one nobody knows to ask for, and
            # `path-in-code-span` exists precisely to tell an author
            # about a primitive they have not met.
            codes = sorted({i["code"] for i in infos})
            shown = ", ".join(codes[:3]) + ("…" if len(codes) > 3 else "")
            print(f"· {len(infos)} info note(s) ({shown}) — print them with --verbose")

        if not _HAS_JSONSCHEMA:
            # Never print a tick for a pass that did not run. This exact
            # line once read "✓ 2 page(s) clean" for a page whose table
            # and step-flow payloads the renderer could not read at all,
            # because the installed tool had no jsonschema and the
            # schema pass silently returned []. jsonschema is a hard
            # dependency now, so reaching here means a broken install —
            # say so, and fail.
            print(f"✗ {_NO_JSONSCHEMA}", file=sys.stderr)
            return 1
        if not errors and not warnings:
            print(f"✓ {len(pages)} page(s) clean (schema + structural + content)")
        elif not errors:
            print(f"✓ {len(pages)} page(s) — no errors (warnings present)")
        note = ignored_paths_note(root)
        if note:
            print(f"  {note}")

    has_errors = any(i["severity"] == "error" for i in issues)
    has_warnings = any(i["severity"] == "warning" for i in issues)
    if has_errors:
        return 1
    if args.strict and has_warnings:
        return 1
    return 0


# Repo-meta files still render as pages (reachable by direct URL) but are
# not documentation, so they're kept OUT of the reader-facing site tree —
# otherwise README (whose H1 here is "oku") and CLAUDE.md crowd the top of
# the sidebar next to the real docs. Matched by stem at the repo ROOT only;
# a CHANGELOG deliberately placed inside docs/ stays in the nav.
_NAV_EXCLUDE_STEMS = frozenset(
    {
        "readme",
        "changelog",
        "claude",
        "agents",
        "license",
        "contributing",
        "code_of_conduct",
        "security",
        "notice",
        "authors",
    }
)


def declared_languages(root: Path) -> tuple[list[str], str]:
    """The site's language codes and its default, from kit.json.

    Returns ([], "") for a monolingual site — which is every site that
    does not ask for otherwise, so the whole feature costs nothing until
    a `languages` key appears.

    `languages` accepts either bare codes or objects carrying a label
    for the switch: ["en", "tr"] or [{"code": "tr", "label": "Türkçe"}].
    """
    kit_path = find_kit_json(root)
    if kit_path is None:
        return [], ""
    try:
        data = json.loads(kit_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return [], ""
    codes = _language_codes(data)
    if len(codes) < 2:
        return [], ""
    default = data.get("defaultLanguage") or codes[0]
    return codes, (default if default in codes else codes[0])


def split_language_suffix(stem: str, codes: list[str]) -> tuple[str, str | None]:
    """`("reference.tr", ["en","tr"])` → `("reference", "tr")`.

    Only a DECLARED code counts. Without that check `format-comparison`
    would split into base `format` with language `comparison`, and a
    page would vanish from the tree the day someone declared a language
    whose code collided with a filename's last dotted part.
    """
    at = stem.rfind(".")
    if at <= 0:
        return stem, None
    suffix = stem[at + 1 :]
    return (stem[:at], suffix) if suffix in codes else (stem, None)


def nav_sort_key(entry: dict) -> tuple:
    """The one order the site tree is in: folder, then `order`, then title.

    Three things consume it — the sidebar tree, `llms.txt`, and
    `_pick_open_target` when it decides which page `oku serve` opens —
    and for a while each carried its own idea of the answer. The manifest
    was emitted in path order while a comment two thousand lines away
    asserted it was already sorted, so `pages[0]` was the alphabetically
    first page rather than the tree's first row. It went unnoticed here
    only because this repo commits one HTML stub: the loop found nothing
    to match until it reached `index.html`.

    `order` defaults to 1000, which parks an unordered page after
    everything explicit. Title is the tie-break, lowercased so `Zebra`
    and `apple` do not sort by case. `chrome.js` mirrors this rule at
    render time and `test_manifest_order.py` holds the two together.
    """
    return (
        entry.get("parent") or "",
        entry.get("order", 1000),
        (entry.get("title") or entry.get("path") or "").lower(),
    )


def compute_manifest(root: Path, *, pages: list | None = None) -> dict:
    """Walk JSON pages under root, return the site manifest dict.

    Entries: { path, source, title, parent, order?, summary? }. Folder
    hierarchy is implicit in the path; the runtime tree-builder groups
    siblings under their common ancestor path.

    When `pages` is supplied, the walk + parse is skipped — used by
    cmd_build to avoid re-parsing every JSON page on each manifest /
    markdown / llms.txt pass.
    """
    if pages is None:
        # Metadata only, so no page carries its `#f/` files: carrying them
        # was 0.9-1.7 s of the 1.0-1.8 s render `oku preview --serve` paid
        # after any save in a 21-page tree, which recomputes this.
        pages = find_json_pages(root, carry=False)
    entries = []
    langs: list[str] = []
    for p, data in pages:
        rel = p.relative_to(root)
        # Repo-meta files at the root are pages but not nav entries.
        if rel.parent == Path(".") and rel.stem.lower() in _NAV_EXCLUDE_STEMS:
            continue
        langs.append(_lang_of_page(data))
        nav_path = rel.with_suffix(".html").as_posix()
        path_parent = _url_path(rel.parent.as_posix()) if rel.parent != Path(".") else None
        meta = _page_meta(data)
        # `p` is always a .json virtual path. For .md-derived pages the
        # .json file doesn't exist on disk; the real source is the
        # sibling .md. Report whichever is real so the manifest's source
        # field matches what a reader can open in their editor.
        source_rel = rel
        if not p.exists():
            for sib in (_source_sibling(p),):
                if sib.exists():
                    source_rel = sib.relative_to(root)
                    break
        # `path_parent` is already in URL space; an author's own `parent`
        # is not, and encoding it twice is how `sub#dir` became
        # `sub%2523dir` and lost every row under it.
        parent = meta["parent"] if "parent" in meta else path_parent
        if parent is not path_parent and isinstance(parent, str) and parent:
            parent = _url_path(parent)
        entry = {
            "path": _url_path(nav_path),
            "source": source_rel.as_posix(),
            "title": _page_title(data) or p.stem,
            "parent": parent,
        }
        if "order" in meta:
            entry["order"] = meta["order"]
        if "summary" in meta:
            entry["summary"] = meta["summary"]
        if facts := cover_facts(meta.get("facts"))[0]:
            entry["facts"] = [list(fact) for fact in facts]
        entries.append(entry)
    entries = _fold_language_variants(entries, root)
    entries.sort(key=nav_sort_key)
    return {
        "schema_version": 1,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
        "root": ".",
        # The manifest is the carrier for build provenance because it is
        # the one thing that already reaches every page in all three
        # modes — fetched under `oku serve` and in dist/site, inlined in
        # a standalone file. What goes in it: `_build_block`.
        "build": _build_block(root),
        **_front_door(root, entries, langs),
        "pages": entries,
    }


def _front_door(root: Path, entries: list[dict], langs: list[str]) -> dict:
    """What the tree's front door is drawn with, for the manifest.

    The front door is the `index.html` `oku init` writes; with no
    `index.md` behind it the runtime draws the tree's pages there. It used
    to take its title from the stub's `<title>Documentation</title>` and
    head its list `Pages`, so a Turkish tree opened on two English words,
    under `<html lang="en">`.

    `lang` is the tree's language: the `defaultLanguage` its kit.json
    declares, else the one most of its pages are written in. `name` and
    `description` are the kit.json's own, the title and lead a reader
    should see first. `home` is the front door's path when the tree has
    one, so every page's site tree can lead back to it — a tree with no
    index.md had no row that did.
    """
    codes, default = declared_languages(root)
    if codes:
        lang = default
    elif langs:
        lang = min(collections.Counter(langs).items(), key=lambda kv: (-kv[1], kv[0]))[0]
    else:
        lang = "en"
    out: dict = {"lang": lang}
    kit = find_kit_json(root)
    data: dict = {}
    if kit is not None:
        try:
            loaded = json.loads(kit.read_text(encoding="utf-8"))
            data = loaded if isinstance(loaded, dict) else {}
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            data = {}
    for key in ("name", "description"):
        if isinstance(data.get(key), str) and data[key].strip():
            out[key] = data[key].strip()
    if data.get("style") in [style["name"] for style in kit_styles()]:
        out["style"] = data["style"]
    paths = {e["path"] for e in entries}
    for home in ("index.html", "docs/index.html"):
        if home in paths or (root / home).is_file():
            out["home"] = home
            break
    return out


def _build_block(root: Path) -> dict:
    """What this artifact was made from, and how to make it again.

    `oku` + `kit` are the same two fields `oku --version` prints, under
    the same names, so the footer and the terminal can be compared
    without translating between them. `cmd` is the only field naming a
    machine, so it is the only one a
    project can turn off (`rebuild_command: false` in kit.json). The
    other two are the same pair `oku --version` prints, under the same
    names, so the footer and the terminal can be compared without
    translating between them.
    """
    out = {"oku": _PKG_VERSION, "kit": _kit_build_stamp()}
    if project_shows_rebuild_command(root):
        out["cmd"] = _rebuild_command(root)
    return out


def _url_path(rel: str) -> str:
    """A tree-relative path as it has to appear inside a URL.

    Every manifest `path` becomes an href, and every href is compared
    against `location.pathname`, which the browser hands back
    percent-encoded. Left raw, a file called `notes#1.md` built into
    `notes#1.html` and the href pointed at `notes` with the fragment
    `1` — the page existed, was written, was indexed, and nothing in
    the tree could reach it. `?` did the same thing with a query
    string, and a space ended the target of the markdown link in
    llms.txt, turning the rest of the filename into a link title.

    Per segment, so the separators survive. A name with no special
    character encodes to itself, which is why this can be applied to
    every path in the manifest rather than only the awkward ones —
    including `parent`, since a path and the parent it is grouped
    under have to be spelled the same way or the tree loses the row.
    """
    return "/".join(quote(seg, safe="") for seg in rel.split("/"))


def _fold_language_variants(entries: list[dict], root: Path) -> list[dict]:
    """Collapse `page.md` + `page.tr.md` into ONE nav entry that knows
    where its translations live.

    A translation is the same page in another language, not another
    page. Left as its own entry it appears in the site tree beside the
    original — so a ten-page site in two languages reads as twenty
    pages, and every reader sees both halves of a tree they can only
    read half of.

    So the base keeps the entry and gains `lang` plus a `variants` map
    (which includes itself, so the switch has no special case for
    "where do I go back to"). The translations leave the tree. Their
    HTML is still built and still indexed for search — `iter_page_stubs`
    emits pages independently of this — they are simply reached by
    switching rather than by browsing.

    A monolingual site takes the early return and nothing below runs.
    """
    codes, default = declared_languages(root)
    if not codes:
        return entries

    by_path = {}
    groups: dict[str, dict[str, str]] = {}
    titles: dict[str, dict[str, str]] = {}
    summaries: dict[str, dict[str, str]] = {}
    for entry in entries:
        rel = PurePosixPath(entry["path"])
        base, lang = split_language_suffix(rel.stem, codes)
        base_path = rel.with_name(base + ".html").as_posix()
        code = lang or default
        entry["_base"] = base_path
        entry["_lang"] = code
        by_path[entry["path"]] = entry
        groups.setdefault(base_path, {})[code] = entry["path"]
        # The tree shows one row per page, so that row has to be able to
        # say the page's name in whichever language the reader is in.
        # Without this the drawer on a Turkish page listed English
        # titles pointing at English pages — the reader switched
        # language and the navigation stayed behind.
        titles.setdefault(base_path, {})[code] = entry["title"]
        if entry.get("summary"):
            summaries.setdefault(base_path, {})[code] = entry["summary"]

    kept = []
    for entry in entries:
        variants = groups.get(entry["_base"], {})
        lang = entry.pop("_lang")
        base_path = entry.pop("_base")
        # A translation whose base is missing is not a translation — it
        # is a page whose name happens to end in a language code, and
        # dropping it would delete it from the tree with no way to reach
        # it. Keep it, and let it carry its own language.
        is_translation = entry["path"] != base_path and base_path in by_path
        entry["lang"] = lang
        if len(variants) > 1:
            entry["variants"] = dict(sorted(variants.items()))
            entry["titles"] = dict(sorted(titles.get(base_path, {}).items()))
            group_summaries = summaries.get(base_path, {})
            if group_summaries:
                entry["summaries"] = dict(sorted(group_summaries.items()))
        if not is_translation:
            kept.append(entry)
    return kept


def build_manifest(root: Path, *, out_dir: Path | None = None, pages: list | None = None) -> Path:
    """Walk root for pages, write site-manifest.json to out_dir
    (defaults to root for legacy / test callsites). The build pipeline
    passes a dist path for out_dir so source dirs stay clean.

    The runtime loader has three resolution paths (chrome.js
    `loadManifest`): inline `window.__okuManifest` first
    (standalone HTMLs ship this), then `fetch('site-manifest.json')`
    (the site build's sidecar), then a final inline fallback. The
    historical `.js` companion file is no longer emitted — it was a
    fourth fallback for `<script src=site-manifest.js>` setups that
    no template wires anymore.
    """
    manifest = compute_manifest(root, pages=pages)
    out_dir = out_dir or root
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "site-manifest.json"
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


# ---------- LLM-friendly markdown twin per JSON page ----------
def compute_llms_txt(
    root: Path, *, pages: list | None = None, name: str | None = None, description: str | None = None
) -> str:
    """Return the llms.txt body (llmstxt.org convention) — sitemap for
    LLM consumers. One line per page: link + summary. No body copy
    (HTML is the source of truth).

    `name` / `description` replace the kit.json's own: `oku pack` titles
    its package after the entry page, not after the tree it came from."""
    if pages is None:
        pages = find_json_pages(root)
    project_name = root.name
    kit_description = ""
    kit_json = find_kit_json(root)
    if kit_json is not None:
        try:
            kit_data = json.loads(kit_json.read_text(encoding="utf-8"))
            project_name = kit_data.get("name", project_name)
            kit_description = kit_data.get("description", "")
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            pass
    project_name = name if name is not None else project_name
    description = description if description is not None else kit_description

    lines = ["# " + project_name, ""]
    if description:
        lines += ["> " + description, ""]
    lines += ["## Pages", ""]
    entries = []
    for p, data in pages:
        rel = p.relative_to(root)
        nav_path = rel.with_suffix(".html").as_posix()
        meta = _page_meta(data)
        entries.append(
            {
                "path": _url_path(nav_path),
                "title": _page_title(data) or p.stem,
                "parent": _url_path(rel.parent.as_posix()) if rel.parent != Path(".") else "",
                "order": meta.get("order", 1000),
                "summary": meta.get("summary", ""),
                "facts": facts_line(meta),
            }
        )
    entries.sort(key=nav_sort_key)
    for e in entries:
        line = "- [" + e["title"] + "](" + e["path"] + ")"
        if e["summary"]:
            line += ": " + e["summary"]
        if e["facts"]:
            line += (" (" if e["summary"] else ": (") + e["facts"] + ")"
        lines.append(line)
    lines.append("")

    return "\n".join(lines)


def build_llms_txt(root: Path, *, out_dir: Path | None = None, pages: list | None = None) -> Path:
    """Walk root for pages, write llms.txt to out_dir (defaults to root
    for legacy / test callsites). The build pipeline passes a dist path
    so source dirs stay clean."""
    out_dir = out_dir or root
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "llms.txt"
    out.write_text(compute_llms_txt(root, pages=pages), encoding="utf-8")
    return out


# ---------- Pagefind search index ----------
_PAGEFIND_NPM_VERSION = "1.5.2"


def _pagefind_cmd(site_dir: Path) -> list[str] | None:
    """Pick the most self-contained pagefind invocation available.

    Resolution order (prefer the one with no system-level prerequisite):
      1. python -m pagefind  — bundled binary from the PyPI `pagefind[bin]`
         extra. Self-contained inside the project's virtualenv.
      2. system `pagefind`   — brew / cargo / manual install on PATH.
      3. npx pagefind        — fall back through Node if available.

    Returns None when nothing is reachable; the caller logs once and
    skips the search step (the rest of the build still completes).
    """
    try:
        probe = subprocess.run(
            [sys.executable, "-m", "pagefind", "--version"],
            capture_output=True,
            timeout=15,
        )
        if probe.returncode == 0:
            return [sys.executable, "-m", "pagefind", "--site", str(site_dir)]
    except (OSError, subprocess.TimeoutExpired):
        pass
    if shutil.which("pagefind"):
        return ["pagefind", "--site", str(site_dir)]
    if shutil.which("npx"):
        # Pinned: `--yes` downloads and runs the package without a prompt,
        # so it has to be a version somebody chose — the one uv.lock
        # carries for the Python package (test_packaging holds them equal).
        return ["npx", "--yes", f"pagefind@{_PAGEFIND_NPM_VERSION}", "--site", str(site_dir)]
    return None


def pagefind_index(site_dir: Path) -> bool:
    """Run Pagefind over an HTML site directory.

    Returns True if pagefind ran successfully, False if absent or failed.
    Pagefind is treated as an optional dependency — search degrades
    gracefully if it's not installed.
    """
    if not site_dir.exists():
        return False
    cmd = _pagefind_cmd(site_dir)
    if cmd is None:
        print("! pagefind not available; skipping search index.")
        print("  The tool's `search` extra carries it: `./ctl deploy` in the oku repository.")
        print("  A pagefind on PATH works too: brew install pagefind  /  npm i -g pagefind")
        return False
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode == 0:
            return True
        print(f"! pagefind failed (exit {result.returncode})")
        if result.stderr.strip():
            print("  stderr:", result.stderr.strip().splitlines()[0])
        return False
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"! pagefind exec error: {e}")
        return False


_PAGE_TEXT_KEYS = (
    "title",
    "subtitle",
    "summary",
    "lead",
    "caption",
    "content",
    "def",
    "label",
    "name",
    "text",
)
_PAGE_TEXT_LISTS = (
    "bullets",
    "blocks",
    "items",
    "rows",
    "steps",
    "tiles",
    "columns",
    "cards",
    "series",
    "data",
    "annotate",
)


def _table_text_rows(blk: dict) -> list:
    """The text of a table's cells, group titles and grouped rows too: a
    line cell is its numbers, a cell with chip values is what it shows."""

    def text(cell: object) -> object:
        if isinstance(cell, list):
            return " ".join(map(str, cell))
        return (
            cell.get("value") or ", ".join(map(str, _items(cell.get("values"))))
            if isinstance(cell, dict)
            else cell
        )

    rows = [*_items(blk.get("rows"))]
    for group in _items(blk.get("groups")):
        if isinstance(group, dict):
            rows += [[group.get("t")], *_items(group.get("rows"))]
    return [[text(c) for c in _items(r.get("cells") if isinstance(r, dict) else r)] for r in rows]


def extract_page_text(page_json: dict) -> str:
    """Walk a JSON page tree and return concatenated plain text for indexing.

    Includes paragraph content, glossary-term / ext-ref labels, callout
    titles and bodies, etc. Skips structural-only fields. Strips inline
    HTML tags that might appear in def/summary strings.
    """
    parts = []

    title = _page_title(page_json)
    if title:
        parts.append(title)
    meta = _page_meta(page_json)
    for k in ("subtitle", "summary", "eyebrow"):
        if isinstance(meta.get(k), str):
            parts.append(meta[k])
    parts.append(facts_line(meta))

    def walk(node):
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, list):
            for n in node:
                walk(n)
        elif isinstance(node, dict) and node.get("k") == "table":
            walk({**node, "k": "", "rows": _table_text_rows(node)})
        elif isinstance(node, dict):
            for k in _PAGE_TEXT_KEYS:
                if k in node and not isinstance(node[k], (list, dict)):
                    walk(node[k])
            for k in _PAGE_TEXT_KEYS:
                if k in node and isinstance(node[k], list):
                    walk(node[k])
            for k in _PAGE_TEXT_LISTS:
                if k in node:
                    walk(node[k])

    # `b` is where a v2/v3 page keeps its blocks; `blocks` is the v1 name.
    # Reading only the v1 key meant every page authored since the format
    # changed indexed as its title plus its summary and nothing else —
    # charts.md, 118 blocks, extracted 182 characters. Pagefind then built
    # a title index, so a search for any word in any page body returned
    # nothing and the UI fell back to "this page only" as though the index
    # were missing. The unit tests fed it v1 pages, which is why they were
    # green the whole time.
    blocks = page_json.get("b")
    if blocks is None:
        blocks = page_json.get("blocks", [])
    walk(blocks)
    # Strip inline HTML that may live in glossary defs etc.
    raw = " ".join(parts)
    # A v2 block is a markdown string, so the typed fences come with it —
    # and their bodies are JSON payloads. Index the prose, not `{"type":
    # "bar","rows":[…]}`. Plain code fences stay: a reader searching for a
    # function name they saw in a sample is searching for real content.
    raw = re.sub(r"```oku-[a-z-]+\n.*?```", " ", raw, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", raw)
    text = re.sub(r"\s+", " ", text).strip()
    return text


_BODY_CLOSE_RE = re.compile(r"</body>", re.I)


# Prefixed onto every heading id in the hidden search index. The index
# sits in the same document as the page the renderer draws, so an
# unprefixed copy of `#setup` would be a second element with that id —
# and at parse time, before the renderer has drawn anything, the FIRST
# one, which a fragment would scroll to and find hidden. chrome.js strips
# the prefix from a Pagefind sub-result's URL (`SEARCH_ANCHOR_PREFIX`
# there); `browser/test_site_search.py` lands on the section both ways.
SEARCH_ANCHOR_PREFIX = "oku-idx-"


def inject_pagefind_body(html: str, title: str, sections: list) -> str:
    """Embed a page's rendered words in a hidden element for Pagefind.

    data-pagefind-body restricts indexing to the marked element;
    data-pagefind-meta carries the title. Each `pack.SearchSection` with
    an anchor becomes a heading with an id, which is what Pagefind turns
    into a sub-result: a hit deep in a long page links to its section
    rather than to the top of the page.
    """

    def esc(s: str) -> str:
        return html_lib.escape(s, quote=True)

    parts = ["<div hidden data-pagefind-body>", f'<h1 data-pagefind-meta="title">{esc(title)}</h1>']
    for sec in sections:
        if sec.level:
            tag = f"h{min(6, max(2, sec.level))}"
            id_attr = f' id="{esc(SEARCH_ANCHOR_PREFIX + sec.anchor)}"' if sec.anchor else ""
            parts.append(f"<{tag}{id_attr}>{esc(sec.title)}</{tag}>")
        parts.extend(f"<p>{esc(line)}</p>" for line in sec.lines)
    parts.append("</div>")
    block = "".join(parts)
    if _BODY_CLOSE_RE.search(html):
        return _BODY_CLOSE_RE.sub(lambda m: block + "\n</body>", html, count=1)
    return html + block


# `<script>window.__okuManifest={…};</script>` as `_stub_for` emits it.
# Anchored on the closing tag rather than the first `};` so a summary
# containing that pair cannot end the match early.
_INLINE_MANIFEST_RE = re.compile(r"window\.__okuManifest\s*=\s*\{.*?\};\s*</script>", re.S)


# The files a page's chips carry, written once beside the site instead of
# inside every page JSON that names them. They were 88-95% of the big
# pages' JSON (roadmap: 587 of 619 KB gzipped), fetched and parsed before
# the first heading, and paid again on every page naming the same file.
# Content-addressed, so `src/oku/cli.py` named from two pages and two
# languages is one file a browser caches for good. Only where something
# can fetch: `dist/site`, and `oku pack --sidecar-files`. A standalone
# page is opened over file://, where fetch is refused before a request
# is made, so it keeps the bytes inline.
CARRIED_FILES_DIR = "_oku-files"
# A small file costs more as a request than as bytes in the page, and
# a chip under it previews on hover with nothing to wait for.
MIN_SIDECAR_BYTES = 1024


def _sidecar_bytes(value: str, kind: str) -> tuple[bytes, str] | None:
    """The bytes a carried value stands for and the extension to write
    them under, or None when it stays inline. Text is written `.txt`
    whatever the file was: a carried `.html` served as HTML from the
    site's own origin would be a page, and the viewer only reads it."""
    if kind == "text":
        data = value.encode("utf-8")
        return (data, ".txt") if len(data) >= MIN_SIDECAR_BYTES else None
    if not value.startswith("data:") or len(value) < MIN_SIDECAR_BYTES:
        return None
    header, _, payload = value.partition(",")
    mime = header[5:].split(";")[0] or "application/octet-stream"
    try:
        data = base64.b64decode(payload) if ";base64" in header else unquote(payload).encode("utf-8")
    except ValueError:
        return None
    return data, mimetypes.guess_extension(mime) or ".bin"


def externalize_carried(page: dict, json_dir: PurePosixPath, out_root: Path) -> tuple[dict, list[str]]:
    """The page with its carried bytes moved into `out_root/_oku-files/`.

    Returns a copy (the caller's dict is left whole, since Pagefind and
    `_pack.json` read the text from it) and the files written, as paths
    under `out_root`. A record's `text`, or its `url` when that is a
    data: URI, becomes `sidecar`: the file's URL relative to the page
    JSON at `json_dir`, which is what the renderer resolves it against.
    An `_file_assets` value becomes that relative URL in place of the
    data: URI. Everything else in the record stays, so a chip's card
    still names the file, its size and its lines before anything is
    fetched. Idempotent: a file already written under its digest is not
    written again.
    """
    meta_key = "m" if page.get("m") is not None else "meta"
    meta = page.get(meta_key)
    if not isinstance(meta, dict) or not any(k in meta for k in _CARRIED_KEYS):
        return page, []
    written: list[str] = []

    def place(data: bytes, ext: str) -> str:
        name = hashlib.sha256(data).hexdigest()[:20] + ext
        rel = f"{CARRIED_FILES_DIR}/{name}"
        dest = out_root / rel
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        written.append(rel)
        return posixpath.relpath(rel, json_dir.as_posix() or ".")

    new_meta = dict(meta)
    for key in ("_files", "_files_more"):
        refs = meta.get(key)
        if not isinstance(refs, dict):
            continue
        out = {}
        for k, ref in refs.items():
            out[k] = ref
            if not isinstance(ref, dict):
                continue
            field = (
                "text"
                if isinstance(ref.get("text"), str)
                else "url"
                if isinstance(ref.get("url"), str)
                else None
            )
            got = _sidecar_bytes(ref[field], field) if field else None
            if got is None:
                continue
            moved = {f: v for f, v in ref.items() if f != field}
            moved["sidecar"] = place(*got)
            out[k] = moved
        new_meta[key] = out
    assets = meta.get("_file_assets")
    if isinstance(assets, dict):
        new_assets = {}
        for k, v in assets.items():
            got = _sidecar_bytes(v, "url") if isinstance(v, str) else None
            new_assets[k] = place(*got) if got else v
        new_meta["_file_assets"] = new_assets
    return {**page, meta_key: new_meta}, sorted(set(written))


def build_site(srcs, out_dir: Path, src_root: Path, *, manifest: dict | None = None) -> None:
    """Build a self-contained multi-page site at out_dir/.

    Layout:
      dist/site/
        _oku/              ← chrome.{css,js}, chrome-boot.js, renderer.js,
                             glossary/, extrefs/, schema/
        kit.json           ← copied from src_root if present
        site-manifest.json ← copied from src_root
        llms.txt           ← copied from src_root if present
        *.html             ← each source HTML, kept as-is
        *.json             ← page JSON for the runtime renderer to fetch

    For each HTML, if a sibling page-JSON exists, inject its extracted
    text into a hidden data-pagefind-body element so the static
    Pagefind index has real content to chew on.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    copy_site_kit(out_dir)

    # Project-level files that pages depend on at runtime. site-manifest
    # and llms.txt are derived; cmd_build writes them into the dist
    # tree's docs_dir directly after this call, NOT into source.
    kit_json = find_kit_json(src_root)
    if kit_json is not None:
        shutil.copy(kit_json, out_dir / "kit.json")
    else:
        # Every page asks for kit.json at load. A project that never wrote
        # one is a normal project, not a broken one — but the browser
        # still prints "404 (File not found)" on every page of the
        # deployed site, and a console that cries wolf on every load is
        # one nobody reads when something real happens. An empty object
        # is what "no project config" means anyway.
        (out_dir / "kit.json").write_text("{}\n", encoding="utf-8")

    # Page sources (HTML stubs + JSON content) — preserve directory structure.
    # For nested pages, rewrite `_oku/...` URLs in the stub to climb the
    # right number of levels up to the dist's single _oku/ at out_dir/.
    for src, html, page_data in srcs:
        rel = src.relative_to(src_root)
        dest_html = out_dir / rel
        dest_html.parent.mkdir(parents=True, exist_ok=True)
        depth = len(rel.parts) - 1  # parts excludes filename via -1
        html = _retarget_kit_urls(html, depth)

        json_sibling = src.with_suffix(".json")
        page = page_data
        if page is None and json_sibling.exists():
            try:
                page = json.loads(json_sibling.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError, OSError):
                page = None
        if page is not None:
            json_rel = json_sibling.relative_to(src_root)
            dest_json = out_dir / json_rel
            dest_json.parent.mkdir(parents=True, exist_ok=True)
            if json_sibling.exists() and not _page_carries(page):
                shutil.copy(json_sibling, dest_json)
            else:
                # Synthesized from .md, or a JSON page carrying the files
                # its #f/ references name or its tables' rows — a copy of
                # the file on disk would drop them. Write the page dict, with the carried
                # bytes beside it (externalize_carried).
                shipped, _ = externalize_carried(page, PurePosixPath(json_rel.parent.as_posix()), out_dir)
                dest_json.write_text(
                    json.dumps(shipped, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
            if _is_page(page):
                from oku.pack import page_search_sections

                title = _page_title(page) or src.stem
                html = inject_pagefind_body(html, title, page_search_sections(page))

        # The .md source travels with the page. It is the canonical
        # authoring surface (llms.txt points readers at it) and it is
        # what the markdown viewer fetches when a page links to a .md
        # over HTTP — without it, a published site is the one place the
        # viewer cannot read its own tree, while `oku serve` and the
        # standalone build both can.
        md_sibling = src.with_suffix(".md")
        if md_sibling.exists():
            dest_md = out_dir / md_sibling.relative_to(src_root)
            dest_md.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(md_sibling, dest_md)

        # The files the page points at, at the paths its own hrefs use.
        # A page and its image were built as if only the page mattered:
        # the reference survived, the file was copied nowhere, and the
        # build said nothing. The author never sees it, because a
        # preview served from the source directory resolves the image
        # and only the handed-over artifact is missing it.
        assets, outside_tree = collect_page_assets(page, src, src_root)
        for href, target in assets.items():
            # At the path the href NAMES, not the one it resolves to: via a
            # symlinked directory the two differ, and the page asks for the
            # first.
            base = src_root if href.startswith("/") else src.parent
            named = Path(os.path.normpath(base / unquote(_asset_file_part(href).lstrip("/"))))
            try:
                rel = named.relative_to(src_root)
            except ValueError:
                rel = target.relative_to(src_root.resolve())
            dest_asset = out_dir / rel
            dest_asset.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(target, dest_asset)
        for href in outside_tree:
            target = (src.parent / unquote(_asset_file_part(href))).resolve()
            carried = target.is_file() and asset_within_project(target, src)
            print(
                f"  ⚠ {src.relative_to(src_root)}: {href} is above the tree being built — "
                + (
                    "not copied into dist/site (the standalone page inlines it)"
                    if carried
                    else "and outside the project; neither tree carries it"
                )
            )

        # A stub `oku init` wrote carries the manifest of the day it was
        # written. The site fetches the real one for its sidebar, so the
        # two disagreed IN THE SAME PAGE: the front page of a delivered
        # tree listed three pages in its body under a sidebar listing
        # four, because the body list is rendered from the inline copy.
        # A built page carries the build's manifest or none at all.
        if manifest is not None:
            fresh = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).replace(
                "</script", "<\\/script"
            )
            html = _INLINE_MANIFEST_RE.sub(lambda m: f"window.__okuManifest={fresh};</script>", html, count=1)
        html = _with_html_lang(_mark_built(html), _built_language(page_data, manifest))
        dest_html.write_text(
            _with_html_lazy_figures(_with_html_style(html, _page_style(_page_meta(page or {}), src)), page),
            encoding="utf-8",
        )


def copy_site_kit(out_dir: Path) -> Path:
    """Lay the kit a site tree loads down at `out_dir/_oku/`, vendor included.

    Two callers: `build_site`, and `oku pack`, whose package is a site tree
    in miniature and has to render offline the same way.
    """
    kit_out = out_dir / "_oku"
    kit_out.mkdir(parents=True, exist_ok=True)

    # Runtime chrome files → _oku/, minified
    for f in KIT_FILES:
        (kit_out / f).write_text(kit_file_text(f), encoding="utf-8")
    # The stylesheet lands beside `_oku/vendor/`, so its own relative
    # font URLs already resolve — but only if the fonts were fetched.
    # The base they already have leaves them as they are and drops the
    # rules of a family that was not, so this tree never asks for a file
    # it did not ship either.
    css_out = kit_out / "chrome.css"
    css_out.write_text(_retarget_font_urls(css_out.read_text(encoding="utf-8"), "vendor/"), encoding="utf-8")
    # Shared registry directories → _oku/<name>/
    for d in ("glossary", "extrefs", "schema", "i18n"):
        src_dir = KIT_DIR / d
        if src_dir.exists():
            dst_dir = kit_out / d
            if dst_dir.exists():
                shutil.rmtree(dst_dir)
            shutil.copytree(src_dir, dst_dir)

    # mermaid + Prism, the same shared copy build_standalone lays down.
    # This was standalone-only, so a dist/site deployed anywhere without
    # internet — an intranet, an air-gapped host, a laptop on a plane —
    # drew no diagrams and highlighted no code, after 404ing on
    # `_oku/vendor/…` first. Measured on this repo's own site build with
    # the CDNs blocked: 0 of 6 diagrams drawn, 0 highlight tokens, while
    # the standalone tree of the same pages had all 6 and 598. The loader
    # falls back to the CDN, so the failure only appears where nobody is
    # watching, which is the point of vendoring in the first place.
    # Refreshed at every copy rather than only after a fetch: the file
    # describes the directory, and a directory that gained a grammar
    # from another project's build would otherwise ship a stale list.
    _write_prism_carried()
    src_vendor = vendor_dir()
    if src_vendor.is_dir():
        shutil.copytree(src_vendor, kit_out / "vendor", dirs_exist_ok=True, ignore=_stale_vendor_fonts)
    return kit_out


_BUILT_MARKER = "<script>window.__okuBuilt=1;</script>"
_HEAD_OPEN_RE = re.compile(r"<head\b[^>]*>", re.IGNORECASE)


def _mark_built(html: str) -> str:
    """Stamp a page as build output rather than dev-server output.

    A site stub and a dev-server stub are otherwise byte-identical, and
    chrome.js can only see that it is on localhost — so previewing
    ``dist/site/`` with any static server made every page open an
    EventSource against ``/__reload``, which that server does not have.
    One 404 per page load, in the console of a shipped artifact, on the
    exact path the build's own output line invites the reader to take.
    """
    if _BUILT_MARKER in html:
        return html
    m = _HEAD_OPEN_RE.search(html)
    if m:
        return html[: m.end()] + "\n" + _BUILT_MARKER + html[m.end() :]
    return _BUILT_MARKER + "\n" + html


def build_kit_bundle(src_root: Path) -> str | None:
    """Assemble the project's kit.json + active domain glossary/extref files
    into one JSON blob for inlining into standalone builds. Returns None
    if no kit.json is present (no glossary to inline).
    """
    kit_json_path = find_kit_json(src_root)
    if kit_json_path is None:
        return None
    try:
        kit_data = json.loads(kit_json_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return None

    domains = kit_data.get("domains") if isinstance(kit_data.get("domains"), list) else []
    glossary = {}
    extrefs = {}

    for domain in domains:
        g_path = KIT_DIR / "glossary" / f"{domain}.json"
        if g_path.exists():
            try:
                g_data = json.loads(g_path.read_text(encoding="utf-8"))
                if g_data.get("entries"):
                    glossary[domain] = g_data["entries"]
            except (json.JSONDecodeError, UnicodeDecodeError, OSError):
                pass
        e_path = KIT_DIR / "extrefs" / f"{domain}.json"
        if e_path.exists():
            try:
                e_data = json.loads(e_path.read_text(encoding="utf-8"))
                if e_data.get("entries"):
                    extrefs[domain] = e_data["entries"]
            except (json.JSONDecodeError, UnicodeDecodeError, OSError):
                pass

    bundle = {
        "kit": kit_data,
        "glossary": glossary,
        "extrefs": extrefs,
    }
    return json.dumps(bundle, ensure_ascii=False)


# A standalone file is meant to be sent as a file. A linked .md that is
# itself book-length would double the artifact for a document the reader
# may never open, so there is a ceiling — and it is reported, not silent.
MAX_INLINE_DOC_BYTES = 512 * 1024

# The two link shapes that still say `.md` by the time the reader clicks.
#
# A RELATIVE markdown link (`[x](notes/plan.md)`) is deliberately absent:
# renderLink in renderer.js rewrites it to `notes/plan.html`, because that
# file is a page in this tree and the whole page beats a file viewer. What
# it leaves alone is a root-absolute destination and anything inside an
# HTML island — those reach the DOM as `.md` and open the viewer, so those
# are the ones a file:// build has to carry.
_ROOT_ABS_MD_LINK_RE = re.compile(r"\]\((/[^)\s]+?\.md)(?:#[^)\s]*)?\)")
_ISLAND_MD_HREF_RE = re.compile(r"""href\s*=\s*["']([^"'\s]+?\.md)(?:#[^"']*)?["']""")


_FENCE_RE = re.compile(r"(?:^|\n)(`{3,}|~{3,})[^\n]*\n.*?\n\1[ \t]*(?=\n|$)", re.S)


def _strip_code(text: str) -> str:
    """Prose with its code samples and code spans removed.

    An href inside backticks is a QUOTATION of a link, not a link: the
    renderer never turns it into an anchor, so the build has nothing to
    inline for it. Without this, documenting the markdown viewer made
    the build warn about the very examples that explain it —
    `<a href="notes/plan.md">` in a table cell became a missing file.
    """
    return _INLINE_CODE_RE.sub(" ", _FENCE_RE.sub("\n", text))


def _iter_strings(node, skip: frozenset[str] = frozenset()):
    """Every string anywhere in a page dict. Typed blocks carry prose in
    fields of their own (an insight's `b`, a table cell, a callout body),
    so a link can sit outside the top-level `b[]` strings. Keys in `skip`
    are not entered."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, list):
        for item in node:
            yield from _iter_strings(item, skip)
    elif isinstance(node, dict):
        for key, value in node.items():
            if key not in skip:
                yield from _iter_strings(value, skip)


# A page's own files — the image beside it above all. Four spellings
# reach the DOM as a request for a file: markdown's `![alt](path)`, an
# attribute inside an HTML island, a CSS `url()` in one, and the `src` of
# an `image` block on a JSON page. All of them shipped as broken references, because the build
# carried the page and left the file behind.
_MD_IMAGE_RE = re.compile(r"!\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*<?([^)\s<>]+?)>?(?:\s+[\"'(][^\n]*?)?\s*\)")
# A tag with its attributes; a quoted value may hold `>` and line breaks.
_HTML_TAG_ATTRS_RE = re.compile(r"""<([a-zA-Z][\w:-]*)((?:\s|/)(?:"[^"]*"|'[^']*'|[^'">])*)>""")
# Read inside a tag only, since unquoted is a spelling too and `src=x.png` in
# a sentence is a sentence.
_HTML_ASSET_ATTR_RE = re.compile(r"""\b(src|poster)\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s"'<>=`]+))""", re.I)
_HTML_SRCSET_RE = re.compile(r"""\bsrcset\s*=\s*["']([^"']+)["']""", re.I)
# An SVG `<image>` names its file under `href`, which on any other tag is a link.
_SVG_IMAGE_HREF_RE = re.compile(r"""\b((?:xlink:)?href)\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s"'<>=`]+))""", re.I)
_CSS_URL_RE = re.compile(r"""\burl\(\s*(?:"([^"]+)"|'([^']+)'|([^"')\s]+))\s*\)""", re.I)
_STYLE_ATTR_RE = re.compile(r"""\bstyle\s*=\s*(?:"[^"]*"|'[^']*')""", re.I)
_SCRIPT_ELEMENT_RE = re.compile(r"<script\b.*?</script\s*>", re.I | re.S)
_STYLE_ELEMENT_RE = re.compile(r"(<style\b[^>]*>)(.*?)(?=</style)", re.I | re.S)


def _sub_html_assets(text: str, uri_for: Callable[[str], str | None]) -> str:
    """`text` with each file its HTML asks for replaced by `uri_for(href)`,
    or left as written where that is None. The scan and the rewrite are
    both this function, so a spelling one of them reads the other does."""

    def attr(m: re.Match) -> str:
        uri = uri_for((m.group(2) or m.group(3) or m.group(4)).strip())
        return m.group(0) if uri is None else f'{m.group(1)}="{uri}"'

    def css(m: re.Match) -> str:
        # Unquoted: a base64 data: URI needs no quotes, and the quote that
        # holds the style attribute may be either one.
        uri = uri_for((m.group(1) or m.group(2) or m.group(3)).strip())
        return m.group(0) if uri is None else f"url({uri})"

    def tag(m: re.Match) -> str:
        out = _HTML_ASSET_ATTR_RE.sub(attr, m.group(0))
        if m.group(1).lower() == "image":
            out = _SVG_IMAGE_HREF_RE.sub(attr, out)
        return _STYLE_ATTR_RE.sub(lambda a: _CSS_URL_RE.sub(css, a.group(0)), out)

    text = _HTML_TAG_ATTRS_RE.sub(tag, text)
    return _STYLE_ELEMENT_RE.sub(lambda m: m.group(1) + _CSS_URL_RE.sub(css, m.group(2)), text)


# Past this, a standalone page stops inlining and copies the file beside
# itself instead. A 20 MB screenshot base64s to 27 MB, in every page
# that shows it; one file you can send is the point of that tree, and a
# file nobody can mail is not one.
MAX_INLINE_ASSET_BYTES = 2 * 1024 * 1024


# The three block kinds that hand a language to Prism.
_LANG_BLOCK_KINDS = ("code", "annotated-code", "live-snippet")
# The fourth spelling: an HTML island writing the class Prism looks for.
# `<pre><code class="language-hcl">` in an island is highlighted by the
# page-level sweep exactly like a fence, so it needs the same grammar.
# Judged on the text with fences and code spans blanked, which is where
# every sample of this attribute lives — a page documenting islands
# shows it inside a fence, and this rule never sees that.
_HTML_LANG_CLASS_RE = re.compile(r"""class\s*=\s*["'][^"']*\blanguage-([A-Za-z0-9_+#.-]+)""")


def _code_langs(block) -> list[tuple[str, int | None]]:
    """Every code-fence language this block hands to Prism, with the
    line inside the block it was written on.

    One scanner for both readers — `oku check` reports what it finds and
    the build vendors it, so the warning and the fetch cannot disagree
    about which languages a page uses.
    """
    out: list[tuple[str, int | None]] = []
    if isinstance(block, str):
        _prose, fences = _split_md_fences(block)
        lines = block.split("\n")
        for lineno, lang, _body, _closed in fences:
            # A diff that names its language is drawn with that grammar.
            said = fence_info(lines[lineno - 1]) if lang == "diff" else {}
            if said.get("lang") or said.get("title"):
                lang = said["lang"]
            if lang:
                out.append((lang, lineno))
        scrubbed = _INLINE_CODE_RE.sub("", _md_fence_mask(block))
        out += [
            (m.group(1), scrubbed[: m.start()].count("\n") + 1)
            for m in _HTML_LANG_CLASS_RE.finditer(scrubbed)
        ]
    elif isinstance(block, dict) and block.get("k") in _LANG_BLOCK_KINDS:
        lang = block.get("lang")
        if isinstance(lang, str) and lang.strip():
            out.append((lang, None))
    return out


def page_code_langs(page: dict) -> list[str]:
    """Every code-fence language in one page dict, deduped.

    v1 pages go through the same shim the check and the renderer use, so
    a legacy page's `code` blocks are found where a v2 page's are.
    """
    if page.get("kind") == "page" and "blocks" in page:
        page = _v1_to_v2(page)
    out: list[str] = []
    for blk in page.get("b") or []:
        out += [lang for lang, _line in _code_langs(blk)]
    return list(dict.fromkeys(out))


# What a page carries of OTHER files: their text, their bytes. A path in
# there is relative to the file it came from, so the page's own scan and
# rewrite must not read it as the page's. Read as the page's, a carried
# note's `img/dot.svg` was replaced in its text by the page's own
# `img/dot.svg`. `collect_file_assets` carries those images instead.
_CARRIED_KEYS = frozenset({"_files", "_files_more", "_file_assets", "_file_data"})


def _is_code_text(block: dict, key: str) -> bool:
    """Whether this field is a code block's own text. The markdown for an
    image shown there is a sample: read as a reference, the sample was
    printed with the picture's bytes in it."""
    return key == "src" and block.get("k") in ("code", "annotated-code")


def _asset_hrefs(page_data) -> list[str]:
    """Every local file this page asks the browser to fetch, in the
    spelling the author used — which is the string a rewrite has to
    match and the path a copy has to land on."""
    hrefs: list[str] = []
    seen: set[str] = set()

    def add(href: str) -> None:
        href = href.strip()
        if not href or href in seen:
            return
        seen.add(href)
        hrefs.append(href)

    def walk(node) -> None:
        if isinstance(node, str):
            text = _strip_code(node)
            for m in _MD_IMAGE_RE.finditer(text):
                add(m.group(1))
            _sub_html_assets(text, add)
            for m in _HTML_SRCSET_RE.finditer(text):
                for candidate in m.group(1).split(","):
                    parts = candidate.split()
                    if parts:
                        add(parts[0])
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            # An `image` block carries a bare path under `src`, which no
            # prose regex can see. It is reachable only from a JSON page,
            # and those keep rendering forever.
            if node.get("k") == "image" and isinstance(node.get("src"), str):
                add(node["src"])
            for key, value in node.items():
                if key not in _CARRIED_KEYS and not _is_code_text(node, key):
                    walk(value)

    walk(page_data)
    return hrefs


def _asset_file_part(href: str) -> str:
    """The file an asset href names, without its `?query` or `#fragment`.
    Kept on the href, the suffix became part of the file name, so
    `x.png?v=2` and a sprite's `x.svg#icon` resolved to nothing and
    neither build tree carried the file."""
    return re.split(r"[?#]", href, maxsplit=1)[0]


def _asset_data_uri(target: Path, href: str) -> str:
    """A data: URI for `target` that keeps the href's fragment — an SVG
    view or sprite id still means something there; a query does not."""
    _, _, frag = href.partition("#")
    return _data_uri(target) + (f"#{frag}" if frag else "")


def collect_page_assets(page_data, src: Path, src_root: Path) -> tuple[dict[str, Path], list[str]]:
    """Local files this page points at, keyed by the href AS AUTHORED.

    Returns (assets, outside). `outside` holds hrefs that resolve to a
    real file above the tree being built: the site cannot copy one
    without inventing a path for it, so it says so instead. A href that
    resolves to nothing is neither — `oku check` already reports it as
    an unresolved link, and saying it twice trains authors to read
    neither message.
    """
    assets: dict[str, Path] = {}
    outside: list[str] = []
    if page_data is None:
        return assets, outside

    root = src_root.resolve()
    for href in _asset_hrefs(page_data):
        if re.match(r"^[a-z][a-z0-9+.-]*:|^//|^#", href, re.I):
            continue  # someone else's origin, a data: URI, or an anchor
        base = root if href.startswith("/") else src.parent
        target = (base / unquote(_asset_file_part(href).lstrip("/"))).resolve()
        if not target.is_file():
            continue
        try:
            target.relative_to(root)
        except ValueError:
            outside.append(href)
            continue
        assets[href] = target
    return assets, outside


def asset_within_project(target: Path, src: Path) -> bool:
    """Whether a page may publish the bytes of a file it points at.

    The same fence a `#f/` reference answers to, for the same reason:
    the build reads the file and copies its bytes into an artifact that
    gets sent to people, so a reference reaching into another project —
    or into a home directory — hands those bytes over with it. An image
    had no fence at all. `collect_page_assets` reports anything above
    the tree being BUILT, which is a different question: a repo whose
    docs live in `docs/` legitimately shows `../screenshots/x.png`, and
    a standalone page can carry it because it carries bytes rather than
    paths. That is inside the project. `../../other-repo/x.png` is not.
    """
    try:
        target.relative_to(project_root_for(src.parent))
        return True
    except ValueError:
        return False


def _data_uri(path: Path) -> str:
    kind, _ = mimetypes.guess_type(path.name)
    return f"data:{kind or 'application/octet-stream'};base64," + base64.b64encode(path.read_bytes()).decode(
        "ascii"
    )


def _code_spans(text: str) -> list[tuple[int, int]]:
    """Where the code samples are. A page that documents figures shows
    the markdown for one, and a sample rewritten into a 40 KB data: URI
    stops being a sample.

    An inline span is dropped when it starts inside a fence. Only fences
    can contain one — inline matches never overlap each other — and they
    arrive in order, so the containing fence is found by bisection rather
    than by testing every span found so far."""
    fences = [m.span() for m in _FENCE_RE.finditer(text)]
    starts = [s for s, _ in fences]
    spans = list(fences)
    for m in _INLINE_CODE_RE.finditer(text):
        i = bisect.bisect_right(starts, m.start()) - 1
        if i < 0 or m.start() >= fences[i][1]:
            spans.append(m.span())
    spans.sort()
    return spans


def _rewrite_assets(node, uris: dict[str, str]):
    """A copy of the page with every carried href replaced by its data:
    URI. Rewriting goes through the same patterns that found the
    href, never plain string replacement — `tiny.png` is also ordinary
    prose — and never inside code, which is a quotation of a reference
    rather than one.
    """
    if isinstance(node, str):

        def sub_group(m):
            uri = uris.get(m.group(1).strip())
            return m.group(0) if uri is None else m.group(0).replace(m.group(1), uri, 1)

        def sub_srcset(m):
            out = []
            for candidate in m.group(1).split(","):
                parts = candidate.split()
                if not parts:
                    continue
                out.append(" ".join([uris.get(parts[0], parts[0])] + parts[1:]))
            return m.group(0).replace(m.group(1), ", ".join(out), 1)

        def rewrite(chunk: str) -> str:
            chunk = _MD_IMAGE_RE.sub(sub_group, chunk)
            chunk = _sub_html_assets(chunk, uris.get)
            return _HTML_SRCSET_RE.sub(sub_srcset, chunk)

        out: list[str] = []
        pos = 0
        for start, end in _code_spans(node):
            out.append(rewrite(node[pos:start]))
            out.append(node[start:end])
            pos = end
        out.append(rewrite(node[pos:]))
        return "".join(out)
    if isinstance(node, list):
        return [_rewrite_assets(item, uris) for item in node]
    if isinstance(node, dict):
        out = {
            k: v if k in _CARRIED_KEYS or _is_code_text(node, k) else _rewrite_assets(v, uris)
            for k, v in node.items()
        }
        if node.get("k") == "image" and isinstance(node.get("src"), str):
            out["src"] = uris.get(node["src"], node["src"])
        return out
    return node


def collect_local_docs(page_data, src: Path, src_root: Path) -> tuple[dict[str, str], list[str]]:
    """Read every local .md this page links to, keyed by the href AS
    AUTHORED — which is exactly what the viewer looks up at runtime
    (`a.getAttribute('href')`), so the two sides cannot drift apart by
    disagreeing about how to normalise a path.

    Returns (docs, skipped). A miss is never fatal: the link keeps working
    over HTTP, and over file:// the viewer says why it cannot read it.
    """
    docs: dict[str, str] = {}
    skipped: list[str] = []
    if page_data is None:
        return docs, skipped

    hrefs: list[str] = []
    # The page's own links only. A carried file's are relative to that
    # file, and the closure carries what they name by its place.
    for text in _iter_strings(page_data, _CARRIED_KEYS):
        if ".md" not in text:
            continue
        text = _strip_code(text)
        hrefs.extend(_ROOT_ABS_MD_LINK_RE.findall(text))
        hrefs.extend(_ISLAND_MD_HREF_RE.findall(text))

    for href in hrefs:
        if href in docs or href in skipped:
            continue
        if re.match(r"^[a-z][a-z0-9+.-]*:|^//", href, re.I):
            continue  # someone else's origin — not ours to inline
        # A root-absolute href means "from the root of what is served",
        # which at build time is the tree being built.
        base = src_root if href.startswith("/") else src.parent
        target = (base / href.lstrip("/")).resolve()
        try:
            target.relative_to(src_root.resolve())
        except ValueError:
            skipped.append(href)  # outside the tree — not ours to ship
            continue
        if not target.is_file():
            skipped.append(href)
            continue
        if target.stat().st_size > MAX_INLINE_DOC_BYTES:
            skipped.append(href)
            continue
        try:
            docs[href] = target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            skipped.append(href)
    return docs, skipped


# ------------------------------------------------------------------ #
# Inline file references — the `filepath` primitive.
#
# A document that mentions a file writes its path, and a path in a code
# span is a dead end: the reader has to leave the page, find the file
# and come back. `[label](#f/<path>)` keeps the mention and adds the
# file — hover for a preview, click for the whole thing, and the path
# stays copyable either way.
#
# The bytes have to TRAVEL WITH THE PAGE, and that is the constraint
# every decision below comes from. None of the three delivery modes can
# fetch the file at read time: `oku serve` and `dist/site` serve the
# docs tree, and the interesting references point outside it (`../src`,
# a sibling repo, an absolute path); `dist/standalone` is opened over
# file://, where fetch is refused before a request is made. So the
# payload is computed once, at the point a page dict is made, and rides
# in `m._files` — which is the one thing all three modes already carry.
# ------------------------------------------------------------------ #

_MD_FILE_REF_RE = re.compile(r"\]\(#f/([^)\n]+?)\)")

# Two caps because the two contents travel differently: text rides as
# text, bytes ride as base64 at 4/3 their size.
MAX_FILE_TEXT_BYTES = MAX_INLINE_DOC_BYTES
MAX_FILE_BINARY_BYTES = MAX_INLINE_ASSET_BYTES

_FILE_KIND_BY_SUFFIX = {
    ".md": "markdown",
    ".markdown": "markdown",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".gif": "image",
    ".webp": "image",
    ".avif": "image",
    ".svg": "image",
    ".bmp": "image",
    ".ico": "image",
    ".mp4": "video",
    ".webm": "video",
    ".mov": "video",
    ".m4v": "video",
    ".ogv": "video",
    ".mp3": "audio",
    ".wav": "audio",
    ".ogg": "audio",
    ".m4a": "audio",
    ".flac": "audio",
    ".pdf": "pdf",
}

# Prism's own language ids, so the popup highlights a file the way the
# page highlights a fence of the same language.
_FILE_LANG_BY_SUFFIX = {
    ".py": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".jsx": "jsx",
    ".json": "json",
    ".css": "css",
    ".scss": "scss",
    ".html": "markup",
    ".xml": "markup",
    ".svg": "markup",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".toml": "toml",
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "bash",
    ".sql": "sql",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".kt": "kotlin",
    ".scala": "scala",
    ".rb": "ruby",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".php": "php",
    ".swift": "swift",
    ".ini": "ini",
    ".conf": "ini",
    ".diff": "diff",
    ".patch": "diff",
    ".md": "markdown",
    ".markdown": "markdown",
}

_project_root_cache: dict[Path, Path] = {}


def project_root_for(page_dir: Path) -> Path:
    """The fence a file reference may not reach past.

    Nearest ancestor holding `.git`, else nearest holding `kit.json`,
    else the page's own directory. `.git` is asked first on purpose:
    this repo has `docs/kit.json`, and a docs-rooted fence would refuse
    `../src/oku/cli.py` — the reference an author most wants to make.

    The fence is not about trust in the author, who typed the path. It
    is about what a page PUBLISHES: the build reads these files and
    copies their bytes into the artifact, so a reference reaching into
    `~/.ssh` or another project would hand them to whoever the document
    is sent to.
    """
    page_dir = page_dir.resolve()
    hit = _project_root_cache.get(page_dir)
    if hit is not None:
        return hit
    kit_root = None
    for parent in [page_dir, *page_dir.parents]:
        if (parent / ".git").exists():
            _project_root_cache[page_dir] = parent
            return parent
        if kit_root is None and (parent / "kit.json").is_file():
            kit_root = parent
    root = kit_root or page_dir
    _project_root_cache[page_dir] = root
    return root


def resolve_file_ref(href: str, page_src: Path) -> tuple[Path | None, str]:
    """Where a `#f/` reference points, and whether the page may carry it.

    Status is one of `ok`, `missing`, `outside`. Returns the resolved
    path alongside `outside` too — the message names where it landed,
    which is the whole diagnosis.

    Two bases, tried in that order: the page's own directory, then the
    project root. The page comes first because that is what a relative
    path means everywhere else in a markdown file — an image, a link to
    a sibling page — and a reference that resolves there must not change
    meaning because a file of the same name appeared at the root.

    The root is the fallback because prose does not write paths that
    way. A sentence about `src/oku/cli.py` says it from the root of the
    project, which is how the reader would type it into an editor; from
    `docs/reference.md` that path resolves nowhere, so the chip rendered
    and its preview never opened. Measured on this repo's own docs, 10
    of 803 inline code spans named a file the page-relative rule could
    find; the paths people actually write are root-relative.

    The fallback is strictly additive — it only runs where the answer
    was already `missing` or `outside` — and when it fails, the reported
    status is the PAGE-relative one, because that is what the author
    wrote.
    """
    raw = unquote(href).strip()
    if not raw:
        return None, "missing"
    # A trailing slash names a directory, and `Path` drops it: `.git/`
    # became `.git`, which in a git worktree is a FILE — so a sentence
    # naming the `.git/` directory was nudged, in that checkout only, to
    # become a chip previewing the worktree's gitlink.
    if raw.endswith(("/", "\\")):
        return None, "missing"
    try:
        expanded = Path(raw).expanduser()
    except RuntimeError:
        # `~someone/notes.md` where no such user exists, and `~~~` — a
        # path the OS cannot expand is a file that is not there, which
        # this function already has a word for. Letting it out crashes
        # `oku check` and `oku build` with a traceback on a page whose
        # only fault is a typo in a link.
        expanded = Path(raw)
    root = project_root_for(page_src.parent)

    def _from(base: Path) -> tuple[Path | None, str]:
        target = expanded if expanded.is_absolute() else (base / expanded)
        try:
            target = target.resolve()
        except OSError:
            return None, "missing"
        try:
            target.relative_to(root)
        except ValueError:
            return target, "outside"
        if not target.is_file():
            return target, "missing"
        return target, "ok"

    target, status = _from(page_src.parent)
    if status == "ok" or expanded.is_absolute():
        return target, status
    alt_target, alt_status = _from(root)
    if alt_status == "ok":
        return alt_target, alt_status
    return target, status


# A reference may name a line or a range: `cli.py:120`, `cli.py:120-140`
# — the form compilers print and every editor takes. The suffix is read
# only when the whole string is not itself a file, which is Zed's rule
# and the reason a file named `notes:2` stays reachable.
_LINE_SUFFIX_RE = re.compile(r"^(.*[^\s:]):(\d+)(?:-(\d+))?$")


def split_line_suffix(href: str) -> tuple[str, int | None, int | None]:
    """`(path, line, end)` for `path:line[-end]`, else `(href, None, None)`."""
    m = _LINE_SUFFIX_RE.match(href)
    if not m:
        return href, None, None
    return m.group(1), int(m.group(2)), int(m.group(3)) if m.group(3) else None


def resolve_file_line(href: str, page_src: Path) -> tuple[Path | None, str, str, int | None, int | None]:
    """`resolve_file_ref` for a reference that may carry a line.

    Returns `(target, status, key, line, end)`, where `key` is the path
    the file is carried under: the whole href when it names a file, the
    path without the suffix when only that does. A suffix whose base
    does not resolve either reports the WHOLE href, which is what the
    author wrote and what the runtime will fail to find.
    """
    target, status = resolve_file_ref(href, page_src)
    if status == "ok":
        return target, status, href, None, None
    base, line, end = split_line_suffix(href)
    if line is None:
        return target, status, href, None, None
    b_target, b_status = resolve_file_ref(base, page_src)
    if b_status == "ok":
        return b_target, b_status, base, line, end
    return target, status, href, None, None


# File names that hold a secret by convention. A committed template of
# one (`.env.example`) is documentation and stays a file like any other.
_SECRET_FILE_RE = re.compile(
    r"^(?:\.env(?:\.(?!example$|sample$|template$|dist$).*)?|\.netrc|\.npmrc|\.pypirc|\.pgpass|\.htpasswd"
    r"|id_(?:rsa|dsa|ecdsa|ed25519)|credentials(?:\.json)?"
    r"|.*\.(?:pem|key|p12|pfx|jks|keystore|kdbx|ppk))$",
    re.IGNORECASE,
)


def offers_a_chip(text: str, page_src: Path) -> bool:
    """Whether a path in a code span should be turned into a `#f/` chip.

    A chip carries the file's BYTES into the page, and `oku check --fix`
    and `oku done` write chips nobody asked for one by one. So existing
    inside the project is not enough: a sentence saying the key lives in
    `config/.env` became a page holding the key. A file named like a
    secret is never offered, and neither is one git ignores, which is the
    project's own word for "not published" — unless the page is ignored
    too, since then the two are private together. An author who wants
    such a file in the page writes the link by hand.
    """
    target, status, *_ = resolve_file_line(text, page_src)
    if status != "ok" or target is None or _SECRET_FILE_RE.match(target.name):
        return False
    root = project_root_for(page_src.parent)
    return not _git_ignores(target, root) or _git_ignores(page_src.resolve(), root)


def _git_ignores(path: Path, root: Path) -> bool:
    """Whether git leaves this one file out. False where git cannot say
    (no git, no repository); a tracked file is never ignored."""
    key = (root, path)
    if key not in _git_ignores_cache:
        try:
            out = _git(["-C", str(root), "check-ignore", "-q", "--", str(path)], timeout=20)
            _git_ignores_cache[key] = out.returncode == 0
        except (OSError, subprocess.SubprocessError):
            _git_ignores_cache[key] = False
    return _git_ignores_cache[key]


def _file_kind(target: Path) -> tuple[str, str]:
    """(kind, mime) for a resolved file. `kind` is what the reader gets:
    a preview they can look at, or a line saying what the file is."""
    suffix = target.suffix.lower()
    mime, _ = mimetypes.guess_type(target.name)
    kind = _FILE_KIND_BY_SUFFIX.get(suffix)
    if kind:
        return kind, mime or "application/octet-stream"
    return "text", mime or "text/plain"


def _file_ref_payload(href: str, page_src: Path, root: Path | None = None) -> dict:
    """What the page hands the browser for one `#f/` reference.

    Always carries the path, the name and the status; carries content
    only when it resolved, is inside the fence and fits the cap. A chip
    with no content still copies its path, which is what the author had
    before the primitive existed — the failure mode is a preview that
    does not open, never a page that loses a reference.

    `rel` is the file's place in the PROJECT, relative to `root` (the
    page's project root unless the caller names one). It is what lets a
    file opened inside another file find its own references, and what
    the runtime turns into an absolute path from wherever the page was
    opened — so the artifact names a layout and never an account.
    """
    target, status = resolve_file_ref(href, page_src)
    out: dict = {"path": href, "name": Path(unquote(href)).name or href, "status": status}
    if status != "ok" or target is None:
        # Where it was looked for is an absolute path on this machine, and
        # the page is published: `oku check` names it, the page does not.
        return out
    try:
        out["rel"] = target.relative_to(root or project_root_for(page_src.parent)).as_posix()
    except ValueError:
        pass
    kind, mime = _file_kind(target)
    size = target.stat().st_size
    out.update({"kind": kind, "mime": mime, "bytes": size})
    if kind in ("markdown", "text"):
        if size > MAX_FILE_TEXT_BYTES:
            out["status"] = "over-cap"
            out["cap"] = MAX_FILE_TEXT_BYTES
            return out
        try:
            text = target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            # Not text after all — a `.dat` full of bytes, or a file the
            # reader cannot see anyway. Say what it is instead of
            # guessing at its contents.
            out["kind"] = "binary"
            return out
        out["text"] = text
        out["lines"] = text.count("\n") + (0 if text.endswith("\n") or not text else 1)
        lang = _FILE_LANG_BY_SUFFIX.get(target.suffix.lower())
        if lang:
            out["lang"] = lang
        return out
    if kind in ("image", "video", "audio"):
        if size > MAX_FILE_BINARY_BYTES:
            out["status"] = "over-cap"
            out["cap"] = MAX_FILE_BINARY_BYTES
            return out
        out["url"] = _data_uri(target)
        return out
    # pdf and everything else: named, sized, not previewed. An <embed>
    # or <iframe> pointed at a data: URI is blocked by the browser, and
    # a preview pane that renders nothing is worse than a line saying
    # what the file is.
    return out


# A file opened from a page is a document too, and its own chips have to
# open. They cannot be looked up by the path as authored — that is
# relative to a file the page did not write — so the build follows them
# and carries each by its place in the project. Breadth-first, so a
# budget that runs out drops the references furthest from the page.
MAX_FILE_CLOSURE_BYTES = 4 * 1024 * 1024


def collect_file_closure(refs: dict[str, dict], src: Path) -> dict[str, dict]:
    """Files the page's markdown files reference, and theirs, keyed by `rel`.

    Only what the page does not already carry, only what resolved, and
    no more than `MAX_FILE_CLOSURE_BYTES` of it. A reference past the
    budget is not an error: its chip renders, copies its path, and says
    on its card that the page did not carry it.
    """
    root = project_root_for(src.parent)
    try:
        seen = {src.resolve().relative_to(root).as_posix()}
    except ValueError:
        seen = set()
    seen.update(r["rel"] for r in refs.values() if r.get("rel"))
    queue = [r for r in refs.values() if r.get("kind") == "markdown" and r.get("text") and r.get("rel")]
    more: dict[str, dict] = {}
    used = 0
    while queue:
        carrier = queue.pop(0)
        carrier_path = root / carrier["rel"]
        # The carrier's references, found the way they would be found
        # on the carrier's own page: its markdown made a page dict, every
        # string walked. A chip in a table fence is a string in a payload,
        # and a scan of the raw text strips the fence with the code.
        try:
            carrier_page = md_to_v2_page(carrier["text"], default_title=carrier_path.stem)
        except Exception:  # noqa: BLE001 — a file that will not parse carries nothing further
            continue
        hrefs: list[str] = []
        # A plain `.md` link too: the viewer opens it over the page. A
        # browser resolves a link from its file's own directory and from
        # nowhere else, so a link is carried only from there, where a
        # chip also tries the project root.
        links: list[str] = []
        for text in _iter_strings(carrier_page):
            if "#f/" in text:
                hrefs.extend(h.strip() for h in _MD_FILE_REF_RE.findall(_strip_code(text)))
            if ".md" in text:
                plain = _strip_code(text)
                links.extend(m.group(1) for m in _PROSE_MD_LINK_RE.finditer(plain))
                links.extend(
                    h
                    for h in _ISLAND_MD_HREF_RE.findall(plain)
                    if not re.match(r"^[a-z][a-z0-9+.-]*:|^[/#]", h, re.I)
                )
        own_dir = posixpath.dirname(carrier["rel"])
        candidates: list[tuple[str, str | None]] = [(h, None) for h in dict.fromkeys(hrefs)]
        candidates += [
            (h, posixpath.normpath(posixpath.join(own_dir, unquote(h)))) for h in dict.fromkeys(links)
        ]
        for href, place in candidates:
            if not href:
                continue
            if place is None:
                # A line is a place in a file the closure carries whole.
                href = resolve_file_line(href, carrier_path)[2]
            payload = _file_ref_payload(href, carrier_path, root)
            rel = payload.get("rel")
            if (
                payload.get("status") != "ok"
                or not rel
                or rel in seen
                or (place is not None and rel != place)
            ):
                continue
            seen.add(rel)
            size = payload.get("bytes") or 0
            if used + size > MAX_FILE_CLOSURE_BYTES:
                continue
            used += size
            # Keyed by place, so the authored path means nothing here.
            payload["path"] = rel
            more[rel] = payload
            if payload.get("kind") == "markdown" and payload.get("text"):
                queue.append(payload)
    return more


# The images the carried markdown files show. Its own budget, because a
# file of text and a screenshot it shows are not traded against each
# other: a closure that ran out of room for one should not lose the other.
MAX_FILE_ASSET_BYTES = 4 * 1024 * 1024

_EQ_AFTER_ATTR_RE = re.compile(r"(?:set)?\s*=")


def _may_show_an_image(text: str) -> bool:
    """Whether `text` holds the start of an image spelling `_asset_hrefs`
    reads: `![`, or `src`, `srcset` or `poster` before an `=`. A superset
    of what the scanner matches, so no file showing one is skipped.

    A carried file that shows no image is not parsed to find out:
    measured on a page carrying 754 KB of markdown in 18 files, none
    showing an image, the parse added 47 ms to every conversion, which an
    editor's preview pays per keystroke. Substring finds rather than one
    case-insensitive regex, which has no literal to skip ahead on: 4.7 ms
    against 21.8 over the same text.
    """
    if "![" in text:
        return True
    if "=" not in text:
        return False
    lower = text.lower()
    for word in ("src", "poster"):
        at = lower.find(word)
        while at >= 0:
            if _EQ_AFTER_ATTR_RE.match(lower, at + len(word)):
                return True
            at = lower.find(word, at + 1)
    return False


def collect_file_assets(carriers: Iterable[dict], root: Path) -> dict[str, str]:
    """Images the carried markdown files show, as data: URIs keyed by `rel`.

    The viewer renders a carried markdown file, and its images are
    relative to THAT file. So each is resolved from its file's place and
    keyed by its own, which the runtime works out from the same two
    strings (`__okuFileStore.asset`): the key is the path the href NAMES
    rather than the one it resolves to, because via a symlinked
    directory the two differ and the runtime only has the first.

    Inside the project only, the fence a `#f/` reference answers to;
    each under `MAX_INLINE_ASSET_BYTES` and all of them under
    `MAX_FILE_ASSET_BYTES`, in the order the files are carried, so a
    budget that runs out drops the images of the files furthest from the
    page. An image past either is not carried, and the viewer resolves
    its path where the page was opened, as it did for all of them.
    """
    real_root = root.resolve()
    out: dict[str, str] = {}
    used = 0
    for carrier in carriers:
        rel = carrier.get("rel")
        if carrier.get("kind") != "markdown" or carrier.get("text") is None or not rel:
            continue
        if not _may_show_an_image(carrier["text"]):
            continue
        # Its images found the way the page's are: the file made a page
        # dict, so one in a table cell or an island counts too.
        try:
            carrier_page = md_to_v2_page(carrier["text"], default_title=PurePosixPath(rel).stem)
        except Exception:  # noqa: BLE001 — a file that will not parse shows nothing
            continue
        for href in _asset_hrefs(carrier_page):
            if re.match(r"^[a-z][a-z0-9+.-]*:|^//|^#", href, re.I):
                continue  # someone else's origin, a data: URI, or an anchor
            named = unquote(_asset_file_part(href))
            if named.startswith("/"):
                key = posixpath.normpath(named.lstrip("/"))
            else:
                key = posixpath.normpath(posixpath.join(posixpath.dirname(rel), named))
            if key in out or key in (".", "..") or key.startswith("../"):
                continue
            target = (root / key).resolve()
            try:
                target.relative_to(real_root)
            except ValueError:
                continue
            if not target.is_file():
                continue
            size = target.stat().st_size
            if size > MAX_INLINE_ASSET_BYTES or used + size > MAX_FILE_ASSET_BYTES:
                continue
            used += size
            out[key] = _data_uri(target)
    return out


def _data_variant(blk: dict) -> str:
    """Which fill of a data file a block takes: a table's, or a chart's
    for the field its records go in. renderer.js asks the same question."""
    return "table" if blk.get("k") == "table" else f"chart:{_data_chart_field(blk)}"


def collect_file_data(carriers: Iterable[dict], root: Path) -> dict[str, dict]:
    """The rows a carried markdown file's tables and charts name by `src`.

    The page's own `src` blocks get their rows as the page is made
    (carry_data_files); a markdown file the viewer opens is rendered in
    the browser from its text, where nothing can read a file. So each
    carried file's data blocks are filled here, from that file's place,
    by the same loader, and keyed by the data file's project-relative
    path and the block's variant — the two things the runtime has
    (`__okuFileStore.data`). A file that cannot be carried is kept as
    its issue code alone, so the viewer can say why without the message,
    which names paths on this machine. All of it under
    MAX_FILE_ASSET_BYTES, nearest files first.
    """
    out: dict[str, dict] = {}
    used = 0
    for carrier in carriers:
        rel = carrier.get("rel")
        text = carrier.get("text")
        if carrier.get("kind") != "markdown" or not isinstance(text, str) or not rel:
            continue
        if '"src"' not in text or not ("oku-table" in text or "oku-chart" in text):
            continue
        try:
            carrier_page = md_to_v2_page(text, default_title=PurePosixPath(rel).stem)
        except Exception:  # noqa: BLE001 — a file that will not parse shows nothing
            continue
        for blk in _data_blocks(carrier_page.get("b") or []):
            src = blk.get("src")
            if not isinstance(src, str) or not src.strip() or re.match(r"^[a-z][a-z0-9+.-]*:|^/", src, re.I):
                continue
            key = posixpath.normpath(posixpath.join(posixpath.dirname(rel), unquote(src)))
            variant = _data_variant(blk)
            if variant in out.get(key, {}):
                continue
            # One fill serves every table naming the file, so it is the whole
            # of it: the renderer keeps a table's own `headers` over these.
            whole = {k: v for k, v in blk.items() if k != "headers"}
            fill, issues = load_block_data(whole, root / rel)
            errors = [code for severity, code, _msg in issues if severity == "error"]
            if not fill:
                out.setdefault(key, {})[variant] = {"error": errors[0] if errors else "data-unreadable"}
                continue
            size = len(json.dumps(fill, ensure_ascii=False))
            if used + size > MAX_FILE_ASSET_BYTES:
                out.setdefault(key, {})[variant] = {"error": "data-over-budget"}
                continue
            used += size
            out.setdefault(key, {})[variant] = {"fill": fill}
    return out


def collect_file_refs(page_data, src: Path) -> dict[str, dict]:
    """Every `#f/` reference on this page, keyed by the path AS AUTHORED.

    The key is what the runtime looks up (`el.getAttribute('path')`), so
    the two sides cannot drift apart by disagreeing about how to
    normalise a path — the same rule `collect_local_docs` follows.
    """
    refs: dict[str, dict] = {}
    if page_data is None:
        return refs
    for text in _iter_strings(page_data):
        if "#f/" not in text:
            continue
        for href in _MD_FILE_REF_RE.findall(_strip_code(text)):
            href = href.strip()
            if not href:
                continue
            # `cli.py:120` and `cli.py:300` are one file, carried once
            # under its own path; the runtime takes the line off the
            # element's own attribute, the same way.
            key = resolve_file_line(href, src)[2]
            if key not in refs:
                refs[key] = _file_ref_payload(key, src)
    return refs


def build_standalone(
    srcs, out_dir: Path, src_root: Path, *, manifest: dict | None = None
) -> dict[Path, str | None]:
    """Inline kit CSS/JS + the page's JSON content into each HTML.

    Produces single self-contained files that render offline, with no
    network fetch. autoBoot picks up the inline JSON automatically.

    Output preserves the source's directory structure under out_dir.
    Returns, per page written, the page JSON it inlined — after the
    asset rewrite, so it is the page the reader gets and not the one
    passed in. `oku preview` hands that text to an editor that updates
    the page in place instead of reloading it.
    """
    inlined: dict[Path, str | None] = {}
    out_dir.mkdir(parents=True, exist_ok=True)
    # One shared copy of the runtime dependencies beside the pages, not a
    # copy inside each of them. Offline does not require a single file —
    # it requires the bytes to be reachable without a network.
    # Refreshed at every copy rather than only after a fetch: the file
    # describes the directory, and a directory that gained a grammar
    # from another project's build would otherwise ship a stale list.
    _write_prism_carried()
    src_vendor = vendor_dir()
    if src_vendor.is_dir():
        shutil.copytree(
            src_vendor, out_dir / "_oku" / "vendor", dirs_exist_ok=True, ignore=_stale_vendor_fonts
        )

    def _safe_js(s: str) -> str:
        # Prevent </script> in code (e.g. inside regexes or strings) from
        # closing the inline <script> early.
        return s.replace("</script", "<\\/script")

    css = kit_file_text("chrome.css")
    boot = _safe_js(kit_file_text("chrome-boot.js"))
    main = _safe_js(kit_file_text("chrome.js"))
    renderer = _safe_js(kit_file_text("renderer.js"))
    kit_bundle = build_kit_bundle(src_root)  # may be None

    for src, html, page_data in srcs:
        # Page data goes in FIRST, while `html` is still the thin stub with
        # exactly one </body>. Inlining the kit first would drag chrome.js's
        # own source into the document — and its layout-skeleton comment
        # contains the literal text "<body></body>", which _BODY_CLOSE_RE
        # matches before the real one. The page JSON then lands mid-script
        # and its closing tag terminates the inlined chrome.js early, so the
        # rest of the kit renders as visible text.
        # Inline the JSON page content so autoBoot finds it offline.
        json_sibling = src.with_suffix(".json")
        page = page_data
        if page is None and json_sibling.exists():
            try:
                page = json.loads(json_sibling.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError, OSError):
                page = None
        # The bytes of every file this page shows travel INSIDE it. A
        # copy beside the page is a copy the reader does not receive —
        # the promise of this tree is one file you can send, and an
        # image left behind is the one part of the page that fails
        # silently, in the artifact nobody re-opens before sending.
        # Past the cap the file is copied instead and the build says so.
        uris: dict[str, str] = {}
        page_assets, outside_tree = collect_page_assets(page, src, src_root)
        for href, target in page_assets.items():
            if target.stat().st_size <= MAX_INLINE_ASSET_BYTES:
                uris[href] = _asset_data_uri(target, href)
                continue
            dest_asset = out_dir / target.relative_to(src_root.resolve())
            dest_asset.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(target, dest_asset)
            print(
                f"  ⚠ {src.relative_to(src_root)}: {href} not inlined "
                f"(over {MAX_INLINE_ASSET_BYTES // 1024}K) — it was copied beside the page, "
                f"so this page is no longer a single file"
            )
        # A file above the tree has no path the site could copy it to,
        # but a standalone page carries bytes, not paths, so it can
        # simply hold it — as long as the project owns it. Past the
        # project fence the page would publish somebody else's bytes to
        # whoever it is sent to, and it did so without a word.
        for href in outside_tree:
            target = (src.parent / unquote(_asset_file_part(href))).resolve()
            if not target.is_file():
                continue
            if not asset_within_project(target, src):
                print(
                    f"  ⚠ {src.relative_to(src_root)}: {href} resolves to {target}, outside the "
                    f"project ({project_root_for(src.parent)}) — not carried into the standalone "
                    "page. `oku check` reports it as image-outside."
                )
                continue
            if target.stat().st_size <= MAX_INLINE_ASSET_BYTES:
                uris[href] = _asset_data_uri(target, href)
        data_text = None
        if uris and page is not None:
            data_text = json.dumps(_rewrite_assets(page, uris), ensure_ascii=False, indent=2)
        elif page_data is not None:
            data_text = json.dumps(page_data, ensure_ascii=False, indent=2)
        elif json_sibling.exists():
            data_text = json_sibling.read_text(encoding="utf-8")
        # Everything below except the page data itself belongs to any page
        # in the tree, source or not. It used to sit inside `if data_text:`,
        # so the ENTRY STUB — the one page in a tree that legitimately has
        # no .md behind it — received none of it: no manifest (its site
        # tree stayed frozen at whatever `oku init` last wrote, missing
        # every page added since), no vendor base, no kit bundle for
        # tooltips, no string table, no inlined .md sources. The front door
        # of a delivered tree was the one page built from a different
        # recipe than the pages behind it.
        inline = ""
        if data_text:
            # Escape </script in the JSON to be safe inside an inline script.
            safe = data_text.replace("</script", "<\\/script")
            inline += f'<script type="application/json" id="__oku_page__">{safe}</script>'
        # A standalone page is opened over file://, where the only
        # manifest chrome.js can reach is an inline one — fetch is
        # blocked before it is made. Only the entry stub `oku init`
        # wrote carried one, so every OTHER page in the tree opened
        # with no site tree and no language switch, which is not
        # what "self-contained" is supposed to mean.
        if manifest is not None:
            safe_manifest = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).replace(
                "</script", "<\\/script"
            )
            inline += f"\n<script>window.__okuManifest={safe_manifest};</script>"
        # Where this page finds mermaid and Prism. A standalone page
        # carries no `_oku/` link tag, so __okuDocsRoot has nothing to
        # derive a root from — the base is computed here, relative to
        # where this page sits in the output tree. The dependencies
        # are NOT inlined: mermaid alone is 3.3 MB against a 1.1 MB
        # page, and every page in the tree would carry its own copy.
        # One shared directory beside them costs it once.
        # `__okuVendoredPrism` used to ride along here as the loader's
        # signal that local Prism components exist. Only this build set
        # it, so the two server-backed modes were told there were none
        # however complete the copy beside them was. The loader decides
        # from the source that actually served prism.min.js now, which is
        # true in all three modes and cannot go stale in a built page.
        depth = len(src.relative_to(src_root).parent.parts)
        vendor_base = ("../" * depth) + "_oku/vendor/"
        inline += f"\n<script>window.__okuVendorBase={json.dumps(vendor_base)};</script>"
        # Inline the kit bundle (project kit.json + active domain
        # glossary/extref entries) so tooltips work offline.
        if kit_bundle:
            safe_bundle = kit_bundle.replace("</script", "<\\/script")
            inline += f'\n<script type="application/json" id="__oku_kit_bundle__">{safe_bundle}</script>'
        # The kit's own strings for THIS page's language. A page on
        # a file:// origin cannot fetch the table, and its chrome
        # would otherwise be English inside a translated document.
        #
        # From the page rather than from the filename: a monolingual
        # Turkish document has no `.tr` in its name and no kit.json to
        # declare one, so the filename answered "en" and the table was
        # never inlined — the reading estimate came out in Turkish and
        # the Contents button, the table filter and `Last updated` did
        # not.
        page_lang = _built_language(page, manifest)
        i18n_path = KIT_DIR / "i18n" / f"{page_lang}.json"
        if page_lang and i18n_path.is_file():
            safe_i18n = i18n_path.read_text(encoding="utf-8").replace("</script", "<\\/script")
            inline += f'\n<script type="application/json" id="__oku_i18n__">{safe_i18n}</script>'

        # Every .md this page links to, so the markdown viewer has
        # something to read over file:// — where fetch() cannot reach
        # the file sitting right next to this one.
        local_docs, skipped_docs = collect_local_docs(page_data, src, src_root)
        if local_docs:
            safe_docs = json.dumps(local_docs, ensure_ascii=False, separators=(",", ":")).replace(
                "</script", "<\\/script"
            )
            inline += f'\n<script type="application/json" id="__oku_local_docs__">{safe_docs}</script>'
        for href in skipped_docs:
            # Not an error — the link still resolves over HTTP. But a
            # standalone file that quietly cannot open one of its own
            # links is exactly the kind of gap that reads as a kit bug.
            print(
                f"  ⚠ {src.relative_to(src_root)}: {href} not inlined "
                f"(missing, outside the tree, or over {MAX_INLINE_DOC_BYTES // 1024}K) — "
                f"the viewer will not open it over file://"
            )
        # Lambda replacement avoids re.sub interpreting \n in the JSON
        # content as a backslash escape and turning it into a newline.
        if inline:
            html = _BODY_CLOSE_RE.sub(lambda m: inline + "\n</body>", html, count=1)

        # chrome.css names its font files relative to ITSELF; inlined,
        # they would resolve against the page instead. Same `vendor_base`
        # the kit's own loaders get, so both point at the one copy this
        # tree carries.
        page_css = _retarget_font_urls(css, vendor_base)
        html = LINK_TO_KIT_CSS.sub(lambda m: f"<style>\n{page_css}\n</style>", html, count=1)
        html = SCRIPT_TO_KIT_BOOT.sub(lambda m: f"<script>\n{boot}\n</script>", html, count=1)
        html = SCRIPT_TO_KIT_MAIN.sub(lambda m: f"<script>\n{main}\n</script>", html, count=1)
        html = SCRIPT_TO_KIT_RENDERER.sub(lambda m: f"<script>\n{renderer}\n</script>", html, count=1)

        # Preserve directory structure relative to src_root.
        rel = src.relative_to(src_root)
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        html = _with_html_lang(html, _built_language(page, manifest))
        html = _with_html_style(html, _page_style(_page_meta(page or {}), src))
        dest.write_text(_with_html_lazy_figures(html, page), encoding="utf-8")
        inlined[dest] = data_text
    return inlined


def cmd_build(args: argparse.Namespace) -> int:
    """`oku build`, with `--changes-since` resolved around it: once, before
    any page is read, and cleared afterwards whatever happens, so nothing
    else in this process ever reads a page with change marks in it."""
    global _CHANGES_SINCE
    rev = getattr(args, "changes_since", None)
    if rev:
        since = _changes.resolve(rev, Path.cwd(), _git)
        if isinstance(since, str):
            print(f"✗ --changes-since {rev}: {since}", file=sys.stderr)
            return 2
        _CHANGES_SINCE = since
        print(f"  changes since {since.short} ({since.date}) are marked in the margin")
    try:
        return _cmd_build(args)
    finally:
        _CHANGES_SINCE = None


def _cmd_build(args: argparse.Namespace) -> int:
    root = Path.cwd()
    # Read before anything overwrites it — this is the only reading of
    # the outgoing artifact there will be.
    prior_stamp = _artifact_kit_stamp(root / "dist")
    # Fetch the shared dependencies the first time they are needed rather
    # than making the author discover a command. Once per installation,
    # then never again; a failure here is not a build failure, because
    # every loader still falls back to the CDN.
    if not getattr(args, "no_vendor", False) and not vendor_is_complete():
        print("  fetching mermaid + Prism once so pages render offline …")
        fetched, _ = fetch_vendor(quiet=True)
        note = _vendor_incomplete_note()
        if fetched and not note:
            print(f"  ✓ vendored {fetched} file(s) into {vendor_dir()}")
        elif fetched:
            print(f"  ! vendored {fetched} file(s), incomplete — {note} (run `oku vendor` to retry)")
        else:
            print(f"  ! could not vendor — {note} (run `oku vendor` later)")
    # Single walk + parse — every downstream consumer (iter_page_stubs,
    # check, manifest, markdown twins, llms.txt) accepts a pre-computed
    # pages list. Avoids ~5 redundant rglob-parse passes over the tree.
    json_pages = find_json_pages(root)
    srcs = iter_page_stubs(root, json_pages=json_pages)
    if not srcs and not json_pages:
        print(f"✗ No .html or page-JSON files found in {root}", file=sys.stderr)
        return 1

    # The tree says which grammars it needs. The baseline list can only
    # hold the languages somebody thought of, and an author writing
    # ```hcl gets a failed request in the reader's console and a block
    # of plain text — so the ones this tree actually uses are fetched
    # into the shared cache before the check runs — a
    # warning about a grammar this same run is about to fetch is noise.
    if not getattr(args, "no_vendor", False):
        langs: list[str] = []
        for _path, data in json_pages:
            langs += page_code_langs(data)
        fetched, failed = fetch_prism_langs(langs, quiet=True)
        if fetched:
            print(f"  ✓ vendored {len(fetched)} more Prism grammar(s): {', '.join(fetched)}")
        if failed:
            print(
                f"  ! no grammar for {', '.join(failed)} — those blocks render as plain text "
                "(the fetch needs a network; `oku vendor` retries)"
            )

    # Schema validation + structural lint — runs the same checks as
    # `oku check` so the build never produces a doctree that the
    # standalone linter would have rejected. Soft-fails without
    # jsonschema (the structural checks still run).
    if json_pages:
        # What `oku check` reports, the files that did not become pages
        # included: `find_json_pages` has already dropped anything that
        # would not parse, so a report over what it returned says nothing
        # about the one that did not.
        check_issues = tree_issues(json_pages, root)
        errors = [i for i in check_issues if i["severity"] == "error"]
        warnings = [i for i in check_issues if i["severity"] == "warning"]
        if errors:
            print(f"! Doctree check: {len(errors)} error(s):")
            for it in errors:
                print(_format_issue(it, root))
            # The contract every consumer reads is "the build refuses to
            # ship if it errors", and the build printed these and shipped
            # anyway with exit code 0 — so CI went green on a tree
            # carrying a page the linter had rejected, and the reader got
            # the page. A schema error is not cosmetic: it names a
            # payload the renderer will draw wrong or not at all.
            if not getattr(args, "allow_errors", False):
                print(
                    "\n✗ Not building. Fix the errors above, or pass --allow-errors to ship anyway.\n"
                    "  `oku check` prints the full report, warnings included.",
                    file=sys.stderr,
                )
                return 1
            print("  (--allow-errors: building anyway)")
        elif warnings:
            print(
                f"✓ Doctree check: {len(json_pages)} page(s) clean (errors); {len(warnings)} warning(s) — run `oku check` for the full report."
            )
        else:
            print(f"✓ Doctree check: {len(json_pages)} page(s) clean")
        note = ignored_paths_note(root)
        if note:
            print(f"  {note}")
        if not _HAS_JSONSCHEMA:
            print(
                "  (schema validation skipped — run through `uv run bin/oku` or `./ctl deploy`; structural checks still ran)"
            )

    if not srcs:
        return 0

    dist = root / "dist"
    # Build BESIDE the previous output, swap when it is whole.
    #
    # The old order removed every tree first and wrote the new pages into
    # the hole. Anything that failed in between — a full disk, a
    # permission on one directory, an interrupt — left the reader's copy
    # deleted and the replacement half-written; measured on a 12 MB disk
    # image, `dist/standalone` ended with one 0-byte page and nothing
    # else, and the previous build was gone. That is the one failure this
    # tool must not have, because the thing destroyed is the artifact
    # somebody already had.
    staging = dist / f".build-{os.getpid()}"
    standalone = staging / "standalone"
    site = staging / "site"
    final_standalone = dist / "standalone"
    final_site = dist / "site"

    # One manifest, computed once, used by both trees: the site fetches
    # it as a sidecar, the standalone pages carry it inline.
    # Every write below lands in staging, and the one statement that
    # touches the previous output is the swap at the end. An OSError
    # anywhere in between — the disk filling, a read-only directory, a
    # name the filesystem refuses — therefore costs the reader nothing
    # but the new build.
    try:
        dist_manifest = compute_manifest(root, pages=json_pages)
        build_standalone(srcs, standalone, root, manifest=dist_manifest)
        build_site(srcs, site, root, manifest=dist_manifest)

        # Each tree carries only what its audience needs:
        #   standalone/  humans, file:// — every HTML inlines its own
        #                window.__okuManifest, so no sidecar is needed.
        #   site/        humans, HTTP — chrome.js fetches site-manifest.json
        #                from the docs root; llms.txt at the docs root
        #                serves AI/LLM consumers (the .md SOURCES are the
        #                canonical AI surface — no twin tree needed).
        # In the SITE tree the docs root is the site root: build_site copies
        # the kit to dist/site/_oku/ once, and chrome.js derives the docs root
        # by stripping back to whichever directory holds _oku/. Writing the
        # manifest anywhere else — e.g. under dist/site/docs/ for a project
        # whose pages all live in docs/ — leaves every built page fetching a
        # manifest that isn't there, and the site tree renders with an empty
        # site-tree nav. Page paths are therefore relative to the project
        # root, which is exactly the layout inside dist/site/.
        build_manifest(root, out_dir=site, pages=json_pages)
        print(f"✓ Wrote dist/site/site-manifest.json ({len(json_pages)} JSON page(s))")

        build_llms_txt(root, out_dir=site, pages=json_pages)
        print("✓ Wrote dist/site/llms.txt")

        # Synthesized stubs (from .json or .md sources with no on-disk
        # .html sibling) are emitted inline by build_site / build_standalone
        # via iter_page_stubs — no separate pass needed.
        synth_count = sum(1 for _, _, d in srcs if d is not None)
        if synth_count:
            print(f"✓ Synthesized {synth_count} stub(s) for pages without on-disk .html")

        # Pagefind search index — soft-fail if pagefind isn't installed.
        # Runs against the staged tree, before the swap: its output lives
        # inside `site/pagefind/` and moves with it.
        if pagefind_index(site):
            print("✓ Pagefind index built: dist/site/pagefind/")

        # The swap. Everything above wrote into staging, so this is the first
        # moment the previous output is touched at all.
        _swap_build_trees(dist, staging)
    except OSError as e:
        shutil.rmtree(staging, ignore_errors=True)
        print(f"\n✗ Build failed: {e}", file=sys.stderr)
        print("  Nothing under dist/ was changed — the previous build still stands.", file=sys.stderr)
        return 1
    standalone, site = final_standalone, final_site

    print(f"✓ Built {len(srcs)} HTML file(s):")
    if prior_stamp and prior_stamp != _kit_build_stamp():
        # The drift, named at the one moment both numbers are in the
        # same process. A page can show what it was built with and how
        # old that is; only the tool that replaces it can say what it
        # was replaced BY.
        print(f"  kit {prior_stamp} → {_kit_build_stamp()}")
    print()
    print("  standalone (inline, send-as-file):")
    for src, _, _ in srcs:
        report("", standalone / src.relative_to(root))
    print()
    print("  site (shared assets, multi-page):")
    report("site root:", site)
    for src, _, _ in srcs:
        report("", site / src.relative_to(root))
    return 0


# ---------- clean ----------
# The only directories under dist/ this tool writes, and therefore the
# only ones it may remove. `markdown` is not written any more — the .md
# sources are the canonical AI surface — but older builds left one, so
# it is cleaned rather than orphaned. `_search` is the serve-time
# Pagefind index; it is here because nothing else removes it, and a
# stale one keeps answering for pages the source no longer has.
BUILD_TREES = ("standalone", "site", "markdown", "_search")


def _swap_build_trees(dist: Path, staging: Path) -> None:
    """Put the finished trees where the previous ones were.

    Called once, after every byte has been written into `staging`. Each
    tree moves in two renames — old aside, new into place — so the window
    in which the final path does not exist is a rename apart rather than
    a whole build long, and a failure on the second rename puts the old
    one back rather than leaving nothing.

    The trees `BUILD_TREES` names but this build did not produce are
    removed here too. That is the stale-artifact sweep the old code did
    up front: `dist/_search` outliving the pages it indexed, a
    `dist/markdown` tree from a version that still wrote one. Doing it at
    swap time rather than at the start is what makes a failed build cost
    nothing.
    """
    dist.mkdir(parents=True, exist_ok=True)
    built = set()
    for name in sorted(p.name for p in staging.iterdir()) if staging.is_dir() else []:
        new = staging / name
        final = dist / name
        old = dist / f".old-{name}-{os.getpid()}"
        if final.exists() or final.is_symlink():
            final.rename(old)
        try:
            new.rename(final)
        except OSError:
            if old.exists():
                old.rename(final)
            raise
        finally:
            shutil.rmtree(old, ignore_errors=True)
        built.add(name)
    for name in BUILD_TREES:
        if name in built:
            continue
        stale = dist / name
        if stale.is_dir() and not stale.is_symlink():
            shutil.rmtree(stale, ignore_errors=True)
    shutil.rmtree(staging, ignore_errors=True)


def cmd_clean(args: argparse.Namespace) -> int:
    """Remove the trees `oku build` writes under dist/, and nothing else.

    It used to be `shutil.rmtree(dist)`. `dist/` is a conventional name,
    not one this tool owns: a project can put a deploy script, a client's
    notes or a checked-in data file in there, and `oku clean` deleted all
    of it with a one-line success message and no way back. Removing only
    what the build writes costs one loop, and the difference is
    somebody's file.
    """
    root = Path.cwd()
    dist = root / "dist"
    if dist.is_symlink():
        # rmtree refuses a symlink with a raw OSError, which reads as a
        # crash rather than as the safe outcome it is.
        print(f"✓ Nothing removed — {dist} is a symlink; delete it yourself if you meant to.")
        return 0
    if not dist.exists():
        print(f"✓ Nothing to clean — {dist} does not exist.")
        return 0
    removed: list[str] = []
    for name in BUILD_TREES:
        tree = dist / name
        if not tree.exists():
            continue
        try:
            shutil.rmtree(tree)
        except OSError as err:
            print(f"✗ Could not remove {tree}: {err.strerror or err}", file=sys.stderr)
            return 1
        removed.append(name)
    kept = sorted(x.name for x in dist.iterdir()) if dist.exists() else []
    if not kept:
        dist.rmdir()
        print(f"✓ Removed {dist}")
        return 0
    if removed:
        print(f"✓ Removed {', '.join('dist/' + r for r in removed)}")
    else:
        print(f"✓ Nothing to clean — {dist} holds no built trees.")
    # Naming them is the point: a file here is either something the
    # project put there on purpose, or an old build product this version
    # no longer knows about, and only the author can tell which.
    # `pdf` is oku's own and still kept: a PDF was asked for by name.
    if "pdf" in kept:
        kept.remove("pdf")
        print("  Kept dist/pdf, the PDFs `oku pdf` printed")
    if kept:
        print(
            f"  Kept {len(kept)} entr{'y' if len(kept) == 1 else 'ies'} oku did not write: {', '.join(kept)}"
        )
    return 0


# ---------- serve ----------
def find_project_root(start: Path) -> Path:
    """Walk up to find the directory containing _oku; fallback to start.

    The walk ends at the first repository root it meets: serve hands out
    the whole tree it finds, and a repository cloned inside another one
    served the OUTER working copy."""
    cur = start.resolve()
    for ancestor in [cur, *cur.parents]:
        if (ancestor / "docs" / "_oku").exists():
            return ancestor
        if (ancestor / ".git").exists():
            break
    return start


# ---------- Serve-time search index (best-effort) ----------
def _common_docs_dir(root: Path, pages: list[tuple[Path, dict]]) -> Path:
    """Find the closest common parent of all JSON pages — the natural
    'docs root' for serving search and other per-project assets.

    Most projects have all JSON pages in one directory (typically
    ``docs/``); a few nest deeper. Returns the project root as a safe
    fallback when pages live in scattered places.
    """
    if not pages:
        return root
    parents = [str(p.parent) for p, _ in pages]
    common = Path(os.path.commonpath(parents))
    try:
        common.relative_to(root)
    except ValueError:
        return root
    return common


def _build_serve_search_index(root: Path) -> bool:
    """Build a Pagefind index against the current docs and link it into
    the docs root so chrome.js's existing search-loader picks it up
    without needing a full ``oku build`` first.

    Best-effort: returns False (silently) if pagefind isn't on PATH or
    if any step fails. The user gets a notice; the rest of serve still
    works.
    """
    pages = find_json_pages(root)
    if not pages:
        return False
    if _pagefind_cmd(root) is None:
        print(
            "! Search disabled — the tool's `search` extra carries pagefind: "
            "`./ctl deploy` in the oku repository. Or pass --no-search to "
            "silence this notice."
        )
        return False
    docs_dir = _common_docs_dir(root, pages)
    htmls = [s for s in iter_page_stubs(docs_dir) if "dist" not in s[0].parts]
    if not htmls:
        return False
    target = root / "dist" / "_search" / "site"
    if target.exists():
        shutil.rmtree(target)
    try:
        build_site(htmls, target, docs_dir)
    except OSError:
        return False
    if not pagefind_index(target):
        return False
    # Surface the index at <docs-dir>/pagefind/ via symlink so the
    # runtime path __okuDocsRoot + 'pagefind/pagefind.js' resolves.
    pf_src = target / "pagefind"
    pf_link = docs_dir / "pagefind"
    if pf_src.exists():
        try:
            if pf_link.is_symlink() or pf_link.exists():
                if pf_link.is_symlink():
                    pf_link.unlink()
                elif pf_link.is_dir():
                    shutil.rmtree(pf_link)
            pf_link.symlink_to(pf_src.resolve())
            print(f"✓ Search index ready: {pf_link.relative_to(root)} ({len(htmls)} page(s))")
            return True
        except OSError as e:
            print(f"! Search index built but link failed: {e}")
    return False


# ---------- Live-reload (SSE + filesystem watcher) ----------
_SSE_CLIENTS: list = []
_SSE_LOCK = threading.Lock()


def _sse_broadcast(msg: str = "change") -> None:
    """Push a message to every connected SSE client. Best-effort — slow or
    disconnected clients are silently dropped on the next sweep when the
    handler thread observes the broken socket."""
    with _SSE_LOCK:
        for q in list(_SSE_CLIENTS):
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass


_WATCH_SKIP = {
    "dist",
    "_oku",
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".idea",
    ".vscode",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".tox",
    "target",
    "build",
    ".gradle",
    "out",
}
_WATCH_SKIP_SUFFIX = {".pyc", ".swp", ".tmp", ".bak", ".log"}
_WATCH_SKIP_NAMES = {".DS_Store", "site-manifest.json", "llms.txt"}  # avoid feedback loop
# Whitelist of file types the renderer actually cares about. Anything
# else changing (Python source, IDE indexer scratch files, build
# artefacts the IDE writes alongside source) must NOT trigger a
# reload — otherwise the page flickers every time the IDE pokes a
# .py / .iml / .lock file. Previously we walked everything and any
# mtime drift caused a reload; the user reported this as "periodic
# refresh / flicker."
_WATCH_INCLUDE_SUFFIX = {
    ".json",
    # A table's or chart's rows (`src`).
    ".csv",
    ".tsv",
    ".html",
    ".htm",
    ".md",
    ".markdown",
    ".css",
    ".js",
    ".svg",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".avif",
}


def _snapshot_tree(root: Path) -> dict:
    """Map every renderable file under root → mtime, skipping generated /
    VCS / IDE dirs. Restricted to the suffix whitelist so IDE writes to
    unrelated files (e.g. .py, .iml, lock files) do not trigger reloads.
    Excludes site-manifest.json + llms.txt to avoid the rebuild→change
    loop.

    A skipped directory is pruned from the walk, not filtered out after
    it. `rglob` entered every one, and `oku preview --serve` snapshots
    the tree on every request: for a README at this repository's root,
    walking `.git`, `.venv` and the build outputs was 605 ms of a 1.3 s
    render. Only what lies below `root` is judged, so a tree that itself
    sits under a directory named `build` or `out` is still watched — the
    old filter tested the root's own path and saw nothing there."""
    state = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _WATCH_SKIP]
        for name in filenames:
            suffix = os.path.splitext(name)[1]
            if name in _WATCH_SKIP or name in _WATCH_SKIP_NAMES or suffix in _WATCH_SKIP_SUFFIX:
                continue
            if suffix.lower() not in _WATCH_INCLUDE_SUFFIX:
                continue
            path = os.path.join(dirpath, name)
            try:
                if not os.path.isfile(path):
                    continue
                state[path] = os.stat(path).st_mtime
            except OSError:
                continue
    return state


def _watcher_loop(root: Path, stop: threading.Event) -> None:
    """Polling watcher (no external deps). Detects adds/deletes/modifies
    every ~400ms, debounces bursts within 200ms, rebuilds site-manifest +
    llms.txt, then broadcasts to SSE clients. Uses os.stat — light enough
    for the kinds of repo sizes oku targets (≤ a few hundred files)."""
    last = _snapshot_tree(root)
    while not stop.is_set():
        if stop.wait(0.4):
            break
        cur = _snapshot_tree(root)
        if cur == last:
            continue
        # Debounce — pause briefly, re-sample to let an editor finish a
        # multi-file save.
        time.sleep(0.2)
        cur = _snapshot_tree(root)
        last = cur
        # No source-side regeneration. The dev server synthesizes
        # site-manifest.{json,js} and llms.txt in memory on each request
        # via _serve_generated_artifact — but from caches of the tree's
        # configuration, which have to be forgotten here or the reload
        # serves the page as it was configured before the edit.
        _forget_tree_state()
        _sse_broadcast("change")


def _forget_tree_state() -> None:
    """Drop every cache derived from the tree being served: the nearest
    kit.json, the project root, the skip list, git's answers. The kit's
    own files (schemas, catalog, examples) are not the tree's and stay."""
    for cache in (
        _tree_kit_cache,
        _project_skip_cache,
        _git_ignored_cache,
        _git_ignores_cache,
        _git_date_cache,
        _git_dir_dates,
        _project_root_cache,
    ):
        cache.clear()


def _make_serve_handler(root: Path, *, local_only: bool = True):
    """Subclass SimpleHTTPRequestHandler with a /__reload SSE endpoint and
    quiet logging for the keepalive ticks."""

    # Resolved once, here, because every containment check below compares
    # a resolved filesystem path against this one. Handed a directory
    # reached through a symlink — `/var/...` on macOS, `~/code` pointing
    # into another tree, a worktree linked beside its repo — the two sides
    # disagree, `_serve_synthesized` decides the request is outside the
    # root, and every page answers 404 for its own JSON. The kit still
    # loads, so the reader gets the chrome, an empty column and no error.
    root = Path(root).resolve()

    class _Handler(http.server.SimpleHTTPRequestHandler):
        # Serve from the captured root regardless of process cwd changes
        # later in the lifetime.
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(root), **kw)

        def handle(self) -> None:
            # Browsers drop SSE / kept-alive sockets unceremoniously
            # on tab navigation, sleep, or reload. The base class lets
            # the resulting ConnectionResetError / BrokenPipeError bubble
            # up to socketserver, which logs a noisy multi-line traceback
            # for every disconnect. Suppress here — these are normal,
            # not actionable.
            try:
                super().handle()
            except (ConnectionResetError, BrokenPipeError):
                pass

        def parse_request(self) -> bool:
            # A loopback bind keeps other machines out and does nothing
            # about other origins: a page open elsewhere can point a name
            # of its own at 127.0.0.1 (DNS rebinding) and read the working
            # copy same-origin. The browser writes Host from the URL, so a
            # rebound request names the attacker's host and is refused.
            if not super().parse_request():
                return False
            if local_only and not _host_header_is_loopback(self.headers.get("Host")):
                self.send_error(403, "Host is not a loopback name")
                return False
            return True

        def do_GET(self) -> None:  # noqa: N802 — base API
            if self.path == "/__reload":
                self._serve_reload_stream()
                return
            if self.path == "/favicon.ico":
                # Browsers auto-request /favicon.ico from every origin;
                # answering with a 1x1 empty PNG avoids a console 404 on
                # every page load without polluting the source tree with
                # a real favicon binary.
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", "0")
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                return
            # Synthesize stubs / JSON on the fly so `oku serve` previews
            # markdown- and json-authored sources without a build step:
            #   /<name>.html  + .md sibling  → md→page→stub
            #   /<name>.json  + .md sibling  → md→page JSON
            #   /<name>.html  + .json sibling → stub from json's title
            # Runtime expects .html (the kit-loading shell) + .json (the
            # renderer fetches this sibling). Authoring only the .json (or
            # .md) keeps source dirs free of boilerplate stubs (D5).
            if self._serve_kit_asset():
                return
            if self._serve_synthesized():
                return
            super().do_GET()

        def _serve_kit_asset(self) -> bool:
            """Serve any `…/_oku/<asset>` request from the kit directory
            when no such file exists on disk.

            `oku init` drops the _oku symlink in one directory — usually
            docs/. A page ANYWHERE else (a root README.md, a nested
            examples/ tree, a sibling notes/ folder) references _oku/
            relative to itself and gets a 404, which means no chrome.css,
            no chrome.js, no renderer: the page renders blank. Six of this
            repo's own 32 pages did exactly that. A real symlink still
            wins; this is the fallback.
            """
            url_path = unquote(self.path.split("?", 1)[0])
            marker = "/_oku/"
            idx = url_path.find(marker)
            if idx < 0:
                return False
            tail = url_path[idx + len(marker) :]
            if not tail or ".." in tail.split("/"):
                return False
            on_disk = (root / url_path.lstrip("/")).resolve()
            assets = _kit_assets_dir()
            # This kit's stylesheet, linked here or not: the file on disk is
            # the base alone, and a page gets the styles' layers with it.
            if tail == "chrome.css" and (
                not on_disk.exists() or on_disk == (assets / tail).resolve() == (KIT_DIR / tail).resolve()
            ):
                return self._send_bytes(kit_source(tail).encode("utf-8"), "text/css; charset=utf-8")
            if on_disk.exists():
                return False  # a real _oku/ here — let the static handler serve it
            try:
                target = (assets / tail).resolve()
                target.relative_to(assets.resolve())
            except (OSError, ValueError):
                return False
            if not target.is_file():
                return False
            body = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(str(target)))
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(body)
            return True

        def _serve_synthesized(self) -> bool:
            """Synthesize generated artifacts in memory so source dirs
            stay clean. Returns True if the response was sent.

            Handles four shapes:
              /<name>.html  + .md sibling   → stub from md→page title
              /<name>.json  + .md sibling   → md→page JSON
              /<name>.html  + .json sibling → stub from json's title
              /<docs>/site-manifest.json / llms.txt
                                            → fresh from compute_manifest
                                              / compute_llms_txt
            Real-file-on-disk always wins (returns False, letting the
            static handler serve it).
            """
            # Percent-DECODE before the path touches the filesystem: a
            # browser encodes every non-ASCII byte and every space, so
            # "ölçüm raporu.md" arrives as %C3%B6l%C3%A7%C3%BCm%20raporu
            # and no synthesis site would ever find its source.
            url_path = unquote(self.path.split("?", 1)[0])
            # Generated docs-root artifacts: synthesize from the docs dir
            # without writing anything to source.
            if self._serve_generated_artifact(url_path):
                return True
            if not (url_path.endswith(".html") or url_path.endswith(".json")):
                return False
            try:
                # Translate the URL path to a filesystem path. Resolve
                # manually relative to `root` — SimpleHTTPRequestHandler's
                # translate_path doesn't honour `directory=` consistently
                # across Python versions.
                rel = url_path.lstrip("/")
                fs = (root / rel).resolve()
                if root not in fs.parents and fs != root:
                    return False
            except (OSError, ValueError):
                return False
            if fs.exists():
                if url_path.endswith(".html") and fs.is_file():
                    return self._serve_shell(fs)
                # A page written as JSON leaves carrying the files its
                # `#f/` references name, as a converted .md page does;
                # anything else on disk is served as it is.
                if not url_path.endswith(".json") or not fs.is_file():
                    return False
                try:
                    page = json.loads(fs.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, UnicodeDecodeError, OSError):
                    return False
                if not _is_page(page) or not _page_carries(carry_file_refs(page, fs)):
                    return False
                return self._send_bytes(
                    json.dumps(page, ensure_ascii=False, indent=2).encode("utf-8"),
                    "application/json; charset=utf-8",
                )

            source_path = None
            for cand in (_source_sibling(fs),):
                if cand.exists():
                    source_path = cand
                    break
            json_path = fs.with_suffix(".json")
            body: bytes | None = None
            content_type: str | None = None

            def _synth_stub(page: dict, stem: str, source: Path) -> bytes:
                stub = _with_html_style(
                    _stub_for(_page_title(page) or stem, lang=_lang_of_page(page)),
                    _page_style(_page_meta(page), source),
                )
                # Nested pages need their _oku/ references walked back
                # up — to the NEAREST ancestor that holds the _oku kit
                # dir (dev layouts carry the symlink per docs root,
                # e.g. docs/_oku and examples/_oku), falling back to
                # the serve root. Applies to EVERY synthesized stub —
                # source-derived and json-derived alike.
                depth = 0
                anc = fs.parent
                while anc != root and not (anc / "_oku").exists():
                    anc = anc.parent
                    depth += 1
                if not (anc / "_oku").exists():
                    depth = len(fs.relative_to(root).parts) - 1
                if depth > 0:
                    stub = _retarget_kit_urls(stub, depth)
                return stub.encode("utf-8")

            if source_path is not None:
                page = _page_from_source_file(source_path, tree=root)
                if page is None:
                    return False
                if url_path.endswith(".json"):
                    body = json.dumps(page, ensure_ascii=False, indent=2).encode("utf-8")
                    content_type = "application/json; charset=utf-8"
                else:
                    body = _synth_stub(page, fs.stem, source_path)
                    content_type = "text/html; charset=utf-8"
            elif url_path.endswith(".html") and json_path.exists():
                # The .json file IS on disk; only the .html shell is missing.
                # Synthesize the stub from the json's title (D5).
                try:
                    page = json.loads(json_path.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, UnicodeDecodeError, OSError):
                    return False
                if not _is_page(page):
                    return False
                body = _synth_stub(page, json_path.stem, json_path)
                content_type = "text/html; charset=utf-8"
            else:
                return False

            return self._send_bytes(body, content_type)

        def _serve_shell(self, fs: Path) -> bool:
            """The shell `oku init` wrote, refreshed the way the build
            refreshes it: this tree's manifest in place of the one of the
            day it was written, and the language of the page it shows on
            `<html>` — the `.md` beside it, or for a front door the
            tree's. Served as it was on disk, a Turkish tree's front door
            opened in English listing the pages init had seen, while both
            built trees were right. An `.html` with a body of its own, or
            no manifest in it, is the author's and goes out untouched.
            """
            try:
                text = fs.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                return False
            if not _is_default_shaped_stub(text) or not _INLINE_MANIFEST_RE.search(text):
                return False
            manifest = compute_manifest(fs.parent)
            fresh = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).replace(
                "</script", "<\\/script"
            )
            text = _INLINE_MANIFEST_RE.sub(lambda m: f"window.__okuManifest={fresh};</script>", text, count=1)
            source = _source_sibling(fs)
            lang, meta = manifest.get("lang", "en"), {}
            if source.is_file():
                try:
                    meta = _strip_md_front_matter(source.read_text(encoding="utf-8"))[1] or {}
                    lang = _page_language(source, meta)
                except (OSError, UnicodeDecodeError):
                    pass
            text = _with_html_style(_with_html_lang(text, lang), _page_style(meta, fs))
            return self._send_bytes(text.encode("utf-8"), "text/html; charset=utf-8")

        def _send_bytes(self, body: bytes, content_type: str) -> bool:
            try:
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return True

        def _serve_generated_artifact(self, url_path: str) -> bool:
            """Synthesize site-manifest.json or llms.txt for any URL
            ending with one of those filenames. The docs root is the
            URL's parent directory: GET /docs/site-manifest.json
            means "manifest of pages under root/docs". Returns True if
            the request was handled."""
            artifact_name = url_path.rsplit("/", 1)[-1]
            if artifact_name not in (
                "site-manifest.json",
                "llms.txt",
                "kit.json",
            ):
                return False
            if artifact_name == "kit.json":
                # The project has ONE kit.json (glossary domains, language),
                # usually in docs/. chrome.js asks for it at whatever docs
                # root the page resolved to, so a page outside that folder
                # would lose its glossary entirely. Serve the project's copy
                # wherever it is asked for; a real file on disk still wins.
                if (root / url_path.lstrip("/")).exists():
                    return False
                found = find_kit_json(root)
                if found is None:
                    return False
                body = found.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(body)
                return True
            try:
                rel_dir = url_path.lstrip("/").rsplit("/", 1)[0] if "/" in url_path.lstrip("/") else ""
                docs_root = (root / rel_dir).resolve() if rel_dir else root
                if docs_root != root and root not in docs_root.parents:
                    return False
                if not docs_root.exists():
                    return False
            except (OSError, ValueError):
                return False
            if artifact_name == "llms.txt":
                body = compute_llms_txt(docs_root).encode("utf-8")
                content_type = "text/plain; charset=utf-8"
            else:
                manifest = compute_manifest(docs_root)
                # Only the live server says where the tree sits on disk,
                # and only while it is bound to loopback: then it answers
                # the author on their own machine. A built manifest is
                # handed to other people and never carries this. The viewer uses it to show a file's
                # full path, which a built page derives from its own URL.
                if local_only:
                    manifest["root_abs"] = docs_root.resolve().as_posix()
                body = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
                content_type = "application/json; charset=utf-8"
            try:
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return True

        def _serve_reload_stream(self) -> None:
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache, no-transform")
                self.send_header("Connection", "keep-alive")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
            except (BrokenPipeError, ConnectionResetError):
                return
            q: queue.Queue = queue.Queue(maxsize=8)
            with _SSE_LOCK:
                _SSE_CLIENTS.append(q)
            try:
                self.wfile.write(b": hello\n\n")
                self.wfile.flush()
                while True:
                    try:
                        msg = q.get(timeout=25)
                        self.wfile.write(f"data: {msg}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    except queue.Empty:
                        # keepalive comment — many proxies drop idle SSE
                        # connections after 30s; 25s is well inside that.
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                with _SSE_LOCK:
                    if q in _SSE_CLIENTS:
                        _SSE_CLIENTS.remove(q)

        def log_message(self, fmt: str, *args) -> None:  # noqa: N802
            # Suppress the per-request log for /__reload — it spams once
            # per second from the keepalive when a tab is open.
            try:
                first = args[0] if args else ""
                if "/__reload" in str(first):
                    return
            except Exception:
                pass
            super().log_message(fmt, *args)

    return _Handler


def _pick_open_target(htmls: list[Path], user_cwd: Path, root: Path) -> Path | None:
    """Choose the page to auto-open. Preference order:
    1. First page in the site tree (`nav_sort_key` order) — this is what
       the sidebar shows as "page 1", so the user lands on real content
       instead of an empty index.
    2. <user_cwd>/index.html if it's on disk under the user's directory.
    3. Fallbacks: first index.html under user_cwd, first HTML, etc.
    """
    if not htmls:
        return None
    try:
        rel_user = user_cwd.resolve().relative_to(root.resolve())
    except ValueError:
        rel_user = Path(".")
    user_prefix = (root / rel_user).resolve()
    html_set = {h.resolve() for h in htmls}

    # Primary: the first page in the manifest, which compute_manifest
    # sorts with `nav_sort_key` — so pages[0] IS the tree's first row,
    # the one a user would open first if browsing the sidebar.
    try:
        manifest = compute_manifest(root)
        entries = manifest.get("pages") or []
        for entry in entries:
            cand = (root / entry["path"]).resolve()
            if cand in html_set:
                # Prefer pages under the user's cwd when one matches,
                # so `cd subdir && oku serve` opens that subdir's first.
                if user_prefix in cand.parents or cand == user_prefix:
                    return cand
        # No user-cwd-local match; fall through to the first entry.
        for entry in entries:
            cand = (root / entry["path"]).resolve()
            if cand in html_set:
                return cand
    except (OSError, ValueError, KeyError):
        pass

    # Fallback chain — same as before, in case manifest computation
    # fails or returns nothing.
    direct = user_prefix / "index.html"
    if direct.exists():
        return direct
    under_user = [h for h in htmls if str(h.resolve()).startswith(str(user_prefix))]
    for h in under_user:
        if h.name == "index.html":
            return h
    if under_user:
        return under_user[0]
    skipped = {"_internal", "examples"}
    public = [h for h in htmls if not (set(h.relative_to(root).parts) & skipped)]
    if public:
        return public[0]
    return htmls[0]


def _is_loopback(host: str) -> bool:
    """Whether an address reaches only this machine.

    Kept as a function rather than a `host == "127.0.0.1"` comparison
    because `::1`, `localhost` and the whole 127.0.0.0/8 block are all
    loopback, and a warning that fires on `127.0.0.2` is one people
    learn to ignore. An empty host is the WILDCARD, not loopback — that
    conflation is the defect this replaces.
    """
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost"


def _host_header_is_loopback(value: str | None) -> bool:
    """Whether a request's Host header names this machine.

    An absent header passes: a browser always sends one, so only a
    non-browser client omits it, and that client is not the rebinding
    threat this guards against.
    """
    if value is None:
        return True
    host = value.strip().lower()
    if host.startswith("["):
        host = host[1 : host.find("]")] if "]" in host else host
    elif host.count(":") == 1:
        host = host.split(":", 1)[0]
    return _is_loopback(host)


# Without --port, serve takes the first free port in this range. With it,
# exactly that port or nothing: a caller that names a port (a dev board
# probing it, a second project kept off the first one's port) is relying
# on it, and quietly landing one higher would serve somewhere nobody looks.
_SERVE_FIRST_PORT = 9876
_SERVE_LAST_PORT = 9900

# Exit code when the port --port names is held by another process: a
# precondition outside oku (sysexits EX_TEMPFAIL), not a failure of it.
_EXIT_PORT_HELD = 75


def _serve_port(value: str) -> int:
    """argparse type for --port: an integer TCP port, 0 meaning "any"."""
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a port number: {value!r}") from None
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError(f"port out of range 0-65535: {port}")
    return port


def cmd_serve(args: argparse.Namespace) -> int:
    """Start an HTTP server at the project root and print HTTP URLs for every HTML.

    Why: file:// has browser-specific restrictions (symlink resolution, CORS-like
    rules, cross-directory script loading). Serving via HTTP makes all references
    resolve reliably across Chrome, Safari, Firefox.

    By default, also starts a filesystem watcher and an SSE channel at
    /__reload — chrome.js opens an EventSource to it and reloads the
    tab when source changes. Disable with --no-watch.
    """
    cwd = Path.cwd()
    root = find_project_root(cwd)
    # Serve reads the kit in place rather than copying it, so the
    # carried-grammar list is refreshed here the way the two build trees
    # refresh it on the way out — three delivery modes, one statement of
    # what the vendor directory holds.
    _write_prism_carried()
    user_cwd = cwd  # capture before chdir so we can prefer pages near where the user was
    os.chdir(root)
    handler_cls = _make_serve_handler(
        root, local_only=_is_loopback(getattr(args, "host", "127.0.0.1") or "127.0.0.1")
    )

    # Loopback by default. The previous bind was `("", port)` — every
    # interface — while the line printed underneath said `localhost`,
    # so the one place a reader could check said the opposite of what
    # happened. What is published is not a doc tree: `_make_serve_handler`
    # serves the PROJECT root, which is the working copy, `.env` and all,
    # to anyone who can route to this machine. On a café or hotel network
    # that is everyone on it.
    host = getattr(args, "host", "127.0.0.1") or "127.0.0.1"
    wanted = getattr(args, "port", None)
    httpd = None
    if wanted is not None:
        try:
            httpd = http.server.ThreadingHTTPServer((host, wanted), handler_cls)
        except OSError as exc:
            if exc.errno == errno.EADDRINUSE:
                print(f"✗ Port {wanted} is in use; --port serves on that port or not at all", file=sys.stderr)
                return _EXIT_PORT_HELD
            print(f"✗ Could not bind {host}:{wanted}: {exc.strerror or exc}", file=sys.stderr)
            return 1
    else:
        for port in range(_SERVE_FIRST_PORT, _SERVE_LAST_PORT + 1):
            try:
                httpd = http.server.ThreadingHTTPServer((host, port), handler_cls)
                break
            except OSError:
                continue
        else:
            print(f"✗ Could not find a free port in {_SERVE_FIRST_PORT}–{_SERVE_LAST_PORT}", file=sys.stderr)
            return 1
    assert httpd is not None
    httpd.daemon_threads = True  # let Ctrl-C terminate hung SSE threads cleanly

    # Source dirs stay clean: site-manifest.{json,js} and llms.txt are
    # synthesized in memory by _serve_generated_artifact on each request.
    # Markdown twins, the build's pagefind index, and dist outputs all
    # land under dist/ via `oku build`.

    htmls = sorted(p for p in root.rglob("*.html") if not any(part in SKIP_DIRS for part in p.parts))

    # Serve-time Pagefind index (background, best-effort) so search works
    # without requiring the user to run `oku build` first.
    search_enabled = not getattr(args, "no_search", False)
    if search_enabled:
        threading.Thread(
            target=_build_serve_search_index, args=(root,), name="oku-search", daemon=True
        ).start()

    # Filesystem watcher → SSE broadcast → in-browser reload.
    watch_enabled = not getattr(args, "no_watch", False)
    watcher_stop = threading.Event()
    watcher_thread = None
    if watch_enabled:
        watcher_thread = threading.Thread(
            target=_watcher_loop,
            args=(root, watcher_stop),
            name="oku-watcher",
            daemon=True,
        )
        watcher_thread.start()

    # Print what was actually bound, not a friendly constant.
    bound_host, bound_port = httpd.server_address[0], httpd.server_address[1]
    loopback = _is_loopback(bound_host)
    display = "localhost" if loopback else bound_host
    print(f"✓ Serving {root} on http://{display}:{bound_port}  (bound {bound_host})")
    if not loopback:
        print(
            f"  ⚠ Reachable from the network. Everything under {root} is readable "
            "by anyone who can route to this machine, with no password."
        )
    if watch_enabled:
        print("  Live reload: on  (SSE at /__reload — disable with --no-watch)")
    else:
        print("  Live reload: off")
    print("  Stop with Ctrl-C.")
    print()
    target = _pick_open_target(htmls, user_cwd, root)
    if htmls:
        print("  HTML files:")
        for h in htmls:
            rel = h.relative_to(root)
            marker = "  ←" if target is not None and h == target else ""
            print(f"    http://{display}:{bound_port}/{rel}{marker}")
        if target is not None and not getattr(args, "no_open", False):
            webbrowser.open(f"http://{display}:{bound_port}/{target.relative_to(root)}")
    print()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n✓ Stopped.")
        watcher_stop.set()
        httpd.shutdown()
        httpd.server_close()
    return 0


def _page_content_fingerprint(page: dict) -> tuple[str, str, str]:
    """Title, typed blocks and prose of a page, in a form that survives
    markdown emission. Two pages with the same fingerprint render the
    same content — used to prove a migration is lossless before the
    source JSON is deleted."""
    v2 = _v1_to_v2(page) if (page.get("kind") == "page" and not page.get("k")) else page
    body = v2.get("b") or []
    typed = json.dumps([b for b in body if isinstance(b, dict)], sort_keys=True, ensure_ascii=False)
    prose = re.sub(r"\s+", " ", " ".join(b for b in body if isinstance(b, str))).strip()
    return (str(v2.get("t") or ""), typed, prose, _comparable_meta(v2))


def _comparable_meta(page: dict) -> str:
    """The front-matter a migration must carry across, as one string.

    The fingerprint used to be title + typed blocks + prose, and `m` was
    not in it — so a value the emitter could not write came back missing
    or changed, the round trip was declared lossless, and the source
    JSON was deleted. Measured on a page carrying four ordinary keys:
    a multi-line `summary` vanished, `tags: ["a","b"]` came back as the
    literal string `"['a', 'b']"`, `order: "007"` as the int 7 and
    `flag: "true"` as a bool. All four passed as lossless.

    Private and derived keys are excluded because they are meant not to
    survive: `_derived` names what the build works out again on the
    next run, and re-emitting those into a source is what freezes them
    stale.
    """
    meta = page.get("m") or {}
    derived = set(meta.get("_derived") or ())
    keep = {k: v for k, v in meta.items() if not k.startswith("_") and k not in derived}
    return json.dumps(keep, sort_keys=True, ensure_ascii=False, default=str)


# ---------- oku preview ----------
#
# One page, rendered for an editor's preview panel. It goes through
# build_standalone, so what the editor shows is the build's own output for
# that page; the markdown comes from the caller, because an editor's buffer
# is usually ahead of the file on disk. The JSON on stdout is the contract
# an editor extension is written against, and PREVIEW_PROTOCOL names it.

# Raised when a request or response changes shape, so an extension can
# refuse an oku it does not speak to instead of failing on a missing field.
PREVIEW_PROTOCOL = 6

# Runs before chrome-boot.js reads `theme-pref`, so the first paint is in
# the editor's theme; and keeps the reader's place across the reload an
# editor does after every edit. `instant`, because the kit sets
# `scroll-behavior: smooth` on <html>: a plain scrollTo animated the page
# down from the top on every keystroke (1938 of 2400 px after 300 ms).
_PREVIEW_SHIM = """<script>/* oku preview */
(function () {
  var theme = __THEME__;
  try { if (theme) localStorage.setItem('theme-pref', theme); } catch (e) {}
  var key = 'oku-preview-scroll:' + location.pathname;
  try { history.scrollRestoration = 'manual'; } catch (e) {}
  function restore() {
    var y = 0;
    try { y = +sessionStorage.getItem(key) || 0; } catch (e) {}
    if (y) window.scrollTo({ top: y, behavior: 'instant' });
  }
  window.addEventListener('oku:rendered', function () {
    requestAnimationFrame(restore);
    setTimeout(restore, 250);
  }, { once: true });
  var t;
  window.addEventListener('scroll', function () {
    clearTimeout(t);
    t = setTimeout(function () {
      try { sessionStorage.setItem(key, String(window.scrollY)); } catch (e) {}
    }, 80);
  }, { passive: true });
})();
</script>
"""


class PreviewError(Exception):
    """A request `oku preview` cannot render, in words for the editor."""


def _require_markdown(md: Path) -> Path:
    if md.suffix.lower() != ".md":
        raise PreviewError(f"{md} is not a markdown page (.md)")
    return md


def _preview_source(path: Path) -> Path | None:
    """The page a preview of `path` draws, or None for a tree's front door.

    A `.md` is itself. An `.html` is a shell the runtime fills from the
    page beside it (`_source_sibling`, the file `oku serve` answers for
    its `.json`), so it previews that page. An `index.html` with no page
    beside it is the front door `oku init` writes, which the runtime
    draws from the manifest and `oku build` ships as such; an editor
    opening it used to be told it was not a markdown page.
    """
    suffix = path.suffix.lower()
    if suffix == ".md":
        return path
    if suffix != ".html":
        raise PreviewError(f"{path} is not a page (a .md, or the .html shell of one)")
    source = _source_sibling(path)
    if source.is_file():
        return source
    if not path.is_file():
        raise PreviewError(f"{path} does not exist")
    if path.name != "index.html":
        raise PreviewError(f"{path} is the shell of a page, and there is no {source.name} beside it")
    return None


def _preview_tree_root(md: Path) -> Path:
    """The tree a page is previewed in: the directory of the nearest
    kit.json between the page and its project fence, else the page's own.

    Bounded by the fence on purpose. `_nearest_kit_data` walks to the
    filesystem root, which is right for reading a configuration and wrong
    for choosing a tree to walk: a stray kit.json in the home directory
    would make every file under it part of the preview's site tree.
    """
    fence = project_root_for(md.parent)
    for d in (md.parent, *md.parent.parents):
        if (d / "kit.json").is_file():
            return d
        if d == fence:
            break
    return md.parent


def preview_page(
    path: Path,
    text: str,
    out_base: Path,
    *,
    theme: str | None = None,
    trees: dict[Path, tuple[dict, dict]] | None = None,
) -> dict:
    """Write the page an editor previews for `path` holding `text`, and say
    where it went: {"html", "page", "shell", "root", "out", "ms", "notes"}.

    `path` is a `.md`, or an `.html` shell (`_preview_source`): a shell
    previews the page beside it as saved, and `text` is not read; a front
    door draws the tree's pages from the manifest, as the build ships it,
    and has no `page` — the reply's `page` is null and an editor reloads.

    `page` is the page JSON the HTML inlines, written beside it, and
    `shell` fingerprints everything else the HTML carries — the kit, the
    manifest, the kit.json bundle, the string table, the linked .md files,
    the theme, `<title>` and `<html lang>`. Two renders with the same
    `html` and `shell` differ only in the page, so an editor showing the
    first can hand the second's `page` to `OkuRenderer.update` and keep
    the reader's place; a different `shell` needs a reload. A digest of
    the HTML rather than a list of what it holds, because a list is what
    misses the next thing somebody inlines.

    Every page of one tree lands in one directory under `out_base`, named
    from the tree's path, so the site tree's relative links reach siblings
    rendered from the same tree and an editor can map one back to its
    source. `trees` is the long-running mode's memory: per tree, the
    snapshot it was last seen at and the manifest computed then. A tree
    that changed since drops every cache derived from it — the reason
    `_forget_tree_state` exists, from `oku serve`.
    """
    started = time.perf_counter()
    path = path.resolve()
    md = _preview_source(path)
    if md is not None and md != path:
        text = _read_preview_source(md)
    root = _preview_tree_root(md or path)
    manifest = None
    snapshot: dict = {}
    if trees is not None:
        snapshot = _snapshot_tree(root)
        held = trees.get(root)
        if held is not None and held[0] == snapshot:
            manifest = held[1]
        else:
            _forget_tree_state()
    page = None
    if md is not None:
        lines: dict[int, int] = {}
        page = page_from_markdown(md, text, block_lines=lines, tree=_preview_tree_root(md))
        # Where each block starts in the source, so the editor beside the page
        # and the page can follow each other (OkuRenderer.scrollToLine / lineAt).
        # Preview only: a built page has no editor, and the numbers would change
        # in every artifact on every edit above them.
        page.setdefault("m", {})["_lines"] = [lines.get(i) for i in range(len(page.get("b", [])))]
    converted = time.perf_counter()
    if manifest is None:
        manifest = compute_manifest(root)
        # Written for an editor on this machine, which is the case where
        # `oku serve` on loopback hands the viewer the tree's real path;
        # nothing here is handed to anyone else.
        manifest["root_abs"] = root.as_posix()
        if trees is not None:
            # Saving the page changes the snapshot and nothing a reader of
            # the tree could see; keep the manifest already held, or its
            # fresh `generated_at` alone would change `shell` and turn every
            # save into a reload.
            held = trees.get(root)
            if held is not None and _without_timestamp(held[1]) == _without_timestamp(manifest):
                manifest = held[1]
            trees[root] = (snapshot, manifest)
    listed = time.perf_counter()

    out = out_base.resolve() / hashlib.sha1(root.as_posix().encode()).hexdigest()[:12]
    rel_html = (md or path).relative_to(root).with_suffix(".html")
    shim = _PREVIEW_SHIM.replace("__THEME__", json.dumps(theme))
    if md is not None:
        stub = _stub_for(page.get("t") or md.stem, lang=_lang_of_page(page))
    else:
        # The shell on disk, which is the one the build fills.
        stub = path.read_text(encoding="utf-8")
    stub = stub.replace('<script src="_oku/chrome-boot.js', shim + '<script src="_oku/chrome-boot.js', 1)
    # build_standalone narrates what it could not carry; in --serve mode
    # stdout is the protocol, so the lines travel in the response instead.
    narrated = io.StringIO()
    with contextlib.redirect_stdout(narrated):
        inlined = build_standalone([(root / rel_html, stub, page)], out, root, manifest=manifest)
    html = out / rel_html
    page_text = inlined[html]
    shell = html.read_text(encoding="utf-8")
    page_json = None
    if page_text is not None:  # None only for a front door
        page_json = html.with_suffix(".json")
        page_json.write_text(page_text, encoding="utf-8")
        shell = shell.replace(page_text.replace("</script", "<\\/script"), "", 1)
    written = time.perf_counter()
    return {
        "html": html.as_posix(),
        "page": page_json.as_posix() if page_json else None,
        "shell": hashlib.sha1(shell.encode("utf-8")).hexdigest()[:16],
        "root": root.as_posix(),
        "out": out.as_posix(),
        "ms": {
            "convert": round(1000 * (converted - started)),
            "manifest": round(1000 * (listed - converted)),
            "standalone": round(1000 * (written - listed)),
        },
        "notes": [line.strip() for line in narrated.getvalue().splitlines() if line.strip()],
    }


def _without_timestamp(manifest: dict) -> dict:
    return {k: v for k, v in manifest.items() if k != "generated_at"}


def _emit(obj: dict) -> None:
    """One JSON line on stdout, UTF-8 whatever the locale: an editor that
    starts oku from its Dock icon may hand the child none."""
    sys.stdout.buffer.write(json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n")
    sys.stdout.buffer.flush()


def _preview_serve(out_base: Path) -> int:
    """`oku preview --serve`: one request per stdin line, one response per
    stdout line, until stdin closes.

    Request  {"id", "path", "text"?, "theme"?} — `text` absent reads the file;
    `path` may be an `.html` shell (`_preview_source`).
    Response {"id", "html", "page", "shell", "root", "out", "ms", "notes"}
    or {"id", "error"}; `page` is null for a front door.
    Request  {"id", "path", "text"?, "check": true} lints instead of
    rendering: {"id", "issues", "ms"} (check_buffer).
    Request  {"id", "path", "text"?, "fix": true} answers with the text as
    `oku check --fix` would leave it: {"id", "text", "moved"} (fix_buffer).
    Request  {"id", "path", "text"?, "registry": true} answers with what the
    page can name with `#g/` and `#x/`: {"id", "glossary", "extrefs"}
    (registry_entries).
    The first line out is a greeting naming the protocol, so an extension
    can tell an oku it does not speak to from one that is merely slow. It
    also maps every `oku-*` fence to a JSON schema for its body
    (fence_schemas), written under `out_base`, and names the link prefixes
    that are not anchors (`inline`, _INLINE_KINDS): `#f/src/x.py` is a file,
    and an editor reading it as a heading id reports it as one it cannot find.
    `snippets` is every component an editor can insert (fence_snippets),
    `front_matter` the schema of a page's front-matter (front_matter_schema)
    and `admonitions` the `> [!TYPE]` alerts with what each is for.
    """
    trees: dict[Path, tuple[dict, dict]] = {}
    held: dict[Path, tuple[dict, list]] = {}
    listed: dict[Path, tuple[dict, list]] = {}
    fences = fence_schemas(out_base / "schemas")
    _emit(
        {
            "protocol": PREVIEW_PROTOCOL,
            "oku": _PKG_VERSION,
            "kit": _kit_build_stamp(),
            "fences": fences,
            "inline": _INLINE_KINDS,
            "snippets": fence_snippets(),
            "front_matter": front_matter_schema(out_base / "schemas"),
            "admonitions": _ADMONITION_TYPES,
        }
    )
    for raw in sys.stdin.buffer:
        if not raw.strip():
            continue
        req_id = None
        try:
            try:
                req = json.loads(raw.decode("utf-8"))
            except ValueError as e:
                raise PreviewError(f"a request is one JSON object per line: {e}") from e
            if not isinstance(req, dict):
                raise PreviewError("a request is a JSON object")
            req_id = req.get("id")
            path, text, theme = req.get("path"), req.get("text"), req.get("theme")
            if not isinstance(path, str):
                raise PreviewError("`path` is required")
            if theme not in (None, "light", "dark"):
                raise PreviewError(f"`theme` is light, dark or absent, not {theme!r}")
            md = Path(path)
            if text is None:
                text = _read_preview_source(md)
            elif not isinstance(text, str):
                raise PreviewError("`text` is a string")
            if req.get("check") is True:
                _emit({"id": req_id, **check_buffer(md, text, held=held)})
                continue
            if req.get("fix") is True:
                _emit({"id": req_id, **fix_buffer(md, text, held=held)})
                continue
            if req.get("registry") is True:
                _emit({"id": req_id, **registry_entries(md, req.get("text"), listed=listed)})
                continue
            anchor = req.get("anchor")
            if anchor is not None:
                if not isinstance(anchor, str):
                    raise PreviewError("`anchor` is a heading id, a string")
                _emit({"id": req_id, "line": heading_lines(md, text).get(anchor)})
                continue
            _emit({"id": req_id, **preview_page(md, text, out_base, theme=theme, trees=trees)})
        except PreviewError as e:
            _emit({"id": req_id, "error": str(e)})
        except SystemExit as e:  # the CLI's stop (a broken install) answers this request and ends nothing
            _emit({"id": req_id, "error": str(e.code)})
        except Exception as e:  # one page that breaks the build must not end the editor's session
            _emit({"id": req_id, "error": f"{type(e).__name__}: {e}"})
    return 0


def fence_schemas(dest: Path) -> dict[str, str]:
    """Write one JSON schema per `oku-*` fence into `dest` and map each fence
    tag to its file.

    For an editor: the body of an `oku-X` fence is `$defs[X]` of the page
    schema without the `k` the converter adds, so it is that def with `k`
    no longer required (an author who writes it anyway is not wrong — the
    converter drops it). Generated rather than shipped, so the fences and
    their shapes have one source, the schema `oku check` validates with.
    """
    schema = json.loads((KIT_DIR / "schema" / "page.schema.json").read_text(encoding="utf-8"))
    defs = schema["$defs"]
    dest.mkdir(parents=True, exist_ok=True)
    out: dict[str, str] = {}
    for kind in sorted(_FENCE_KINDS):
        body = dict(defs[kind])
        body["required"] = [r for r in body.get("required", []) if r != "k"]
        doc = {"$schema": schema["$schema"], "title": f"oku-{kind}", **body, "$defs": defs}
        target = dest / f"oku-{kind}.schema.json"
        text = json.dumps(doc, ensure_ascii=False, indent=1)
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            partial = target.with_suffix(f".{os.getpid()}.tmp")
            partial.write_text(text, encoding="utf-8")
            partial.replace(target)
        out[f"oku-{kind}"] = target.as_posix()
    return out


def front_matter_schema(dest: Path) -> str:
    """Write a JSON schema for a page's front-matter into `dest` and return
    its path.

    The keys and their words are `oku spec front-matter`'s — `$defs.meta`
    of the page schema plus `title` — so an editor completing a key, or
    showing what one does, says what the spec says. Three things are
    added for an editor: `accent` offers the seven tokens the kit tunes
    while still taking any CSS colour, `style` offers the styles the kit
    has, and a derived key says so. Unknown keys are allowed: `oku check` reports them, with
    the nearest known one, and a second report here would be noise.
    """
    schema = json.loads((KIT_DIR / "schema" / "page.schema.json").read_text(encoding="utf-8"))
    props = dict((schema.get("$defs", {}).get("meta") or {}).get("properties") or {})
    rows = {"title": {"type": "string", "description": "Page title. Required."}, **props}
    for key, why in _DERIVABLE_META.items():
        if key in rows:
            said = rows[key].get("description", "")
            rows[key] = {
                **rows[key],
                "description": f"{said} Set it only to override what the build derives from {why}.",
            }
    if "accent" in rows:
        rows["accent"] = {
            "description": rows["accent"].get("description", ""),
            "anyOf": [{"enum": list(_KIT_ACCENTS)}, {"type": "string"}],
        }
    if "style" in rows:
        rows["style"] = {**rows["style"], "enum": [style["name"] for style in kit_styles()]}
    doc = {
        "$schema": schema["$schema"],
        "title": "oku page front-matter",
        "type": "object",
        "required": ["title"],
        "properties": rows,
    }
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "front-matter.schema.json"
    text = json.dumps(doc, ensure_ascii=False, indent=1)
    if not target.exists() or target.read_text(encoding="utf-8") != text:
        partial = target.with_suffix(f".{os.getpid()}.tmp")
        partial.write_text(text, encoding="utf-8")
        partial.replace(target)
    return target.as_posix()


def fence_snippets() -> list[dict]:
    """Every component an author can start from, as an editor inserts it:
    `{"tag", "type", "body"}`, one per fence kind and one per chart type
    (`type` names it; null for any other kind).

    The bodies are the payloads `oku spec` prints, from the same
    examples.json `test_spec_examples.py` holds valid, so an editor's
    starting point is a payload that draws rather than a list of keys. The
    chart kind's own example is left out: it is one of the 53 types, each
    of which has an entry.
    """
    ex = _load_examples()
    blocks = ex.get("blocks") or {}
    out = [
        {"tag": f"oku-{kind}", "type": None, "body": _hand_layout(blocks[kind])}
        for kind in sorted(_FENCE_KINDS)
        if kind in blocks and kind != "chart"
    ]
    out += [
        {"tag": "oku-chart", "type": name, "body": _hand_layout(payload)}
        for name, payload in sorted((ex.get("charts") or {}).items())
    ]
    return out


def _hand_layout(payload: dict) -> str:
    """A fence body laid out for somebody typing into it: a key per line, a
    list of records one record per line, and everything inside a line
    compact. `oku spec` prints one line, which is what a page stores and
    what a reader of the source skims past; in an editor, a record per line
    is what makes the third row as easy to change as the first."""

    def one(value: object) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))

    lines = []
    for i, (key, value) in enumerate(payload.items()):
        comma = "," if i < len(payload) - 1 else ""
        if isinstance(value, list) and value and all(isinstance(v, (dict, list)) for v in value):
            rows = ",\n".join(f"    {one(v)}" for v in value)
            lines.append(f"  {one(key)}: [\n{rows}\n  ]{comma}")
        else:
            lines.append(f"  {one(key)}: {one(value)}{comma}")
    return "{\n" + "\n".join(lines) + "\n}"


def registry_entries(
    md: Path, text: str | None = None, *, listed: dict[Path, tuple[dict, list]] | None = None
) -> dict:
    """Every glossary term and external reference a page at `md` can name
    with `#g/` and `#x/`, with the definition a reader would see on hover:
    `{"glossary": [{"term", "domain", "def"}], "extrefs": [...], "pages":
    [{"id", "title"}]}` — the last being what its `parent:` can name.

    The slice is the one `oku check` resolves the page's references against
    (`_active_registry`: the domains the page's kit.json activates, plus the
    project's own entries over them), so a term an editor offers is one the
    check accepts and the runtime finds. The definition is in the page's
    language when the entry has one, else English, else the first it has;
    `text` is the page's unsaved buffer, read for a `lang:` in it.

    `listed` is the long-running mode's memory, kept the way preview_page
    keeps `trees`: per tree, the snapshot it was last seen at and the
    pages read from it then. Listing them is a manifest of the whole tree,
    nearly all of what this costs, and a completion asks again every few
    seconds; a tree that changed since drops every cache derived from it
    and is read again.
    """
    md = md.resolve()
    root = _preview_tree_root(md)
    held = None
    if listed is not None:
        snapshot = _snapshot_tree(root)
        held = listed.get(root)
        if held is not None and held[0] != snapshot:
            held = None
        if held is None:
            _forget_tree_state()
    page_kit = _nearest_kit_json(md.parent, root) or find_kit_json(root)
    meta = _strip_md_front_matter(text)[1] if text is not None else None
    lang = _page_language(md, meta)
    local: dict = {}
    if page_kit is not None:
        try:
            loaded = json.loads(page_kit.read_text(encoding="utf-8"))
            local = loaded if isinstance(loaded, dict) else {}
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            local = {}
    out: dict[str, list[dict]] = {}
    for kind in ("glossary", "extrefs"):
        active, _ = _active_registry(_load_registry(KIT_DIR, kind), kind, page_kit)
        central = _registry_texts(kind)
        mine = local.get(kind) if isinstance(local.get(kind), dict) else {}
        rows = []
        for entry in sorted(active.values(), key=lambda e: e["term"].lower()):
            domain, term = entry["domain"], entry["term"]
            langs = (mine.get(domain) or {}).get(term) or central.get(domain, {}).get(term) or {}
            rows.append({"term": term, "domain": domain, "def": _registry_def(langs, lang)})
        out[kind] = rows
    # What `parent:` can name: every page of the tree by its stem, the
    # value the manifest groups a page under.
    if held is None:
        pages = [
            {"id": e["source"].rsplit(".", 1)[0], "title": e["title"]}
            for e in compute_manifest(root)["pages"]
            if isinstance(e.get("source"), str)
        ]
        if listed is not None:
            listed[root] = (snapshot, pages)
    else:
        pages = held[1]
    out["pages"] = pages
    return out


def fix_buffer(md: Path, text: str, *, held: dict[Path, tuple[dict, list]] | None = None) -> dict:
    """The page's text as `oku check --fix` would leave it, for an editor
    applying the fix to an unsaved buffer: `{"text", "moved"}`.

    The same rule as `apply_path_chip_fixes`: apply what the report said.
    The buffer is checked inside its tree first, and only a page the check
    reports `path-in-code-span` on is rewritten, with the predicate the
    build uses — so a README the check exempts is left as it is.
    """
    reported = check_buffer(md, text, held=held)["issues"]
    if not any(i["code"] == "path-in-code-span" for i in reported):
        return {"text": text, "moved": []}
    page = md.resolve()
    after, moved = _rewrite_code_span_paths(text, lambda t: offers_a_chip(t, page))
    return {"text": after, "moved": moved}


def _registry_texts(kind: str) -> dict[str, dict]:
    """The kit's central entries of one kind, by domain then term, as written."""
    out: dict[str, dict] = {}
    for f in sorted((KIT_DIR / kind).glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            continue
        out.setdefault(data.get("domain") or f.stem, {}).update(data.get("entries") or {})
    return out


def _registry_def(langs: object, lang: str) -> str:
    """An entry's definition as plain text, in `lang` when it has one."""
    if not isinstance(langs, dict) or not langs:
        return ""
    chosen = langs.get(lang) or langs.get("en") or next(iter(langs.values()))
    # A glossary entry says `def`, an external reference `summary`.
    text = (chosen.get("def") or chosen.get("summary") or "") if isinstance(chosen, dict) else ""
    return unescape(re.sub(r"<[^>]+>", "", str(text))).strip()


def heading_lines(md: Path, text: str) -> dict[str, int]:
    """Every heading id on the page, and the source line its heading is on.

    For an editor that follows a link to `other.md#setup` and wants the
    line rather than the top of the file. The ids are the ones `oku check`
    collects, through the same lint pass, so they are the set
    `unresolved-anchor` judges a link by; the slug rule itself is
    `_md_slug`, held against the renderer's by test_heading_slug.py. Two
    headings sharing an id answer with the first, as the document does.
    """
    lines: dict[int, int] = {}
    page = page_from_markdown(_require_markdown(md), text, block_lines=lines)
    found: dict[str, int] = {}
    open_els: list[tuple[str, int]] = []
    for idx, blk in enumerate(page.get("b", [])):
        base = lines.get(idx)
        if not isinstance(blk, str) or base is None:
            continue

        def _abs(rel: int | None, _base: int = base) -> int | None:
            return _base + rel - 1 if rel else None

        _issues, ids, *_ = _lint_md_string(blk, skip_prose=True, open_els=open_els, abs_line=_abs)
        for rel, hid in ids:
            found.setdefault(hid, base + rel - 1)
    return found


def check_buffer(md: Path, text: str, *, held: dict[Path, tuple[dict, list]] | None = None) -> dict:
    """What `oku check` would report for `md` if it held `text`:
    {"issues": [{severity, code, where, message, line?}], "ms"}.

    The page is checked inside its tree, because some of its findings are
    about other pages — a link to an anchor another page lacks, a
    translation whose original pins different ids, an accent its siblings
    do not share. The rest of the tree is linted as it is on disk and
    validated against the schema not at all (`schema_for`); only this
    page's findings are returned. `held` is the long-running mode's
    memory: per tree, the snapshot it was last seen at and its pages.
    """
    if not _HAS_JSONSCHEMA:
        # An editor shows nothing for a clean page, so an empty list here
        # would read as "nothing wrong" on a page nobody validated.
        raise PreviewError(_NO_JSONSCHEMA)
    started = time.perf_counter()
    md = _require_markdown(md).resolve()
    root = _preview_tree_root(md)
    pages = None
    snapshot = _snapshot_tree(root) if held is not None else {}
    if held is not None:
        kept = held.get(root)
        if kept is not None and kept[0] == snapshot:
            pages = kept[1]
        else:
            _forget_tree_state()
    if pages is None:
        pages = find_json_pages(root)
        if held is not None:
            held[root] = (snapshot, pages)
    lines: dict[int, int] = {}
    page = page_from_markdown(md, text, block_lines=lines, tree=root)
    virtual = _synth_json_path(md)
    converted = time.perf_counter()
    before = (_PAGE_SOURCE_OF.get(virtual), _PAGE_BLOCK_LINES.get(virtual))
    _remember_source(virtual, md, lines)
    try:
        others = [(p, d) for p, d in pages if p != virtual]
        issues = check_pages(others + [(virtual, page)], root, schema_for={virtual})
    finally:
        # The tree's own record of this page is the file on disk; a later
        # check of another page reads its lines from there.
        if before[0] is None:
            _PAGE_SOURCE_OF.pop(virtual, None)
            _PAGE_BLOCK_LINES.pop(virtual, None)
        else:
            _remember_source(virtual, before[0], before[1] or {})
    checked = time.perf_counter()
    mine = []
    for it in issues:
        if Path(it["path"]).resolve() != md:
            continue
        entry = {k: it[k] for k in ("severity", "code", "where", "message")}
        if it.get("line"):
            entry["line"] = it["line"]
        mine.append(entry)
    return {
        "issues": mine,
        "ms": {
            "convert": round((converted - started) * 1000),
            "check": round((checked - converted) * 1000),
        },
    }


def _read_preview_source(path: Path) -> str:
    """The text of the page a preview of `path` draws; a front door has none."""
    md = _preview_source(path)
    if md is None:
        return ""
    try:
        return md.read_text(encoding="utf-8")
    except FileNotFoundError as e:
        raise PreviewError(f"{md} does not exist") from e
    except UnicodeDecodeError as e:
        raise PreviewError(f"{md} is not UTF-8") from e


def cmd_preview(args: argparse.Namespace) -> int:
    out_base = Path(args.out)
    if args.serve:
        return _preview_serve(out_base)
    if args.path is None:
        print("oku preview: a page path is required (or --serve)", file=sys.stderr)
        return 2
    md = Path(args.path)
    try:
        if args.stdin:
            try:
                text = sys.stdin.buffer.read().decode("utf-8")
            except UnicodeDecodeError as e:
                raise PreviewError("stdin is not UTF-8") from e
        else:
            text = _read_preview_source(md)
        result = preview_page(md, text, out_base, theme=args.theme)
    except PreviewError as e:
        print(f"oku preview: {e}", file=sys.stderr)
        return 1
    _emit({"protocol": PREVIEW_PROTOCOL, **result})
    return 0


# ---------- main ----------
# ---------- vendored runtime dependencies ----------
#
# Two libraries are fetched from a CDN at RUNTIME: mermaid draws the
# diagrams, Prism colours the code. Measured on the built
# docs/architecture.html with the CDN blocked: 6 of 6 diagrams fail and
# 598 syntax tokens become 0. Line numbers survive — they were made
# independent of the CDN earlier.
#
# Inlining mermaid into each page is the obvious fix and the wrong one:
# it is 5,757,583 bytes (12.4.1) against a 1.5 MB page, and a doc tree pays that
# per page that draws anything. The files are identical across every
# document, so they are fetched ONCE into the installed kit and shared —
# which also stops a reader's browser re-fetching 3.3 MB per cold page
# load. The CDN stays as the fallback for a file that travels alone.
#
# mermaid is pinned to one release and one hash. It was `@10`, a range: a
# file vendored once kept whatever 10.x it got, and 10.x bundles a KaTeX
# with GHSA-238p-pmpm-9mq7 (prototype pollution bypasses `trust`; katex
# < 0.18.2). 12.4.1 bundles KaTeX 0.18.11. Diagram text comes from agents
# and from any Markdown a board opens, so it is not always trusted. The
# hash is the file's SRI digest (the same bytes on npm and jsDelivr): the
# fetch refuses other bytes, a vendored file without it is replaced, and
# chrome.js's CDN fallback carries it as `integrity` (test_vendor_pins).
_PRISM_VERSION = "1.29.0"
_MERMAID_VERSION = "12.4.1"
_MERMAID_SRI = "sha384-z0cuOi4jvuyyFKlaE/uufTDT1IuX+FasUgwIYWcQpTQbzihEruzZs4waB7YMxREO"
_PRISM_CDN = f"https://cdn.jsdelivr.net/npm/prismjs@{_PRISM_VERSION}/"
_MERMAID_CDN = f"https://cdn.jsdelivr.net/npm/mermaid@{_MERMAID_VERSION}/dist/mermaid.min.js"
# KaTeX draws ```math fences and `$…$` spans. Its own release, not the
# copy inside mermaid's bundle: that one is mermaid's to move, and whether
# the bundle exposes it is not something a page should depend on. 0.19.1
# is past GHSA-238p-pmpm-9mq7 (fixed in 0.18.2). Every file is pinned by
# its SRI digest — the script, the stylesheet and the twenty woff2 faces
# the stylesheet names beside itself (`fonts/…`), so a vendored copy is
# one release and the fonts work with no network. chrome.js's CDN
# fallback names the same release with the script's and the sheet's
# digests as `integrity` (test_vendor_pins).
_KATEX_VERSION = "0.19.1"
_KATEX_CDN = f"https://cdn.jsdelivr.net/npm/katex@{_KATEX_VERSION}/dist/"
_KATEX_FILES = {
    "katex.min.js": "sha384-a1WQdjRj162i159OYq041X6I4K8NenkrI09LlPmiHg0YOb7CR+wJOraXwK9abpnE",
    "katex.min.css": "sha384-WwGtaC6ywCHxA5cstpj/3+xIZvTez8dq2IcBQaXRkenHZ7FVVq1ZROtURwfbtTlG",
    "fonts/KaTeX_AMS-Regular.woff2": "sha384-PY9KakbvJJoGRFr9TsImY6e9PzVmMRFtphQ0xTPhQj7VgIR9nnPXP2nA4P49sNux",
    "fonts/KaTeX_Caligraphic-Bold.woff2": "sha384-GhFwF3Lk94gRRX3fKvK8qVRIaPRKBawaOWoLpTeJCC1rYaTrY7A8sjVjyaJCdvb0",
    "fonts/KaTeX_Caligraphic-Regular.woff2": "sha384-0LpsQdZ8FRkW+0vIhMl+kNMsgYPhTA7pbCJDt43k6AHTpq7dv67sLl+bIaMuOiON",
    "fonts/KaTeX_Fraktur-Bold.woff2": "sha384-23N9yDc6628Shv+2pdeDIDYIXemJPKfZaANtneHGjhBoaxqeQsZQFBRLj+0/drG9",
    "fonts/KaTeX_Fraktur-Regular.woff2": "sha384-N4B5/o3aSwC8EE7MIGghu2mB6cSIwYHNyiY9bhuVnozyLoHpYT+VEEjdYqJ+7mN7",
    "fonts/KaTeX_Main-Bold.woff2": "sha384-MnzwPa3V5+Sly78huHTxfNszB+vQQmvhX4O4+m3UZ7LzQoA9wxEhsgxQsvW1y8dV",
    "fonts/KaTeX_Main-BoldItalic.woff2": "sha384-XtHiL6YLLShFl6oq2ZOcqTQBsloU+AvJDaGE7Xz/76bt4BWZuJn8tsj7dHnKndKi",
    "fonts/KaTeX_Main-Italic.woff2": "sha384-pZ+saBD2/qiUjsKqk1z1NqixWQMZGxYCRcit0Dqfscp5Mj2xUX8bxMm8iKOYsAsQ",
    "fonts/KaTeX_Main-Regular.woff2": "sha384-K4rU/m6R4ygdFA2s4iphVuNOm4ksiQlo7BPut2DKbuGQFsmOTsh1vie2QdS8+qD/",
    "fonts/KaTeX_Math-BoldItalic.woff2": "sha384-/bG/IuB65SsDidFgz28e7vwT1pxHih+EkPgQpjqmDVtOaSsPi/CXI7uT4nJnozAI",
    "fonts/KaTeX_Math-Italic.woff2": "sha384-ahAgpD3waV7F+QiHuM0WaQnVF/FMS0RXhS0dsThbGBuwv3RPHoxvT/8UGwzyOATH",
    "fonts/KaTeX_SansSerif-Bold.woff2": "sha384-FWRmzdMUcxpbgWzOqA1THk/7QOuMshS6cTUeprW3TVnzjVrGnO9oCvWhE9lEwgGX",
    "fonts/KaTeX_SansSerif-Italic.woff2": "sha384-cIAn4buHZvRkXL5LFuK8pAPVzxv0niY78zTOBRHvRmalHZh9IYFAzZQPwNnHj05g",
    "fonts/KaTeX_SansSerif-Regular.woff2": "sha384-hFb2fFUxKsM3r80syP3hRUPdmRjMS09eYDF7almTU926xWabYjc1wdbrC7CaV5N/",
    "fonts/KaTeX_Script-Regular.woff2": "sha384-A6AdZ/mywRJao07EiGdwk4swWZyx+X1pi9aYMAdEYNUcIzbZzbrOlEnIBFn2tUvI",
    "fonts/KaTeX_Size1-Regular.woff2": "sha384-vXXP3yBdT6+htUbz5gNLFqA/PE6AUmW++GDGZTnxOaHX2IFPIG1ie1qo3Ra6QXHy",
    "fonts/KaTeX_Size2-Regular.woff2": "sha384-hCKAtKJzh4FhbOKEWInGgZoaS+sek0VFv7B866K51w2+KRZ5E6GJcpWQHbEPGPZz",
    "fonts/KaTeX_Size3-Regular.woff2": "sha384-dJES0vnXQqt06SV8gVM87Qsddvp2jjMCSjJ/jfADNWOP1feq4AqxkHeo/HZRTeya",
    "fonts/KaTeX_Size4-Regular.woff2": "sha384-N0i7aW7M3/ioHKtRjR78Td+YATjbmUh0waMuUQOjBtv/bp4qTWd58I4etzZ71USy",
    "fonts/KaTeX_Typewriter-Regular.woff2": "sha384-EwGF1si4JOX2592vVUMe7CnToRBlq2lo+w+8tVWLrJW5ZiwBuSry7Ozgs+cGHjmB",
}
# The five the loader preloads, plus the languages this kit's own pages
# and its likely consumers actually use. An unlisted language falls back
# to no highlighting offline, which is the same degradation as today.
# `regex` is here for a reason the others are not: nothing tags a block
# with it. Prism's own JavaScript grammar gives a regex literal's source
# the alias `language-regex`, and the autoloader then goes looking for a
# component the kit did not vendor — one 404 in the reader's console per
# page carrying a JS regex, with the page otherwise fine. Vendoring it
# turns that request into the highlighting it was asking for.
_PRISM_LANGS = (
    "javascript css bash json yaml python typescript jsx tsx java go rust sql markup "
    "diff toml ini docker kotlin scala c cpp csharp php ruby swift graphql markdown mermaid "
    "regex"
).split()


# Prism's own catalog for the release pinned above — ids, aliases, what
# each grammar requires, and the twelve names compiled into
# prism.min.js. Generated by tools/prism_catalog.py and committed, so
# `oku check` answers the same on a fresh clone with no vendor directory
# and no network.
#
# It carries what the vendor directory cannot answer. The autoloader
# resolves an alias ITSELF before it builds a URL — measured, a ```adoc
# fence fetches prism-asciidoc.min.js — so a rule reading the directory
# alone calls every alias missing. It also tells a grammar from a word:
# `hcl` is one and `text` is not, and only the first is worth reporting.
# And a component without its dependencies is a file that still cannot
# highlight, because cpp needs c and tsx needs jsx and typescript.
_prism_catalog_cache: dict | None = None


def prism_catalog() -> dict:
    """The committed catalog, with the membership sets derived once."""
    global _prism_catalog_cache
    if _prism_catalog_cache is None:
        path = Path(__file__).resolve().parent / "prism_catalog.json"
        try:
            cat = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            cat = {"prism": "", "ids": [], "bundled": [], "aliases": {}, "requires": {}}
        cat["ids"] = set(cat["ids"])
        cat["bundled"] = set(cat["bundled"])
        _prism_catalog_cache = cat
    return _prism_catalog_cache


def prism_components_needed(names: Iterable[str]) -> list[str]:
    """Every component file the vendor directory must hold for these
    fence languages to highlight, dependencies first.

    A name contributes nothing in two different cases, and the caller
    wants neither: it is not a Prism grammar at all (`text`, an
    `oku-chart` fence, a typo), or its grammar is already inside
    prism.min.js (`js`, `html`, `css`). The autoloader asks for a file
    only in the remaining case.
    """
    cat = prism_catalog()
    out: list[str] = []
    seen: set[str] = set()

    def want(ident: str) -> None:
        if ident in seen or ident in cat["bundled"] or ident not in cat["ids"]:
            return
        seen.add(ident)
        for dep in cat["requires"].get(ident, []):
            want(dep)
        out.append(ident)

    for name in names:
        n = str(name).strip().lower()
        if n:
            want(cat["aliases"].get(n, n))
    return out


def prism_component_path(ident: str) -> Path:
    return vendor_dir() / "prism" / "components" / f"prism-{ident}.min.js"


def _write_prism_carried() -> None:
    """Declare, beside the components, which languages this vendor
    directory can actually serve.

    The loader needs it to stop asking for what is not there. It is a
    script rather than a JSON file because a standalone page is opened
    over file://, where fetch is refused before a request is made, and
    every other vendored dependency is already loaded with a script tag.

    Written from the DIRECTORY, not from `_PRISM_LANGS`: the list is
    what the reader's page can load, and a project that pulled hcl in
    for its own fences has one the baseline does not name. Aliases are
    carried for the ids that are here, so the loader resolves `rb` the
    way the autoloader would before deciding.
    """
    root = vendor_dir() / "prism"
    if not (root / "prism.min.js").exists():
        return
    components = {
        p.name[len("prism-") : -len(".min.js")] for p in (root / "components").glob("prism-*.min.js")
    }
    (root / "carried.js").write_text(prism_carried_js(components), encoding="utf-8")


def prism_carried_js(components: Iterable[str]) -> str:
    """carried.js for a directory holding these component files: the
    grammars compiled into prism.min.js count as carried too. Sorted, so
    the same set is the same bytes — `oku kit export` is addressed by
    its content."""
    cat = prism_catalog()
    ids = sorted(set(components) | cat["bundled"])
    carried = set(ids)
    aliases = {a: t for a, t in cat["aliases"].items() if t in carried}
    payload = json.dumps({"ids": ids, "aliases": aliases}, separators=(",", ":"), sort_keys=True)
    return f"window.__okuPrismCarried={payload};\n"


# Fontsource publishes the files Google Fonts serves, under the same
# OFL-1.1 licence, at a URL that does not change per request: one variable
# woff2 per family, subset and slope, every weight inside.
#
# Which files is the stylesheets' to say, chrome.css and every style's
# layer: a list here was a second copy of the @font-face rules. latin-ext
# belongs in every family a style names: Turkish `ş` and `ğ` live in it,
# and without it those two letters fall back to the system font mid-word.
_FONTSOURCE = "https://cdn.jsdelivr.net/npm/@fontsource-variable/"


def _kit_fonts() -> list[str]:
    """Every font file an @font-face of the kit names, in that order."""
    return list(dict.fromkeys(_FONT_FILE_RE.findall(kit_source("chrome.css"))))


def _font_family_of(name: str) -> str:
    """`inter-latin-ext-wght-normal.woff2` → `inter`, which is also the name
    of the Fontsource package the file comes from."""
    return name.split("-latin", 1)[0]


def _stale_vendor_fonts(directory: str, names: list[str]) -> set[str]:
    """`shutil.copytree` ignore filter: font files the kit no longer names.

    The vendor directory is a cache that outlives a change of typeface,
    so a machine that vendored the previous faces still holds them, and a
    whole-directory copy shipped them beside every built tree — bytes no
    stylesheet asks for, published with the page. The kit's own fonts
    directory only: KaTeX keeps its faces in a `fonts/` too, and going by
    the name alone emptied it, so every formula in a built tree fell back
    to whatever face the reader's machine had.
    """
    if Path(directory).parts[-2:] != ("vendor", "fonts"):
        return set()
    wanted = set(_kit_fonts())
    return {n for n in names if n.endswith(".woff2") and n not in wanted}


def vendor_fonts_present() -> bool:
    """True when every face the kit's stylesheets declare is on disk."""
    return not _absent_font_families()


def _absent_font_families() -> set[str]:
    """The families with a file missing from the vendor directory.

    A family is all or nothing on purpose: half its files present means a
    page that renders Latin in Inter and Turkish in the system font, which
    reads as a rendering bug rather than as a missing dependency. One
    family's absence says nothing about another's, so a style whose faces
    were never fetched does not take the default style's with it.
    """
    root = vendor_dir() / "fonts"
    return {_font_family_of(name) for name in _kit_fonts() if not (root / name).exists()}


def _vendor_files() -> list[tuple[str, str]]:
    """(path under vendor/, source URL) for every shared dependency."""
    out = [
        ("mermaid.min.js", _MERMAID_CDN),
        ("prism/prism.min.js", _PRISM_CDN + "prism.min.js"),
        (
            "prism/plugins/autoloader/prism-autoloader.min.js",
            _PRISM_CDN + "plugins/autoloader/prism-autoloader.min.js",
        ),
    ]
    # Through the catalog rather than straight off the list: a grammar
    # without its dependencies is a vendored file that still cannot
    # highlight, and the hand-written list had that — `php` was on it
    # and `markup-templating`, which php requires, was not, so an
    # offline page with a PHP block loaded neither. Resolving here means
    # the list stays a statement of what the kit wants and cannot be
    # dependency-incomplete again.
    out += [
        (f"prism/components/prism-{ident}.min.js", f"{_PRISM_CDN}components/prism-{ident}.min.js")
        for ident in prism_components_needed(_PRISM_LANGS)
    ]
    out += [(f"fonts/{name}", f"{_FONTSOURCE}{_font_family_of(name)}/files/{name}") for name in _kit_fonts()]
    out += [(f"katex/{name}", _KATEX_CDN + name) for name in _KATEX_FILES]
    return out


def vendor_dir() -> Path:
    return _kit_assets_dir() / "vendor"


# Files whose bytes are pinned, not just their names: a vendored copy
# whose digest differs is a different release and is never served.
_VENDOR_SRI = {"mermaid.min.js": _MERMAID_SRI, **{f"katex/{name}": sri for name, sri in _KATEX_FILES.items()}}


def _sri(data: bytes) -> str:
    return "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode("ascii")


def _vendored_ok(rel: str, path: Path) -> bool:
    if rel not in _VENDOR_SRI:
        return path.exists()
    try:
        return _sri(path.read_bytes()) == _VENDOR_SRI[rel]
    except OSError:
        return False


def vendor_is_complete() -> bool:
    root = vendor_dir()
    return all(_vendored_ok(rel, root / rel) for rel, _url in _vendor_files())


def fetch_vendor(*, update: bool = False, quiet: bool = False) -> tuple[int, int]:
    """Download missing (or all, with update) dependencies. Returns
    (fetched, skipped). Never raises on a network failure: the CDN
    fallback still works, so a failed vendor is a slower page, not a
    broken one."""
    import urllib.error
    import urllib.request

    root = vendor_dir()
    fetched = skipped = 0
    for rel, url in _vendor_files():
        dest = root / rel
        if not update and _vendored_ok(rel, dest):
            skipped += 1
            continue
        # A pinned file with other bytes (an older release vendored before
        # the pin moved) goes before the fetch, not after it: if the fetch
        # fails, the loader falls back to the pinned CDN copy instead of
        # serving the release the pin moved away from.
        if rel in _VENDOR_SRI and dest.exists():
            dest.unlink()
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            with urllib.request.urlopen(url, timeout=30) as r:  # noqa: S310 - pinned https CDN
                data = r.read()
        except (urllib.error.URLError, OSError, ValueError) as e:
            if not quiet:
                print(f"  ! {rel}: {e}", file=sys.stderr)
            continue
        if rel in _VENDOR_SRI and _sri(data) != _VENDOR_SRI[rel]:
            if not quiet:
                print(
                    f"  ! {rel}: the bytes fetched are not the pinned release, not written", file=sys.stderr
                )
            continue
        dest.write_bytes(data)
        fetched += 1
    if fetched:
        _write_prism_carried()
    return fetched, skipped


def fetch_prism_langs(names: Iterable[str], *, quiet: bool = False) -> tuple[list[str], list[str]]:
    """Fetch the grammars these fence languages need and are missing.

    Returns (fetched, still missing). The baseline in `_PRISM_LANGS` can
    only hold the languages somebody thought of; what a project writes is
    open, and an unvendored grammar is a failed request in the reader's
    console and a code block that renders as plain text. So the tree
    being built says which ones it needs, and they are fetched into the
    same shared cache — once per installation, per language.
    """
    import urllib.error
    import urllib.request

    need = [i for i in prism_components_needed(names) if not prism_component_path(i).exists()]
    fetched: list[str] = []
    failed: list[str] = []
    for ident in need:
        dest = prism_component_path(ident)
        dest.parent.mkdir(parents=True, exist_ok=True)
        url = f"{_PRISM_CDN}components/prism-{ident}.min.js"
        try:
            with urllib.request.urlopen(url, timeout=30) as r:  # noqa: S310 - pinned https CDN
                data = r.read()
        except (urllib.error.URLError, OSError, ValueError) as e:
            failed.append(ident)
            if not quiet:
                print(f"  ! prism-{ident}: {e}", file=sys.stderr)
            continue
        dest.write_bytes(data)
        fetched.append(ident)
    if fetched:
        _write_prism_carried()
    return fetched, failed


def cmd_vendor(args: argparse.Namespace) -> int:
    """`oku vendor` — fetch the shared runtime dependencies once."""
    root = vendor_dir()
    fetched, skipped = fetch_vendor(update=args.update)
    # Run inside a project, `oku vendor` fetches what that project
    # writes as well as the baseline — the same collector the build
    # uses, so the two cannot disagree about which languages a tree has.
    # Only when the cwd IS a doc tree. `oku vendor` is also the command
    # you run to warm the cache from anywhere, and a recursive walk of a
    # home directory is not something it should do on the way.
    tree = Path.cwd()
    if (tree / "kit.json").exists() or any(tree.glob("*.md")) or any(tree.glob("*.html")):
        langs: list[str] = []
        for _path, data in find_json_pages(tree):
            langs += page_code_langs(data)
        extra, _failed = fetch_prism_langs(langs)
        if extra:
            print(f"  ✓ {len(extra)} grammar(s) this tree uses: {', '.join(extra)}")
        fetched += len(extra)
    total = sum(f.stat().st_size for f in root.rglob("*") if f.is_file()) if root.exists() else 0
    print(f"✓ vendor: {fetched} fetched, {skipped} already present — {total / 1_000_000:.1f} MB in {root}")
    note = _vendor_incomplete_note()
    if note:
        print(f"  ! incomplete — {note}", file=sys.stderr)
        return 1
    return 0


def _vendor_incomplete_note() -> str | None:
    """What a reader loses while the vendor directory is incomplete, or
    None when it is whole. Two different fallbacks, so the line says which
    one applies: mermaid and Prism have a CDN behind them; the fonts do
    not, by design — reaching a font host is the defect vendoring them
    fixed, so their absence is a typeface change, not a slow page."""
    if vendor_is_complete():
        return None
    note = "pages fall back to the CDN for whatever is missing"
    if not vendor_fonts_present():
        note += "; without the fonts, pages render in the system stack"
    return note


_examples_cache: dict | None = None


def _load_examples() -> dict:
    """Lazy-load and cache the shipped payload examples."""
    global _examples_cache
    if _examples_cache is not None:
        return _examples_cache
    path = KIT_DIR / "schema" / "examples.json"
    try:
        _examples_cache = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        _examples_cache = {}
    return _examples_cache


def _spec_entry(name: str) -> dict | None:
    """Resolve a name to what an author would paste.

    Not every block kind is a typed fence. `code`, `image` and `svg` are
    real `$defs` entries reachable from a JSON page, but a v3 markdown
    page writes them as a plain code fence, an `![alt](src)`, and an HTML
    island — `_FENCE_KINDS` does not lift them, so printing an
    ```oku-code fence would print something that stays literal text.
    Those kinds carry their authoring form instead.

    Block kinds win a tie against chart types, and `test_spec_examples`
    asserts there is never a tie to win.
    """
    ex = _load_examples()
    blocks = ex.get("blocks") or {}
    charts = ex.get("charts") or {}
    markdown = ex.get("markdown") or {}
    inline = ex.get("inline") or {}
    if name in inline:
        entry = inline[name]
        return {
            "payload": entry,
            "fence": None,
            "markdown": entry.get("markdown"),
            "note": entry.get("note"),
            "inline": True,
        }
    if name in blocks:
        return {
            "payload": blocks[name],
            "fence": f"oku-{name}" if name in _FENCE_KINDS else None,
            "markdown": markdown.get(name),
        }
    if name in charts:
        return {"payload": charts[name], "fence": "oku-chart", "markdown": None}
    return None


def cmd_spec(args: argparse.Namespace) -> int:
    """Print the payload an author would otherwise go hunting for.

    The hunt was the expensive part. `docs/reference.md` and
    `docs/charts.md` carry every shape, but neither ships in the wheel —
    the force-include list is assets only — so from any project that
    installed the tool, the sole local source of truth was
    `page.schema.json`: 11.6k tokens, 75 chart properties, 29 `allOf`
    branches, and no worked example of any of them. The realistic
    alternatives were to guess and let `oku check` referee, or to read the
    schema. Both cost more than this prints, and the first also risks a
    wrong-but-valid payload, which validates clean and renders empty.
    """
    ex = _load_examples()
    if not ex:
        print(f"! no examples file at {KIT_DIR / 'schema' / 'examples.json'}", file=sys.stderr)
        return 1

    blocks = ex.get("blocks") or {}
    charts = ex.get("charts") or {}

    if not args.name:
        fenced = sorted(k for k in blocks if k in _FENCE_KINDS)
        plain = sorted(k for k in blocks if k not in _FENCE_KINDS)
        print(f"block kinds ({len(fenced)}) — fence is ```oku-<kind>")
        # Every name here is hyphenated (`calendar-heatmap`, `kpi-grid`) and
        # is meant to be copied, so the wrapper must never break on a hyphen.
        wrap = {
            "width": 76,
            "initial_indent": "  ",
            "subsequent_indent": "  ",
            "break_on_hyphens": False,
            "break_long_words": False,
        }
        print(textwrap.fill(" ".join(fenced), **wrap))
        if plain:
            print(f"\nwritten as plain markdown ({len(plain)}) — no oku- fence")
            print(textwrap.fill(" ".join(plain), **wrap))
        print(f'\nchart types ({len(charts)}) — fence is ```oku-chart with "type"')
        print(textwrap.fill(" ".join(sorted(charts)), **wrap))
        # Written inside a sentence, so they belong to no fence and were
        # listed nowhere. An author reading this list concluded the kit
        # had 70 primitives and none of them for a path.
        inline = ex.get("inline") or {}
        if inline:
            print(f"\ninline ({len(inline)}) — written as a link, inside a sentence")
            print(
                textwrap.fill(" ".join(f"{k} {v}" for k, v in _INLINE_KINDS.items() if k in inline), **wrap)
            )
        # Listed with the rest, because a discoverability feature nobody
        # can discover is the failure this command exists to fix.
        print("\nalso: front-matter — every page-level key, with what it does")
        print("      kit          — every kit.json key, with what it does")
        print("      data         — a table's or chart's rows from a .csv / .tsv / .json file")
        print("      mermaid      — a diagram as a plain ```mermaid fence")
        print("      chart-fields — what any chart can say beside its data: subtitle, source,")
        print("                     highlight, annotate, y_scale, forecast_from, dates as x")
        print("\noku spec <name>   one ready-to-paste payload")
        return 0

    # Not a block kind: the other thing every page has, and the one an
    # author cannot infer from the body they are writing. 7 of the 10
    # keys were named nowhere in the briefing.
    if args.name in ("front-matter", "frontmatter", "meta"):
        schema = _load_schema()
        props = ((schema.get("$defs") or {}).get("meta") or {}).get("properties") or {}
        rows = {"title": {"type": "string", "description": "Page title. Required."}, **props}
        if args.json:
            print(json.dumps(rows, ensure_ascii=False))
            return 0
        derived = set(_DERIVABLE_META)
        print("---")
        for key, spec in rows.items():
            kind = spec.get("type", "string")
            note = spec.get("description", "")
            mark = f" # DERIVED from {_DERIVABLE_META[key]} — do not hand-set" if key in derived else ""
            print(f"{key}: <{kind}>{mark or ((' # ' + note) if note else '')}")
        print("---")
        print("\nAny other key is accepted and ignored; one that resembles these is flagged.")
        return 0

    # The other file every tree has, and the one with the least to go
    # on: kit.json is not a page, so `oku spec` could not answer for it
    # and `oku check` did not read it. Sixteen keys, five of which were
    # not even in the schema an editor autocompletes from.
    if args.name in ("kit", "kit.json", "project-kit"):
        props = _load_kit_schema().get("properties") or {}
        if not props:
            print(
                f"! no kit schema at {KIT_DIR / 'schema' / 'project-kit.schema.json'}",
                file=sys.stderr,
            )
            return 1
        if args.json:
            print(json.dumps(props, ensure_ascii=False))
            return 0
        print("kit.json — tree-wide configuration, one per docs root\n")
        # Aligned in three columns rather than run together, because
        # this is read by scanning down for the key you half-remember;
        # the descriptions are paragraphs and a ragged left edge buries
        # the names inside them.
        width = max(len(k) for k in props)
        # The type column is sized from the longest TYPE, not from a
        # constant: `<boolean>` is a character wider than `<string>`, and
        # a hardcoded stop puts the two shipped booleans hard against
        # their own descriptions with no space between them.
        kinds = max(len(str(s.get("type", "string"))) for s in props.values()) + 2
        lead = " " * (width + kinds + 6)
        for key, spec in props.items():
            kind = spec.get("type", "string")
            note = spec.get("description", "")
            head = f"  {key.ljust(width)}  {f'<{kind}>'.ljust(kinds)}  "
            print(
                textwrap.fill(note, width=88, initial_indent=head, subsequent_indent=lead).rstrip()
                if note
                else head.rstrip()
            )
        print("\nAny other key is refused: `oku check` says kit-invalid and names the")
        print("nearest key it does know, because every reader of this file has a default")
        print("behind it and a misspelling is the setting silently not applying.")
        return 0

    # Not a block kind either: a way of filling two of them. Asked for by
    # the name an author would reach for when a payload grows too long.
    if args.name in ("data", "csv", "src"):
        print("```oku-table\n" + '{"src":"data/sales.csv"}' + "\n```\n")
        print("```oku-chart\n" + '{"type":"bar","src":"data/sales.csv"}' + "\n```\n")
        print(
            textwrap.fill(
                "A .csv, .tsv or .json file beside the page holds the rows, so a long table is a "
                "file and not one JSON line. A table takes the first row as headers (or keeps "
                "the payload's `headers`) and every cell as text. A chart's records fill "
                "`src_field` — by default `data` with marks/encoding, else `rows` — and a column "
                "of numbers becomes numbers. The build inlines the file; `oku check` reports a "
                "missing file, one outside the project, one that does not parse, and rows given "
                "both inline and by file.",
                width=76,
            )
        )
        return 0

    # The fields a chart takes whatever its type. Printed with no payload of
    # their own they would be known only to whoever reads the schema.
    if args.name in (
        "chart-fields",
        "annotate",
        "highlight",
        "forecast_from",
        "y_scale",
        "subtitle",
        "source",
    ):
        props = ((_load_schema().get("$defs") or {}).get("chart") or {}).get("properties") or {}
        rows = {
            f: props.get(f, {}).get("description", "")
            for f in ("subtitle", "source", "highlight", "annotate")
        }
        rows |= {f: props.get(f, {}).get("description", "") for f in ("y_scale", "forecast_from")}
        rows["x"] = (
            props.get("series", {})
            .get("items", {})
            .get("properties", {})
            .get("data", {})
            .get("items", {})
            .get("properties", {})
            .get("x", {})
            .get("description", "")
        )
        if args.json:
            print(json.dumps(rows, ensure_ascii=False))
            return 0
        for name in ("line", "area"):
            body = json.dumps(charts.get(name) or {}, separators=(",", ":"), ensure_ascii=False)
            print(f"```oku-chart\n{body}\n```\n")
        for field, note in rows.items():
            print(textwrap.fill(note, width=76, initial_indent=f"{field}: ", subsequent_indent="  "))
        return 0

    # The fence most pages use for a diagram is plain ```mermaid, which
    # GitHub draws too, and `mermaid` is the name an author asks for: a
    # measured author got "unknown name" here and wrote the fence from
    # memory. The diagram example, in the form the briefing teaches.
    if args.name == "mermaid":
        diagram = blocks.get("diagram") or {}
        if args.json:
            print(json.dumps(diagram, ensure_ascii=False))
            return 0
        print(f"```mermaid\n{diagram.get('src', '')}\n```")
        if diagram.get("caption"):
            print(f"*{diagram['caption']}*")
        print("\nAn italic line right after the fence is the caption; ```oku-diagram is the JSON form,")
        print("which also takes `steps`: a route the reader follows. `oku spec diagram` prints it.")
        return 0

    entry = _spec_entry(args.name)
    if entry is None:
        known = sorted(set(blocks) | set(charts) | set(ex.get("inline") or {}))
        near = difflib.get_close_matches(args.name, known, n=3, cutoff=0.5)
        print(f"! unknown name {args.name!r}", file=sys.stderr)
        if near:
            print(f"  did you mean: {', '.join(near)}", file=sys.stderr)
        else:
            print("  `oku spec` with no argument lists every name", file=sys.stderr)
        return 1

    if entry.get("inline"):
        if args.json:
            print(json.dumps(entry["payload"], ensure_ascii=False))
            return 0
        print(entry["markdown"])
        # The syntax alone answers "how"; an author reaching for a
        # primitive is asking "when", and that is the half that decides
        # whether it gets used at all.
        print("\n" + textwrap.fill(entry["note"] or "", width=76))
        return 0

    body = json.dumps(entry["payload"], separators=(",", ":"), ensure_ascii=False)
    if args.json:
        print(body)
    elif entry["fence"]:
        print(f"```{entry['fence']}\n{body}\n```")
    else:
        print(entry["markdown"])
    return 0


# What a browser can decide about a built page, and a linter cannot.
# `oku check` reads the source; this reads the RESULT, which is where
# the failures it cannot see live: a payload that validates and draws
# nothing, a figure that overflows the column, a diagram whose source
# parsed and whose renderer then failed, a block the renderer replaced
# with an error card, a disclosure that opens onto nothing.
# When a page has finished drawing. The kit counts the work its walk
# leaves running (a Mermaid draw, Prism, KaTeX) and `__okuBusy()` is that
# count, so a diagram that fails with ANY error is finished, and the probe
# then says what went wrong. Waiting for `_rendered` or "Parse error"
# instead held every other failure for the whole timeout and reported it
# as "never finished rendering", hiding the reason. A page built by a kit
# older than the counter still gets the old question.
_VERIFY_SETTLED = (
    "() => typeof window.__okuBusy === 'function'"
    " ? window.__okuBusy() === 0"
    " : [...document.querySelectorAll('oku-diagram')]"
    ".every((d) => d._rendered || /Parse error/i.test(d.textContent))"
)

_VERIFY_PROBE = """() => {
  const bad = [];
  // A diagram that drew is not yet a diagram the reader can read. Mermaid
  // measured blind (in a frame that had no layout at that moment) returns
  // an svg all the same: 0 x 0 label boxes and a viewBox of padding
  // alone, shown as a 16px speck or as a graph collapsed into one corner
  // of a tall card. Every check above passed that page. Judged from the
  // drawing, not from the kit's own helpers, so a page an older kit
  // built is held to the same bar.
  const LEGIBLE_PX = 7;
  function diagramLegibility(d, name) {
    const out = [];
    if (d.closest('.okt-compare-preview') || !d.getClientRects().length) return out;
    const svg = d.querySelector('.okd-render svg');
    let sized = 0, blind = false;
    svg.querySelectorAll('foreignObject').forEach((fo) => {
      const w = parseFloat(fo.getAttribute('width')) || 0, h = parseFloat(fo.getAttribute('height')) || 0;
      if (w > 0 && h > 0) sized++;
      else if (fo.textContent.trim()) blind = true;
    });
    if (blind || (svg.querySelector('foreignObject') && !sized)) out.push(name + ' was measured without a layout (its label boxes are 0 x 0)');
    const box = svg.getBoundingClientRect();
    // What is drawn: the union of the svg's top-level parts. Mermaid
    // puts a flowchart in one <g> and a sequence diagram in dozens.
    let ink = null;
    [...svg.children].forEach((c) => {
      if (/^(style|defs|title|desc|marker)$/i.test(c.tagName)) return;
      const r = c.getBoundingClientRect();
      if (!r.width && !r.height) return;
      ink = ink ? { left: Math.min(ink.left, r.left), top: Math.min(ink.top, r.top),
                    right: Math.max(ink.right, r.right), bottom: Math.max(ink.bottom, r.bottom) } : r;
    });
    ink = ink ? { width: ink.right - ink.left, height: ink.bottom - ink.top } : box;
    const px = (r) => Math.round(r.width) + 'x' + Math.round(r.height);
    // A speck, not a strip: a wide diagram at phone width is a short
    // strip by design and is read in the fullscreen view.
    if (box.width < 40 && box.height < 40) out.push(name + ' is drawn ' + px(box) + ' px');
    else if (ink.width < box.width / 2 && ink.height < box.height / 2)
      out.push(name + ' fills ' + px(ink) + ' of its ' + px(box) + ' box');
    else if (ink.width > box.width * 1.1 + 2 || ink.height > box.height * 1.1 + 2)
      out.push(name + ' is ' + px(ink) + ', clipped to a ' + px(box) + ' box');
    // Text size is judged on a desk-width pass only. At phone width a
    // wide diagram is fitted to the column and read in the fullscreen
    // view, by design; at 1440 the column has room, and text under
    // LEGIBLE_PX there is a diagram drawn too wide for any page.
    if (window.innerWidth >= 1024 && !out.length) {
      const sizes = [];
      svg.querySelectorAll('foreignObject *, text, tspan').forEach((el) => {
        const own = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
        const ctm = own && el.closest('svg') === svg ? (el.getScreenCTM ? el : el.closest('foreignObject')).getScreenCTM() : null;
        if (ctm) sizes.push(parseFloat(getComputedStyle(el).fontSize) * Math.hypot(ctm.a, ctm.b));
      });
      sizes.sort((a, b) => a - b);
      const median = sizes.length ? sizes[sizes.length >> 1] : null;
      if (median !== null && median < LEGIBLE_PX)
        out.push(name + ' draws its text at ' + median.toFixed(1) + ' px (under ' + LEGIBLE_PX + ')');
    }
    return out;
  }
  document.querySelectorAll('oku-diagram').forEach((d, i) => {
    const failed = d.querySelector('.okd-error-msg');
    if (/Parse error|Syntax error/i.test(d.textContent)) bad.push('diagram ' + (i + 1) + ' failed to parse');
    else if (failed) bad.push('diagram ' + (i + 1) + ' failed to render: ' + failed.textContent.trim().slice(0, 120));
    else if (!d.querySelector('svg')) bad.push('diagram ' + (i + 1) + ' drew no svg');
    else bad.push(...diagramLegibility(d, 'diagram ' + (i + 1)));
  });
  const PAINT = 'svg rect, svg path, svg circle, svg line, svg polygon, canvas, img,'
    + ' .bar-track, .kpi, .step-card, .compare-card, .okt-tl-item, aside.insight,'
    + ' details.info-tip, td, th, pre code, .okt-diag-node';
  document.querySelectorAll('oku-chart, .bar-chart, .okt-table-wrap, .kpi-grid,'
    + ' .step-flow, .compare-grid, .okt-timeline, .okt-chart-grid').forEach((fig) => {
    // A comparison card's preview is a CLONE of a figure that is itself
    // checked, deliberately miniature — 203x104 with marks of a few
    // square pixels. Judging it by the same threshold reports every one
    // of them as empty, which is how this probe first behaved. The rail
    // skips them for the same reason.
    if (fig.closest('.okt-compare-preview')) return;
    // Total ink, not the largest mark: a dense chart is hundreds of tiny
    // paths and no single one of them is big.
    const ink = [...fig.querySelectorAll(PAINT)].reduce((sum, e) => {
      const r = e.getBoundingClientRect();
      return sum + r.width * r.height;
    }, 0);
    if (ink <= 100) bad.push((fig.tagName.toLowerCase() + '.' + (fig.className || '')).slice(0, 40)
      + ' rendered an empty box');
  });
  // The renderer already draws a card where a block it cannot read
  // should have been. Nothing outside the browser was reading them, so
  // a page could carry a contract violation in plain sight and still
  // verify clean.
  document.querySelectorAll('.okt-block-error').forEach((card) => {
    bad.push('block error: ' + (card.textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 90));
  });
  // A disclosure holding only its summary. The ink check above cannot
  // see it — the summary is painted, and that IS a closed <details>'s
  // rendered state — so an empty body reads as a healthy figure.
  document.querySelectorAll('details.info-tip').forEach((d, i) => {
    if (d.childElementCount < 2) bad.push('disclosure ' + (i + 1) + ' opens onto nothing');
  });
  const doc = document.documentElement;
  if (doc.scrollWidth > window.innerWidth + 1) {
    const wide = [...document.querySelectorAll('main *')].filter((e) => {
      const r = e.getBoundingClientRect();
      return r.right > window.innerWidth + 1 && getComputedStyle(e).overflowX !== 'auto';
    })[0];
    bad.push('page scrolls sideways' + (wide ? ' — ' + wide.tagName.toLowerCase() + '.' + (wide.className || '') : ''));
  }
  return bad;
}"""


class _VerifySiteHandler(http.server.SimpleHTTPRequestHandler):
    """Serves dist/site to the browser `oku verify` drives.

    Quiet in both ways the serve handler is: a verify run reports
    findings, not a request log, and a request the browser abandons (a
    navigation, a media range it no longer wants) is a disconnect rather
    than a finding — left to socketserver, each one printed a traceback in
    the middle of a clean report.
    """

    def log_message(self, *args):  # noqa: A003 - stdlib hook name
        pass

    def handle(self) -> None:
        try:
            super().handle()
        except (ConnectionResetError, BrokenPipeError):
            pass


class BrowserMissing(Exception):
    """Playwright is installed and the browser it pins is not."""


def launch_browser(browser_type):  # noqa: ANN001, ANN201 - playwright's own types, an optional import
    """`browser_type.launch()`, with a browser that is not installed said in
    a sentence naming the command that installs it."""
    from playwright.sync_api import Error

    try:
        return browser_type.launch()
    except Error as err:
        if "Executable doesn't exist" not in str(err):
            raise
        name = getattr(browser_type, "name", "chromium")
        raise BrowserMissing(
            f"the {name} this playwright pins is not installed; "
            f"run `{sys.executable} -m playwright install {name}`"
        ) from err


def _verify_one(new_page, url: str, rel: str, sizes: list[tuple[int, int, str]]) -> list[str]:
    """Open one page and record everything a source check cannot see.

    A FRESH page per document, deliberately. The listeners below were
    attached inside the loop on one shared page, so every document
    added another set that never came off — and any state a page
    stored (a pinned drawer, a theme, a width) carried into the next
    one, which is the state that hid a crash for a whole release.
    """
    failures: list[str] = []
    page = new_page()
    errors: list[str] = []
    missing: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)[:120]))
    # A failed request reports as a generic "Failed to load
    # resource" on the console, with no URL — useless for saying
    # WHAT is missing, so the request itself is what gets
    # recorded and the console duplicate is dropped.
    page.on(
        "console",
        lambda m: (
            errors.append(m.text[:120])
            if m.type == "error" and "Failed to load resource" not in m.text
            else None
        ),
    )
    page.on("requestfailed", lambda r: missing.append(r.url))
    page.on("response", lambda r: missing.append(r.url) if r.status == 404 else None)
    try:
        for width, height, at in sizes:
            page.set_viewport_size({"width": width, "height": height})
            page.goto(url)
            try:
                # A page that writes its own HTML and uses the kit for
                # the chrome alone has no renderer, so nothing will ever
                # set the flag; its content is in the document already.
                page.wait_for_function(
                    "() => window.__okuRendered === true || !window.OkuRenderer", timeout=20000
                )
                # A page that draws its figures as they near the screen
                # (`data-oku-lazy-figures`) is checked whole: every
                # figure drawn now, as print does.
                page.evaluate("() => window.__okuFigures && window.__okuFigures.renderAll()")
                page.wait_for_function(_VERIFY_SETTLED, timeout=30000)
            except Exception:  # noqa: BLE001 - a page that never finishes IS the finding
                failures.append(f"{rel} {at}: never finished rendering")
                continue
            for problem in page.evaluate(_VERIFY_PROBE):
                failures.append(f"{rel} {at}: {problem}")
        for err in dict.fromkeys(errors):
            failures.append(f"{rel}: console — {err}")
        for url_missing in dict.fromkeys(missing):
            # Prism's markdown grammar probes for the language of any
            # fence nested inside a markdown sample, so a page that
            # documents this kit asks for `prism-oku-chart.min.js`.
            # That set is unbounded and a missing grammar degrades to
            # unhighlighted code, which is not a build failure.
            if "/prism/components/" in url_missing:
                continue
            # A REMOTE origin failing is the network's state, not the
            # page's, and judging the page on it makes this command
            # fail for reasons the author cannot fix. A local one is
            # the page asking for something the build did not write,
            # which is precisely this command's job.
            if url_missing.startswith(("http://", "https://")) and "127.0.0.1" not in url_missing:
                continue
            failures.append(f"{rel}: could not load {url_missing.rsplit('/', 1)[-1]}")
    finally:
        page.close()
    return failures


def cmd_verify(args: argparse.Namespace) -> int:
    """`oku verify` — open the built pages and report what a linter cannot see.

    Four of the skill's manual browser steps, run for real: console
    errors, diagrams that failed to draw or drew too small to read,
    figures that render an empty box, and sideways scroll. Each was prose asking an author to look,
    and a step you have to remember is a step that gets skipped —
    especially the one that catches the wrong-but-valid payload, which
    is the failure no source-level check can reach.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(
            "✗ oku verify needs playwright, which the `oku[verify]` extra carries: "
            "run `./ctl deploy` in the oku repository, which installs it with its browser",
            file=sys.stderr,
        )
        return 2

    root = Path.cwd()
    standalone = sorted((root / "dist" / "standalone").rglob("*.html"))
    site_dir = root / "dist" / "site"
    if not standalone:
        print(
            f"✗ nothing built under {root / 'dist' / 'standalone'} — run `oku build` first", file=sys.stderr
        )
        return 1

    failures: list[str] = []

    desk = [(1440, 900, "@1440px"), (360, 900, "@360px")]
    with sync_playwright() as p:
        try:
            browser = launch_browser(p.chromium)
        except BrowserMissing as err:
            print(f"✗ oku verify: {err}", file=sys.stderr)
            return 2
        for html in standalone:
            failures += _verify_one(browser.new_page, html.as_uri(), str(html.relative_to(root)), desk)

        # dist/site is the OTHER tree the build ships, and this command
        # never opened it. Everything that only breaks there — the shared
        # `_oku/` assets, the fetched manifest, kit.json, the vendored
        # dependencies — was outside the gate by construction, so it was
        # found by opening a deployed page by hand instead. It needs a
        # server: those pages fetch, and file:// refuses.
        site_pages = sorted(site_dir.rglob("*.html")) if site_dir.is_dir() else []
        if site_pages:
            import functools
            import http.server
            import threading

            handler = functools.partial(_VerifySiteHandler, directory=str(site_dir))
            httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{httpd.server_address[1]}"
            try:
                for html in site_pages:
                    rel = html.relative_to(site_dir).as_posix()
                    # One width here: the CSS is the same file in both
                    # trees, so the narrow pass above already covered
                    # layout. What differs is what the page can REACH.
                    failures += _verify_one(
                        browser.new_page, f"{base}/{rel}", f"dist/site/{rel}", [(1440, 900, "@1440px")]
                    )
            finally:
                httpd.shutdown()
        browser.close()

        # The owner reads on an iPhone, and every check above runs in
        # Chromium: a Safari-only layout or `zoom` difference reached the
        # reader first. Opt-in, because WebKit is a second large download
        # and a second engine in memory; the default run is unchanged.
        if getattr(args, "webkit", False):
            try:
                webkit = launch_browser(p.webkit)
            except BrowserMissing as err:
                print(f"✗ oku verify --webkit: {err}", file=sys.stderr)
                return 2
            # An iPhone's viewport, touch and DPR: `(pointer: coarse)` and
            # `(hover: none)` decide which controls are drawn, so a desk
            # viewport in WebKit would test a layout no phone shows.
            phone = webkit.new_context(
                viewport={"width": 390, "height": 664},
                device_scale_factor=3,
                is_mobile=True,
                has_touch=True,
            )
            for html in standalone:
                failures += _verify_one(
                    phone.new_page, html.as_uri(), str(html.relative_to(root)), [(390, 664, "@390px webkit")]
                )
            webkit.close()

    if failures:
        print(f"✗ {len(failures)} problem(s) a source check cannot see:", file=sys.stderr)
        for f in failures[:40]:
            print(f"  ✗ {f}", file=sys.stderr)
        if len(failures) > 40:
            print(f"  … {len(failures) - 40} more", file=sys.stderr)
        return 1
    site_count = len(sorted(site_dir.rglob("*.html"))) if site_dir.is_dir() else 0
    on_phone = ", and in WebKit at 390x664 touch" if getattr(args, "webkit", False) else ""
    print(
        f"✓ {len(standalone) + site_count} page(s) render clean: "
        f"{len(standalone)} standalone at 1440px and 360px, {site_count} in dist/site at 1440px{on_phone}"
    )
    return 0


def _done_spec_name(issue: dict, data: object) -> str | None:
    """The `oku spec` name whose example answers a payload finding.

    A finding inside a typed block names the block by its index (`b.3` in
    a schema message, `b[3]` in a structural one). The block itself says
    what it is; a chart answers with its type, because the chart example
    is what the author was trying to write, and an unknown type answers
    with the nearest real one.
    """
    m = re.search(r"\bb[.\[](\d+)", f"{issue.get('where', '')} {issue.get('message', '')}")
    if not m or not isinstance(data, dict):
        return None
    blocks = data.get("b") or []
    i = int(m.group(1))
    if i >= len(blocks) or not isinstance(blocks[i], dict):
        return None
    kind = blocks[i].get("k")
    if kind == "chart":
        ctype = blocks[i].get("type")
        if isinstance(ctype, str) and _spec_entry(ctype) is not None:
            return ctype
        charts = sorted((_load_examples().get("charts") or {}))
        near = difflib.get_close_matches(str(ctype or ""), charts, n=1, cutoff=0.5)
        return near[0] if near else "bar"
    return kind if isinstance(kind, str) and _spec_entry(kind) is not None else None


def _done_spec_example(name: str) -> str:
    """What `oku spec <name>` prints, as the one line a fix is copied from."""
    entry = _spec_entry(name) or {}
    if entry.get("inline"):
        return str(entry.get("markdown") or "")
    if entry.get("fence"):
        return json.dumps(entry["payload"], separators=(",", ":"), ensure_ascii=False)
    return str(entry.get("markdown") or "")


def cmd_done(args: argparse.Namespace) -> int:
    """`oku done <page.md>` — the whole delivery gate for one page, in one call.

    The skill used to spend a third of its briefing on a procedure: check
    from the right directory, read the schema error, look the payload up,
    fix the mechanical slips, build, verify in a browser, find the file to
    hand over. Every step was prose an author had to remember and every
    skipped step shipped. This runs them in order and stops at the first
    stage that fails, with each finding followed by what fixes it:

    1. `oku check` over the page's tree, strict — warnings fail too — with
       the mechanical rewrites `oku check --fix` makes applied first, and
       each payload finding followed by the example `oku spec` prints.
    2. `oku build`, quietly unless it fails.
    3. `oku verify` on this page's standalone file, at 1440px and 360px.

    The last line is the file to deliver. Exit 0: delivered clean. 1: a
    finding to fix. 2: built and checked, but no browser to verify with.
    """
    md = Path(args.page).expanduser()
    if md.suffix != ".md" or not md.is_file():
        print(f"✗ {args.page}: not a markdown page (oku done takes the .md you wrote)", file=sys.stderr)
        return 1
    md = md.resolve()
    if not _HAS_JSONSCHEMA:
        print(f"✗ {_NO_JSONSCHEMA}", file=sys.stderr)
        return 1
    root = _preview_tree_root(md)
    rel_md = md.relative_to(root).as_posix()

    def run_check() -> tuple[list, list[dict]]:
        _PAGE_SOURCE_OF.clear()
        _PAGE_BLOCK_LINES.clear()
        pages = find_json_pages(root)
        return pages, tree_issues(pages, root)

    def is_mine(issue: dict) -> bool:
        # A `.json` shadowing the page is reported at the `.json`.
        path = Path(issue["path"]).resolve()
        return path == md or (path.suffix == ".json" and _source_sibling(path) == md)

    pages, issues = run_check()
    # This page's own slips. The same one in a page beside it is left to
    # whoever is writing that page.
    moved = apply_path_chip_fixes([i for i in issues if is_mine(i)], root)
    if moved:
        total = sum(len(paths) for _src, paths in moved)
        print(f"✎ rewrote {total} path(s) in code spans into #f/ chips")
        pages, issues = run_check()

    data = next((d for p, d in pages if Path(_PAGE_SOURCE_OF.get(p, p)).resolve() == md), None)
    mine = [i for i in issues if is_mine(i) and i["severity"] in ("error", "warning")]
    infos = [i for i in issues if is_mine(i) and i["severity"] == "info"]
    blocking_elsewhere = [i for i in issues if not is_mine(i) and i["severity"] == "error"]

    if mine:
        shown: set[str] = set()
        mine.sort(key=lambda i: (i.get("line") or 0, i["severity"] != "error"))
        for it in mine:
            print(_format_issue(it, root))
            name = _done_spec_name(it, data) if it["severity"] == "error" else None
            if name and name not in shown:
                shown.add(name)
                print(f"      → the shape `oku spec {name}` prints; rewrite the fence to match it:")
                print(f"        {_done_spec_example(name)}")
    if infos:
        print(f"· {len(infos)} info note(s) — `oku check --verbose` prints them; they do not block")
    if mine:
        errors = sum(1 for i in mine if i["severity"] == "error")
        print(
            f"✗ not done: {errors} error(s), {len(mine) - errors} warning(s) in {rel_md}. "
            f"Fix them and run `oku done {args.page}` again."
        )
        return 1
    if blocking_elsewhere:
        print(
            f"✗ not done: {len(blocking_elsewhere)} error(s) in other pages under {root} stop the build; "
            "`oku check` there lists them."
        )
        return 1
    print(f"✓ check: {rel_md} clean (strict)")

    buffer = io.StringIO()
    cwd = Path.cwd()
    try:
        os.chdir(root)
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
            rc = cmd_build(argparse.Namespace(no_vendor=False, allow_errors=False))
    finally:
        os.chdir(cwd)
    built = root / "dist" / "standalone" / Path(rel_md).with_suffix(".html")
    if rc != 0 or not built.is_file():
        print(buffer.getvalue().rstrip())
        print(f"✗ not done: `oku build` in {root} failed (its output is above)")
        return 1
    print("✓ build: dist/standalone and dist/site written")

    if args.no_browser:
        print("! browser check skipped (--no-browser): the page is checked and built, not verified")
        print(f"→ deliver {built}")
        return 0
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(
            "! not verified in a browser: playwright is missing from this oku install. "
            "Say so when you deliver; the fix is `./ctl deploy` in the oku repository."
        )
        print(f"→ built, unverified: {built}")
        return 2
    with sync_playwright() as p:
        try:
            browser = launch_browser(p.chromium)
        except BrowserMissing as err:
            print(f"! not verified in a browser: {err}. Say so when you deliver.")
            print(f"→ built, unverified: {built}")
            return 2
        try:
            failures = _verify_one(
                browser.new_page, built.as_uri(), rel_md, [(1440, 900, "@1440px"), (360, 900, "@360px")]
            )
        finally:
            browser.close()
    if failures:
        for f in failures:
            print(f"  ✗ {f}")
        # Said per kind, because a reader of the summary acts on it. One
        # sentence about empty figures under a report of labels too small
        # to read sent the author looking at a payload that was fine.
        hints = []
        if any(k in f for f in failures for k in (" px (under ", " is drawn ", " fills ")):
            hints.append(
                "A diagram drawn too small to read has too much in one row: split it, "
                "or turn a wide `LR` flowchart into `TD`."
            )
        if any(
            k in f
            for f in failures
            for k in ("empty box", "drew no svg", "failed to parse", "block error", "never finished")
        ):
            hints.append(
                "A figure that drew nothing usually has a payload that validates but is "
                "not the shape `oku spec` prints."
            )
        print(f"✗ not done: {len(failures)} problem(s) only a browser sees. " + " ".join(hints))
        return 1
    print("✓ verify: renders clean at 1440px and 360px")
    print(f"→ deliver {built}")
    return 0


def _lossy_detail(before: tuple, after: tuple) -> str:
    """Name the part that would not survive, so the message is a lead.

    "Report this page" alone gives the author nothing to look at, and
    the answer is usually one front-matter key they can rewrite in ten
    seconds.
    """
    labels = ("title", "typed blocks", "prose", "front-matter")
    changed = [labels[i] for i in range(min(len(before), len(after))) if before[i] != after[i]]
    if changed == ["front-matter"]:
        try:
            was, now = json.loads(before[3]), json.loads(after[3])
        except (json.JSONDecodeError, IndexError):
            return " Front-matter would change."
        keys = sorted(set(was) | set(now))
        lost = [k for k in keys if was.get(k) != now.get(k)]
        return " These front-matter keys would not survive: " + ", ".join(lost) + "."
    return (
        " Would change: " + ", ".join(changed) + "."
        if changed
        else " Report this page; the JSON still renders."
    )


def cmd_migrate(args: argparse.Namespace) -> int:
    """`oku migrate [path]` — convert page-JSON sources (v1 or v2) to
    v3 markdown.

    Each page `foo.json` becomes `foo.md` next to it and the JSON file
    is removed (`--keep-json` retains it; note a kept .json shadows the
    .md — the walkers prefer the real JSON sibling). The .html stub is
    untouched: it fetches `foo.json`, which `oku serve` and `oku build`
    synthesize from the .md source.

    The renderer accepts v1/v2 pages indefinitely, so migration is
    optional — run it when you want the on-disk source in the current
    authoring format.

    Exit codes:
      0 — done (zero or more files migrated; --dry-run also returns 0).
      1 — input path missing.
    """
    target = Path(args.path or ".").resolve()
    if not target.exists():
        print(f"✗ {target} not found", file=sys.stderr)
        return 1
    candidates: list[Path] = []
    if target.is_file():
        candidates = [target]
    else:
        for p in iter_repo_files(target, (".json",), extra_skip=project_skip_dirs(target)):
            if p.name in ("kit.json", "site-manifest.json", "package.json", "tsconfig.json"):
                continue
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError, OSError):
                continue
            if _is_page(data):
                candidates.append(p)
    if not candidates:
        print(f"✓ No page-JSON files found under {target}")
        return 0
    migrated = 0
    for p in candidates:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, OSError) as e:
            print(f"  skip {p}: {e}", file=sys.stderr)
            continue
        if not _is_page(data):
            print(f"  skip {p.name}: not a page")
            continue
        md_path = p.with_suffix(".md")
        try:
            rel = p.relative_to(target if target.is_dir() else target.parent)
        except ValueError:
            rel = p
        if md_path.exists():
            print(f"  skip {rel}: {md_path.name} already exists")
            continue
        # Deleting the JSON is irreversible, so prove the round-trip first:
        # emit the markdown, parse it back, and compare content. A page
        # holding something the emitter cannot express keeps its JSON.
        # The guard below compares content after the v1 shim, which has
        # already left these out on both sides, so it cannot see them.
        dropped = _v1_dropped_blocks(data)
        if dropped:
            print(
                f"  skip {rel}: {', '.join(dropped)} cannot be converted — source kept.",
                file=sys.stderr,
            )
            continue
        md_text = page_to_md(data)
        back = md_to_v2_page(md_text, default_title=_page_title(data) or md_path.stem)
        before, after = _page_content_fingerprint(data), _page_content_fingerprint(back)
        if before != after:
            detail = _lossy_detail(before, after)
            print(
                f"  skip {rel}: markdown round-trip is not lossless — source kept.{detail}",
                file=sys.stderr,
            )
            continue
        if args.dry_run:
            print(f"  would migrate {rel} → {md_path.name}")
        else:
            md_path.write_text(md_text, encoding="utf-8")
            if not args.keep_json:
                p.unlink()
            print(f"  migrated {rel} → {md_path.name}")
        migrated += 1
    label = "Would migrate" if args.dry_run else "Migrated"
    print(f"\n{label} {migrated} page(s).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="oku",
        description="Shared HTML chrome kit. Init projects, build artifacts, serve locally.",
    )
    # Version prints the kit build stamp and the assets path too: an
    # installed tool carries its own copy of the kit, and "did my kit
    # change reach the tool?" is otherwise a filesystem hunt.
    parser.add_argument(
        "--version",
        action=_VersionAction,
        version=(
            f"oku {_PKG_VERSION} · kit {_kit_build_stamp()} · src {_tool_digest()}"
            f" · as of {_tool_dated()} · assets {_kit_assets_dir()}"
        ),
    )
    sub = parser.add_subparsers(dest="cmd")
    verify_parser = sub.add_parser(
        "verify",
        help="open the built pages in a browser and report what a source check cannot see",
    )
    verify_parser.add_argument(
        "--webkit",
        action="store_true",
        help="also open every standalone page in WebKit at an iPhone's 390x664 touch viewport "
        "(needs `python -m playwright install webkit`)",
    )
    pdf_parser = sub.add_parser(
        "pdf",
        help="print one page to PDF in the browser `oku verify` uses, after `oku check`",
    )
    pdf_parser.add_argument("page", help="a page's .md, or a built standalone .html")
    pdf_parser.add_argument(
        "-o", "--out", help="the PDF to write (default: dist/pdf/<page>.pdf under the cwd)"
    )
    pdf_parser.add_argument(
        "--format", choices=("a4", "letter"), default="a4", help="paper size (default: a4)"
    )
    done_parser = sub.add_parser(
        "done",
        help="check, build and browser-verify one page; print each finding with its fix, then the file to deliver",
    )
    done_parser.add_argument("page", help="the .md page you wrote")
    done_parser.add_argument(
        "--no-browser",
        action="store_true",
        help="stop after check + build (the page is then not verified)",
    )
    vendor_parser = sub.add_parser(
        "vendor",
        help="fetch mermaid + Prism once so pages render offline without re-downloading",
    )
    vendor_parser.add_argument(
        "--update",
        action="store_true",
        help="re-fetch even when a copy is already present (new upstream release)",
    )
    spec_parser = sub.add_parser(
        "spec",
        help="print a ready-to-paste payload for a block kind or chart type",
    )
    spec_parser.add_argument(
        "name",
        nargs="?",
        help="block kind (table, kpi-grid, …) or chart type (sankey, gantt, …); omit to list every name",
    )
    spec_parser.add_argument(
        "--json",
        action="store_true",
        help="print the bare payload instead of the fence that wraps it",
    )
    sub.add_parser("init", help="create an _oku symlink in the current directory")
    build_parser = sub.add_parser("build", help="build dist/{standalone,site}/ from current dir")
    build_parser.add_argument(
        "--no-vendor",
        action="store_true",
        help="skip fetching mermaid + Prism; pages fall back to the CDN",
    )
    build_parser.add_argument(
        "--changes-since",
        metavar="REV",
        help="mark, in the margin, the blocks of each page that differ from git revision REV "
        "(a reader can hide the marks); off by default",
    )
    build_parser.add_argument(
        "--allow-errors",
        action="store_true",
        help="build even when the doctree check reports errors (they are still printed)",
    )
    sub.add_parser("clean", help="remove the trees oku built under dist/")
    pack_parser = sub.add_parser(
        "pack",
        help="publish chosen pages, the pages their links reach and every file they name, as one directory",
    )
    pack_parser.add_argument(
        "pages", nargs="+", metavar="page.md", help="entry pages; the first is the one index.html opens"
    )
    pack_parser.add_argument(
        "--out",
        required=True,
        help="directory to write; replaced when it holds an earlier pack, refused when it holds anything else",
    )
    pack_parser.add_argument(
        "--kit",
        metavar="DIR",
        help="load the kit `oku kit export` wrote to DIR, served at --kit-url, instead of carrying _oku/",
    )
    pack_parser.add_argument(
        "--kit-url",
        metavar="URL",
        help="the root-relative address the export at --kit is served under (/k/)",
    )
    pack_parser.add_argument(
        "--sidecar-files",
        action="store_true",
        help="write carried file text and images once under _oku-files/ and fetch them when a chip opens,"
        " instead of inside each page JSON; the host must serve that directory",
    )
    kit_parser = sub.add_parser("kit", help="the kit itself, for a host that serves one copy to many packs")
    kit_sub = kit_parser.add_subparsers(dest="kit_cmd", required=True)
    kit_export_parser = kit_sub.add_parser(
        "export",
        help="write exactly the files a page loads from the kit, in layers named for their content",
    )
    kit_export_parser.add_argument(
        "--out",
        required=True,
        help="directory to write; replaced when it holds an earlier export, refused when it holds anything else",
    )
    migrate_parser = sub.add_parser(
        "migrate",
        help="convert page-JSON sources (v1/v2) to v3 markdown",
    )
    migrate_parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="file or directory to migrate (defaults to cwd)",
    )
    migrate_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="list files that would change without writing",
    )
    migrate_parser.add_argument(
        "--keep-json",
        action="store_true",
        help="keep the source .json next to the emitted .md (it shadows the .md until removed)",
    )
    check_parser = sub.add_parser(
        "check",
        help="lint every page-JSON in the project (schema + structural + content)",
    )
    check_parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 on warnings too (default exits 1 only on errors)",
    )
    check_parser.add_argument(
        "--json",
        action="store_true",
        help="emit issues as a JSON stream (for the oku skill's auto-verify step)",
    )
    check_parser.add_argument(
        "--verbose",
        action="store_true",
        help="show info-level nudges in addition to errors and warnings",
    )
    check_parser.add_argument(
        "--fix",
        action="store_true",
        help="rewrite what the check can fix mechanically (path-in-code-span → #f/ chips), then re-check",
    )
    check_parser.add_argument(
        "--errors-only",
        action="store_true",
        help="suppress warnings in the human-readable output (errors still shown; exit code unchanged)",
    )
    serve_parser = sub.add_parser(
        "serve",
        help="start local HTTP server so kit assets resolve correctly (live-reload by default)",
    )
    serve_parser.add_argument(
        "--no-watch",
        action="store_true",
        help="disable the filesystem watcher + auto-reload (serve static only)",
    )
    serve_parser.add_argument(
        "--no-search",
        action="store_true",
        help="skip background Pagefind index generation at startup",
    )
    serve_parser.add_argument(
        "--no-open",
        action="store_true",
        help="do not open the page in a browser (for a server started in the background)",
    )
    serve_parser.add_argument(
        "--host",
        default="127.0.0.1",
        help=(
            "address to bind (default 127.0.0.1 — this machine only). "
            "Pass 0.0.0.0 to reach the preview from a phone or another "
            "machine on the same network; everything under the project "
            "root becomes readable to anyone who can route to this host."
        ),
    )
    serve_parser.add_argument(
        "--port",
        type=_serve_port,
        default=None,
        help=(
            "serve on exactly this port, or exit 75 if something else holds it. "
            "Default: the first free port from 9876 up to 9900."
        ),
    )
    preview_parser = sub.add_parser(
        "preview",
        help="render one page for an editor's preview panel; prints where it went as JSON",
    )
    preview_parser.add_argument(
        "path",
        nargs="?",
        help="the .md page, or the .html shell of one, e.g. the index.html `oku init` writes "
        "(its tree, kit.json and links resolve from here)",
    )
    preview_parser.add_argument(
        "--out",
        required=True,
        help="directory to write into; each tree gets its own subdirectory",
    )
    preview_parser.add_argument(
        "--stdin",
        action="store_true",
        help="read the page's markdown from stdin (an unsaved buffer) instead of the file",
    )
    preview_parser.add_argument(
        "--theme",
        choices=["light", "dark"],
        help="theme for the first paint (default: the reader's system setting)",
    )
    preview_parser.add_argument(
        "--serve",
        action="store_true",
        help="stay running: one JSON request per stdin line, one JSON response per stdout line",
    )

    args = parser.parse_args()
    # Every run of the installed tool keeps the stable kit link on its own
    # assets, so the first command after a reinstall repairs the `_oku`
    # link of every project that goes through it.
    _refresh_stable_kit_link()
    if args.cmd == "init":
        return cmd_init(args)
    if args.cmd == "build":
        return cmd_build(args)
    if args.cmd == "clean":
        return cmd_clean(args)
    if args.cmd == "kit":
        from oku.pack import cmd_kit_export  # the export is pack's counterpart, imported late like it

        return cmd_kit_export(args)
    if args.cmd == "pack":
        from oku.pack import cmd_pack  # pack builds on this module, so it is imported late

        return cmd_pack(args)
    if args.cmd == "check":
        return cmd_check(args)
    if args.cmd == "migrate":
        return cmd_migrate(args)
    if args.cmd == "serve":
        return cmd_serve(args)
    if args.cmd == "preview":
        return cmd_preview(args)
    if args.cmd == "spec":
        return cmd_spec(args)
    if args.cmd == "vendor":
        return cmd_vendor(args)
    if args.cmd == "verify":
        return cmd_verify(args)
    if args.cmd == "pdf":
        from oku.pdf import cmd_pdf  # builds on this module, so it is imported late like pack

        return cmd_pdf(args)
    if args.cmd == "done":
        return cmd_done(args)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
