"""`oku done <page.md>` — the delivery gate for one page.

The skill briefing used to carry the procedure as prose: run the check
from the right directory, read a schema error, look up the payload,
build, verify, find the file. `oku done` runs it, and the briefing says
one line. These cases hold the parts an author leans on: a payload
finding arrives with the example that fixes it, warnings fail the gate,
the gate stops before building, and success names the file to deliver.

The browser stage is held by `browser/test_done_verifies.py`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pytest

from oku import cli


@pytest.fixture(autouse=True)
def _offline_build(monkeypatch):
    """The build fetches mermaid, Prism and a search index; none of that
    is what these cases are about, and none of it may need a network."""
    monkeypatch.setattr(cli, "vendor_is_complete", lambda: True)
    monkeypatch.setattr(cli, "fetch_prism_langs", lambda langs, quiet=False: ([], []))
    monkeypatch.setattr(cli, "pagefind_index", lambda site_dir: False)


def _page(path: Path, body: str, title: str = "T") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\ntitle: {title}\nsummary: A page.\n---\n\n{body}", encoding="utf-8")
    return path


def _done(page: Path | str, *, browser: bool = False) -> int:
    return cli.cmd_done(argparse.Namespace(page=str(page), no_browser=not browser))


CLEAN = (
    "## Numbers\n\n```oku-chart\n"
    '{"type":"bar","rows":[{"label":"a","value":1},{"label":"b","value":2}]}\n```\n'
)


def test_a_clean_page_is_built_and_named_for_delivery(tmp_path, capsys) -> None:
    page = _page(tmp_path / "p.md", CLEAN)
    assert _done(page) == 0
    out = capsys.readouterr().out
    built = tmp_path / "dist" / "standalone" / "p.html"
    assert built.is_file()
    assert out.strip().splitlines()[-1] == f"→ deliver {built}", "the last line is the file to hand over"
    assert "not verified" in out, "--no-browser must not read as a verified page"


def test_a_payload_error_carries_the_example_of_the_chart_the_author_wrote(tmp_path, capsys) -> None:
    page = _page(
        tmp_path / "p.md",
        '## Numbers\n\n```oku-chart\n{"type":"bar","data":[{"name":"a","value":1}]}\n```\n',
    )
    assert _done(page) == 1
    out = capsys.readouterr().out
    assert "[schema]" in out and "rows" in out
    assert "`oku spec bar`" in out
    assert '{"type":"bar","rows":[' in out, "the example is printed, not only named"
    assert not (tmp_path / "dist").exists(), "a page with errors is not built"


def test_an_unknown_chart_type_is_answered_with_the_nearest_real_one(tmp_path, capsys) -> None:
    page = _page(
        tmp_path / "p.md",
        '## Numbers\n\n```oku-chart\n{"type":"lines","rows":[{"label":"a","value":1}]}\n```\n',
    )
    assert _done(page) == 1
    assert "`oku spec line`" in capsys.readouterr().out


def test_each_example_is_printed_once(tmp_path, capsys) -> None:
    bad = '```oku-kpi-grid\n{"items":[{"label":"a","value":"1"}]}\n```\n\n'
    page = _page(tmp_path / "p.md", "## A\n\n" + bad + "## B\n\n" + bad)
    assert _done(page) == 1
    assert capsys.readouterr().out.count("`oku spec kpi-grid`") == 1


def test_a_warning_fails_the_gate(tmp_path, capsys) -> None:
    prose = "\n\n".join(f"Paragraph {i} of plain prose with nothing for the eye." for i in range(4))
    page = _page(tmp_path / "p.md", f"## Only words\n\n{prose}\n")
    assert _done(page) == 1
    out = capsys.readouterr().out
    assert "prose-only-section" in out
    assert "0 error(s), 1 warning(s)" in out


def test_an_error_in_another_page_is_named_as_what_stops_the_build(tmp_path, capsys) -> None:
    page = _page(tmp_path / "p.md", CLEAN)
    _page(tmp_path / "other.md", '## X\n\n```oku-chart\n{"type":"bar"}\n```\n')
    assert _done(page) == 1
    out = capsys.readouterr().out
    assert "other pages" in out and "oku check" in out


def test_a_path_in_a_code_span_is_rewritten_before_the_gate_judges(tmp_path, capsys) -> None:
    (tmp_path / "kit.json").write_text("{}", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "tool.py").write_text("print('hi')\n", encoding="utf-8")
    page = _page(tmp_path / "p.md", CLEAN + "\nThe code lives in `src/tool.py`.\n")
    assert _done(page) == 0
    assert "#f/src/tool.py" in page.read_text(encoding="utf-8")
    assert "rewrote 1 path(s)" in capsys.readouterr().out


def test_the_page_is_judged_in_its_own_tree_from_any_directory(tmp_path, capsys, monkeypatch) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "kit.json").write_text("{}", encoding="utf-8")
    page = _page(docs / "guide" / "p.md", CLEAN)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    assert _done(page) == 0
    assert (docs / "dist" / "standalone" / "guide" / "p.html").is_file()
    assert Path.cwd() == elsewhere, "the gate leaves the caller where it was"


def test_anything_but_a_markdown_page_is_refused(tmp_path, capsys) -> None:
    (tmp_path / "p.json").write_text("{}", encoding="utf-8")
    assert _done(tmp_path / "p.json") == 1
    assert _done(tmp_path / "missing.md") == 1


def test_only_the_page_named_is_rewritten(tmp_path, capsys) -> None:
    """The gate is for one page. The same slip in a page beside it is that
    page's business: its author may be in the middle of it."""
    (tmp_path / "kit.json").write_text("{}", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "tool.py").write_text("print('hi')\n", encoding="utf-8")
    page = _page(tmp_path / "p.md", CLEAN + "\nThe code lives in `src/tool.py`.\n")
    other = _page(tmp_path / "other.md", CLEAN + "\nIt is `src/tool.py` here too.\n", title="Other")
    before = other.read_bytes()
    assert _done(page) == 0
    assert "#f/src/tool.py" in page.read_text(encoding="utf-8")
    assert other.read_bytes() == before


def test_a_page_a_json_shadows_is_not_delivered(tmp_path, capsys) -> None:
    """The build draws the `.json` beside a `.md`, so the gate named a file
    holding the old page and called it done."""
    page = _page(tmp_path / "p.md", CLEAN)
    (tmp_path / "p.json").write_text('{"k":"page","t":"Old","m":{},"b":["## Old"]}', encoding="utf-8")
    assert _done(page) == 1
    out = capsys.readouterr().out
    assert "shadowed-source" in out and "deliver" not in out


def test_no_chromium_is_said_and_the_built_file_named(tmp_path, capsys, monkeypatch) -> None:
    """The package is there and its browser is not: a fresh install."""
    sync_api = pytest.importorskip("playwright.sync_api")

    class _Playwright:
        def __enter__(self):
            return self

        def __exit__(self, *exc) -> None:
            return None

        class chromium:  # noqa: N801 - playwright's own name
            @staticmethod
            def launch():
                raise sync_api.Error("BrowserType.launch: Executable doesn't exist at /x/chrome")

    monkeypatch.setattr(sync_api, "sync_playwright", _Playwright)
    page = _page(tmp_path / "p.md", CLEAN)
    assert _done(page, browser=True) == 2
    out = capsys.readouterr().out
    assert "not verified" in out and "playwright install chromium" in out
    assert out.strip().splitlines()[-1].endswith("p.html")
