"""A style is one stylesheet and one line in a registry.

`window.__okuStyles` in chrome-boot.js names the styles; the first is
chrome.css and every other is `kit/styles/<name>.css`, delivered inside
the same stylesheet. An author picks one with `style`, in kit.json for a
tree or in front matter for a page, and the build stamps it on `<html>`
so the first paint is the right one.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

from oku import cli, pack

NAMES = [style["name"] for style in cli.kit_styles()]
LAYERS = NAMES[1:]


def _layer(name: str) -> str:
    text = (cli.KIT_DIR / "styles" / f"{name}.css").read_text(encoding="utf-8")
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def _tree(tmp_path: Path, *, kit: dict | None = None, **pages: str) -> Path:
    docs = tmp_path / "docs"
    docs.mkdir()
    if kit is not None:
        (docs / "kit.json").write_text(json.dumps(kit), encoding="utf-8")
    for name, front in pages.items():
        (docs / f"{name}.md").write_text(f"---\ntitle: {name}\n{front}---\n\nText.\n", encoding="utf-8")
    return docs


def _oku(monkeypatch, *args: str) -> None:
    monkeypatch.setattr(sys, "argv", ["oku", *args])
    assert cli.main() == 0


def _stamped(html: str) -> str | None:
    m = re.search(r'<html[^>]*\bdata-oku-style="([^"]*)"', html)
    return m.group(1) if m else None


# ---------- the registry and the files ----------


def test_every_registered_style_has_a_sheet_and_every_sheet_is_registered() -> None:
    on_disk = {p.stem for p in (cli.KIT_DIR / "styles").glob("*.css")}
    assert on_disk == set(LAYERS)
    assert len(set(NAMES)) == len(NAMES)
    assert all(style.keys() == {"name", "label"} for style in cli.kit_styles())


@pytest.mark.parametrize("name", LAYERS)
def test_a_layer_reaches_only_its_own_pages(name) -> None:
    """Every style is on every page, so one selector without the attribute
    would restyle the others."""
    css = re.sub(r"@font-face\s*\{[^}]*\}", "", _layer(name))
    selectors = [s.strip() for s in re.findall(r"([^{}]+)\{", css) if not s.strip().startswith("@")]
    assert selectors
    for selector in selectors:
        # A comma inside :is() is not a new selector.
        for part in re.split(r",(?![^()]*\))", selector):
            assert f'[data-oku-style="{name}"]' in part, f"{name}.css: `{part.strip()}`"


@pytest.mark.parametrize("name", LAYERS)
def test_a_layer_does_not_put_its_light_values_on_a_dark_page(name) -> None:
    """`:root[data-oku-style]` weighs what `:root[data-theme="dark"]` does
    and comes later, so a light token written that way would beat the kit's
    dark one wherever the layer restates no dark value."""
    assert not re.search(r":root\[data-oku-style", _layer(name))


@pytest.mark.parametrize("name", NAMES)
def test_every_face_a_style_names_is_declared_with_its_turkish_half(name) -> None:
    sheet = cli.kit_source("chrome.css")
    source = _layer(name) if name in LAYERS else (cli.KIT_DIR / "chrome.css").read_text(encoding="utf-8")
    faces = re.findall(r"@font-face\s*\{[^}]*\}", sheet)
    named = set(re.findall(r"--font-(?:read|ui|display):\s*'([^']+)'", source))
    assert named
    for family in named:
        urls = [u for f in faces if f"'{family}'" in f for u in cli._FONT_FILE_RE.findall(f)]
        assert any("-latin-ext-" in u for u in urls), f"{name}: {family} has no latin-ext file: {urls}"
        assert any("-latin-ext-" not in u for u in urls), f"{name}: {family} has no latin file: {urls}"


def test_what_ships_is_the_base_with_every_layer_under_it() -> None:
    sheet = cli.kit_file_text("chrome.css")
    at = [sheet.index(f'[data-oku-style="{name}"]') for name in LAYERS]
    assert at == sorted(at)
    assert sheet.index("header.cover{") < at[0]


def test_the_schemas_and_the_editor_name_every_style(tmp_path) -> None:
    page = json.loads((cli.KIT_DIR / "schema" / "page.schema.json").read_text(encoding="utf-8"))
    kit = json.loads((cli.KIT_DIR / "schema" / "project-kit.schema.json").read_text(encoding="utf-8"))
    for said in (page["$defs"]["meta"]["properties"]["style"], kit["properties"]["style"]):
        assert [n for n in NAMES if n not in said["description"]] == []
    editor = json.loads(Path(cli.front_matter_schema(tmp_path)).read_text(encoding="utf-8"))
    assert editor["properties"]["style"]["enum"] == NAMES


def test_the_menu_names_every_style_in_turkish() -> None:
    table = json.loads((cli.KIT_DIR / "i18n" / "tr.json").read_text(encoding="utf-8"))
    words = ["Style", "Auto", *(style["label"] for style in cli.kit_styles())]
    assert [w for w in words if f"menu:{w}" not in table] == []


# ---------- what the author chose ----------


@pytest.mark.parametrize(
    ("kit", "front", "expected"),
    [
        (None, "", NAMES[0]),
        ({"style": "calm"}, "", "calm"),
        ({"style": "calm"}, "style: cards\n", "cards"),
        (None, "style: cards\n", "cards"),
        # A name the kit does not have is passed over, not drawn as nothing.
        ({"style": "calm"}, "style: clam\n", "calm"),
        ({"style": "clam"}, "", NAMES[0]),
    ],
)
def test_the_page_wins_over_its_tree_and_the_build_stamps_the_answer(
    tmp_path, monkeypatch, kit, front, expected
) -> None:
    docs = _tree(tmp_path, kit=kit, page=front)
    monkeypatch.chdir(docs)
    _oku(monkeypatch, "build", "--no-vendor")
    for tree in ("site", "standalone"):
        html = (docs / "dist" / tree / "page.html").read_text(encoding="utf-8")
        assert _stamped(html) == expected, tree


def test_the_front_door_takes_the_trees_style(tmp_path, monkeypatch) -> None:
    docs = _tree(tmp_path, kit={"style": "calm"}, page="style: cards\n")
    monkeypatch.chdir(docs)
    _oku(monkeypatch, "init")
    _oku(monkeypatch, "build", "--no-vendor")
    for tree in ("site", "standalone"):
        assert _stamped((docs / "dist" / tree / "index.html").read_text(encoding="utf-8")) == "calm"
    manifest = json.loads((docs / "dist" / "site" / "site-manifest.json").read_text(encoding="utf-8"))
    assert manifest["style"] == "calm"


def test_a_preview_and_a_package_are_stamped_too(tmp_path, monkeypatch) -> None:
    docs = _tree(tmp_path, kit={"style": "calm"}, page="style: cards\n")
    monkeypatch.chdir(docs)
    md = docs / "page.md"
    reply = cli.preview_page(md, md.read_text(encoding="utf-8"), tmp_path / "preview")
    assert _stamped(Path(reply["html"]).read_text(encoding="utf-8")) == "cards"
    out = tmp_path / "package"
    assert pack.run([str(md)], out=str(out)) == 0
    assert _stamped(next(out.rglob("page.html")).read_text(encoding="utf-8")) == "cards"


def test_the_check_names_a_style_the_kit_does_not_have(tmp_path) -> None:
    docs = _tree(tmp_path, kit={"style": "clam"}, page="style: card\n", other="")
    cli._forget_tree_state()
    found = [i for i in cli.check_pages(cli.find_json_pages(docs), docs) if i["code"] == "style-unknown"]
    # Once per place it is written: the page that says nothing inherits the
    # tree's mistake and is not blamed for it.
    assert sorted(Path(i["path"]).name for i in found) == ["kit.json", "page.md"], found
    said = {Path(i["path"]).name: i["message"] for i in found}
    assert "mean: calm" in said["kit.json"] and "mean: cards" in said["page.md"], said


# ---------- the fonts ----------


def test_a_face_no_stylesheet_names_stays_in_the_cache(tmp_path) -> None:
    """The vendor directory outlives a change of typeface, and a copy of
    the whole directory shipped the old faces beside every built tree."""
    fonts = tmp_path / "vendor" / "fonts"
    kept = cli._kit_fonts()
    names = [*kept, "old-face-latin-wght-normal.woff2", "LICENSE"]
    assert cli._stale_vendor_fonts(str(fonts), names) == {"old-face-latin-wght-normal.woff2"}
    # Only in fonts/: a .woff2 under katex/ is KaTeX's own.
    assert cli._stale_vendor_fonts(str(tmp_path / "vendor" / "katex"), ["KaTeX_Main.woff2"]) == set()
    # KaTeX's own faces, one level down in a directory of the same name:
    # going by the name alone shipped every formula without them.
    katex = tmp_path / "vendor" / "katex" / "fonts"
    assert cli._stale_vendor_fonts(str(katex), ["KaTeX_Main-Regular.woff2"]) == set()


def test_a_style_whose_faces_are_missing_keeps_the_others(tmp_path, monkeypatch) -> None:
    fonts = tmp_path / "vendor" / "fonts"
    fonts.mkdir(parents=True)
    for name in cli._kit_fonts():
        if name != "literata-latin-ext-opsz-italic.woff2":
            (fonts / name).write_bytes(b"x")
    monkeypatch.setattr(cli, "vendor_dir", lambda: tmp_path / "vendor")
    assert cli._absent_font_families() == {"literata"}
    css = cli._retarget_font_urls(cli.kit_source("chrome.css"), "v/")
    left = re.findall(r'url\("([^"]*\.woff2)"\)', css)
    assert left == [f"v/fonts/{n}" for n in cli._kit_fonts() if not n.startswith("literata")]
