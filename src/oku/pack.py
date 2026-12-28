"""`oku pack` — chosen pages, and everything they reach, as one directory.

`oku build` publishes a whole tree, and a page shared alone out of that
tree takes the rest of it along: the site manifest, llms.txt and the
search index name every page beside it, a carried markdown file can hold
an absolute path from the author's machine, and a PDF that a `#f/` chip
names is never carried at all. A pack is the other shape. The pages the
author names, every page of the same project their prose links reach,
every file any of them references carried as a real file, all under one root, and the result
checked for anything that would leave the machine with it before a byte
is placed at `--out`.

The package is a `dist/site` tree in miniature — the same kit, the same
stubs, the same page JSON — so it renders the way a site does, from any
path prefix, with no CDN. Two things are left out on purpose. Pagefind:
its worker and wasm need a looser CSP than a host should have to grant a
document, and a host searches `_pack.json`, which carries every page's
plain text. And the rebuild command, which names a directory on the
author's machine.

A host that serves many packages can keep ONE copy of the kit instead of
one per package: `oku kit export` writes exactly the files a page loads
from it, in layers named for their content (`core-<hex>`, `fonts-<hex>`,
`katex-<hex>`, `mermaid-<hex>`, `prism-<hex>`), the same bytes on every run; `oku pack
--kit <export> --kit-url /k/` then writes no `_oku/` and points every kit
reference at those layers under that address.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html as html_lib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
import zlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

from oku import cli

PACK_FORMAT = 1
EXIT_FINDINGS = 1
EXIT_USAGE = 2
INDEX_NAME = "_pack.json"


class PackUsageError(Exception):
    """The command line names something a pack cannot be made from."""


@dataclass
class Finding:
    """One reason the package may not leave the machine, or one note.

    `source` is the file the author edits to fix it — the markdown that
    carried the text — and `outputs` the package files it reached.
    """

    severity: str  # "error" | "info"
    kind: str
    detail: str
    source: Path | None = None
    line: int | None = None
    outputs: set[str] = field(default_factory=set)


@dataclass
class PackPage:
    src: Path  # the resolved .md
    page: dict
    rel: PurePosixPath = PurePosixPath()  # the page's HTML, relative to the package root

    @property
    def json_rel(self) -> PurePosixPath:
        return self.rel.with_suffix(".json")

    @property
    def md_rel(self) -> PurePosixPath:
        return self.rel.with_suffix(".md")


@dataclass
class Plan:
    pages: list[PackPage]  # the first entry page first, then in the order links reached them
    files: set[Path]  # resolved files carried as themselves
    root: Path


# ------------------------------------------------------------------ #
# What a page references.
#
# Two kinds, because the renderer treats them differently: a markdown
# link or a payload `href` to `x.md` is rewritten to `x.html` (renderLink),
# so it names a PAGE; an HTML island attribute reaches the DOM exactly as
# written, so `<a href="x.md">` names the FILE and opens the viewer.
# ------------------------------------------------------------------ #

_ISLAND_REF_RE = re.compile(r"""\b(?:href|src|poster|data)\s*=\s*["']([^"'\s]+)["']""", re.I)
_NOT_LOCAL_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#)", re.I)
_PAGE_SUFFIXES = (".md", ".html")


# One attribute in any of HTML's spellings: quoted either way, or bare.
_ATTR_RE = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'<>=`]+))""")
_STYLE_BODY_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.S | re.I)
_CSS_URL_RE = re.compile(r"""url\(\s*["']?([^"')\s]+)|@import\s+["']([^"']+)""", re.I)
# The attributes that make a browser fetch, on any tag that has them; an
# `href` fetches everywhere but on a link the reader has to press.
_FETCHING_ATTRS = ("src", "poster", "data", "srcset", "background", "ping")


def _attrs(text: str) -> Iterator[tuple[str, str, str]]:
    """Every `(tag, attribute, value)` of a stretch of HTML."""
    for tag in cli._HTML_TAG_ATTRS_RE.finditer(text):
        for a in _ATTR_RE.finditer(tag.group(2)):
            value = next(v for v in a.groups()[1:] if v is not None)
            yield tag.group(1).lower(), a.group(1).lower(), html_lib.unescape(value).strip()


def _html_refs(text: str) -> Iterator[tuple[str, bool]]:
    """Every address in a stretch of HTML, and whether opening the page
    fetches it: attributes, inline and embedded CSS, and a frame's own
    document in `srcdoc`."""
    for tag, name, value in _attrs(text):
        if name == "srcdoc":
            yield from _html_refs(value)
        elif name == "style":
            yield from ((a or b, True) for a, b in _CSS_URL_RE.findall(value))
        elif name == "srcset":
            yield from ((c.split()[0], True) for c in value.split(",") if c.split())
        elif name in ("href", "xlink:href") or name in _FETCHING_ATTRS:
            yield value, name in _FETCHING_ATTRS or tag != "a"
    for body in _STYLE_BODY_RE.findall(text):
        yield from ((a or b, True) for a, b in _CSS_URL_RE.findall(body))


def _html_texts(blk: object) -> Iterator[str]:
    """The strings of a block a browser reads as HTML: its prose, with code
    taken out, and a live snippet's source, which runs in a frame."""
    for s in cli._iter_block_strings(blk):
        yield cli._strip_code(s)
    yield from _snippet_sources(blk)


def _snippet_sources(node: object) -> Iterator[str]:
    if isinstance(node, list):
        for x in node:
            yield from _snippet_sources(x)
    elif isinstance(node, dict):
        if node.get("k") in ("live-snippet", "svg") and isinstance(node.get("src"), str):
            yield node["src"]
        for v in node.values():
            yield from _snippet_sources(v)


def _definition_hrefs(text: str) -> list[str]:
    """The addresses of `[label]: href` lines, which `[words][label]` links to."""
    matches = (cli._MD_LINK_DEF_RE.match(line) for line in text.split("\n"))
    return [m.group(2) for m in matches if m]


def _local_refs(page: dict) -> list[tuple[str, str]]:
    """Every local reference in a page's body as `(href, how)`.

    `how` is "link" for the spellings renderLink rewrites (`.md` becomes
    `.html`) and "raw" for the ones that reach the DOM as written. Code
    is a quotation of a reference rather than one, so it is skipped, the
    way the build skips it.
    """
    refs: list[tuple[str, str]] = []
    for blk in page.get("b") or []:
        for text in _html_texts(blk):
            refs += [(h, "link") for h in cli._MD_LINK_TARGET_RE.findall(text) + _definition_hrefs(text)]
            refs += [(h, "raw") for h, _fetched in _html_refs(text)]
        if isinstance(blk, dict):
            refs += [(h, "link") for h in cli._iter_block_hrefs(blk)]
            if blk.get("k") == "image" and isinstance(blk.get("src"), str):
                refs.append((blk["src"], "raw"))
    out: list[tuple[str, str]] = []
    for href, how in refs:
        href = href.strip()
        if href and not _NOT_LOCAL_RE.match(href) and (href, how) not in out:
            out.append((href, how))
    return out


def _ref_path(href: str) -> str:
    """The file part of an href: no query, no fragment, percent-decoded."""
    return unquote(re.split(r"[?#]", href, maxsplit=1)[0])


def _page_target(href: str, how: str, src: Path) -> Path | None:
    """The `.md` page a link names, or None when it names no page."""
    if how != "link" or href.startswith("/"):
        return None
    target = (src.parent / _ref_path(href)).resolve()
    if target.suffix.lower() not in _PAGE_SUFFIXES:
        return None
    md = target if target.suffix.lower() == ".md" else target.with_suffix(".md")
    return md if md.is_file() else None


def _data_targets(page: dict, src: Path) -> list[Path]:
    """The files the page's tables and charts read their rows from. The rows
    are in the page, so what is wrong with one is fixed in the file."""
    blocks = cli._data_blocks(page.get("b") or [])
    return [cli._data_target(b["src"], src) for b in blocks if isinstance(b["src"], str)]


def _chip_targets(page: dict, src: Path) -> list[Path]:
    """The files the page's `#f/` chips carry, its own and its files' files."""
    meta = page.get("m") or {}
    root = cli.project_root_for(src.parent)
    out = []
    for key in ("_files", "_files_more"):
        for ref in (meta.get(key) or {}).values():
            if ref.get("status") in ("ok", "over-cap") and ref.get("rel"):
                out.append((root / ref["rel"]).resolve())
    return out


def plan_pack(entries: list[Path]) -> Plan:
    """The pages and files a pack holds, and the root they sit under.

    A page and a file answer to the same project fence `oku build` applies
    to a file (`asset_within_project`), because packing either publishes
    it: one past the fence stays behind, and the check reports the
    reference that names it. A link used to carry a page from anywhere,
    so `[notes](../../other/private.md)` sent the whole of another
    project's page with no word said. A page named on the command line is
    packed wherever it is, and its project is inside the fence.
    """
    fences = {cli.project_root_for(e.parent) for e in entries}
    pages: dict[Path, dict] = {}
    files: set[Path] = set()
    queue = list(entries)
    while queue:
        src = queue.pop(0)
        if src in pages:
            continue
        page = cli._page_from_source_file(src)
        if page is None:
            continue  # unreadable; the link to it is reported as dangling
        pages[src] = page
        for href, how in _local_refs(page):
            linked = _page_target(href, how, src)
            if linked is not None:
                if cli.asset_within_project(linked, src) or any(f in linked.parents for f in fences):
                    queue.append(linked)
                continue
            if href.startswith("/"):
                continue
            target = (src.parent / _ref_path(href)).resolve()
            if target.is_file() and cli.asset_within_project(target, src):
                files.add(target)
        files.update(_chip_targets(page, src))
    if not pages:
        return Plan([], set(), Path.cwd())
    dirs = [str(p.parent) for p in pages] + [str(f.parent) for f in files]
    root = Path(os.path.commonpath(dirs))
    plan = Plan([PackPage(src, page) for src, page in pages.items()], files, root)
    for pp in plan.pages:
        pp.rel = PurePosixPath(cli._synth_json_path(pp.src).with_suffix(".html").relative_to(root).as_posix())
    return plan


# ------------------------------------------------------------------ #
# Writing the tree.
# ------------------------------------------------------------------ #


def _relative_url(from_dir: PurePosixPath, to: PurePosixPath) -> str:
    return cli._url_path(PurePosixPath(os.path.relpath(to.as_posix(), from_dir.as_posix() or ".")).as_posix())


def _localize_files(pp: PackPage, root: Path) -> None:
    """Point every carried chip at its file in the package.

    In a build a PDF is named and never carried, and an image rides as a
    data: URI. In a package each is a real file beside the page, so the
    payload gets the URL that reaches it from the page — which also
    makes a PDF chip openable (chrome.js opens it in a tab of its own).
    """
    meta = pp.page.get("m") or {}
    proj = cli.project_root_for(pp.src.parent)
    for key in ("_files", "_files_more"):
        for ref in (meta.get(key) or {}).values():
            if ref.get("status") not in ("ok", "over-cap") or not ref.get("rel"):
                continue
            target = (proj / ref["rel"]).resolve()
            ref["url"] = _relative_url(pp.rel.parent, PurePosixPath(target.relative_to(root).as_posix()))


def _text_sources(pp: PackPage) -> list[Path]:
    """The files whose text rides inside this page's JSON."""
    meta = pp.page.get("m") or {}
    proj = cli.project_root_for(pp.src.parent)
    out = _data_targets(pp.page, pp.src)
    for key in ("_files", "_files_more"):
        for ref in (meta.get(key) or {}).values():
            if ref.get("text") is not None and ref.get("rel"):
                out.append((proj / ref["rel"]).resolve())
    return out


@dataclass(frozen=True)
class SharedKit:
    """An exported kit the package loads instead of carrying `_oku/`: the
    address it is served under, its layers by name (`core` →
    `core-<hex>`), and every file in it as `<layer>/<path>`."""

    url: str
    layers: dict[str, str]
    files: frozenset[str]


def _stub(pp: PackPage, kit: SharedKit | None) -> str:
    lang = cli._lang_of_page(pp.page)
    html = cli._stub_for(cli._page_title(pp.page) or pp.src.stem, lang=lang)
    depth = len(pp.rel.parts) - 1
    html = cli._retarget_kit_urls(html, depth) if kit is None else _at_shared_kit(html, kit, depth)
    html = cli._with_html_lang(cli._mark_built(html), lang)
    return cli._with_html_style(html, cli._page_style(cli._page_meta(pp.page), pp.src))


_STUB_KIT_TAG_RE = re.compile(r'((?:src|href)=")_oku/([^"?]+)(?:\?[^"]*)?"', re.I)


def _at_shared_kit(html: str, kit: SharedKit, depth: int) -> str:
    """Point a stub's kit tags at the core layer, and name every root.

    chrome.js finds the docs root by the `_oku/` in its own tags, the kit
    as `_oku/` under that root, and the vendored files under the kit.
    None of that holds once the tags name `/k/core-<hex>/`: the root falls
    back to the page's own directory (wrong for every page in a subfolder)
    and every lazy load — mermaid, Prism, i18n, the registries — went to
    an `_oku/` the package does not have. So the stub says each: the root
    relative to the page, so the package still works under any prefix;
    the core; and one base per vendor layer, which `__okuVendorPath(part)`
    reads. The fonts need none: the core's chrome.css names them.

    No `?v=` on the tags: the layer's name is its content, and a stamp
    that differs between two machines would make the same file two
    addresses, and every reader download it twice.
    """
    core = f"{kit.url}{kit.layers['core']}/"
    html = _STUB_KIT_TAG_RE.sub(lambda m: f'{m.group(1)}{core}{m.group(2)}"', html)
    root = "../" * depth or "./"
    metas = [f'<meta name="oku-docs-root" content="{root}">', f'<meta name="oku-kit-base" content="{core}">']
    metas += [
        f'<meta name="oku-vendor-{name}" content="{kit.url}{d}/">'
        for name, d in kit.layers.items()
        if name != "core"
    ]
    m = cli._HEAD_OPEN_RE.search(html)
    return html[: m.end()] + "\n" + "\n".join(metas) + "\n" + html[m.end() :]


def _manifest(plan: Plan, title: str, summary: str) -> dict:
    """The site manifest of the packed pages and nothing else.

    No `cmd`: it names the author's directory. No `home` unless it is a
    packed page: the source tree's front door is not in the package.
    """
    m = cli.compute_manifest(plan.root, pages=[(cli._synth_json_path(pp.src), pp.page) for pp in plan.pages])
    m.get("build", {}).pop("cmd", None)
    m["name"] = title
    if summary:
        m["description"] = summary
    else:
        m.pop("description", None)
    if m.get("home") not in {e["path"] for e in m["pages"]}:
        m.pop("home", None)
    return m


def _kit_config(plan: Plan, title: str, summary: str) -> dict:
    """The kit.json the package's pages fetch: the one the entry page builds
    with, titled as the package, with the rebuild command off.

    Found from the page up, not at the package root: that root is the
    common directory of what is packed, so a page alone in a subfolder
    sits below its tree's kit.json and lost every glossary term. What only
    the build reads goes: `skip_dirs` names directories nobody was sent."""
    data: dict = {}
    entry = plan.pages[0].src.parent
    found = cli._nearest_kit_json(entry, cli.project_root_for(entry)) or cli.find_kit_json(plan.root)
    if found is not None:
        try:
            loaded = json.loads(found.read_text(encoding="utf-8"))
            data = loaded if isinstance(loaded, dict) else {}
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            data = {}
    data["name"] = title
    for key in ("description", "skip_dirs", "skip_gitignored"):
        data.pop(key, None)
    if summary:
        data["description"] = summary
    data["rebuild_command"] = False
    return data


def _door(entry: PackPage, title: str) -> str:
    """`index.html`: a plain forward to the entry page, no script.

    A copy of the entry would need its own page JSON and would be a
    second page at a second URL; `<base>` would need a CSP `base-uri`.
    A refresh with a link under it works under any prefix and any CSP.
    """
    url = html_lib.escape(_relative_url(PurePosixPath(""), entry.rel), quote=True)
    t = html_lib.escape(title)
    lang = html_lib.escape(cli._lang_of_page(entry.page))
    return (
        f'<!DOCTYPE html>\n<html lang="{lang}">\n<head>\n<meta charset="UTF-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'<meta http-equiv="refresh" content="0; url={url}">\n<title>{t}</title>\n'
        f'</head>\n<body><p><a href="{url}">{t}</a></p></body>\n</html>\n'
    )


_DERIVED_NAMES = frozenset({"index.html", "site-manifest.json", "llms.txt", "kit.json", INDEX_NAME})


def _write(staging: Path, rel: str | PurePosixPath, data: str | bytes) -> None:
    dest = staging / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        dest.write_bytes(data)
    else:
        dest.write_text(data, encoding="utf-8")


def _write_tree(
    plan: Plan, staging: Path, kit: SharedKit | None = None, sidecar_files: bool = False
) -> tuple[dict[str, list[Path]], list[Finding]]:
    """Write the package into `staging`; return each file's sources.

    The sources are what a finding is reported against: the markdown the
    author edits, not the JSON the build derived from it. With `kit` the
    kit is not written: the host serves one copy at its address.

    With `sidecar_files` each page's carried text and images are written
    once under `_oku-files/` and the page JSON names them, as `dist/site`
    does; the host must then serve that directory. Off by default: a host
    that serves only the pages and the kit would show every chip as a
    file that could not be fetched.
    """
    entry = plan.pages[0]
    title, summary = _entry_title(entry)
    if kit is None:
        cli.copy_site_kit(staging)
    origins: dict[str, list[Path]] = {}
    findings: list[Finding] = []
    srcs = [pp.src for pp in plan.pages]
    for pp in plan.pages:
        _localize_files(pp, plan.root)
        texts = _text_sources(pp)
        _write(staging, pp.rel, _stub(pp, kit))
        shipped = pp.page
        if sidecar_files:
            shipped, side = cli.externalize_carried(
                pp.page, PurePosixPath(pp.json_rel.parent.as_posix()), staging
            )
            for rel in side:
                origins.setdefault(rel, [pp.src, *texts])
        _write(staging, pp.json_rel, json.dumps(shipped, ensure_ascii=False, indent=2))
        _write(staging, pp.md_rel, pp.src.read_bytes())
        for rel in (pp.rel, pp.json_rel, pp.md_rel):
            origins[rel.as_posix()] = [pp.src, *texts]
    for target in sorted(plan.files):
        rel = target.relative_to(plan.root).as_posix()
        # The package's own files sit at fixed names at its root; a carried
        # file there would be overwritten by them, or would replace them.
        taken = (
            rel in _DERIVED_NAMES
            or (kit is None and rel.startswith("_oku/"))
            or (sidecar_files and rel.startswith(f"{cli.CARRIED_FILES_DIR}/"))
        )
        if taken or (rel in origins and origins[rel][0] != target):
            findings.append(
                Finding(
                    "error",
                    "path-collision",
                    f"{rel} is carried, and the package writes its own file there",
                    target,
                )
            )
            continue
        _write(staging, rel, target.read_bytes())
        origins[rel] = [target]
    pages = [(cli._synth_json_path(pp.src), pp.page) for pp in plan.pages]
    derived = {
        "site-manifest.json": json.dumps(_manifest(plan, title, summary), indent=2, ensure_ascii=False)
        + "\n",
        "llms.txt": cli.compute_llms_txt(plan.root, pages=pages, name=title, description=summary),
        "kit.json": json.dumps(_kit_config(plan, title, summary), indent=2, ensure_ascii=False) + "\n",
    }
    if "index.html" not in origins:
        derived["index.html"] = _door(entry, title)
    elif entry.rel.as_posix() != "index.html":
        findings.append(
            Finding("info", "door", "index.html is a packed page, so it opens that page, not the entry")
        )
    for rel, text in derived.items():
        _write(staging, rel, text)
        origins[rel] = srcs
    index = pack_index(staging, plan, kit)
    _write(staging, INDEX_NAME, json.dumps(index, indent=2, ensure_ascii=False) + "\n")
    origins[INDEX_NAME] = srcs
    return origins, findings


def _entry_title(entry: PackPage) -> tuple[str, str]:
    summary = (entry.page.get("m") or {}).get("summary")
    return cli._page_title(entry.page) or entry.src.stem, summary if isinstance(summary, str) else ""


# ------------------------------------------------------------------ #
# _pack.json — what a host needs without opening a page.
# ------------------------------------------------------------------ #

_MIME = {
    ".html": "text/html",
    ".json": "application/json",
    ".md": "text/markdown",
    ".txt": "text/plain",
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".py": "text/x-python",
    ".csv": "text/csv",
    ".xml": "application/xml",
    ".yaml": "application/yaml",
    ".yml": "application/yaml",
    ".toml": "application/toml",
}


def _mime(path: Path) -> str:
    """A fixed table first: `mimetypes` reads the host's own tables, so
    the same package would describe itself differently on two machines."""
    import mimetypes

    return _MIME.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def pack_index(staging: Path, plan: Plan, kit: SharedKit | None = None) -> dict:
    """`_pack.json`. Paths are package-relative POSIX paths, as on disk;
    a host quotes each segment to make a URL. `files` lists every file in
    the package but this one. `kit` is there only when the pages load the
    kit from a shared address, which the host must then serve."""
    entry = plan.pages[0]
    title, summary = _entry_title(entry)
    pages = []
    for pp in plan.pages:
        meta = pp.page.get("m") or {}
        pages.append(
            {
                "path": pp.rel.as_posix(),
                "title": cli._page_title(pp.page) or pp.src.stem,
                "summary": meta.get("summary") if isinstance(meta.get("summary"), str) else "",
                "lang": cli._lang_of_page(pp.page),
                "text": page_plain_text(pp.page),
            }
        )
    files = []
    for f in sorted(
        p for p in staging.rglob("*") if p.is_file() and p.relative_to(staging).as_posix() != INDEX_NAME
    ):
        data = f.read_bytes()
        files.append(
            {
                "path": f.relative_to(staging).as_posix(),
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "type": _mime(f),
            }
        )
    index = {
        "pack": PACK_FORMAT,
        "entry": entry.rel.as_posix(),
        "title": title,
        "summary": summary,
    }
    if kit is not None:
        index["kit"] = {"url": kit.url, "layers": sorted(kit.layers.values())}
    return {**index, "pages": pages, "files": files}


# Plain text: what a search index needs and nothing it would have to strip.
_SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1\s*>", re.S | re.I)
_QUOTE_RE = re.compile(r"^\s*(?:>\s?)+")
_ADMONITION_RE = re.compile(r"^\[![A-Za-z]+\][+-]?\s*")
_RULE_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$|^\s*([-*_])(?:\s*\1){2,}\s*$")
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*(?:\{#[^}]*\})?\s*#*\s*$")
_LIST_RE = re.compile(r"^\s*(?:[-*+]|\d{1,9}[.)])\s+(?:\[[ xX]\]\s+)?|^\s*:\s+")
_CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")
_CODE_SPAN_RE = re.compile(r"(`+)(.+?)\1", re.S)
_INLINE_SUBS = (
    (re.compile(r"!\[([^\]]*)\]\([^)]*\)"), r"\1"),
    (re.compile(r"\[([^\]]+)\]\([^)]*\)"), r"\1"),
    (re.compile(r"\[([^\]]+)\]\[[^\]]*\]"), r"\1"),
    (re.compile(r"\[\^[^\]]+\]"), ""),
    (re.compile(r"<((?:https?|mailto):[^>\s]+)>"), r"\1"),
    (re.compile(r"<[^>]+>"), " "),
    (re.compile(r"\{#[^}]*\}"), ""),
    (re.compile(r"\*\*|__|~~"), ""),
    (re.compile(r"(?<![\w*])\*(?=\S)|(?<=\S)\*(?![\w*])"), ""),
    (re.compile(r"(?<!\w)_(?=\S)|(?<=\S)_(?!\w)"), ""),
    (re.compile(r"\\([\\`*_{}\[\]()#+\-.!|<>~])"), r"\1"),
)


def _inline_plain(s: str) -> str:
    """One line of markdown as the words a reader sees. Code spans keep
    their characters; everything else loses its markup."""
    out = []
    pos = 0
    for m in _CODE_SPAN_RE.finditer(s):
        out.append(_strip_inline(s[pos : m.start()]))
        out.append(m.group(2).strip())
        pos = m.end()
    out.append(_strip_inline(s[pos:]))
    return re.sub(r"\s+", " ", html_lib.unescape("".join(out))).strip()


def _strip_inline(s: str) -> str:
    for pattern, repl in _INLINE_SUBS:
        s = pattern.sub(repl, s)
    return s


def _line_plain(line: str) -> str:
    """One prose line of markdown as the words a reader sees: a quote or
    alert marker, a list marker, a heading's `#`s and `{#id}` and every
    inline mark gone; a table row as its cells, tab-separated."""
    line = _ADMONITION_RE.sub("", _QUOTE_RE.sub("", line))
    if _RULE_RE.match(line):
        return ""
    if line.lstrip().startswith("|"):
        cells = [_inline_plain(c) for c in _CELL_SPLIT_RE.split(line.strip().strip("|"))]
        return "\t".join(c for c in cells if c)
    heading = _HEADING_RE.match(line)
    return _inline_plain(heading.group(1) if heading else _LIST_RE.sub("", line))


def _markdown_lines(md: str) -> list[str]:
    """Headings, paragraphs, list items and table cells of one markdown
    chunk; fenced code and island scripts are not text a reader reads."""
    prose, _fences = cli._split_md_fences(_SCRIPT_STYLE_RE.sub(" ", md))
    return [text for _n, line in prose if (text := _line_plain(line))]


def page_plain_text(page: dict) -> str:
    """A page body as plain text, one paragraph, heading, item or table
    row per line. Typed blocks give the words they draw (a table's cells,
    a step's body) through the same walk the search index uses."""
    lines: list[str] = []
    for blk in page.get("b") or []:
        if isinstance(blk, str):
            lines += _markdown_lines(blk)
        elif isinstance(blk, dict):
            text = _inline_plain(cli.extract_page_text({"k": "page", "b": [blk]}))
            if text:
                lines.append(text)
    return "\n".join(lines)


# The heading line as renderer.js reads it (`parseMarkdown`): column 0,
# an optional `{#id}` after a space, a closing run of `#`s dropped from
# the title. The id is the one the reader lands on, so it is read the
# same way here, and the same `_md_slug` names a heading that pins none.
_RENDER_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)(?:\s+\{#([\w-]+)\})?\s*$")


# The fields of a typed block that hold words the reader sees: the
# compact v2 names (`t` a title, `b` a markdown body, `value` a cell) and
# the long ones v1 payloads and charts use, a table's `headers` and
# `rows` of plain strings. An allow-list, because the rest of a payload
# is addresses, icons, colours and kinds. `extract_page_text` reads none
# of the compact names, so an insight or a step-flow was not searchable.
_TYPED_TEXT_KEYS = frozenset(
    (
        "t",
        "b",
        "title",
        "subtitle",
        "source",
        "summary",
        "lead",
        "caption",
        "content",
        "def",
        "label",
        "name",
        "text",
        "value",
        "before",
        "meta",
        "headers",
        "rows",
        "num",
    )
)


def _typed_lines(node: object, key: str = "") -> list[str]:
    """The words a typed block draws, one entry per string it holds."""
    if isinstance(node, str):
        if key not in _TYPED_TEXT_KEYS:
            return []
        return _markdown_lines(node) if key == "b" else [t for t in [_inline_plain(node)] if t]
    if isinstance(node, list):
        if key == "rows" and node and all(isinstance(n, (int, float)) for n in node):
            return [" ".join(map(str, node))]  # a table's line cell
        return [line for n in node for line in _typed_lines(n, key)]
    if isinstance(node, dict):
        # `source` is a sentence under a chart and an address everywhere else.
        skip = {"k"} if str(node.get("k", "")).startswith("chart") else {"k", "source"}
        return [line for k, v in node.items() if k not in skip for line in _typed_lines(v, k)]
    return []


@dataclass(frozen=True)
class SearchSection:
    """One stretch of a page between two headings, for the search index.

    `level` 0 and `anchor` "" is the page's opening, before any heading.
    `anchor` is the id the rendered heading carries, or "" for a heading
    whose title slugs to nothing (the renderer gives that one a
    positional id after the fact, which no index can predict)."""

    level: int
    anchor: str
    title: str
    lines: tuple[str, ...]


def page_search_sections(page: dict) -> list[SearchSection]:
    """A page's rendered words, cut at its headings.

    The index used to be the page's markdown source in one paragraph, so
    a search excerpt read `> [!TLDR] > **…**` and had no heading to hang
    a deep link from. Each section here carries the id its heading gets
    in the DOM, de-duplicated the way `uniqueAnchorId` does it (`x`,
    `x-2`, `x-3` in page order), and its text as a reader sees it.
    Plain code fences stay, as they did: a reader searching for a name
    they saw in a sample is searching for real content."""
    meta = cli._page_meta(page)
    opening = [meta[k] for k in ("eyebrow", "subtitle", "summary") if isinstance(meta.get(k), str)]
    opening += [facts] if (facts := cli.facts_line(meta)) else []
    sections: list[tuple[int, str, str, list[str]]] = [(0, "", "", [_inline_plain(s) for s in opening])]
    used: set[str] = set()

    def unique(anchor: str) -> str:
        if anchor in used:
            n = 2
            while f"{anchor}-{n}" in used:
                n += 1
            anchor = f"{anchor}-{n}"
        used.add(anchor)
        return anchor

    def add(text: str) -> None:
        if text:
            sections[-1][3].append(text)

    def typed_text(blk: dict) -> None:
        for line in _typed_lines(blk):
            add(line)

    blocks = page.get("b")
    if blocks is None:
        # A v1 page: no markdown strings to cut, so the whole of it is
        # the opening. It still indexes as words rather than source.
        add(_inline_plain(cli.extract_page_text(page)))
        blocks = []
    for blk in blocks:
        if isinstance(blk, dict):
            typed_text(blk)
            continue
        if not isinstance(blk, str):
            continue
        words = _SCRIPT_STYLE_RE.sub(" ", blk)
        source = words.split("\n")
        prose, fences = cli._split_md_fences(words)
        events: list[tuple[int, str, str]] = [(n, "line", line) for n, line in prose]
        events += [(n, lang, body) for n, lang, body, _closed in fences]
        for _n, kind, value in sorted(events, key=lambda e: e[0]):
            if kind == "line":
                head = _RENDER_HEADING_RE.match(value)
                if head:
                    title = re.sub(r"\s+#+\s*$", "", head.group(2))
                    anchor = head.group(3) or cli._md_slug(title)
                    sections.append(
                        (len(head.group(1)), unique(anchor) if anchor else "", _inline_plain(title), [])
                    )
                else:
                    add(_line_plain(value))
            elif kind.startswith("oku-"):
                try:
                    payload = json.loads(value)
                except json.JSONDecodeError:
                    continue
                if isinstance(payload, dict):
                    typed_text(payload)
            elif kind != "mermaid":
                name = cli.fence_info(source[_n - 1])["title"]
                add(re.sub(r"\s+", " ", f"{name} {value}").strip())
    return [SearchSection(lv, a, t, tuple(ls)) for lv, a, t, ls in sections if lv == 0 or t or ls]


# ------------------------------------------------------------------ #
# The leak check, on the built package.
# ------------------------------------------------------------------ #

# A path into somebody's home directory. Not preceded by a host-name
# character, so `https://example.com/home/news/` is a URL and not a home;
# `file:///Users/x/` still is one.
_HOME_RE = re.compile(
    rb"(?:(?<![\w.-])|(?<=\\[nrt]))(?:/Users|/home)/[^/\s\"'<>`|\\*]+/[^\s\"'<>`|\\*)\]]*"
    rb"|[A-Za-z]:(?:\\\\|\\)Users(?:\\\\|\\)[^\\\s\"'<>]+"
)
_EXTERNAL_RE = re.compile(r"^(?:(?:https?|wss?):)?//", re.I)
_EXTERNAL_JS_RE = re.compile(
    r"""(?:\b(?:fetch|import|importScripts|EventSource|WebSocket|Worker|SharedWorker|sendBeacon)\s*\(|"""
    r"""\.src\s*=)\s*["'`]((?:https?:|wss?:)?//[^"'`\s]+)"""
)
_LOAD_KEYS = ("src", "poster", "image", "img", "icon", "thumbnail")
# Blocks whose `src` is their own source text, not an address: code that
# opens with a `//` comment reads as a protocol-relative URL otherwise.
# What such a block loads is found in its text, like any other string.
_SOURCE_TEXT_KINDS = ("code", "annotated-code", "live-snippet", "diagram", "svg")


# How much a compressed part of one file may open to. A real document's
# metadata is far smaller; a file built to expand forever is not read on.
_MAX_UNPACKED = 64 * 1024 * 1024
_DATA_URI_RE = re.compile(rb"data:[\w.+/-]*(?:;[\w.+=-]*)*;base64,([A-Za-z0-9+/]+={0,2})")
_PDF_STREAM_RE = re.compile(rb"stream\r?\n(.*?)endstream", re.S)
_PDF_HEX_RE = re.compile(rb"<([0-9A-Fa-f\s]{16,})>")


def _inflated(data: bytes, wbits: int) -> bytes:
    """What `data` opens to, as far as it does: a PDF stream under another
    filter is not zlib and gives nothing."""
    try:
        return zlib.decompressobj(wbits).decompress(data, _MAX_UNPACKED)
    except zlib.error:
        return b""


def _readable(data: bytes) -> Iterator[bytes]:
    """A file's bytes, and the ones a recipient reads by opening it.

    A home path sits in the metadata of a PDF, in a document that is a zip
    or in an image a page carries as base64, and the raw bytes show none
    of the three. UTF-16, which a PDF title turns to for a letter like
    `ş`, reads as text once its zero bytes are out."""
    yield data
    if b"\0" in data:
        yield data.replace(b"\0", b"")
    for m in _DATA_URI_RE.finditer(data):
        yield from _readable(base64.b64decode(m.group(1) + b"=" * (-len(m.group(1)) % 4)))
    if data.startswith(b"%PDF"):
        for part in [data, *(_inflated(m.group(1), zlib.MAX_WBITS) for m in _PDF_STREAM_RE.finditer(data))]:
            if part is not data:
                yield part
                yield part.replace(b"\0", b"")
            for m in _PDF_HEX_RE.finditer(part):
                digits = b"".join(m.group(1).split())
                yield bytes.fromhex(digits[: len(digits) // 2 * 2].decode("ascii")).replace(b"\0", b"")
    elif data.startswith(b"PK\x03\x04"):
        yield from _zip_members(data)
    elif data.startswith(b"\x1f\x8b"):
        yield _inflated(data, zlib.MAX_WBITS | 16)


def _zip_members(data: bytes) -> Iterator[bytes]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for info in z.infolist():
                yield info.filename.encode("utf-8")
                if info.file_size <= _MAX_UNPACKED:
                    yield z.read(info)
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, zlib.error, OSError):
        return  # not a zip, encrypted, or a method Python lacks: its bytes were read above


def _home_findings(staging: Path, origins: dict[str, list[Path]], texts: dict[Path, str]) -> list[Finding]:
    """(a) Every home-directory path in any file of the package.

    Bytes, not text: a PDF's metadata is where a script's working
    directory ends up, and it is as much a part of what is sent as the
    page is. Each one is reported against the file the author edits.
    What a PDF draws on its sheets is glyph numbers and is not read.
    """
    home = str(Path.home())
    # This machine's home with nothing after it names the account too. Any
    # other `/home/x` that ends there may be a web address, so it passes.
    known = home.startswith(("/Users/", "/home/"))
    own = re.compile(re.escape(home.encode()) + (rb"(?!/|[\w-]|\.\w)" if known else rb"(?![\w-])"))
    found: dict[tuple, Finding] = {}
    for f in sorted(p for p in staging.rglob("*") if p.is_file()):
        rel = f.relative_to(staging).as_posix()
        hits = dict.fromkeys(
            m.group(0)
            for part in _readable(f.read_bytes())
            for rx in (_HOME_RE, own)
            for m in rx.finditer(part)
        )
        for raw in hits:
            token = raw.decode("utf-8", "replace").rstrip(".,;:")
            src, line = _locate(token, origins.get(rel, []), texts)
            key = (src, line, token) if src else (rel, token)
            found.setdefault(key, Finding("error", "home-path", token, src, line)).outputs.add(rel)
    return list(found.values())


def _locate(token: str, candidates: list[Path], texts: dict[Path, str]) -> tuple[Path | None, int | None]:
    """The first candidate source holding `token`, and the line it is on.

    Whole tokens first: `/a/b/` is also the head of `/a/b/c.py`, and a
    plain substring search reported the shorter path on the longer one's
    line, in the wrong file. Then any occurrence, then the account part
    (`/Users/name/`) for a token the build assembled rather than the
    author typed.
    """
    parts = token.split("/")
    searches = [re.compile(re.escape(token) + r"(?![^\s\"'<>`|\\*)\]])"), re.compile(re.escape(token))]
    if len(parts) > 3:
        searches.append(re.compile(re.escape("/".join(parts[:3]) + "/")))
    for pattern in searches:
        for c in candidates:
            if c not in texts:
                try:
                    texts[c] = c.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    texts[c] = ""
            m = pattern.search(texts[c])
            if m:
                return c, texts[c].count("\n", 0, m.start()) + 1
    return None, None


def _why_not_carried(href: str, src: Path) -> str:
    """Why the package lacks what a reference names, in the source's terms."""
    target = (src.parent / _ref_path(href)).resolve()
    if not target.exists():
        return "names nothing at the source"
    if target.is_dir():
        return "names a directory"
    if not cli.asset_within_project(target, src):
        if _page_target(href, "link", src) is not None:
            return "is a page outside the project; name it on the command line too if it is meant to be sent"
        return f"names a file outside the project ({cli.project_root_for(src.parent).name}), which is not carried"
    return "names a file the package does not carry"


def _dangling(href: str, how: str, base: Path, staging: Path) -> str | None:
    """What is wrong with a reference inside the built package, or None."""
    if href.startswith("/"):
        return "is root-absolute, so under a path prefix it leaves the package"
    path = _ref_path(href)
    if how == "link" and path.lower().endswith(".md"):
        path = path[:-3] + ".html"
    target = Path(os.path.normpath(base / path))
    if target != staging and staging not in target.parents:
        return "resolves outside the package"
    if target.is_dir():
        return None if (target / "index.html").is_file() else "names a directory"
    return None if target.is_file() else "missing"


def _ref_findings(
    staging: Path, plan: Plan, texts: dict[Path, str], kit: SharedKit | None = None
) -> list[Finding]:
    """(b) Every local reference a packed page makes, resolved against the
    package rather than the source: it must land on a file inside it.

    The one exception is the shared kit. A reference under its URL is
    root-absolute on purpose and lands on the host's copy, not in the
    package, so it is held to what the export holds instead."""
    out: list[Finding] = []
    for pp in plan.pages:
        page = json.loads((staging / pp.json_rel).read_text(encoding="utf-8"))
        base = (staging / pp.rel).parent
        for href, how in _local_refs(page):
            problem = _dangling(href, how, base, staging)
            if problem == "missing" or (problem == "resolves outside the package" and how == "link"):
                problem = _why_not_carried(href, pp.src)
            if problem:
                src, line = _locate(href, [pp.src], texts)
                out.append(
                    Finding(
                        "error", "outside-package", f"{href} {problem}", src, line, {pp.json_rel.as_posix()}
                    )
                )
        out += _chip_findings(page, pp, staging, texts)
    for f in sorted(staging.rglob("*.html")):
        rel = f.relative_to(staging)
        if rel.parts[0] == "_oku":
            continue
        for href in _ISLAND_REF_RE.findall(f.read_text(encoding="utf-8")):
            if kit is not None and href.startswith(kit.url):
                problem = None if _ref_path(href[len(kit.url) :]) in kit.files else "names no file of the kit"
            else:
                problem = None if _NOT_LOCAL_RE.match(href) else _dangling(href, "raw", f.parent, staging)
            if problem:
                out.append(
                    Finding("error", "outside-package", f"{href} {problem}", None, None, {rel.as_posix()})
                )
    return out


_CHIP_STATUS = {
    "missing": "names nothing at the source",
    "outside": "names a file outside the project, which is not carried",
}


def _chip_status(status: str | None) -> str:
    return _CHIP_STATUS.get(status or "", f"is {status} at the source")


def _chip_findings(page: dict, pp: PackPage, staging: Path, texts: dict[Path, str]) -> list[Finding]:
    """The `#f/` half of (b): a chip whose file did not travel, on the page
    or inside a carried markdown file the viewer will open."""
    out: list[Finding] = []
    meta = page.get("m") or {}
    files, more = meta.get("_files") or {}, meta.get("_files_more") or {}
    for key, ref in files.items():
        status = ref.get("status")
        if status not in ("ok", "over-cap"):
            src, line = _locate(f"#f/{key}", [pp.src], texts)
            out.append(Finding("error", "outside-package", f"#f/{key} {_chip_status(status)}", src, line))
    for ref in [*files.values(), *more.values()]:
        problem = _dangling(ref["url"], "raw", (staging / pp.rel).parent, staging) if ref.get("url") else None
        if problem:
            out.append(
                Finding("error", "outside-package", f"#f/{ref.get('path')} → {ref['url']} {problem}", pp.src)
            )
    # The page's own source is in the package too, as its .md copy.
    store = {r.get("rel") for r in files.values()} | set(more) | {meta.get("_rel")}
    proj = cli.project_root_for(pp.src.parent)
    for carrier in [*files.values(), *more.values()]:
        if carrier.get("kind") != "markdown" or carrier.get("text") is None or not carrier.get("rel"):
            continue
        carrier_path = proj / carrier["rel"]
        for href in _chip_hrefs(carrier["text"], carrier_path):
            target, status, _key, _line, _end = cli.resolve_file_line(href, carrier_path)
            rel = target.relative_to(proj).as_posix() if status == "ok" and target else None
            if rel not in store:
                why = _chip_status(status) if status != "ok" else "was not carried (past the closure budget)"
                src, line = _locate(f"#f/{href}", [carrier_path], texts)
                out.append(Finding("error", "outside-package", f"#f/{href} {why}", src, line))
    return out


def _chip_hrefs(text: str, path: Path) -> list[str]:
    """The `#f/` references in a carried markdown file, found the way
    `collect_file_closure` finds them: the file made a page, every string
    walked."""
    try:
        page = cli.md_to_v2_page(text, default_title=path.stem)
    except Exception:  # noqa: BLE001 — a file that will not parse carries nothing further
        return []
    hrefs = []
    for s in cli._iter_strings(page):
        if "#f/" in s:
            hrefs += [h.strip() for h in cli._MD_FILE_REF_RE.findall(cli._strip_code(s)) if h.strip()]
    return list(dict.fromkeys(hrefs))


def _external(page: dict) -> tuple[list[str], list[str]]:
    """(loads, links): what the page would fetch from another origin, and
    the plain hyperlinks a reader may follow."""
    loads: list[str] = []
    links: list[str] = []
    for blk in page.get("b") or []:
        for text in _html_texts(blk):
            images = {m.group(1) for m in cli._MD_IMAGE_RE.finditer(text)}
            loads += [*images, *_EXTERNAL_JS_RE.findall(text)]
            links += [h for h in cli._MD_LINK_TARGET_RE.findall(text) if h not in images]
            links += _definition_hrefs(text)
            for href, fetched in _html_refs(text):
                (loads if fetched else links).append(href)
        if isinstance(blk, dict):
            loads += _values_at(blk, _LOAD_KEYS)
            links += cli._iter_block_hrefs(blk)
    return tuple([h for h in dict.fromkeys(found) if _EXTERNAL_RE.match(h)] for found in (loads, links))


def _comments(page: dict) -> list[str]:
    """HTML comments in the page's prose. No reader sees one on the page,
    and everyone who is sent the package has it, in the `.md` and the JSON."""
    texts = (cli._strip_code(s) for blk in page.get("b") or [] for s in cli._iter_block_strings(blk))
    return [
        m.group(0)
        for text in texts
        for m in cli._HTML_COMMENT_RE.finditer(text)
        if not cli._TABLE_PLAIN_RE.fullmatch(m.group(0))
    ]


def _values_at(node, keys: tuple[str, ...]):
    if isinstance(node, list):
        for x in node:
            yield from _values_at(x, keys)
    elif isinstance(node, dict):
        own_text = node.get("k") in _SOURCE_TEXT_KINDS
        for k, v in node.items():
            if k in keys and isinstance(v, str):
                if not (own_text and k == "src"):
                    yield v.strip()
            else:
                yield from _values_at(v, keys)


def _external_findings(staging: Path, plan: Plan, texts: dict[Path, str]) -> list[Finding]:
    """(c) External resource loads are findings; plain links are notes, and
    so are the comments that travel unseen.

    Scanned: every packed page, and every carried markdown file, because
    the viewer draws one the way a page draws its body (its images too).
    The kit under `_oku/` is not: its CDN fallbacks are code that never
    runs while the vendored copy is there, which the browser test holds.
    """
    out: list[Finding] = []
    bodies = [
        (json.loads((staging / pp.json_rel).read_text(encoding="utf-8")), pp.src, pp.json_rel)
        for pp in plan.pages
    ]
    for target in sorted(f for f in plan.files if f.suffix.lower() in (".md", ".markdown")):
        rel = PurePosixPath(target.relative_to(plan.root).as_posix())
        bodies.append(
            (
                cli.md_to_v2_page((staging / rel).read_text(encoding="utf-8"), default_title=target.stem),
                target,
                rel,
            )
        )
    seen: set[str] = set()
    for page, src, rel in bodies:
        loads, links = _external(page)
        for url, severity, kind in [(u, "error", "external-load") for u in loads] + [
            (u, "info", "external-link") for u in links
        ]:
            if severity == "info" and url in seen:
                continue
            seen.add(url)
            where, line = _locate(url, [src], texts)
            out.append(Finding(severity, kind, url, where, line, {rel.as_posix()}))
        for comment in _comments(page):
            where, line = _locate(comment, [src], texts)
            shown = " ".join(comment.split())
            shown = shown if len(shown) <= 80 else shown[:79] + "…"
            out.append(Finding("info", "comment", shown, where, line, {rel.as_posix()}))
    return out


def _check_findings(plan: Plan) -> list[Finding]:
    """The errors `oku check` would stop `oku build` on, for the packed pages."""
    pages = [(cli._synth_json_path(pp.src), pp.page) for pp in plan.pages]
    out = []
    for issue in cli.check_pages(pages, plan.root):
        if issue["severity"] == "error":
            src = cli._source_sibling(issue["path"])
            out.append(
                Finding("error", "check", f"[{issue['code']}] {issue['message']}", src, issue.get("line"))
            )
    return out


def _vendor_findings(plan: Plan) -> list[Finding]:
    """mermaid, Prism and the fonts are fetched once per installation; a
    package without them would reach a CDN for every diagram."""
    if not cli.vendor_is_complete():
        cli.fetch_vendor(quiet=True)
    langs: list[str] = []
    for pp in plan.pages:
        langs += cli.page_code_langs(pp.page)
    cli.fetch_prism_langs(langs, quiet=True)
    if cli.vendor_is_complete():
        return []
    note = cli._vendor_incomplete_note() or "incomplete"
    return [Finding("error", "kit-incomplete", f"the kit's vendor copy is {note}; run `oku vendor`")]


def leak_check(
    staging: Path, plan: Plan, origins: dict[str, list[Path]], kit: SharedKit | None = None
) -> list[Finding]:
    texts: dict[Path, str] = {}
    return (
        _home_findings(staging, origins, texts)
        + _ref_findings(staging, plan, texts, kit)
        + _external_findings(staging, plan, texts)
    )


# ------------------------------------------------------------------ #
# The command.
# ------------------------------------------------------------------ #


def _validate(pages: list[str], out: str) -> tuple[list[Path], Path]:
    entries: list[Path] = []
    for raw in pages:
        p = Path(raw).expanduser()
        if not p.is_file():
            raise PackUsageError(f"{raw}: no such file")
        if p.suffix.lower() != ".md":
            raise PackUsageError(f"{raw}: not a markdown page (.md)")
        if p.resolve() not in entries:
            entries.append(p.resolve())
    out_dir = Path(out).expanduser().absolute()
    if out_dir.exists() and not out_dir.is_dir():
        raise PackUsageError(f"{out}: exists and is not a directory")
    if out_dir.is_dir() and any(out_dir.iterdir()) and not (out_dir / INDEX_NAME).is_file():
        raise PackUsageError(
            f"{out}: not empty and holds no {INDEX_NAME}; refusing to replace a directory oku did not pack"
        )
    if not out_dir.parent.is_dir():
        raise PackUsageError(f"{out}: its parent directory does not exist")
    return entries, out_dir


def _staging(out_dir: Path, what: str) -> tuple[Path, Path]:
    """(the directory to remove afterwards, the directory to write in).

    Two, because `mkdtemp` makes one only its owner may open, and the tree
    is renamed into place with the mode it was made with: a web server
    under another account answered 403 for every page."""
    holder = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.{what}-", dir=out_dir.parent))
    staging = holder / what
    staging.mkdir()
    return holder, staging


def _place(staging: Path, out_dir: Path) -> None:
    """The one statement that touches `--out`, after every check passed."""
    if not out_dir.exists():
        staging.rename(out_dir)
        return
    old = out_dir.with_name(f".{out_dir.name}.old-{os.getpid()}")
    out_dir.rename(old)
    try:
        staging.rename(out_dir)
    except OSError:
        old.rename(out_dir)
        raise
    shutil.rmtree(old, ignore_errors=True)


def _shown(path: Path) -> str:
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def _format(f: Finding) -> str:
    icon = "✗" if f.severity == "error" else "·"
    where = (
        f"{_shown(f.source)}{f':{f.line}' if f.line else ''}" if f.source else ", ".join(sorted(f.outputs))
    )
    carried = ""
    if f.source and f.outputs and f.kind == "home-path":
        names = sorted(f.outputs)
        carried = f"  (in {', '.join(names[:3])}{f' +{len(names) - 3}' if len(names) > 3 else ''})"
    return f"  {icon} {where} [{f.kind}] {f.detail}{carried}"


# Root-relative, every segment non-empty, ending in `/`. Only characters
# that need no escaping in an HTML attribute, so the stub can carry the
# value as given and the leak check can match it as written.
_KIT_URL_FORM = re.compile(r"^/(?:(?:[A-Za-z0-9._~@:!$()*+,;=-]|%[0-9A-Fa-f]{2})+/)*$")


def _check_kit_url(url: str) -> None:
    if not _KIT_URL_FORM.match(url) or any(seg in (".", "..") for seg in url.split("/")):
        raise PackUsageError(
            f"--kit-url {url!r}: not a root-relative path ending in / (for example /k/); "
            "a scheme, a host, a query, a dot segment or an empty segment is refused"
        )


def _shared_kit(kit_dir: str, url: str) -> SharedKit:
    """The export at `kit_dir`, as this package will load it from `url`.

    Refused unless it is one this oku wrote: a core of another release
    would run this release's pages with that release's renderer."""
    root = Path(kit_dir).expanduser()
    if not root.is_dir():
        raise PackUsageError(
            f"--kit {kit_dir}: not a directory; write one with `oku kit export --out {kit_dir}`"
        )
    layers: dict[str, str] = {}
    for d in sorted(root.iterdir()):
        m = _LAYER_DIR.match(d.name)
        if not m or not d.is_dir() or m.group(1) in layers:
            raise PackUsageError(
                f"--kit {kit_dir}: holds {d.name}, which no kit export writes beside the layers"
            )
        layers[m.group(1)] = d.name
    if "core" not in layers:
        raise PackUsageError(
            f"--kit {kit_dir}: no core layer; write one with `oku kit export --out {kit_dir}`"
        )
    core = root / layers["core"]
    for name in ("chrome.js", "renderer.js", "chrome-boot.js"):
        f = core / name
        if not f.is_file() or f.read_text(encoding="utf-8") != cli.kit_file_text(name):
            raise PackUsageError(
                f"--kit {kit_dir}: its {name} is not this oku's (kit {cli._kit_build_stamp()}); export it again"
            )
    files = frozenset(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
    return SharedKit(url, layers, files)


def run(
    pages: list[str],
    out: str,
    kit_url: str | None = None,
    kit_dir: str | None = None,
    sidecar_files: bool = False,
) -> int:
    kit: SharedKit | None = None
    try:
        entries, out_dir = _validate(pages, out)
        if (kit_url is None) != (kit_dir is None):
            raise PackUsageError(
                "--kit and --kit-url go together: the exported kit, and the address it is served under"
            )
        if kit_url is not None:
            _check_kit_url(kit_url)
            kit = _shared_kit(kit_dir, kit_url)
    except PackUsageError as e:
        print(f"✗ {e}", file=sys.stderr)
        return EXIT_USAGE
    plan = plan_pack(entries)
    if not plan.pages:
        print(f"✗ {pages[0]}: not readable as a page", file=sys.stderr)
        return EXIT_USAGE
    # The vendor copy matters only to a package that carries it; with a
    # shared kit, `oku kit export` is the command that answered for it.
    findings = ([] if kit is not None else _vendor_findings(plan)) + _check_findings(plan)
    holder, staging = _staging(out_dir, "pack")
    try:
        origins, written = _write_tree(plan, staging, kit, sidecar_files)
        findings += written + leak_check(staging, plan, origins, kit)
        errors = [f for f in findings if f.severity == "error"]
        for f in errors + [f for f in findings if f.severity != "error"]:
            print(_format(f))
        if errors:
            print(
                f"✗ Not packed: {len(errors)} finding(s). Nothing was written to {out}; fix the sources.",
                file=sys.stderr,
            )
            return EXIT_FINDINGS
        count = sum(1 for p in staging.rglob("*") if p.is_file())
        _place(staging, out_dir)
    except OSError as e:
        print(f"✗ Pack failed: {e}. Nothing was written to {out}.", file=sys.stderr)
        return EXIT_FINDINGS
    finally:
        shutil.rmtree(holder, ignore_errors=True)
    print(f"✓ Packed {len(plan.pages)} page(s), {count} file(s) into {out}")
    print(f"  entry: {plan.pages[0].rel.as_posix()}")
    if kit is not None:
        print(
            f"  kit:   {kit.url} + {', '.join(sorted(kit.layers.values()))} (not carried; serve the export there)"
        )
    return 0


def cmd_pack(args: argparse.Namespace) -> int:
    return run(args.pages, args.out, args.kit_url, args.kit, getattr(args, "sidecar_files", False))


# ------------------------------------------------------------------ #
# `oku kit export` — one copy of the kit for every package a host serves.
# ------------------------------------------------------------------ #

# What chrome.js loads from the kit besides the four files a stub names:
# `i18n/<lang>.json`, `glossary/<domain>.json`, `extrefs/<domain>.json`,
# and the vendor copy. `schema/` is left out: nothing a page runs fetches
# a schema or examples.json — the renderer carries the schema's
# `required` lists as a literal — and they exist for `oku check` and
# `oku spec`. The browser test asserts no page asks for one.
_EXPORT_DIRS = ("glossary", "extrefs", "i18n")

# The export is layers, each a directory named for its content,
# `<name>-<16 hex>`: the core (oku's own files: the four a stub names,
# i18n, the registries) and one per vendored dependency (fonts, katex,
# mermaid, prism). A host that keeps each address for good — pano's /k/ — then
# takes an oku release that changed only oku's code as one new core
# layer, and readers download only that: mermaid's 3.3 MB, the fonts and
# the grammars keep their addresses and stay in every browser's cache.
_LAYER_DIR = re.compile(r"^([a-z0-9]{1,32})-([0-9a-f]{16})$")


def layer_id(files: dict[str, bytes]) -> str:
    """The 16 hex digits of a layer's name: the SHA-256 of its sorted
    "path<TAB>sha256" lines, paths inside the layer. pano computes the same
    (kitIdOf in its src/lib/server/publish.ts) and refuses a layer whose
    name is not its content's."""
    lines = sorted(f"{p}\t{hashlib.sha256(d).hexdigest()}\n" for p, d in files.items())
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()[:16]


def _layer_of(rel: str) -> tuple[str, str]:
    """(layer, path inside it) for a path of `_export_sources()`. A vendor
    file keeps its path under vendor/, so the kit's loaders find it at
    the layer's base exactly as they do under `vendor/`."""
    if not rel.startswith("vendor/"):
        return "core", rel
    inner = rel.removeprefix("vendor/")
    return inner.split("/", 1)[0].split(".", 1)[0], inner


def export_layers() -> dict[str, dict[str, bytes]]:
    """Every layer the export writes, by directory name, with its files."""
    parts: dict[str, dict[str, bytes]] = {}
    for rel, src in _export_sources().items():
        name, inner = _layer_of(rel)
        parts.setdefault(name, {})[inner] = src.encode("utf-8") if isinstance(src, str) else src.read_bytes()
    named = {name: f"{name}-{layer_id(files)}" for name, files in parts.items() if name != "core"}
    # chrome.css names its fonts beside itself, `vendor/fonts/…`; exported,
    # they are a sibling layer, so the stylesheet names that, and the
    # core's name follows the fonts': new fonts are a new core.
    core = parts["core"]
    if "fonts" in named:
        css = core["chrome.css"].decode("utf-8")
        core["chrome.css"] = cli._FONT_URL_RE.sub(f'url("../{named["fonts"]}/fonts/', css).encode("utf-8")
    named["core"] = f"core-{layer_id(core)}"
    return {named[name]: dict(sorted(files.items())) for name, files in sorted(parts.items())}


def _grammar_dir() -> Path:
    """Every grammar of the pinned Prism release, cached once per machine.

    Not the vendor directory. That one holds the grammars this machine's
    builds happened to need, so it grows, and an export copied from it
    changed bytes — and the host's kit id, so every reader re-fetched the
    whole kit — whenever any project used a language for the first time.
    An export made before the pack that fetched a grammar also lacked
    it, and that block drew as plain text. Not inside it either: every
    build copies the whole vendor directory into its tree.
    """
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "oku" / f"prism-{cli._PRISM_VERSION}" / "components"


def _all_grammars() -> list[str]:
    """The component files Prism's catalog has; the grammars compiled into
    prism.min.js have none."""
    cat = cli.prism_catalog()
    return sorted(cat["ids"] - cat["bundled"])


def _export_sources() -> dict[str, Path | str]:
    """Every file the export writes, by its path in the export, mapped to
    the file it is copied from (or, for carried.js, its text). A function
    of the installed oku alone, so two runs write the same bytes."""
    kit, vendor = cli.KIT_DIR, cli.vendor_dir()
    out: dict[str, Path | str] = {name: cli.kit_file_text(name) for name in cli.KIT_FILES}
    for d in _EXPORT_DIRS:
        out.update({f"{d}/{f.name}": f for f in (kit / d).glob("*.json")})
    for rel, _url in cli._vendor_files():
        if not rel.startswith("prism/components/"):
            out[f"vendor/{rel}"] = vendor / rel
    grammars = _all_grammars()
    out.update(
        {f"vendor/prism/components/prism-{g}.min.js": _grammar_dir() / f"prism-{g}.min.js" for g in grammars}
    )
    out["vendor/prism/carried.js"] = cli.prism_carried_js(grammars)
    return dict(sorted(out.items()))


def _fetch_grammar(ident: str) -> bool:
    import http.client
    import urllib.error
    import urllib.request

    dest = _grammar_dir() / f"prism-{ident}.min.js"
    try:
        with urllib.request.urlopen(f"{cli._PRISM_CDN}components/prism-{ident}.min.js", timeout=30) as r:  # noqa: S310 - pinned https CDN
            data = r.read()
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        return False
    if not data:
        return False
    # Through a temporary name: a file cut short by an interrupted run
    # would otherwise count as present, and every later export carry it.
    part = dest.with_name(f".{dest.name}.{os.getpid()}.part")
    part.write_bytes(data)
    os.replace(part, dest)
    return True


def _fetch_grammars() -> list[str]:
    """Fill the grammar cache; return the grammars that could not be fetched."""
    from concurrent.futures import ThreadPoolExecutor

    need = [g for g in _all_grammars() if not (_grammar_dir() / f"prism-{g}.min.js").is_file()]
    if not need:
        return []
    _grammar_dir().mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=16) as pool:
        fetched = list(pool.map(_fetch_grammar, need))
    # One more pass, one at a time, for what failed. Measured on the first
    # fill of an empty cache: 15 of 285 failed in the opening wave of
    # parallel connections and every one fetched on the next run.
    return [g for g, ok in zip(need, fetched, strict=True) if not ok and not _fetch_grammar(g)]


def _validate_export_out(out: str) -> Path:
    out_dir = Path(out).expanduser().absolute()
    if out_dir.exists() and not out_dir.is_dir():
        raise PackUsageError(f"{out}: exists and is not a directory")
    if out_dir.is_dir():
        foreign = sorted(p.name for p in out_dir.iterdir() if not (_LAYER_DIR.match(p.name) and p.is_dir()))
        if foreign:
            raise PackUsageError(
                f"{out}: holds {foreign[0]}, which no kit export writes; "
                "refusing to replace a directory oku did not export"
            )
    if not out_dir.parent.is_dir():
        raise PackUsageError(f"{out}: its parent directory does not exist")
    return out_dir


def export_kit(out: str) -> int:
    try:
        out_dir = _validate_export_out(out)
    except PackUsageError as e:
        print(f"✗ {e}", file=sys.stderr)
        return EXIT_USAGE
    if not cli.vendor_is_complete():
        cli.fetch_vendor(quiet=True)
    if not cli.vendor_is_complete():
        note = cli._vendor_incomplete_note() or "incomplete"
        print(f"✗ Not exported: the kit's vendor copy is {note}; run `oku vendor`.", file=sys.stderr)
        return EXIT_FINDINGS
    failed = _fetch_grammars()
    if failed:
        print(
            f"✗ Not exported: {len(failed)} Prism grammar(s) could not be fetched into {_grammar_dir()}"
            f" ({', '.join(failed[:5])}{', …' if len(failed) > 5 else ''}). Nothing was written to {out}.",
            file=sys.stderr,
        )
        return EXIT_FINDINGS
    layers = export_layers()
    holder, staging = _staging(out_dir, "kit")
    try:
        for layer, files in layers.items():
            for rel, data in files.items():
                _write(staging, f"{layer}/{rel}", data)
        _place(staging, out_dir)
    except OSError as e:
        print(f"✗ Export failed: {e}. Nothing was written to {out}.", file=sys.stderr)
        return EXIT_FINDINGS
    finally:
        shutil.rmtree(holder, ignore_errors=True)
    count = sum(len(files) for files in layers.values())
    total = sum(len(d) for files in layers.values() for d in files.values())
    print(
        f"✓ Exported kit {cli._kit_build_stamp()}: {len(layers)} layers, {count} file(s), "
        f"{total / 1_000_000:.1f} MB into {out}"
    )
    for layer, files in layers.items():
        print(f"  {layer}  {len(files)} file(s), {sum(map(len, files.values())) / 1_000_000:.1f} MB")
    return 0


def cmd_kit_export(args: argparse.Namespace) -> int:
    return export_kit(args.out)
