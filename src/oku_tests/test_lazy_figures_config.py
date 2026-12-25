"""Whether figures wait for the reader is settable per tree and per page.

kit.json's `lazy_figures` and front-matter `lazy_figures` both reach the
page as `m.lazy_figures` (the page's own value wins, the tree's is
recorded as derived) and both build trees stamp it on `<html>` as
`data-oku-lazy-figures="true"` / `"false"`. A page that says nothing is
left unstamped, so the runtime's default applies — which is the half a
test of the two keys alone would not hold.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

import pytest

from oku import cli

ATTR = re.compile(r"<html\b[^>]*>", re.I)


def _attr(html: str) -> str | None:
    tag = ATTR.search(html).group(0)
    m = re.search(r'data-oku-lazy-figures="([^"]*)"', tag)
    return m.group(1) if m else None


def _build(tmp_path: Path, kit: dict | None, pages: dict[str, str]) -> Path:
    docs = tmp_path / "docs"
    docs.mkdir()
    if kit is not None:
        (docs / "kit.json").write_text(json.dumps(kit), encoding="utf-8")
    for name, front in pages.items():
        (docs / f"{name}.md").write_text(
            f"---\ntitle: {name}\nsummary: s.\n{front}---\n\nBody.\n", encoding="utf-8"
        )
        (docs / f"{name}.html").write_text(cli._stub_for(name), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        cli._tree_kit_cache.clear()
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
        cli._tree_kit_cache.clear()
    return docs / "dist"


@pytest.mark.parametrize("tree", ["standalone", "site"])
def test_the_tree_and_the_page_each_say_and_the_page_wins(tmp_path: Path, tree: str) -> None:
    dist = _build(
        tmp_path,
        {"lazy_figures": False},
        {"plain": "", "on": "lazy_figures: true\n"},
    )
    assert _attr((dist / tree / "plain.html").read_text(encoding="utf-8")) == "false"
    assert _attr((dist / tree / "on.html").read_text(encoding="utf-8")) == "true"


@pytest.mark.parametrize("tree", ["standalone", "site"])
def test_a_page_that_says_nothing_is_left_to_the_runtime(tmp_path: Path, tree: str) -> None:
    dist = _build(tmp_path, None, {"plain": "", "off": "lazy_figures: false\n"})
    assert _attr((dist / tree / "plain.html").read_text(encoding="utf-8")) is None
    assert _attr((dist / tree / "off.html").read_text(encoding="utf-8")) == "false"


def test_the_tree_value_is_derived_and_does_not_migrate_back(tmp_path: Path) -> None:
    """The site tree's page JSON is what the renderer reads on an in-place
    move; it carries the value, marked derived, so `oku migrate` never
    writes the tree's setting into a page."""
    dist = _build(tmp_path, {"lazy_figures": True}, {"plain": ""})
    meta = json.loads((dist / "site" / "plain.json").read_text(encoding="utf-8"))["m"]
    assert meta["lazy_figures"] is True
    assert "lazy_figures" in meta["_derived"]
    assert "lazy_figures" not in cli.page_to_md({"k": "page", "t": "x", "m": meta, "b": []})


def test_a_hand_written_attribute_is_replaced_not_doubled() -> None:
    html = '<html lang="en" data-oku-lazy-figures>'
    out = cli._with_html_lazy_figures(html, {"m": {"lazy_figures": False}})
    assert out == '<html lang="en" data-oku-lazy-figures="false">'


def test_both_schemas_declare_the_key() -> None:
    assert "lazy_figures" in cli._known_kit_keys()
    page = json.loads((cli.KIT_DIR / "schema" / "page.schema.json").read_text(encoding="utf-8"))
    assert page["$defs"]["meta"]["properties"]["lazy_figures"]["type"] == "boolean"
