"""Tests for the heavier build helpers: build_site, build_standalone,
build_kit_bundle, and the kit-assets resolver.

These touch real kit files (chrome.css etc.) under the repo's KIT_ROOT,
so the tests assert on the wiring (right files copied, JSON inlined,
pagefind body injected) rather than the content of the kit itself.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from oku import cli


# Sample HTML stub matching src/oku/templates/starter.html in shape.
SAMPLE_STUB = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{title}</title>
<link rel="stylesheet" href="_oku/chrome.css">
<script src="_oku/chrome-boot.js"></script>
<script src="_oku/chrome.js" defer></script>
<script src="_oku/renderer.js" defer></script>
</head>
<body>
<page-chrome></page-chrome>
<div class="layout"><main id="main-content"></main></div>
</body>
</html>
"""


_SCRIPT_OPEN_RE = re.compile(r"<script\b[^>]*>", re.I)
_SCRIPT_CLOSE_RE = re.compile(r"</script", re.IGNORECASE)


def _script_bodies(html: str) -> list[str]:
    """Split html into script bodies the way an HTML parser would.

    A parser ends a script element at the first `</script` in the raw text,
    regardless of JS syntax — which is exactly the failure mode this file
    guards against. Mirroring that rule here (rather than counting tags)
    keeps the assertions honest.

    The close tag is found with a case-insensitive search rather than on
    `html.lower()`: `str.lower()` is not length-preserving — a Turkish
    `İ` lowercases to `i` plus a combining dot — so every index after the
    first one is off by one, and the body comes back with a stray `<` on
    the end. It arrived the day chrome.js gained an `İ` in a comment, and
    it presented as the page JSON failing to parse.
    """
    bodies: list[str] = []
    pos = 0
    while (m := _SCRIPT_OPEN_RE.search(html, pos)) is not None:
        close = _SCRIPT_CLOSE_RE.search(html, m.end())
        end = close.start() if close else -1
        if end == -1:
            bodies.append(html[m.end() :])
            break
        bodies.append(html[m.end() : end])
        pos = end + len("</script")
    return bodies


def _scaffold_project(root: Path, *, with_kit_json: bool = True) -> list[tuple[Path, str, dict | None]]:
    """Lay out a minimal site under root: two HTML + sibling JSON pages,
    optional kit.json. Returns the iter_page_stubs-shaped tuple list
    (path, html_text, page_data | None) that build_site / build_standalone
    consume.
    """
    docs = root
    pages: list[tuple[Path, str, dict | None]] = []
    for stem, title in (("index", "Index"), ("about", "About")):
        html_path = docs / f"{stem}.html"
        html_text = SAMPLE_STUB.format(title=title)
        html_path.write_text(html_text, encoding="utf-8")
        (docs / f"{stem}.json").write_text(
            json.dumps(
                {
                    "kind": "page",
                    "title": title,
                    "blocks": [
                        {
                            "kind": "section",
                            "id": "x",
                            "title": "X",
                            "blocks": [{"kind": "paragraph", "content": f"Body of {title}"}],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        pages.append((html_path, html_text, None))
    if with_kit_json:
        (docs / "kit.json").write_text(json.dumps({"name": "Test kit", "domains": []}), encoding="utf-8")
    return pages


# ---------- build_site ----------


class TestBuildSite:
    def test_copies_kit_chrome_files(self, tmp_path: Path) -> None:
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_root.mkdir()
        pages = _scaffold_project(src_root)
        cli.build_site(pages, out_dir, src_root)
        for f in cli.KIT_FILES:
            assert (out_dir / "_oku" / f).exists(), f"missing kit asset: {f}"

    def test_copies_kit_registry_dirs_when_present(self, tmp_path: Path) -> None:
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_root.mkdir()
        pages = _scaffold_project(src_root)
        cli.build_site(pages, out_dir, src_root)
        # Runtime JS/CSS and shared registries (schema/glossary/extrefs)
        # both live under _oku/. schema/ is always shipped.
        assert (out_dir / "_oku" / "schema").is_dir()

    def test_copies_kit_json_when_present(self, tmp_path: Path) -> None:
        # build_site copies the user-authored kit.json. site-manifest /
        # llms.txt are NO LONGER copied from source — cmd_build writes
        # them directly into each dist tree to keep source clean.
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_root.mkdir()
        pages = _scaffold_project(src_root)
        cli.build_site(pages, out_dir, src_root)
        assert (out_dir / "kit.json").exists()
        # Manifest / llms NOT here — written by cmd_build into the dist
        # tree's docs_dir, not by build_site from source files.
        assert not (out_dir / "site-manifest.json").exists()
        assert not (out_dir / "site-manifest.js").exists()
        assert not (out_dir / "llms.txt").exists()

    def test_copies_kit_json_from_docs_subdir(self, tmp_path: Path) -> None:
        """Canonical kit.json home is docs/kit.json (per the schema's
        own description). build_site must find it via find_kit_json
        and copy it to the dist root, sibling of _oku/. Earlier
        regression: build looked only at root/kit.json, so authoring
        at docs/ silently shipped no kit.json — runtime then 404'd on
        /docs/kit.json (dev server) or /kit.json (dist site)."""
        src_root = tmp_path / "src"
        docs = src_root / "docs"
        docs.mkdir(parents=True)
        # Pages laid out under docs/.
        pages: list[tuple[Path, str, dict | None]] = []
        for stem, title in (("index", "Index"), ("about", "About")):
            html_path = docs / f"{stem}.html"
            html_text = SAMPLE_STUB.format(title=title)
            html_path.write_text(html_text, encoding="utf-8")
            (docs / f"{stem}.json").write_text(
                json.dumps({"kind": "page", "title": title, "blocks": []}), encoding="utf-8"
            )
            pages.append((html_path, html_text, None))
        # Authored kit.json under docs/, NOT at src_root.
        (docs / "kit.json").write_text(json.dumps({"name": "from-docs", "domains": []}), encoding="utf-8")
        out_dir = tmp_path / "out"
        cli.build_site(pages, out_dir, src_root)
        # The copied kit.json lands at the dist root (sibling of _oku/),
        # regardless of whether it was authored at docs/ or root/.
        assert (out_dir / "kit.json").exists()
        contents = json.loads((out_dir / "kit.json").read_text(encoding="utf-8"))
        assert contents["name"] == "from-docs"

    def test_copies_html_and_json_pages(self, tmp_path: Path) -> None:
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_root.mkdir()
        pages = _scaffold_project(src_root, with_kit_json=False)
        cli.build_site(pages, out_dir, src_root)
        assert (out_dir / "index.html").exists()
        assert (out_dir / "index.json").exists()
        assert (out_dir / "about.html").exists()
        assert (out_dir / "about.json").exists()

    def test_injects_pagefind_body_into_each_html(self, tmp_path: Path) -> None:
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_root.mkdir()
        pages = _scaffold_project(src_root, with_kit_json=False)
        cli.build_site(pages, out_dir, src_root)
        body = (out_dir / "index.html").read_text(encoding="utf-8")
        # The pagefind block uses data-pagefind-body and carries the page title
        # plus extracted text.
        assert "data-pagefind-body" in body
        assert "Body of Index" in body
        assert 'data-pagefind-meta="title"' in body
        # The original kit references remain untouched (no inlining at this
        # step — that's build_standalone's job).
        assert "_oku/chrome.css" in body

    def test_preserves_nested_directory_structure(self, tmp_path: Path) -> None:
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        (src_root / "guides").mkdir(parents=True)
        html_text = SAMPLE_STUB.format(title="Intro")
        (src_root / "guides" / "intro.html").write_text(html_text, encoding="utf-8")
        (src_root / "guides" / "intro.json").write_text(
            json.dumps({"kind": "page", "title": "Intro", "blocks": []}), encoding="utf-8"
        )
        cli.build_site([(src_root / "guides" / "intro.html", html_text, None)], out_dir, src_root)
        assert (out_dir / "guides" / "intro.html").exists()
        assert (out_dir / "guides" / "intro.json").exists()


# ---------- build_kit_bundle ----------


class TestBuildKitBundle:
    def test_returns_none_without_kit_json(self, tmp_path: Path) -> None:
        assert cli.build_kit_bundle(tmp_path) is None

    def test_returns_json_blob_with_kit_block(self, tmp_path: Path) -> None:
        (tmp_path / "kit.json").write_text(json.dumps({"name": "X", "domains": []}), encoding="utf-8")
        blob = cli.build_kit_bundle(tmp_path)
        assert isinstance(blob, str)
        parsed = json.loads(blob)
        assert parsed["kit"]["name"] == "X"
        assert "glossary" in parsed
        assert "extrefs" in parsed

    def test_skips_unknown_domains_gracefully(self, tmp_path: Path) -> None:
        # Reference a domain that doesn't exist in the kit — bundle skips
        # silently rather than raising.
        (tmp_path / "kit.json").write_text(
            json.dumps({"name": "X", "domains": ["nonexistent-domain"]}),
            encoding="utf-8",
        )
        blob = cli.build_kit_bundle(tmp_path)
        parsed = json.loads(blob)
        assert parsed["glossary"] == {}
        assert parsed["extrefs"] == {}

    def test_includes_real_domain_entries(self, tmp_path: Path) -> None:
        # web/ is one of the kit's bundled glossary domains; assert its
        # entries surface when declared.
        (tmp_path / "kit.json").write_text(json.dumps({"name": "X", "domains": ["web"]}), encoding="utf-8")
        blob = cli.build_kit_bundle(tmp_path)
        parsed = json.loads(blob)
        assert "web" in parsed["glossary"]
        assert parsed["glossary"]["web"]  # non-empty


# ---------- build_standalone ----------


class TestBuildStandalone:
    def test_inlines_css_and_scripts(self, tmp_path: Path) -> None:
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_root.mkdir()
        pages = _scaffold_project(src_root)
        cli.build_standalone(pages, out_dir, src_root)
        body = (out_dir / "index.html").read_text(encoding="utf-8")
        # External kit references gone — replaced with inline <style>/<script>.
        assert 'href="_oku/chrome.css"' not in body
        assert 'src="_oku/chrome.js"' not in body
        assert "<style>" in body
        # Each kit script tag becomes <script>...</script> (count covers boot,
        # main, renderer, plus the inlined JSON tags).
        assert body.count("<script>") >= 3

    def test_inlines_page_json(self, tmp_path: Path) -> None:
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_root.mkdir()
        pages = _scaffold_project(src_root)
        cli.build_standalone(pages, out_dir, src_root)
        body = (out_dir / "index.html").read_text(encoding="utf-8")
        # autoBoot looks for this id; missing → standalone is dead on arrival.
        assert 'id="__oku_page__"' in body
        assert "Body of Index" in body

    def test_inlined_kit_scripts_are_not_split_by_the_page_data(self, tmp_path: Path) -> None:
        """The page-data tag must not land inside an inlined kit script.

        chrome.js documents the layout skeleton with a comment containing the
        literal text "<body></body>". Injecting the page data after the kit
        was inlined matched that comment first, so the JSON landed mid-script
        and its </script> terminated chrome.js early — the remaining ~11k
        lines rendered as visible page text.
        """
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_root.mkdir()
        pages = _scaffold_project(src_root)
        cli.build_standalone(pages, out_dir, src_root)
        body = (out_dir / "index.html").read_text(encoding="utf-8")

        bodies = _script_bodies(body)
        # Exactly one script body is the page data, and it parses as JSON —
        # a truncated one would not.
        page_blobs = [b for b in bodies if '"k"' in b or '"kind"' in b]
        assert len(page_blobs) == 1
        json.loads(page_blobs[0])

        # chrome.js arrives whole: the body that opens it also carries its
        # tail. A split leaves the tail outside every script body.
        # Markers from the file as the build ships it: minified, so without
        # the comments the source opens with.
        chrome_src = cli.kit_file_text("chrome.js").strip()
        head_marker = chrome_src[:80]
        tail_marker = chrome_src[-80:]
        hosting = [b for b in bodies if head_marker in b]
        assert len(hosting) == 1, "chrome.js should occupy exactly one script element"
        assert tail_marker in hosting[0], "chrome.js was cut off mid-script"

    def test_escapes_closing_script_tag_in_json(self, tmp_path: Path) -> None:
        # JSON content that literally contains "</script" would close the
        # inline tag early; the build must escape it.
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_root.mkdir()
        tricky_html = SAMPLE_STUB.format(title="T")
        (src_root / "tricky.html").write_text(tricky_html, encoding="utf-8")
        (src_root / "tricky.json").write_text(
            json.dumps(
                {
                    "kind": "page",
                    "title": "T",
                    "blocks": [
                        {
                            "kind": "section",
                            "id": "x",
                            "title": "X",
                            "blocks": [
                                {"kind": "code", "language": "html", "source": "<script>alert(1)</script>"}
                            ],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        cli.build_standalone([(src_root / "tricky.html", tricky_html, None)], out_dir, src_root)
        body = (out_dir / "tricky.html").read_text(encoding="utf-8")
        # The inlined JSON block should NOT contain a raw </script that
        # would terminate the surrounding inline script tag.
        json_block_start = body.index('id="__oku_page__"')
        json_block_end = body.index("</script>", json_block_start)
        json_segment = body[json_block_start:json_block_end]
        assert "</script" not in json_segment

    def test_inlines_kit_bundle_when_kit_json_present(self, tmp_path: Path) -> None:
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_root.mkdir()
        pages = _scaffold_project(src_root, with_kit_json=True)
        cli.build_standalone(pages, out_dir, src_root)
        body = (out_dir / "index.html").read_text(encoding="utf-8")
        # __oku_kit_bundle__ surfaces when kit.json exists and the
        # bundle has at least the kit block.
        assert 'id="__oku_kit_bundle__"' in body

    def test_preserves_nested_directory_structure(self, tmp_path: Path) -> None:
        src_root = tmp_path / "src"
        out_dir = tmp_path / "out"
        (src_root / "guides").mkdir(parents=True)
        intro_html = SAMPLE_STUB.format(title="Intro")
        (src_root / "guides" / "intro.html").write_text(intro_html, encoding="utf-8")
        (src_root / "guides" / "intro.json").write_text(
            json.dumps({"kind": "page", "title": "Intro", "blocks": []}), encoding="utf-8"
        )
        cli.build_standalone([(src_root / "guides" / "intro.html", intro_html, None)], out_dir, src_root)
        assert (out_dir / "guides" / "intro.html").exists()


# ---------- _kit_assets_dir ----------


class TestKitAssetsResolver:
    def test_resolver_walks_up_through_src(self, repo_root: Path) -> None:
        # The cli module lives at src/oku/cli.py; the resolver
        # must walk up to the repo root to find <repo>/kit/ (not stop
        # at src/ or oku/).
        kit_dir = cli._kit_assets_dir()
        assert (kit_dir / "chrome.css").exists()
        assert (kit_dir / "chrome.js").exists()
        assert (kit_dir / "chrome-boot.js").exists()
        assert (kit_dir / "renderer.js").exists()
        assert (kit_dir / "schema" / "page.schema.json").exists()
        assert (kit_dir / "glossary").is_dir()
        assert (kit_dir / "extrefs").is_dir()


# ---------- validate_pages (soft-import jsonschema gate) ----------


jsonschema = pytest.importorskip("jsonschema")


class TestValidatePages:
    def test_clean_pages_return_empty_errors(self, tmp_path: Path) -> None:
        good = tmp_path / "good.json"
        good.write_text(json.dumps({"kind": "page", "title": "Good", "blocks": []}), encoding="utf-8")
        pages = [(good, json.loads(good.read_text(encoding="utf-8")))]
        # When jsonschema is installed, validate_pages walks each page;
        # the empty list means no errors.
        assert cli.validate_pages(pages) == []

    def test_returns_errors_for_invalid_page(self, tmp_path: Path) -> None:
        bad = tmp_path / "bad.json"
        # Missing required "title" on the root page schema.
        bad.write_text(json.dumps({"kind": "page", "blocks": []}), encoding="utf-8")
        pages = [(bad, json.loads(bad.read_text(encoding="utf-8")))]
        errors = cli.validate_pages(pages)
        assert errors  # at least one issue surfaced
        path, msg = errors[0]
        assert path == bad
        assert isinstance(msg, str) and msg


# ---------- authored stubs must keep their page data ----------


class TestAuthoredStubKeepsItsPage:
    """`docs/<page>.md` + a thin `docs/<page>.html` is the documented
    authoring shape. When the stub exists on disk the build must use the
    author's HTML *and* the parsed page — dropping the page left the
    standalone build with nothing to inline, so the artifact fetched
    `<page>.json` at runtime and rendered blank from a file:// origin.
    """

    MD = "---\ntitle: Authored\n---\n\n## Body {#body}\n\nText.\n"

    def _tree(self, tmp_path: Path) -> Path:
        (tmp_path / "page.md").write_text(self.MD, encoding="utf-8")
        (tmp_path / "page.html").write_text(cli._stub_for("Authored"), encoding="utf-8")
        return tmp_path

    def test_iter_page_stubs_attaches_the_page(self, tmp_path: Path) -> None:
        root = self._tree(tmp_path)
        srcs = cli.iter_page_stubs(root)
        entry = [s for s in srcs if s[0].name == "page.html"]
        assert len(entry) == 1, srcs
        path, html, page = entry[0]
        assert page is not None, "authored stub lost its page data"
        assert "_oku/chrome.js" in html, "the author's own stub was replaced"

    def test_standalone_inlines_the_page(self, tmp_path: Path) -> None:
        root = self._tree(tmp_path)
        out = tmp_path / "out"
        cli.build_standalone(cli.iter_page_stubs(root), out, root)
        built = (out / "page.html").read_text(encoding="utf-8")
        assert 'id="__oku_page__"' in built, "standalone build inlined no page data"
        assert '"Body"' in built or "Body" in built

    def test_site_build_indexes_the_page(self, tmp_path: Path) -> None:
        """Same omission kept authored-stub pages out of Pagefind."""
        root = self._tree(tmp_path)
        out = tmp_path / "site"
        cli.build_site(cli.iter_page_stubs(root), out, root)
        built = (out / "page.html").read_text(encoding="utf-8")
        assert "data-pagefind-body" in built, "page missing from the search index"


class TestKitSniffWindow:
    def test_stub_with_a_large_inline_manifest_is_recognised(self, tmp_path: Path) -> None:
        """`oku init` writes the entry stub with an inline manifest. On a
        site of any size that pushes the kit <script> well past the first
        couple of KB; a short sniff window made the build treat the stub
        as foreign HTML and ignore it."""
        manifest = {"pages": [{"path": f"p{i}.html", "title": f"Page {i}"} for i in range(200)]}
        stub = cli._stub_for("Big", inline_manifest=manifest)
        assert stub.index("_oku/chrome-boot.js") > 4096, "fixture is not exercising the window"
        (tmp_path / "big.html").write_text(stub, encoding="utf-8")
        found = [p.name for p in cli.find_html_files(tmp_path)]
        assert "big.html" in found, found


class TestBuiltMarker:
    def test_site_pages_are_stamped_as_build_output(self, tmp_path: Path) -> None:
        """A built stub and a dev-server stub are otherwise identical, so
        a site previewed from a local static server opened an EventSource
        against the dev server's /__reload and logged a 404 per page."""
        (tmp_path / "page.md").write_text("---\ntitle: T\n---\n\n## S {#s}\n\nx.\n", encoding="utf-8")
        out = tmp_path / "site"
        cli.build_site(cli.iter_page_stubs(tmp_path), out, tmp_path)
        built = (out / "page.html").read_text(encoding="utf-8")
        assert "window.__okuBuilt=1" in built
        assert built.index("window.__okuBuilt=1") < built.index("_oku/chrome-boot.js")

    def test_marker_is_not_doubled(self) -> None:
        once = cli._mark_built("<html><head><title>t</title></head><body></body></html>")
        assert once.count("window.__okuBuilt=1") == 1
        assert cli._mark_built(once) == once


class TestPayloadBudget:
    """The kit's own weight, asserted rather than assumed.

    Every reader downloads chrome.js + chrome.css + renderer.js, and a
    standalone page carries all three inline, so this is the one number
    that scales with nothing the author writes. It had no ceiling: the
    repo's stated rule is that a rule which is not a numeric assertion is
    not a rule yet, and page weight was carrying no assertion at all.

    These budgets are not targets. They sit close above today so that
    ordinary work never trips them and a step change does. Raising one is
    a decision — make it deliberately, in a commit that says what was
    bought with the bytes.
    """

    # 1,162 KB today. Raised from 1,150,000 by the copy-region
    # primitive (the three clipboard serialisers, the word diff, and
    # the styling for both), then from 1,190,000 by the theme-tracking
    # pass on Mermaid: five cScale entries and the crit colours read
    # from tokens instead of literals, plus `darkMode`, plus the
    # navigation token and the scroll-behaviour helper. 1.6 KB, most
    # of it the comments that say why. Then from 1,200,000 by the inert
    # markdown viewer (`makeInert`, the notice the viewer draws, and the
    # comment naming the two orderings that are load-bearing) and by
    # binding the three drags on press instead of permanently. 864 bytes
    # over, most of it prose. The gap is headroom for a feature, not for
    # drift — and the kit's comment share is on the board as its own
    # row, which is where a real answer to this number lives.
    #
    # Then from 1,210,000 by `markSpan` / `markSize` and the ten call
    # sites that order a pair before drawing it. 1,343 bytes, of which
    # the two functions are 240 and the rest is the comment naming what
    # produced 904 `<rect> attribute width` errors on one page. Then from
    # 1,213,000 by the five long-token declarations and by one heading
    # slug rule replacing three: 975 bytes, nearly all of it the two
    # comments saying which languages the old rules dropped. Then from
    # 1,215,000 by `__okuLowerWithMap`: 974 bytes, of which the two
    # functions are about 300 and the rest is the comment saying why an
    # index into a lowercased copy is not an index into the text. Then
    # from 1,217,000 by the four accent palettes the schema documented
    # and the renderer did not carry, `resolveCssColour`, and the
    # comment naming what `accent: rose` did to every diagram on a page:
    # 2,446 bytes, of which the four palette rows are about 460.
    # Then from 1,220,000 by the two readout gutters — range-bar and
    # bullet — and the comments naming what a constant `pad.right` did:
    # a row whose high IS the domain maximum had its "120-220" printed
    # across its own band, and a wide bullet value was SHORTENED to
    # `1234567…`, which reads as a different quantity rather than as a
    # truncation. About 1,100 bytes, of which the two okuFitLabelGutter
    # calls are roughly 330.
    # Then from 1,222,000 by the reader's text scale and the presentation
    # menu that holds it: `zoom` on the reading column, the ladder and
    # its persistence, `__okuSetFixedPos` for the three tooltips that
    # live inside the zoomed subtree, and five registered menu rows
    # replacing four corner buttons. About 23,500 bytes across the two
    # files, of which roughly 9,000 is the comment saying why it is
    # `zoom` and not a font-size, and what that costs.
    # Then from 1,250,000 by the review pass over that work: snapping a
    # stored scale that chrome-boot had already written (an off-ladder
    # value passed an equality test against itself and survived), the
    # capture-phase Escape that stops the menu closing the drawer under
    # it, one route to the panel's state through the events the setters
    # fire, and the knob fill that follows its button. About 2,100
    # bytes, nearly all of it the comments naming what each replaced.
    # Then from 1,256,000 by the theme control's third stop, the display
    # glyph beside it, and the network node's keyboard: one shared mover
    # for the drag and the nudge, clamped to the viewBox, plus the
    # comments naming what each replaced and why the `preventDefault`
    # makes no claim about itself. About 2,500 bytes.
    # Then from 1,260,000 by the line splitter's recursion: an element
    # straddling a newline is rebuilt per line rather than flattened to
    # text, so a sub-language inside a fenced block survives to the
    # reader, plus the id strip that keeps Prism's per-block handle off
    # every shard it makes. About 2,900 bytes, most of it the comments
    # naming what `clone.textContent = seg` had been deleting and why
    # nothing had ever seen that id before the flattening stopped.
    # Then from 1,264,000 by the lightbox's keyboard: focus lands on the
    # pan/zoom stage that owns the keys instead of on the holder around
    # it, the stage carries a name saying what those keys are, and the
    # overlay's Tab wraps at both ends — it claimed a focus trap in a
    # comment and in `aria-modal` and leaked to the page behind at 39
    # presses. About 2,300 bytes, of which the trap is roughly 700 and
    # the rest is the comments naming what each was measured doing.
    # Then from 1,267,000 by the tooltip's single-owner rule: one element
    # per chart with three writers — the Cartesian dot path, the per-mark
    # anchors and the vertical cursor — and only the one that showed it
    # may hide it. About 1,500 bytes, of which the rule is four lines and
    # the rest is the comment naming what the cursor's out-of-band branch
    # was deleting: a reading the chart had already built correctly and
    # never showed.
    # Then from 1,269,000 by the two charts that answered the pointer
    # with a line and no numbers: a violin's five-number summary on both
    # orientations (one shared builder, because the two renderers share
    # nothing else and two copies of a chart's reading is how they stop
    # agreeing), and a density cursor that reads out the curve as a share
    # of its own peak and the share of observations at or below.
    # About 3,800 bytes, of which the two readings are roughly 1,400.
    # Then from 1,273,000 by the pin the cursor's tooltip had been
    # offering and not honouring: one flag and one host click handler
    # covering all five call sites, the dot path's focus narrowed to
    # `:focus-visible` so a mouse click stops swapping the reading it is
    # about to pin, and a `pinnable: false` for a mark whose gesture is
    # already a drag. About 4,200 bytes, of which the mechanism is
    # roughly 900 and the rest is the comments naming what each was
    # measured doing.
    # Then from 1,278,000 by the two ways out of a pin the pin itself
    # had broken: one `unpinAny` so the close button releases whichever
    # kind is held, and the cursor pin taking focus so the Escape its own
    # button advertises actually fires. 1,110 bytes, of which the code is
    # about 200 and the rest names what each was measured doing --
    # clicking the × left the chart unable to answer the pointer at all.
    # Then from 1,280,000 by making reader personalization actually run:
    # a `registered` flag replacing a reference to an undeclared `btn`,
    # and one exit from the kit loader so every branch hands off to it
    # rather than only the fetching one. About 2,200 bytes, of which the
    # mechanism is roughly 400 — the rest names three defects that hid
    # each other, and the silent `catch` that kept all three invisible.
    # Then from 1,282,000 by a table header that stays in view: the
    # measured fit that lifts the scroll container, and for a table too
    # wide to lift it, a ghost of the thead that sticks outside the box
    # and scrolls in step with it. About 9,000 bytes, roughly half of it
    # naming why the header stuck to the wrong thing for as long as it
    # did and why the wide case needs a second mechanism at all.
    # Then from 1,292,000 by the loader refusing to ask for a grammar
    # the vendor directory does not carry: the carried-list script, the
    # alias-aware refusal, and the note on what it measured — 16 ```text
    # fences in this repo's own docs, one failed request each. About
    # 2,500 bytes, of which the mechanism is roughly 400.
    # Then from 1,296,000 by a sticky table header that clears the fixed
    # chrome buttons standing over its own columns — measured rather
    # than answered with a breakpoint, because which buttons overlap
    # depends on a column width the reader sets. About 1,900 bytes, of
    # which the mechanism is roughly 500; the rest is the measurement
    # that showed it is most window widths and not a phone case.
    # Then from 1,298,000 by a page declaring the language it is written
    # in: the kit reads <html lang> when no filename or manifest can
    # answer, and the info-tip marker takes its gap from a margin rather
    # than a space an inline-block trims. Under 1,000 bytes of kit.
    # Then from 1,299,500 by two answers to a delivered document that
    # raised an alarm over nothing: the warning indicator no longer
    # badges what it cannot attribute to the document, and the sticky
    # header measures inside its ResizeObserver callback but writes in
    # the next frame, and only what changed. About 3,700 bytes, of which
    # the mechanism is roughly 900; the rest is the reasoning, because
    # both rules are about what NOT to do and a deleted line leaves
    # nothing for the next reader to find.
    # Then from 1,304,000 by the text-fit work a reader asked for:
    # labels that are cut or drawn over each other, measured across
    # every figure with labels as long as author text really is. Nine
    # renderers changed, plus okuFitAxisTicks, the clip-aware and
    # row-bounded post-paint fit, and the point-label side and band
    # clamp. About 25,000 bytes, and most of it is the reasoning — each
    # rule is a measurement someone would otherwise have to take again.
    # Then from 1,336,000 by a reader's screenshot of a table whose
    # cells would not wrap: the phrase/token rule for cell code and the
    # two flex items in the config popover that refused to shrink.
    # Under 3,000 bytes, most of it the measurement that says why a
    # blanket `white-space: normal` is the wrong fix.
    # Then from 1,340,000 by the Cells row a reader asked for, and the
    # three defects in the same panel found while building it: the
    # panel English on every Turkish page, a column named `View`
    # translated in the group-by list, and the View row highlighting
    # a view that was no longer on screen. About 9,000 bytes with three
    # icons, of which the reasoning is most.
    # Then from 1,350,000 by the file viewer a reader asked for in four
    # parts: every kind of file in one frame that fills the window, the
    # full path derived from where the page was opened, a new tab, and a
    # trail of files opened from files. About 20,000 bytes, roughly half
    # of it the reasoning for why nesting lives in the viewer and why the
    # artifact never carries a machine path.
    # Then from 1,375,000 by the sidebar a reader asked for: the two
    # lists scrolling on their own with the contents claiming height
    # first, the file's name under every title, and one filter over both
    # with Turkish-aware folding and compact fuzzy matching. About
    # 17,000 bytes, the matcher and its reasoning the larger part.
    # Then from 1,395,000 by the reading look: the reading face's four
    # @font-face rules and the rules scoping it, the hyphenation probe
    # that gates justified prose, the nested lightbox, and the link rules
    # (balanced brackets, bare URLs). About 3,000 bytes.
    # Then from 1,400,000 by the rail becoming a capsule between the
    # corner buttons — the section name, the percentage, the measured
    # placement and the phone's compact form. About 5,000 bytes, most of
    # it the reasoning in the stylesheet.
    # Then from 1,410,000 by the viewer's editor links: three URL formats
    # with the source each was read from, the chooser, its keyboard and
    # its measured placement, and the phone's icon-only actions. About
    # 10,500 bytes.
    # Then from 1,420,000 by a phone capsule that opens the contents and by
    # file references that name a line (the suffix rule, the card's row
    # window, marking and revealing the line, the editor link's line).
    # 6,052 bytes measured against 97d6549, 1,440 of them the capsule.
    # Then from 1,430,000 by the bug-hunt fixes: the viewer's allow-list,
    # the parsed-then-confined stylesheet, the safe-URL probe, the page
    # collator and number reader, one shared bar Escape listener, the log
    # domain and the NaN guards, and the comments saying what each
    # closed. 5,363 bytes measured against c0f801c, net of the 300-byte
    # lowercase map the fold made redundant.
    # Then from 1,440,000 by the hover card colouring its code and the
    # viewer's contents list and width stops: 1,445,177 measured with
    # both in, most of it the reasoning.
    # Then from 1,446,000 by axis labels judged against their own step
    # (fmtTicks, evenTicks, every renderer handing its ticks over whole,
    # y gutters sized from their labels, end ticks anchored inward) and
    # payload links going through linkHref: 1,451,945.
    # Then by readings that say the value (fmtReading for the tooltip,
    # <title> and aria-label; fmtAt for a value read off the pointer):
    # 1,453,976.
    # Then by OkuRenderer.update — an edit re-renders only the blocks it
    # touched and keeps the reader's place — and render() building
    # detached so a block's markup can be read before it is enhanced:
    # 1,459,990.
    # Then by window.__okuHost — a page inside an editor opens files in the
    # editor — and an oku preview page finding its full path from the
    # inlined manifest's root_abs: 1,462,594.
    # Then by source lines — the page follows the editor beside it
    # (scrollToLine / lineAt) and a double-click reveals the line: 1,468,084.
    # Then by a `.md#heading` link handing the host its anchor: 1,468,501.
    # Then by the table wiring reading every cell before writing any:
    # 1,469,274.
    # Then by the page handing the host the reader's scrolls (`pageTop`):
    # 1,471,131.
    # Then by the front door drawn in the tree's language, the site tree's
    # label leading back to it, and the string table loaded per language:
    # 1,476,087.
    # Then by rail marks growing to 24px targets (WCAG 2.5.8), with the
    # pointer meaning the nearest mark rather than the box on top:
    # 1,478,477.
    # Then by a chip whose file travelled beside the page (`oku pack`)
    # opening that file in a tab, and the card saying so: 1,479,361.
    # Then by a table's header sticking in a copy region and in the viewer
    # (overflow: clip, and the viewer's padding as a property): 1,481,254.
    # Then by client measurements written in the frame they land in
    # (__okuZoomOf, __okuFixedContainer, __okuVisibleBox, one tooltip
    # clamp instead of two, only the latest placement clamped): 1,485,712.
    # Then by what is drawn inside an overlay being drawn on top of it at
    # its own size (a hover card takes its trigger's layer, a reading in
    # the pan/zoom stage undoes the stage's scale): 1,487,520.
    # Then by a compare preview laid out as its source and fitted both
    # ways (the legend fix before it came in under, at 1,487,666):
    # 1,488,887.
    # Then by a code block's language label living on its host, and the
    # single-language dimming sweeping when a label is stamped: 1,490,589.
    # Then by a viewed file's images looked up by its place
    # (`__okuFileStore.asset`, the `asset` option, and a srcset read the
    # way the HTML parser reads it, which a data: URI's comma needs):
    # 1,494,382.
    # Then by a viewed file's `.md` links resolved from its place (a page
    # of the tree by its manifest `source`, a file by the bytes carried
    # for it, a served URL only inside the served tree): 1,498,780.
    # Then by a diagram waiting for its document to have a layout
    # (`__okuLaidOut`, on both hand-offs to Mermaid): 1,499,699.
    # Then by a move to a page in another language loading it (`m.lang` against <html lang>): 1,502,001.
    # Then by a sort button inside each column header, the arrow inside it: 1,504,646.
    # Then by the modal drawer as a dialog (inert page behind, focus in and back): 1,507,841.
    # Then by the presentation menu closing when focus leaves it: 1,509,962.
    # Then by search landing on what it found (a page's matching sections
    # as deep links, results ten at a time behind "Show more", the modal's
    # words looked up on open, Escape captured, a chosen result closing
    # the overlays under it): 1,508,995. Then by Up and Down through the
    # results, a same-page site hit taking the in-page path, and the
    # browser's own clear cross hidden: 1,511,491. With the language, header, drawer and menu fixes landed beside it: 1,520,888.
    # Then by `__okuTrimGanttToday`, which keeps a plan that is not now
    # from drawing 2px tall in its column: 1,503,178.
    # Then by `mermaidPalette()`: every per-type palette variable Mermaid
    # reads (sections, pie, git, journey, quadrant, xychart, radar,
    # gantt, packet, edge labels) set from the two ramps, where section
    # labels measured 1.1-2.1:1 and pie slices 1.04-1.18:1 on the page:
    # 1,509,911. With W1 and W5 landed beside it: 1,531,111.
    # Then by the editorial redesign (W2): a radius, type, shadow and
    # motion scale in :root, headings in the interface face, prose links,
    # a code block as one surface, the quiet rail, the opaque band behind
    # the corner row and the pinned-header mask: 1,547,165, about 16 KB,
    # most of it chrome.css comments stating why each rule changed.
    # Then by a closed drawer made inert: 1,532,406.
    # Then by 44px touch targets in the table toolbar and the contents: 1,534,072.
    # Then by the resume-reading offer (one chrome.js module and its CSS,
    # about 8 KB, half of it the comments saying why): 1,558,360.
    # Then by math (the KaTeX loader and <oku-math>; KaTeX itself is
    # vendored, not in the kit), figure numbers with `[](#id)`, and change
    # marks with their menu row: 1,578,715, about 20 KB.
    # Then by a chip's file fetched from beside the site when it is
    # opened (`hydrateCarried`, `__okuFileStore.load`, the waiting line in
    # the viewer and on the card): 1,552,048.
    # Then by one shared scroll pass for every stuck table header
    # (`__okuStuckHeads`, reads then writes): 1,554,036.
    # Then by the rail moving the marks it has when only the page's
    # height changed (`railLandmarks`, `rail._okuLast`): 1,556,360.
    # Then by figures drawn as they near the screen, behind an opt-in
    # (`__okuFigures`): 1,559,343.
    # With the resume offer, math, numbering and change marks landed beside
    # the performance wave: 1,591,503.
    # Then by `__okuWork` / `__okuBusy()`, the count of draws a page has
    # left in flight (mermaid, Prism, KaTeX): 1,593,811.
    # Then by one reading rule for the contents and the rail, the end of
    # the page included (`__okuReadingIndex`): 1,595,924.
    # Then by one number style per axis (fmtTicks) and C4's fills and
    # relationship words taken from the kit's ramps: 1,595,739.
    # Then by `__okuGeoInk`, each choropleth cell's words in the ink its
    # fill can carry, again on a theme flip: 1,598,783.
    # Then by point labels that keep a leader to their dot, stay off
    # other dots and are never under 8 screen px: 1,602,401.
    # With the end-of-page reading rule landed beside the W3 follow-up: 1,604,514.
    # Then by chart readings in the page's language (`readingWord`,
    # `okuReadingBody`, `okuReadingTitle`; `kit:` rows beside the
    # author's `k:`): 1,607,788.
    # Then by the front door asked its language before it is drawn in
    # place (`__okuCrossesLanguage`, `frontDoorLanguage`): 1,609,171.
    # Then by numbered equations (```math {#id}, "(N)", `.okt-equation`): 1,606,870.
    # Then by collected references (`[@id]`, the `references` block, the
    # citation card wiring): 1,617,247.
    # Then by "since you last read" (`unitDigest`, `__okuSinceRead`, the
    # shared margin rule): 1,625,756.
    # Then by a viewed file's `src` rows (`viewedData`, `__okuFileStore.data`,
    # the card that says why a file was not carried): 1,630,015.
    # Then by the browser pass over them (a reference line's number as an
    # element, the equation's symmetric tracks): 1,631,098.
    # With those four landed beside the readings in the page's language: 1,635,323.
    # Then by a label too short to read hidden rather than drawn as a stub
    # (`OKU_MIN_LABEL_CHARS`, `__okuFitHide`, row thinning): 1,640,502.
    # Then by hexbin and horizon marks kept inside the plot: 1,641,700.
    # Then by dense labels kept apart (slope spread, polar-area chord cap,
    # pareto diagonal thinning, connected-scatter stagger): 1,647,353.
    # Then by M and B beside k in fmtNum and fmtTicks: 1,648,047.
    # Then by the y gutter keeping the rotated title's column: 1,648,510.
    # Then by scatter-matrix names wrapped to their diagonal cell: 1,649,543.
    # Then by one hover highlight for every chart type (`_wireMarkHighlight`,
    # `OKU_HL_MARKS`, the `.okc-hl-on` fade): 1,655,597.
    # The redesigned charts then measured 1,569,679.
    # Then by figures drawn as the reader nears them (`lazy_figures`,
    # `__okuFigures`, off by default) and a review of the runtime: two
    # lists sharing one count, counted numbers out of the since-read digest,
    # the stuck header leaving with its table, a formula read once as its
    # TeX, Enter in the search, and an address kept at its place
    # (`__okuLanding`): 1,586,542.
    # Then by a wide flowchart drawn top-down on a phone (`_renderReadable`,
    # `__okuTurnDown`): 1,595,029.
    # Then by the sheet a page prints on (`@page`, page numbers, code and
    # table labels that survive print, transitions off) and labels Mermaid
    # can measure with Reduce Motion on: 1,598,567.
    # Then by the sideways subgraphs of a top-down chart: 1,598,867.
    # Then by what a comparison with other tools found broken: one scale
    # across a chart grid (`_pool`, `_span`; 7 KB of it), an image's
    # caption, a tap that names a scatter's point, a sequence diagram that
    # scrolls on a phone, a Pareto's first number, a diff's colours and
    # where a sheet may end: 1,617,299.
    # Then by the same comparison's smaller ones: a card alone in a row, a
    # quote's mark and signature, buttons beside code that has no language,
    # an image that opens by a tap, a sheet under a calm chart: 1,622,294.
    # Then by what that round had left open: any wide diagram that scrolls and
    # fades on a phone, comments that leave with their markers, a caption
    # line under every figure's fence: 1,626,485.
    # Then by table columns read as what they hold, with bars and small
    # lines in cells (`__okuTypeColumns`; the word lists are 3 KB of it): 1,653,161.
    # Then by a diagram followed step by step, ten Mermaid types of it:
    # 1,687,431.
    # Then by cover facts, images side by side, and code that names its file and lines:
    # 1,721,876.
    # Then by what a chart says beside its data: notes, a highlight, dates, a log scale:
    # 1,805,911.
    # Then by the way back out of a page (`__okuBack`):
    # 1,820,037.
    # Then by lines and leaders that keep clear of names and numbers:
    # 1,826,633.
    KIT_BUDGET_BYTES = 1_826_700
    # Raised from 1,500,400 by drawing a diagram only from a measurement
    # taken with a layout (`_draw`, `__okuDrewBlind`): 812 bytes of kit
    # measured against 184af78, most of it code; the reasoning is in
    # CLAUDE.md.
    # A standalone page is the kit plus its own content; this page's
    # content is 45 KB of it. The ceiling is what the kit costs plus a
    # generous page.
    # Raised from 1,432,000 by the fixes a sweep of 49 project doc trees
    # found: custom elements defined at the foot of chrome.js, the list
    # of central registries the loader may ask for, and a v1 disclosure
    # body written as one string. 1,131 bytes of kit measured against
    # ad357fc, most of it the reasoning.
    # Raised from 1,434,000 by the hover card colouring its code the way
    # the viewer does, and the reading-face rules naming prose before the
    # first section: the page measured 1,436,529 with both in.
    # Then by the viewer's contents list and width stops: 1,445,757.
    # Then by axis labels judged against their step and payload links
    # through linkHref: 1,452,525.
    # Then by readings that say the value: 1,454,556.
    # Then by OkuRenderer.update: 1,460,570.
    # Then by window.__okuHost: 1,463,174.
    # Then by source lines for an editor beside the page: 1,468,664.
    # Then by the anchor a `.md#heading` link hands the host: 1,469,081.
    # Then by the table wiring's reads: 1,469,877.
    # Then by `pageTop`: 1,471,734.
    # Then by the front door in the tree's language: 1,476,690.
    # Then by 24px rail targets and the nearest-mark pointer: 1,479,080.
    # Then by a carried-beside file opening in a tab: 1,479,964.
    # Then by sticky headers in a copy region and the viewer: 1,481,857.
    # Then by client measurements written in their own frame: 1,486,315.
    # Then by overlays drawing their own on top, at its own size: 1,488,123.
    # Then by previews laid out as their source, fitted both ways: 1,489,490.
    # Then by the code label on its host and the sweep on stamp: 1,491,192.
    STANDALONE_BUDGET_BYTES = 1_492_000

    KIT_FILES = ("chrome.js", "chrome.css", "renderer.js", "chrome-boot.js")

    def test_the_kit_payload_stays_under_budget(self) -> None:
        kit = Path(__file__).resolve().parents[2] / "kit"
        sizes = {n: (kit / n).stat().st_size for n in self.KIT_FILES}
        total = sum(sizes.values())
        assert total <= self.KIT_BUDGET_BYTES, (
            f"kit payload is {total:,} bytes, over the {self.KIT_BUDGET_BYTES:,} budget. "
            f"Per file: { {k: f'{v:,}' for k, v in sizes.items()} }. "
            "Raise the budget deliberately, or find the weight."
        )

    def test_a_standalone_page_stays_under_budget(self, tmp_path: Path) -> None:
        """A standalone file is what a reader is handed for offline
        reading, and it inlines the whole kit. Nothing measured its
        size, so a doubling would have shipped silently."""
        (tmp_path / "page.md").write_text(
            "---\ntitle: T\nsummary: S\n---\n\n## S {#s}\n\nBody text.\n", encoding="utf-8"
        )
        out = tmp_path / "standalone"
        cli.build_standalone(cli.iter_page_stubs(tmp_path), out, tmp_path)
        built = out / "page.html"
        size = built.stat().st_size
        assert size <= self.STANDALONE_BUDGET_BYTES, (
            f"a standalone page is {size:,} bytes, over the {self.STANDALONE_BUDGET_BYTES:,} budget."
        )

    def test_the_budget_is_not_slack(self) -> None:
        """A ceiling far above the thing it measures reports success
        forever. This fails if the kit ever shrinks enough to make the
        budget meaningless — at which point lower it and keep the gate
        working."""
        kit = Path(__file__).resolve().parents[2] / "kit"
        total = sum((kit / n).stat().st_size for n in self.KIT_FILES)
        assert total >= self.KIT_BUDGET_BYTES * 0.6, (
            f"kit payload is {total:,} bytes against a {self.KIT_BUDGET_BYTES:,} budget — "
            "the ceiling is now so far above the floor that it can never fail. Lower it."
        )
