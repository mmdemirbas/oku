"""Filesystem-touching tests for the build helpers.

All work happens inside pytest's tmp_path, so these stay fast and don't
collide with the real repo's docs/ directory. The tests cover the three
artifact emitters and the page-text extraction used by Pagefind.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest


from oku import cli
from oku.pack import SearchSection, page_search_sections


# ---------- find_json_pages / find_html_files ----------


def _write_page(path: Path, *, title: str = "A page", extra: dict | None = None) -> None:
    payload: dict = {"kind": "page", "title": title, "blocks": []}
    if extra:
        payload.update(extra)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _write_html(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("<!doctype html>\n", encoding="utf-8")


class TestFindHelpers:
    def test_find_json_pages_skips_kit_json(self, tmp_path: Path) -> None:
        # kit.json is a project-config file, not a page; the walker must skip it.
        _write_page(tmp_path / "docs" / "p1.json")
        (tmp_path / "kit.json").write_text('{"name": "X"}')
        pages = cli.find_json_pages(tmp_path)
        sources = {p.name for p, _ in pages}
        assert sources == {"p1.json"}

    def test_find_json_pages_skips_non_page_json(self, tmp_path: Path) -> None:
        # JSON that isn't kind: "page" — config blobs, data files — is skipped.
        _write_page(tmp_path / "docs" / "p1.json")
        (tmp_path / "docs" / "data.json").write_text('{"foo": "bar"}')
        pages = cli.find_json_pages(tmp_path)
        assert len(pages) == 1
        assert pages[0][0].name == "p1.json"

    def test_find_json_pages_skips_dist_and_kit_dirs(self, tmp_path: Path) -> None:
        _write_page(tmp_path / "docs" / "p1.json")
        _write_page(tmp_path / "dist" / "site" / "p1.json")
        (tmp_path / "_oku").mkdir()
        _write_page(tmp_path / "_oku" / "schema-example.json")
        pages = cli.find_json_pages(tmp_path)
        assert {p.relative_to(tmp_path).as_posix() for p, _ in pages} == {"docs/p1.json"}

    def test_find_html_files_sorted(self, tmp_path: Path) -> None:
        for rel in ("b.html", "a.html", "sub/c.html"):
            _write_html(tmp_path / rel)
        out = cli.find_html_files(tmp_path)
        names = [p.name for p in out]
        assert names == sorted(names, key=str.lower)


# ---------- build_manifest ----------


class TestBuildManifest:
    def test_emits_only_json(self, tmp_path: Path) -> None:
        _write_page(tmp_path / "a.json", title="Alpha")
        _write_page(tmp_path / "b.json", title="Beta")
        manifest = cli.build_manifest(tmp_path)
        assert manifest == tmp_path / "site-manifest.json"
        body = json.loads(manifest.read_text(encoding="utf-8"))
        assert body["schema_version"] == 1
        titles = {entry["title"] for entry in body["pages"]}
        assert titles == {"Alpha", "Beta"}
        # No .js companion — the runtime falls back to inline
        # window.__okuManifest (shipped in every standalone HTML)
        # or to a fresh fetch on each request.
        assert not (tmp_path / "site-manifest.js").exists()

    def test_entries_include_meta_fields_when_present(self, tmp_path: Path) -> None:
        _write_page(
            tmp_path / "a.json",
            title="Alpha",
            extra={"meta": {"order": 1, "summary": "The first page"}},
        )
        manifest = cli.build_manifest(tmp_path)
        body = json.loads(manifest.read_text(encoding="utf-8"))
        entry = body["pages"][0]
        assert entry["order"] == 1
        assert entry["summary"] == "The first page"

    def test_parent_is_null_for_root_pages(self, tmp_path: Path) -> None:
        _write_page(tmp_path / "a.json")
        body = json.loads(cli.build_manifest(tmp_path).read_text(encoding="utf-8"))
        assert body["pages"][0]["parent"] is None

    def test_parent_is_dirname_for_nested(self, tmp_path: Path) -> None:
        _write_page(tmp_path / "guide" / "intro.json")
        body = json.loads(cli.build_manifest(tmp_path).read_text(encoding="utf-8"))
        assert body["pages"][0]["parent"] == "guide"


# ---------- build_llms_txt ----------


class TestBuildLlmsTxt:
    def test_emits_pages_section_with_links(self, tmp_path: Path) -> None:
        _write_page(tmp_path / "a.json", title="Alpha")
        _write_page(tmp_path / "b.json", title="Beta")
        out = cli.build_llms_txt(tmp_path)
        text = out.read_text(encoding="utf-8")
        assert "## Pages" in text
        assert "- [Alpha](a.html)" in text
        assert "- [Beta](b.html)" in text

    def test_includes_summary_when_present(self, tmp_path: Path) -> None:
        _write_page(
            tmp_path / "a.json",
            title="Alpha",
            extra={"meta": {"summary": "First page"}},
        )
        text = cli.build_llms_txt(tmp_path).read_text(encoding="utf-8")
        assert "- [Alpha](a.html): First page" in text

    def test_uses_kit_json_name_and_description(self, tmp_path: Path) -> None:
        (tmp_path / "kit.json").write_text(json.dumps({"name": "MyDocs", "description": "A test kit"}))
        _write_page(tmp_path / "a.json")
        text = cli.build_llms_txt(tmp_path).read_text(encoding="utf-8")
        assert text.startswith("# MyDocs")
        assert "> A test kit" in text


# ---------- extract_page_text ----------


class TestExtractPageText:
    def test_pulls_title_subtitle_summary(self) -> None:
        page = {
            "kind": "page",
            "title": "Alpha",
            "meta": {"subtitle": "Sub", "summary": "Sum"},
            "blocks": [],
        }
        text = cli.extract_page_text(page)
        assert "Alpha" in text
        assert "Sub" in text
        assert "Sum" in text

    def test_strips_inline_html(self) -> None:
        page = {
            "kind": "page",
            "title": "Alpha",
            "blocks": [
                {"kind": "paragraph", "content": "Hello <strong>world</strong>"},
            ],
        }
        text = cli.extract_page_text(page)
        assert "<strong>" not in text
        assert "world" in text

    def test_collapses_whitespace(self) -> None:
        page = {
            "kind": "page",
            "title": "Alpha",
            "blocks": [{"kind": "paragraph", "content": "foo\n\n   bar"}],
        }
        text = cli.extract_page_text(page)
        assert re.search(r"\s{2,}", text) is None


# ---------- inject_pagefind_body ----------


def _opening(text: str) -> list[SearchSection]:
    return [SearchSection(0, "", "", (text,))]


class TestInjectPagefindBody:
    def test_inserts_before_body_close(self) -> None:
        html = "<html><body><h1>Hi</h1></body></html>"
        out = cli.inject_pagefind_body(html, "Title", _opening("indexable text"))
        assert "data-pagefind-body" in out
        assert "indexable text" in out
        # The block lands before </body>, not after.
        idx_block = out.index("data-pagefind-body")
        idx_close = out.index("</body>")
        assert idx_block < idx_close

    def test_escapes_lt_in_text(self) -> None:
        out = cli.inject_pagefind_body("<body></body>", "T", _opening("1 < 2"))
        # The unescaped "<" would close the hidden div or worse.
        assert "1 &lt; 2" in out
        assert "1 < 2" not in out.replace("&lt;", "")

    def test_appends_when_no_body_close(self) -> None:
        # Defensive: a malformed input (no </body>) still gets the body
        # appended at the end rather than silently dropping it.
        original = "<div>only</div>"
        out = cli.inject_pagefind_body(original, "T", _opening("x"))
        assert "data-pagefind-body" in out
        # Original content is preserved and the indexable block lands after it.
        assert out.startswith(original)


class TestTheIndexIsTheRenderedPageCutAtItsHeadings:
    """The index was the markdown source in one `<p>`: excerpts read
    `> [!TLDR] >` and `**`, and with no heading in it Pagefind had no
    sub-result to deep-link to, so every hit opened at the page top."""

    PAGE = {
        "k": "page",
        "t": "Guide",
        "m": {"summary": "A *short* summary."},
        "b": [
            "> [!TLDR]\n> **Bold** lead with [a link](other.md).\n\n"
            "## Set up {#setup}\n\nRun `oku init` here.\n\n"
            "### Özet\n\n- a list item\n\n| A | B |\n|---|---|\n| one | two |\n\n"
            "```python\ndef needle(): pass\n```\n\n```mermaid\nflowchart TB\n  A --> B\n```\n\n"
            "## Özet\n\nSecond one.",
            {"k": "insight", "b": "Typed **block** words."},
            {"k": "table", "headers": ["Col"], "rows": [["`cell`", "two"]], "href": "x.html"},
        ],
    }

    def test_sections_carry_the_ids_the_renderer_gives(self) -> None:
        secs = page_search_sections(self.PAGE)
        assert [(s.level, s.anchor, s.title) for s in secs] == [
            (0, "", ""),
            (2, "setup", "Set up"),
            (3, "özet", "Özet"),
            (2, "özet-2", "Özet"),
        ]

    def test_no_markdown_syntax_reaches_the_index(self) -> None:
        secs = page_search_sections(self.PAGE)
        assert secs[0].lines == ("A short summary.", "Bold lead with a link.")
        assert secs[1].lines == ("Run oku init here.",)
        assert secs[2].lines == ("a list item", "A\tB", "one\ttwo", "def needle(): pass")
        assert secs[3].lines == ("Second one.", "Typed block words.", "Col", "cell", "two")
        text = " ".join(line for s in secs for line in s.lines)
        for syntax in ("[!TLDR]", "**", "](", "{#", "flowchart", "```", "> "):
            assert syntax not in text, syntax

    def test_each_anchor_is_a_prefixed_heading_in_the_hidden_body(self) -> None:
        out = cli.inject_pagefind_body("<body></body>", "Guide", page_search_sections(self.PAGE))
        prefix = cli.SEARCH_ANCHOR_PREFIX
        assert f'<h2 id="{prefix}setup">Set up</h2>' in out
        assert f'<h3 id="{prefix}özet">Özet</h3>' in out
        assert f'<h2 id="{prefix}özet-2">Özet</h2>' in out

    def test_the_kit_strips_the_same_prefix_the_index_adds(self) -> None:
        chrome = Path(__file__).resolve().parents[2] / "kit" / "chrome.js"
        assert f"var SEARCH_ANCHOR_PREFIX = '{cli.SEARCH_ANCHOR_PREFIX}';" in chrome.read_text(
            encoding="utf-8"
        )


# ---------- serve handler ----------


def _serve(root: Path):
    """Start the real serve handler on an ephemeral port; yields the base URL."""
    import http.server
    import threading

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(root))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


def test_serve_synthesizes_pages_with_non_ascii_filenames(tmp_path: Path) -> None:
    """A browser percent-encodes every non-ASCII byte and every space, so
    the handler has to decode before it looks for the source. Without it,
    `oku serve` 404s on any page whose filename is not plain ASCII —
    which is most of a Turkish doc tree."""
    import urllib.request

    (tmp_path / "_oku").mkdir()
    (tmp_path / "ölçüm raporu.md").write_text(
        "---\ntitle: Ölçüm raporu\n---\n\n## Bölüm\n\nmetin\n", encoding="utf-8"
    )
    httpd, base = _serve(tmp_path)
    try:
        quoted = urllib.request.quote("ölçüm raporu")
        html = urllib.request.urlopen(f"{base}/{quoted}.html")
        assert html.status == 200
        assert "Ölçüm raporu" in html.read().decode("utf-8")
        page = json.loads(urllib.request.urlopen(f"{base}/{quoted}.json").read().decode("utf-8"))
        assert page["t"] == "Ölçüm raporu"
    finally:
        httpd.shutdown()


def test_serve_falls_back_to_the_kit_for_pages_outside_the_init_directory(tmp_path: Path) -> None:
    """`oku init` drops the _oku symlink in one directory. A page anywhere
    else references _oku/ relative to itself, so without a fallback it
    gets a 404 for chrome.css / chrome.js / renderer.js and renders
    blank — which is what a root-level README.md did."""
    import urllib.error
    import urllib.request

    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "_oku").symlink_to(cli._kit_assets_dir(), target_is_directory=True)
    (docs / "kit.json").write_text(json.dumps({"domains": ["web"]}), encoding="utf-8")
    (tmp_path / "README.md").write_text("---\ntitle: R\n---\n\n## S\n\nx\n", encoding="utf-8")

    httpd, base = _serve(tmp_path)
    try:
        # The root README's stub asks for /_oku/... — no symlink there.
        for asset in ("chrome.css", "chrome.js", "renderer.js", "chrome-boot.js"):
            resp = urllib.request.urlopen(f"{base}/_oku/{asset}")
            assert resp.status == 200 and len(resp.read()) > 0, asset
        # kit.json is a single per-project file; it resolves from anywhere.
        assert json.loads(urllib.request.urlopen(f"{base}/kit.json").read()) == {"domains": ["web"]}
        # …and the real symlink still serves the docs/ copy.
        assert urllib.request.urlopen(f"{base}/docs/_oku/chrome.css").status == 200
        # Path traversal through the fallback is refused.
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(f"{base}/_oku/../../etc/hosts")
    finally:
        httpd.shutdown()
