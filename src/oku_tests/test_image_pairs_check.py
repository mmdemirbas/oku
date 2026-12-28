"""Images on consecutive lines, on the check's side: which lines are a
group, which two are a before/after pair, and what the author is told."""

from __future__ import annotations

import struct

import pytest

from oku import cli


def _png(w: int, h: int) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        + struct.pack(">II", w, h)
        + b"\x08\x02\x00\x00\x00"
        + b"\x00" * 8
    )


def _codes(tmp_path, body: str) -> list[tuple[str, int]]:
    (tmp_path / "a.png").write_bytes(_png(800, 500))
    (tmp_path / "b.png").write_bytes(_png(1600, 1000))
    (tmp_path / "tall.png").write_bytes(_png(500, 800))
    (tmp_path / "tall.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 50 80"/>')
    jpeg = (
        b"\xff\xd8\xff\xe0\x00\x04\x00\x00\xff\xc0\x00\x11\x08" + struct.pack(">HH", 500, 800) + b"\x03" * 12
    )
    (tmp_path / "a.jpg").write_bytes(jpeg)
    (tmp_path / "p.md").write_text(f"---\ntitle: T\nsummary: S\n---\n\n{body}\n", encoding="utf-8")
    issues = cli.check_pages(cli.find_json_pages(tmp_path), root=tmp_path)
    return [
        (i["code"], i["line"]) for i in issues if i["code"].startswith("image-") or i["severity"] == "error"
    ]


@pytest.mark.parametrize(
    ("body", "want"),
    [
        ("![Before | x](a.png)\n![After | y](b.png)", []),
        ("![ÖNCE | x](a.png)\n![Sonra | y](a.jpg)", []),
        ("![2019 || x](a.png)\n![2026 || y](b.png)", []),
        ("![Before | x](a.png)\n![After | y](tall.png)", [("image-pair-shape", 6)]),
        ("![Before | x](a.png)\n![After | y](tall.svg)", [("image-pair-shape", 6)]),
        ("![Before | x](a.png)\n\n![After | y](b.png)", [("image-pair", 6)]),
        ("![Before | x](a.png)\n![Later](b.png)", [("image-pair", 6)]),
        ("![Before | x](a.png)\n![Before | y](b.png)", [("image-pair", 6)]),
        ("![Before | x](a.png)\n![After | y](b.png)\n![After | z](b.png)", [("image-pair", 6)]),
        # A bar in ordinary alt text says nothing.
        ("![Sales | Q1](a.png)\n![Sales | Q2](b.png)", []),
        ("![Sales | Q1](a.png)\n\n![Sales | Q2](b.png)", []),
        ("```markdown\n![Before | x](a.png)\n\n![After | y](b.png)\n```", []),
    ],
)
def test_a_labelled_pair_that_will_not_open_is_reported(tmp_path, body, want):
    assert _codes(tmp_path, body) == want


def test_the_caption_of_a_group_is_an_anchor_of_the_page(tmp_path):
    body = "![a](a.png)\n![b](b.png)\n\n*The two* {#two}\n\nSee [](#two).\n"
    (tmp_path / "p.md").write_text(f"---\ntitle: T\nsummary: S\n---\n\n{body}", encoding="utf-8")
    codes = [i["code"] for i in cli.check_pages(cli.find_json_pages(tmp_path), root=tmp_path)]
    assert "xref-dangling" not in codes


def test_the_markdown_for_an_image_shown_as_code_is_left_a_sample(tmp_path):
    (tmp_path / "a.png").write_bytes(_png(8, 5))
    page = {"k": "page", "b": [{"k": "code", "lang": "markdown", "src": "![x](a.png)"}, "![x](a.png)"]}
    assets, _ = cli.collect_page_assets(page, tmp_path / "p.json", tmp_path)
    out = cli._rewrite_assets(page, {h: "data:x" for h in assets})
    assert out["b"] == [page["b"][0], "![x](data:x)"]
    assert cli._asset_hrefs(page["b"][0]) == []
