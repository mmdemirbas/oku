"""Rules the skill briefing stated in prose, now decided by `oku check`.

The briefing told an author to cap headings at H4, to keep the kit's
chrome out of a page, and not to auto-play media. Nothing failed when a
page ignored any of the three, and the briefing is paid for on every
invocation. A decidable rule belongs in the check (CLAUDE.md: "presentation
rules live in `oku check`, not in prose"); each case below pairs the shape
that must be reported with the near shape that must not.
"""

from __future__ import annotations

from pathlib import Path

from oku import cli


def _codes(tmp_path: Path, body: str) -> list[str]:
    (tmp_path / "p.md").write_text(
        f"---\ntitle: T\nsummary: S\n---\n\n## A\n\nText.\n\n{body}", encoding="utf-8"
    )
    cli._PAGE_SOURCE_OF.clear()
    cli._PAGE_BLOCK_LINES.clear()
    pages = cli.find_json_pages(tmp_path)
    return [i["code"] for i in cli.check_pages(pages, tmp_path)]


class TestHeadingTooDeep:
    def test_an_h5_is_reported(self, tmp_path) -> None:
        assert "heading-too-deep" in _codes(tmp_path, "### B\n\n#### C\n\n##### D\n")

    def test_an_h4_is_the_last_level_allowed(self, tmp_path) -> None:
        assert "heading-too-deep" not in _codes(tmp_path, "### B\n\n#### C\n")

    def test_a_hash_run_inside_a_code_fence_is_code(self, tmp_path) -> None:
        assert "heading-too-deep" not in _codes(tmp_path, "```text\n##### not a heading\n```\n")


class TestHandWrittenChrome:
    def test_a_kit_element_in_an_island_is_reported(self, tmp_path) -> None:
        codes = _codes(tmp_path, '<div class="okt-card">\n<page-toc></page-toc>\n</div>\n')
        assert "hand-written-chrome" in codes

    def test_an_island_opening_with_main_is_reported(self, tmp_path) -> None:
        assert "hand-written-chrome" in _codes(tmp_path, "<main>\n\nContent.\n\n</main>\n")

    def test_the_element_named_in_prose_or_a_sample_is_not(self, tmp_path) -> None:
        body = "Use `<main>` sparingly.\n\n```html\n<page-chrome></page-chrome>\n```\n"
        assert "hand-written-chrome" not in _codes(tmp_path, body)

    def test_a_tag_that_only_starts_with_the_name_is_not(self, tmp_path) -> None:
        assert "hand-written-chrome" not in _codes(
            tmp_path, '<div class="okt-card">\n<header>Hi</header>\n</div>\n'
        )


class TestAutoplay:
    def test_autoplaying_video_is_reported(self, tmp_path) -> None:
        assert "autoplay" in _codes(tmp_path, '<video src="a.mp4" controls autoplay muted></video>\n')

    def test_video_with_controls_only_is_not(self, tmp_path) -> None:
        assert "autoplay" not in _codes(tmp_path, '<video src="a.mp4" controls></video>\n')

    def test_autoplay_in_a_code_sample_is_not(self, tmp_path) -> None:
        assert "autoplay" not in _codes(tmp_path, "```html\n<audio autoplay></audio>\n```\n")

    def test_an_attribute_on_a_line_of_its_own_counts(self, tmp_path) -> None:
        assert "autoplay" in _codes(tmp_path, '<video controls\n  autoplay\n  src="a.mp4"></video>\n')

    def test_the_word_in_another_attribute_does_not(self, tmp_path) -> None:
        assert "autoplay" not in _codes(tmp_path, '<video controls title="no autoplay here"></video>\n')


def test_a_readme_is_not_held_to_the_kits_outline(tmp_path) -> None:
    """A file with no `title` in its front matter was not written as a page."""
    (tmp_path / "README.md").write_text("# R\n\n## A\n\n### B\n\n#### C\n\n##### D\n", encoding="utf-8")
    assert "heading-too-deep" not in _codes(tmp_path, "")
