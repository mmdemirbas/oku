"""`oku pdf` before it opens a browser: it runs `oku check` first and
refuses a page with errors, and it tells a built page from a stub."""

from __future__ import annotations

from pathlib import Path

import pytest

from oku import cli
from oku import pdf as okupdf


def test_a_page_with_errors_is_refused_before_anything_is_printed(tmp_path: Path, capsys, monkeypatch) -> None:
    md = tmp_path / "broken.md"
    md.write_text("---\ntitle: Broken\n---\n\n## A\n\ntext\n\n```python\nnever closed\n", encoding="utf-8")
    out = tmp_path / "broken.pdf"
    monkeypatch.setattr("sys.argv", ["oku", "pdf", str(md), "-o", str(out)])
    assert cli.main() == 1
    captured = capsys.readouterr()
    assert "fence-unclosed" in captured.out
    assert "no PDF written" in captured.err
    assert not out.exists()


def test_a_stub_prints_the_page_beside_it_and_a_built_page_prints_itself(tmp_path: Path) -> None:
    md = tmp_path / "page.md"
    md.write_text("---\ntitle: P\n---\n\nx\n", encoding="utf-8")
    stub = tmp_path / "page.html"
    stub.write_text(cli._stub_for("P"), encoding="utf-8")
    assert okupdf.source_for(stub) == md
    built = tmp_path / "built.html"
    built.write_text("<html><script>/* the kit, inlined */</script></html>", encoding="utf-8")
    assert okupdf.source_for(built) is None
    with pytest.raises(okupdf.PdfError):
        okupdf.source_for(tmp_path / "notes.txt")


def test_page_count_reads_pages_not_the_page_tree() -> None:
    pdf = b"<< /Type /Pages /Kids [3 0 R 4 0 R] >> << /Type /Page >> << /Type/Page /Parent 2 0 R >>"
    assert okupdf.count_pages(pdf) == 2
