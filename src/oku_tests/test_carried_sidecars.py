"""A site carries a chip's file once, beside the pages, not inside each.

The files a page's `#f/` chips name rode inside the page JSON, and on
the kit's own roadmap page they were 587 of its 619 KB gzipped: fetched
and parsed before the first heading, and paid again on every page that
named the same file. `dist/site` writes each one under `_oku-files/`,
named by its digest, and leaves `sidecar` in the record; the runtime
fetches it when a reader opens the chip. A standalone page is opened
over file://, where nothing can be fetched, so it keeps the bytes
inline, and `oku pack` keeps them inline unless asked, because a host
must first learn to serve the directory.

The reader's half is `browser/test_carried_sidecars.py`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import zlib
from pathlib import Path, PurePosixPath

import pytest

from oku import cli, pack

BIG_PY = "".join(f"def f{i}(x):\n    return x * {i}  # a line long enough to count\n" for i in range(60))
SMALL_PY = "x = 1\n"
DEEP_PY = "".join(f"DEEP_{i} = {i}  # carried because the note names it\n" for i in range(60))
NOTE = (
    "---\ntitle: Note\n---\n\n## Note {#note}\n\n"
    + "A long note. " * 120
    + ("\n\nIts code: [`deep.py`](#f/../../src/deep.py)\n\nIts picture: ![dot](dot.png)\n")
)


def png(side: int) -> bytes:
    """A real picture, stored uncompressed so it is worth a request of
    its own; its width is how the browser half tells it loaded."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\0" + bytes((x * 7 + y * 3) % 256 for x in range(side * 3)) for y in range(side))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows, 0))
        + chunk(b"IEND", b"")
    )


PNG = png(32)
PIC = png(40)


def make_project(tmp_path: Path) -> Path:
    """The tree both halves read: the browser half builds it too."""
    root = tmp_path / "proj"
    (root / ".git").mkdir(parents=True)
    docs = root / "docs"
    (docs / "notes").mkdir(parents=True)
    (docs / "img").mkdir()
    (docs / "sub").mkdir()
    (root / "src").mkdir()
    (root / "src" / "big.py").write_text(BIG_PY, encoding="utf-8")
    (root / "src" / "small.py").write_text(SMALL_PY, encoding="utf-8")
    (root / "src" / "deep.py").write_text(DEEP_PY, encoding="utf-8")
    (docs / "notes" / "big.md").write_text(NOTE, encoding="utf-8")
    (docs / "notes" / "dot.png").write_bytes(PNG)
    (docs / "img" / "pic.png").write_bytes(PIC)
    (docs / "index.md").write_text(
        "---\ntitle: Index\n---\n\n## One {#one}\n\n"
        "Code: [`big.py`](#f/../src/big.py) and [`small.py`](#f/../src/small.py)\n\n"
        "A note: [`big.md`](#f/notes/big.md)\n\n"
        "A picture: [`pic.png`](#f/img/pic.png)\n",
        encoding="utf-8",
    )
    (docs / "index.html").write_text(cli._stub_for("Index"), encoding="utf-8")
    (docs / "sub" / "other.md").write_text(
        "---\ntitle: Other\n---\n\n## Two {#two}\n\nThe same code: [`big.py`](#f/../../src/big.py)\n",
        encoding="utf-8",
    )
    (docs / "sub" / "other.html").write_text(cli._stub_for("Other"), encoding="utf-8")
    return root


def build(project: Path) -> Path:
    docs = project / "docs"
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist"


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    return build(make_project(tmp_path_factory.mktemp("sidecars")))


def _site_meta(dist: Path, rel: str) -> dict:
    return json.loads((dist / "site" / rel).read_text(encoding="utf-8"))["m"]


def _sidecar(dist: Path, json_rel: str, ref: str | dict) -> Path:
    href = ref if isinstance(ref, str) else ref["sidecar"]
    return (dist / "site" / PurePosixPath(json_rel).parent / href).resolve()


def test_a_large_text_leaves_the_page_and_lands_beside_it(dist: Path) -> None:
    ref = _site_meta(dist, "index.json")["_files"]["../src/big.py"]
    assert "text" not in ref
    assert ref["sidecar"].startswith("_oku-files/") and ref["sidecar"].endswith(".txt")
    assert _sidecar(dist, "index.json", ref).read_text(encoding="utf-8") == BIG_PY
    # The card still names the file before anything is fetched.
    assert ref["lines"] == 120 and ref["kind"] == "text" and ref["lang"] == "python"


def test_a_small_text_stays_inline(dist: Path) -> None:
    ref = _site_meta(dist, "index.json")["_files"]["../src/small.py"]
    assert ref["text"] == SMALL_PY and "sidecar" not in ref


def test_an_image_is_written_as_its_own_bytes(dist: Path) -> None:
    ref = _site_meta(dist, "index.json")["_files"]["img/pic.png"]
    assert "url" not in ref and ref["sidecar"].endswith(".png")
    assert _sidecar(dist, "index.json", ref).read_bytes() == PIC


def test_what_a_carried_note_names_goes_too(dist: Path) -> None:
    m = _site_meta(dist, "index.json")
    assert "text" not in m["_files"]["notes/big.md"]
    deep = m["_files_more"]["src/deep.py"]
    assert _sidecar(dist, "index.json", deep).read_text(encoding="utf-8") == DEEP_PY
    ((key, asset),) = m["_file_assets"].items()
    assert key == "docs/notes/dot.png" and not asset.startswith("data:")
    assert _sidecar(dist, "index.json", asset).read_bytes() == PNG


def test_one_file_named_from_two_pages_is_written_once(dist: Path) -> None:
    here = _site_meta(dist, "index.json")["_files"]["../src/big.py"]
    there = _site_meta(dist, "sub/other.json")["_files"]["../../src/big.py"]
    # Named from its own directory, so the page one level down climbs.
    assert there["sidecar"] == "../" + here["sidecar"]
    assert _sidecar(dist, "sub/other.json", there) == _sidecar(dist, "index.json", here)
    digest = hashlib.sha256(BIG_PY.encode()).hexdigest()[:20]
    assert [p.name for p in (dist / "site" / "_oku-files").glob(f"{digest}*")] == [f"{digest}.txt"]


def test_the_page_json_is_a_fraction_of_what_it_carried(dist: Path) -> None:
    site = (dist / "site" / "index.json").stat().st_size
    assert site < len(BIG_PY) + len(NOTE) + len(DEEP_PY)


def test_standalone_keeps_the_bytes_inline(dist: Path) -> None:
    html = (dist / "standalone" / "index.html").read_text(encoding="utf-8")
    body = html.split('id="__oku_page__">', 1)[1].split("</script>", 1)[0]
    m = json.loads(body.replace("<\\/script", "</script"))["m"]
    assert m["_files"]["../src/big.py"]["text"] == BIG_PY
    assert "sidecar" not in json.dumps(m)


def test_externalizing_twice_changes_nothing(tmp_path: Path) -> None:
    page = {"k": "page", "m": {"_files": {"a": {"kind": "text", "text": BIG_PY}}}, "b": []}
    once, w1 = cli.externalize_carried(page, PurePosixPath("."), tmp_path)
    twice, w2 = cli.externalize_carried(once, PurePosixPath("."), tmp_path)
    assert once == twice and w2 == [] and len(w1) == 1
    assert page["m"]["_files"]["a"]["text"] == BIG_PY, "the caller's page is left whole"


# ---------- oku pack ----------


@pytest.fixture()
def packable(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.setattr(cli, "vendor_is_complete", lambda: True)
    monkeypatch.setattr(cli, "fetch_prism_langs", lambda names, quiet=False: ([], []))
    return make_project(tmp_path)


def test_pack_keeps_the_bytes_inline_by_default(packable: Path) -> None:
    out = packable.parent / "out"
    assert pack.run([str(packable / "docs" / "index.md")], str(out)) == 0
    m = json.loads((out / "docs" / "index.json").read_text(encoding="utf-8"))["m"]
    assert m["_files"]["../src/big.py"]["text"] == BIG_PY
    assert not (out / "_oku-files").exists()


def test_pack_writes_sidecars_when_asked(packable: Path) -> None:
    out = packable.parent / "out"
    assert pack.run([str(packable / "docs" / "index.md")], str(out), sidecar_files=True) == 0
    page_dir = next(p.parent for p in out.rglob("index.json") if p.parent.name == "docs")
    m = json.loads((page_dir / "index.json").read_text(encoding="utf-8"))["m"]
    ref = m["_files"]["../src/big.py"]
    assert "text" not in ref
    assert (page_dir / ref["sidecar"]).resolve().read_text(encoding="utf-8") == BIG_PY
    listed = {f["path"] for f in json.loads((out / "_pack.json").read_text(encoding="utf-8"))["files"]}
    assert any(p.startswith("_oku-files/") for p in listed), "the index tells a host what to serve"


def test_a_home_path_in_a_sidecar_still_stops_the_pack(packable: Path, capsys) -> None:
    home = str(Path.home())
    (packable / "src" / "big.py").write_text(BIG_PY + f"# {home}/secret\n", encoding="utf-8")
    out = packable.parent / "out"
    assert pack.run([str(packable / "docs" / "index.md")], str(out), sidecar_files=True) == 1
    assert "[home-path]" in capsys.readouterr().out
    assert not out.exists()
