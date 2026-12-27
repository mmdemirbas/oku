"""`oku pdf` before it opens a browser: it runs `oku check` first and
refuses a page with errors, and it tells a built page from a stub."""

from __future__ import annotations

from pathlib import Path

import pytest

from oku import cli
from oku import pdf as okupdf


def test_a_page_with_errors_is_refused_before_anything_is_printed(
    tmp_path: Path, capsys, monkeypatch
) -> None:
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


def test_a_shell_in_a_subfolder_is_a_shell_and_a_site_page_is_refused(tmp_path: Path) -> None:
    """Both load the kit by reference, so printed as they are they come out
    empty: the content is a file away, or behind a server."""
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "p.md").write_text("---\ntitle: P\n---\n\nx\n", encoding="utf-8")
    nested = cli._retarget_kit_urls(cli._stub_for("P"), 1)
    (sub / "p.html").write_text(nested, encoding="utf-8")
    assert okupdf.source_for(sub / "p.html") == sub / "p.md"
    (sub / "p.html").write_text(cli._mark_built(nested), encoding="utf-8")
    with pytest.raises(okupdf.PdfError, match="dist/standalone"):
        okupdf.source_for(sub / "p.html")


def test_two_pages_of_one_name_get_two_files(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    a, b = tmp_path / "a" / "report.md", tmp_path / "b" / "report.md"
    assert okupdf._out_path(None, a) == tmp_path / "dist" / "pdf" / "a" / "report.pdf"
    assert okupdf._out_path(None, b) != okupdf._out_path(None, a)
    built = tmp_path / "dist" / "standalone" / "a" / "report.html"
    assert okupdf._out_path(None, built) == okupdf._out_path(None, a)
    assert okupdf._out_path(None, Path("/elsewhere/x.md")) == tmp_path / "dist" / "pdf" / "x.pdf"


def test_the_output_is_a_pdf_and_never_the_source(tmp_path: Path) -> None:
    page = tmp_path / "p.md"
    assert okupdf._out_path(str(tmp_path), page) == tmp_path / "p.pdf"
    with pytest.raises(okupdf.PdfError, match="name a .pdf"):
        okupdf._out_path(str(page), page)


def test_clean_keeps_the_printed_pdfs_and_calls_them_its_own(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(tmp_path)
    pdf = tmp_path / "dist" / "pdf" / "report.pdf"
    (tmp_path / "dist" / "site").mkdir(parents=True)
    pdf.parent.mkdir()
    pdf.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr("sys.argv", ["oku", "clean"])
    assert cli.main() == 0
    said = capsys.readouterr().out
    assert pdf.is_file() and not (tmp_path / "dist" / "site").exists()
    assert "dist/pdf, the PDFs" in said and "did not write" not in said, said
