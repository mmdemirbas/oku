"""Tests for the `oku check` doctree linter.

Each test builds a small in-memory page-JSON fixture, feeds it through
check_pages(), and asserts on the resulting issue list. This isolates
the linter's behaviour from the rest of the build pipeline and from
the project's own docs/.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest

from oku import cli


# ---------- helpers ----------


def _issues_of(issues: list[dict], *, code: str | None = None, severity: str | None = None) -> list[dict]:
    """Filter issues by code and/or severity."""
    out = issues
    if code is not None:
        out = [i for i in out if i["code"] == code]
    if severity is not None:
        out = [i for i in out if i["severity"] == severity]
    return out


def _run(page_dict: dict, *, filename: str = "page.json", tmp_path: Path | None = None) -> list[dict]:
    """Run check_pages against a single in-memory page dict and return
    the issue list."""
    p = (tmp_path or Path("/tmp")) / filename
    return cli.check_pages([(p, page_dict)], tmp_path or Path("/tmp"))


# ---------- clean baseline ----------


def test_clean_minimal_page(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "Minimal page",
        "meta": {"summary": "A trivial page."},
        "blocks": [
            {
                "kind": "section",
                "id": "intro",
                "title": "Intro",
                "blocks": [
                    {"kind": "paragraph", "content": "Hello world."},
                ],
            },
        ],
    }
    issues = _run(page, tmp_path=tmp_path)
    errors = _issues_of(issues, severity="error")
    assert errors == [], f"Expected no errors, got: {errors}"


# ---------- deprecated kinds ----------


def test_flags_deprecated_bar_chart(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [
                    {"kind": "bar-chart", "rows": [{"label": "x", "value": 1}]},
                ],
            },
        ],
    }
    issues = _run(page, tmp_path=tmp_path)
    deprecated = _issues_of(issues, code="deprecated-kind")
    assert len(deprecated) == 1
    assert "type:bar" in deprecated[0]["message"]
    assert deprecated[0]["severity"] == "error"


def test_flags_deprecated_scope_grid(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [
                    {
                        "kind": "scope-grid",
                        "columns": [
                            {"status": "in", "title": "A", "items": ["x"]},
                            {"status": "out", "title": "B", "items": ["y"]},
                        ],
                    },
                ],
            },
        ],
    }
    deprecated = _issues_of(_run(page, tmp_path=tmp_path), code="deprecated-kind")
    assert len(deprecated) == 1
    assert "compare-grid" in deprecated[0]["message"]


# ---------- chart shape ----------


def test_chart_bar_without_rows_errors(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [{"kind": "chart", "type": "bar"}],
            },
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="chart-bar-missing-rows")
    assert len(issues) == 1


def test_chart_scatter_without_series_errors(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [{"kind": "chart", "type": "scatter"}],
            },
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="chart-cartesian-missing-series")
    assert len(issues) == 1


def test_chart_unknown_type_errors(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [{"kind": "chart", "type": "spirograph", "rows": []}],
            },
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="chart-unknown-type")
    assert len(issues) == 1
    assert "scatter, line, area, bubble, quadrant" in issues[0]["message"]


# ---------- Tier-1 / Tier-3 chart shape sanity ----------


@pytest.mark.parametrize(
    "ctype, code",
    [
        ("heatmap", "chart-heatmap-missing-cells"),
        ("sparkline", "chart-sparkline-missing-values"),
        ("waffle", "chart-waffle-missing-segments"),
        ("gauge", "chart-gauge-missing-fields"),
        ("radar", "chart-radar-missing-fields"),
        ("box-plot", "chart-boxplot-missing-boxes"),
        ("bullet", "chart-bullet-missing-tracks"),
        ("slope", "chart-slope-missing-items"),
        ("histogram", "chart-histogram-missing-bins"),
        ("calendar-heatmap", "chart-calendar-missing-date-values"),
        ("treemap", "chart-treemap-missing-tree"),
        ("ridgeline", "chart-ridgeline-missing-distributions"),
        ("funnel", "chart-funnel-missing-stages"),
    ],
)
def test_chart_extension_missing_payload_flagged(tmp_path: Path, ctype: str, code: str) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [{"kind": "chart", "type": ctype}],
            }
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code=code)
    assert len(issues) == 1


def test_chart_heatmap_with_cells_passes(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [
                    {
                        "kind": "chart",
                        "type": "heatmap",
                        "cells": [[1, 2], [3, 4]],
                    }
                ],
            }
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="chart-heatmap-missing-cells")
    assert len(issues) == 0


def test_chart_gauge_with_value_and_max_passes(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [{"kind": "chart", "type": "gauge", "value": 62, "max": 100}],
            }
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="chart-gauge-missing-fields")
    assert len(issues) == 0


def test_chart_histogram_with_bins_passes(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [
                    {
                        "kind": "chart",
                        "type": "histogram",
                        "bins": [{"lo": 0, "hi": 10, "count": 3}, {"lo": 10, "hi": 20, "count": 7}],
                    }
                ],
            }
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="chart-histogram-missing-bins")
    assert len(issues) == 0


def test_chart_treemap_with_tree_passes(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [
                    {
                        "kind": "chart",
                        "type": "treemap",
                        "tree": [
                            {"label": "A", "value": 40},
                            {"label": "B", "value": 30},
                        ],
                    }
                ],
            }
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="chart-treemap-missing-tree")
    assert len(issues) == 0


def test_chart_calendar_heatmap_with_date_values_passes(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [
                    {
                        "kind": "chart",
                        "type": "calendar-heatmap",
                        "year": 2026,
                        "date_values": {"2026-01-01": 4, "2026-06-15": 9},
                    }
                ],
            }
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="chart-calendar-missing-date-values")
    assert len(issues) == 0


# ---------- duplicate anchors ----------


def test_duplicate_section_ids_flagged(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {"kind": "section", "id": "dup", "title": "A", "blocks": []},
            {"kind": "section", "id": "dup", "title": "B", "blocks": []},
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="duplicate-anchor")
    assert len(issues) == 1


# ---------- forbidden prose ----------


def test_round_breadcrumb_in_lead_flagged(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "lead": "Fixed in round 3 — see prior notes.",
                "blocks": [],
            },
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="process-breadcrumb")
    assert len(issues) == 1
    assert issues[0]["severity"] == "warning"


def test_round_breadcrumb_in_inline_text_flagged(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [
                    {
                        "kind": "paragraph",
                        "content": [
                            "See ",
                            {"kind": "code", "text": "round-5"},
                            " for context.",
                        ],
                    },
                ],
            },
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="process-breadcrumb")
    assert len(issues) == 1


class TestAPageWhoseSubjectIsAHistory:
    """The rule scoped itself by who WROTE the prose, which is the wrong
    question for a report.

    `process-breadcrumb` exempted pages materialised from repo markdown
    (README, CHANGELOG and friends) because the kit does not own that
    prose. A hand-authored measurement report correcting an earlier
    round is owned by its author and is still not kit documentation, so
    it had no escape: every sentence citing the round it corrects raised
    a warning and `oku check --strict` exited 1. Observed at 29 warnings
    on one document, all on correct prose, where the only way past the
    gate was to rewrite each citation into a date and lose the reference
    the reader needs.

    `documents_history: true` says what the page IS. It exempts this one
    rule on this one page — deliberately not folded into `skip_prose`,
    which would have taken `placeholder-text` with it, and deliberately
    not a kit.json switch, which would exempt pages written later from a
    file nobody opens while writing prose.
    """

    REPORT = (
        "---\ntitle: Breadcrumb repro\n"
        "summary: A measurement report citing a dated prior report by round number.\n"
        "{flag}---\n\n## Findings {{#f}}\n\n"
        "The round 3 report measured 2.5x more compactions. This document corrects it.\n"
    )

    def _check(self, tmp_path: Path, body: str) -> list[dict]:
        (tmp_path / "kit.json").write_text('{"name":"probe"}', encoding="utf-8")
        src = tmp_path / "report.md"
        src.write_text(body, encoding="utf-8")
        page = cli._page_from_source_file(src)
        assert page is not None
        return cli.check_pages([(src, page)], tmp_path)

    def test_the_citation_is_flagged_without_the_flag(self, tmp_path: Path) -> None:
        """The control. Every assertion below is an absence, and would
        hold on a page the rule never looked at."""
        issues = _issues_of(self._check(tmp_path, self.REPORT.format(flag="")), code="process-breadcrumb")

        assert len(issues) == 1, issues
        assert issues[0]["severity"] == "warning"

    def test_the_flag_clears_it(self, tmp_path: Path) -> None:
        issues = _issues_of(
            self._check(tmp_path, self.REPORT.format(flag="documents_history: true\n")),
            code="process-breadcrumb",
        )

        assert issues == [], issues

    def test_the_message_names_the_way_out(self, tmp_path: Path) -> None:
        """A warning on correct prose with no named escape is one the
        author works around by deleting the citation."""
        issues = _issues_of(self._check(tmp_path, self.REPORT.format(flag="")), code="process-breadcrumb")

        assert "documents_history" in issues[0]["message"], issues[0]["message"]

    def test_the_flag_is_a_key_the_kit_knows(self, tmp_path: Path) -> None:
        """Front-matter keys come from the schema, so a key added to the
        code and not to `$defs/meta` is one `oku check` calls a typo and
        `oku spec front-matter` cannot print."""
        codes = {
            i["code"] for i in self._check(tmp_path, self.REPORT.format(flag="documents_history: true\n"))
        }

        assert "unknown-meta-key" not in codes, codes
        assert "documents_history" in cli._known_meta_keys()

    def test_a_placeholder_still_fires_under_the_flag(self, tmp_path: Path) -> None:
        """The narrowness is the point. `skip_prose=True` — the seam that
        looks like the fix — turns off every prose rule, and a report is
        still a document someone is writing."""
        body = self.REPORT.format(flag="documents_history: true\n").replace(
            "This document corrects it.", "This document corrects it. TODO: add the second table."
        )
        codes = {i["code"] for i in self._check(tmp_path, body)}

        assert "placeholder-text" in codes, codes
        assert "process-breadcrumb" not in codes, codes

    def test_prose_inside_a_typed_payload_honours_it_too(self, tmp_path: Path) -> None:
        """Two emitters raise this code — a b[] string and prose nested
        in a step body — and an exemption that reached one of them would
        leave the report failing `--strict` for the same sentence in a
        card."""
        body = (
            "---\ntitle: Nested\nsummary: A round citation inside a typed payload.\n"
            "{flag}---\n\n## Findings {#f}\n\n"
            '```oku-step-flow\n{"steps":[{"t":"Compare","b":"The round 3 report measured more."},'
            '{"t":"Correct","b":"This supersedes it."}]}\n```\n'
        )
        before = {i["code"] for i in self._check(tmp_path, body.replace("{flag}", ""))}
        after = {
            i["code"] for i in self._check(tmp_path, body.replace("{flag}", "documents_history: true\n"))
        }

        assert "process-breadcrumb" in before, before
        assert "process-breadcrumb" not in after, after

    def test_strict_goes_from_one_to_zero(self, tmp_path: Path, monkeypatch, capsys) -> None:
        """The statement the report was actually about: the gate."""

        class _Args:
            json = False
            strict = True
            verbose = False
            errors_only = False

        (tmp_path / "kit.json").write_text('{"name":"probe"}', encoding="utf-8")
        src = tmp_path / "report.md"
        monkeypatch.chdir(tmp_path)

        src.write_text(self.REPORT.format(flag=""), encoding="utf-8")
        before = cli.cmd_check(_Args())
        capsys.readouterr()

        src.write_text(self.REPORT.format(flag="documents_history: true\n"), encoding="utf-8")
        after = cli.cmd_check(_Args())
        capsys.readouterr()

        assert before == 1, "the reproduction stopped reproducing"
        assert after == 0, "the exemption did not reach the gate"

    def test_the_flag_survives_a_round_trip(self, tmp_path: Path) -> None:
        """`oku migrate` deletes the source it converted, so a key the
        emitter drops is a page that starts warning again with nothing
        left to compare against."""
        (tmp_path / "kit.json").write_text('{"name":"probe"}', encoding="utf-8")
        src = tmp_path / "report.md"
        src.write_text(self.REPORT.format(flag="documents_history: true\n"), encoding="utf-8")
        page = cli._page_from_source_file(src)

        assert page["m"].get("documents_history") is True, page["m"]
        assert "documents_history: true" in cli.page_to_md(page)


# ---------- glossary / extref resolution ----------


def test_unresolved_glossary_term_flagged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Point KIT_DIR to an empty fixture dir so no term resolves.
    fixture = tmp_path / "kit_empty"
    (fixture / "glossary").mkdir(parents=True)
    (fixture / "extrefs").mkdir(parents=True)
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [
                    {
                        "kind": "paragraph",
                        "content": [{"kind": "glossary-term", "term": "Nonexistent"}],
                    },
                ],
            },
        ],
    }
    issues = cli.check_pages([(tmp_path / "page.json", page)], tmp_path, kit_dir=fixture)
    unresolved = _issues_of(issues, code="unresolved-glossary")
    assert len(unresolved) == 1


def test_an_unresolved_reference_is_reported_on_the_line_it_is_on(tmp_path: Path) -> None:
    """A prose block runs from one typed fence to the next, so its first
    line can be far from the link. The link form used to come back from
    the lint with no line, and the finding sat on the block's first line —
    in an editor, a mark on the heading for a link four lines below it."""
    (tmp_path / ".git").mkdir()
    (tmp_path / "kit.json").write_text('{"name": "t"}', encoding="utf-8")
    (tmp_path / "a.md").write_text(
        "---\ntitle: A\nsummary: a\n---\n\n## A {#a}\n\nFirst.\n\nA [term](#g/nowhere) and [ref](#x/nowhere).\n",
        encoding="utf-8",
    )
    issues = cli.check_pages(cli.find_json_pages(tmp_path), tmp_path)
    lines = {
        i["code"]: i.get("line") for i in issues if i["code"] in ("unresolved-glossary", "unresolved-extref")
    }
    assert lines == {"unresolved-glossary": 10, "unresolved-extref": 10}, issues


def _registry_fixture(tmp_path: Path) -> Path:
    """One central domain, `test`, holding one term."""
    fixture = tmp_path / "kit"
    (fixture / "glossary").mkdir(parents=True)
    (fixture / "extrefs").mkdir(parents=True)
    (fixture / "glossary" / "test.json").write_text(
        json.dumps(
            {
                "domain": "test",
                "version": 1,
                "entries": {"Iceberg": {"en": {"summary": "..."}}},
            }
        )
    )
    return fixture


def _term_page(*terms: str) -> dict:
    return {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [
                    {
                        "kind": "paragraph",
                        "content": [{"kind": "glossary-term", "term": t} for t in terms],
                    },
                ],
            },
        ],
    }


def test_known_glossary_term_passes(tmp_path: Path) -> None:
    """A term resolves when its domain is ACTIVE. The kit.json is the
    part that used to be missing from this test: without it the check
    resolved against every file on disk while the runtime, which walks
    `kit.domains`, resolved nothing at all."""
    fixture = _registry_fixture(tmp_path)
    (tmp_path / "kit.json").write_text(json.dumps({"domains": ["test"]}), encoding="utf-8")
    page = {
        "kind": "page",
        "title": "T",
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [
                    {
                        "kind": "paragraph",
                        "content": [{"kind": "glossary-term", "term": "iceberg"}],
                    },
                ],
            },
        ],
    }
    issues = cli.check_pages([(tmp_path / "page.json", page)], tmp_path, kit_dir=fixture)
    assert _issues_of(issues, code="unresolved-glossary") == []


def test_a_project_local_entry_resolves(tmp_path: Path) -> None:
    """The documented way to add a term — `docs/glossary.md` shows
    `"glossary": {"data-platforms": {"OurInternalTerm": …}}` in kit.json
    — was reported `unresolved-glossary` by the check and failed
    `--strict`. The runtime merges those entries over the central file;
    the check never opened kit.json."""
    fixture = _registry_fixture(tmp_path)
    (tmp_path / "kit.json").write_text(
        json.dumps(
            {
                "domains": ["test"],
                "glossary": {"test": {"OurInternalTerm": {"en": {"def": "Defined in this project only."}}}},
            }
        ),
        encoding="utf-8",
    )
    issues = cli.check_pages(
        [(tmp_path / "page.json", _term_page("OurInternalTerm", "Iceberg"))], tmp_path, kit_dir=fixture
    )
    assert _issues_of(issues, code="unresolved-glossary") == []


def test_a_term_from_an_inactive_domain_is_named_with_its_domain(tmp_path: Path) -> None:
    """The opposite direction. `resolveGlossary` walks `kit.domains` and
    nothing else, so a term from a domain the project never activated
    renders as an unknown-entry card — and the check used to pass it.
    The message names the domain rather than suggesting a respelling of
    a reference that is spelled right."""
    fixture = _registry_fixture(tmp_path)
    (tmp_path / "kit.json").write_text(json.dumps({"domains": ["other"]}), encoding="utf-8")
    issues = _issues_of(
        cli.check_pages([(tmp_path / "page.json", _term_page("Iceberg"))], tmp_path, kit_dir=fixture),
        code="unresolved-glossary",
    )
    assert len(issues) == 1, issues
    assert "`test` registry" in issues[0]["message"]
    assert "does not activate" in issues[0]["message"]
    assert "Did you mean" not in issues[0]["message"]


def test_a_local_entry_in_an_inactive_domain_is_still_unreachable(tmp_path: Path) -> None:
    """The merge in chrome.js puts a local entry into `kit.glossary[d]`
    whatever `d` is, and the lookup then never visits `d`. The check
    mirrors the lookup, not the merge."""
    fixture = _registry_fixture(tmp_path)
    (tmp_path / "kit.json").write_text(
        json.dumps(
            {
                "domains": ["test"],
                "glossary": {"dormant": {"Sleeper": {"en": {"def": "in a domain nobody activated"}}}},
            }
        ),
        encoding="utf-8",
    )
    issues = _issues_of(
        cli.check_pages([(tmp_path / "page.json", _term_page("Sleeper"))], tmp_path, kit_dir=fixture),
        code="unresolved-glossary",
    )
    assert len(issues) == 1, issues


def _island_page(*lines: str) -> dict:
    """A markdown page whose body is one HTML island holding `lines` —
    the form docs/glossary.md prints for a qualified reference."""
    return {
        "k": "page",
        "t": "T",
        "m": {"summary": "s"},
        "b": ["## S {#s}", "<p>\n" + "\n".join(lines) + "\n</p>"],
    }


def _two_domain_fixture(tmp_path: Path) -> Path:
    """Central `test` holds Iceberg; central `other` holds Spark."""
    fixture = _registry_fixture(tmp_path)
    (fixture / "glossary" / "other.json").write_text(
        json.dumps({"domain": "other", "version": 1, "entries": {"Spark": {"en": {"summary": "..."}}}})
    )
    return fixture


class TestTheElementFormInsideAnIsland:
    """The link form carries the id alone, so a QUALIFIED reference —
    `in="…"` to pin one domain — is written as the element itself inside
    an HTML island, which is what docs/glossary.md shows. The check read
    the link form and nothing else: an island naming a term that exists
    nowhere, or restricting the lookup to a domain the project never
    activated, passed `--strict` and rendered as an unknown-entry card.
    Measured before the fix, in both delivery modes."""

    def test_an_unknown_term_in_an_island_is_reported_on_its_line(self, tmp_path: Path) -> None:
        """A file-backed page rather than a dict, because the line is the
        point: a link-form reference is found again in the source after
        the fact, an element in an island is reported from the line the
        walk was on. An in-memory page has no line map to convert."""
        fixture = _registry_fixture(tmp_path)
        (tmp_path / "kit.json").write_text(json.dumps({"domains": ["test"]}), encoding="utf-8")
        src = tmp_path / "page.md"
        src.write_text(
            "---\ntitle: T\nsummary: s\n---\n\n## S {#s}\n\n<p>\n"
            'Two: <glossary-term term="Iceberg">Iceberg</glossary-term> and\n'
            '<glossary-term term="Nonesuch">Nonesuch</glossary-term>.\n</p>\n',
            encoding="utf-8",
        )
        page = cli._page_from_source_file(src)
        # Under the virtual `.json` path the walker uses: the block line
        # map is keyed by it, and `_locate` maps it back to the `.md`.
        issues = _issues_of(
            cli.check_pages([(cli._synth_json_path(src), page)], tmp_path, kit_dir=fixture),
            code="unresolved-glossary",
        )
        assert [i["where"].split("#g/")[1] for i in issues] == ["Nonesuch"], issues
        assert issues[0]["path"] == src
        assert issues[0]["line"] == 10, issues

    def test_in_restricts_the_lookup_to_one_domain(self, tmp_path: Path) -> None:
        """Both domains are active, so the unqualified lookup finds Spark
        in the second. `in="test"` pins the first, where Spark is not,
        and the message names where it IS rather than respelling it."""
        fixture = _two_domain_fixture(tmp_path)
        (tmp_path / "kit.json").write_text(json.dumps({"domains": ["test", "other"]}), encoding="utf-8")
        page = _island_page(
            '<glossary-term term="Spark" in="other">ok</glossary-term>',
            '<glossary-term term="Spark" in="test">pinned wrong</glossary-term>',
            '<glossary-term term="Spark">unqualified</glossary-term>',
        )
        issues = _issues_of(
            cli.check_pages([(tmp_path / "page.json", page)], tmp_path, kit_dir=fixture),
            code="unresolved-glossary",
        )
        assert len(issues) == 1, issues
        assert issues[0]["where"].endswith('#g/Spark in="test"'), issues
        assert "It is in the `other` registry" in issues[0]["message"]
        assert "Did you mean" not in issues[0]["message"]

    def test_in_naming_a_domain_nothing_reaches_says_so(self, tmp_path: Path) -> None:
        """`resolveGlossary` visits `kit.glossary[in]`, which is empty for
        a domain that was never fetched, never bundled and never added to
        locally. That is a different failure from "not found", and the
        message says which."""
        fixture = _registry_fixture(tmp_path)
        (tmp_path / "kit.json").write_text(json.dumps({"domains": ["test"]}), encoding="utf-8")
        page = _island_page('<glossary-term term="Iceberg" in="chemistry">x</glossary-term>')
        issues = _issues_of(
            cli.check_pages([(tmp_path / "page.json", page)], tmp_path, kit_dir=fixture),
            code="unresolved-glossary",
        )
        assert len(issues) == 1, issues
        assert "neither activates nor adds entries to" in issues[0]["message"]

    def test_in_reaches_a_local_entry_in_a_domain_the_project_does_not_activate(self, tmp_path: Path) -> None:
        """The loader merges kit.json's own entries into `kit.glossary[d]`
        whatever `domains` says, and `in` bypasses `domains`. So this
        resolves at runtime, and the check mirrors the lookup — the
        mirror is the rule, not an opinion about whether it should."""
        fixture = _registry_fixture(tmp_path)
        (tmp_path / "kit.json").write_text(
            json.dumps(
                {
                    "domains": ["test"],
                    "glossary": {"dormant": {"Sleeper": {"en": {"def": "reachable only by name"}}}},
                }
            ),
            encoding="utf-8",
        )
        page = _island_page('<glossary-term term="Sleeper" in="dormant">x</glossary-term>')
        issues = cli.check_pages([(tmp_path / "page.json", page)], tmp_path, kit_dir=fixture)
        assert _issues_of(issues, code="unresolved-glossary") == []

    def test_a_tag_that_is_code_is_a_sample(self, tmp_path: Path) -> None:
        """This repo's own glossary page names `<glossary-term …>` inside
        a code span, and a `<pre>` in an island is the documented way to
        show one. Neither is a reference."""
        fixture = _registry_fixture(tmp_path)
        (tmp_path / "kit.json").write_text(json.dumps({"domains": ["test"]}), encoding="utf-8")
        page = _island_page(
            'Write `<glossary-term term="Nonesuch">` for a term, or',
            "<pre>",
            '<glossary-term term="Nonesuch" in="chemistry">sample</glossary-term>',
            "</pre>",
        )
        issues = cli.check_pages([(tmp_path / "page.json", page)], tmp_path, kit_dir=fixture)
        assert _issues_of(issues, code="unresolved-glossary") == [], issues

    def test_an_ext_ref_element_is_read_the_same_way(self, tmp_path: Path) -> None:
        fixture = _registry_fixture(tmp_path)
        (fixture / "extrefs" / "test.json").write_text(
            json.dumps(
                {
                    "domain": "test",
                    "version": 1,
                    "entries": {"Spec": {"en": {"name": "Spec", "summary": "s", "link": "https://x.test"}}},
                }
            )
        )
        (tmp_path / "kit.json").write_text(json.dumps({"domains": ["test"]}), encoding="utf-8")
        page = _island_page(
            '<ext-ref name="Spec">ok</ext-ref> <ext-ref name="Nowhere" in="test">gone</ext-ref>',
        )
        issues = _issues_of(
            cli.check_pages([(tmp_path / "page.json", page)], tmp_path, kit_dir=fixture),
            code="unresolved-extref",
        )
        assert [i["where"].split("#x/")[1] for i in issues] == ['Nowhere in="test"'], issues


def test_without_a_kit_json_nothing_resolves_and_the_message_says_why(tmp_path: Path) -> None:
    """`kit.domains` defaults to an empty list, so a project that never
    wrote a kit.json has every glossary reference render as an
    unknown-entry card under `oku serve`. The check saying "resolved"
    there was the check lying in the direction that hides a broken
    page. It names the cause and, where the term exists somewhere, the
    domain to activate."""
    fixture = _registry_fixture(tmp_path)
    issues = _issues_of(
        cli.check_pages(
            [(tmp_path / "page.json", _term_page("Iceberg", "Nonesuch"))], tmp_path, kit_dir=fixture
        ),
        code="unresolved-glossary",
    )
    assert [i["where"].split("#g/")[1] for i in issues] == ["Iceberg", "Nonesuch"], issues
    assert "no kit.json declares `domains`" in issues[0]["message"]
    assert "It is in the `test` registry" in issues[0]["message"]
    assert "It is in" not in issues[1]["message"]


def test_multi_word_markdown_refs_are_collected(tmp_path: Path) -> None:
    """Registry ids carry spaces ("Iceberg paper", "Time travel"). The
    reference scanner used to match `[\\w-]+` only, so a multi-word
    reference was never collected — an unresolved one passed check in
    silence, and that is most of the registry."""
    fixture = tmp_path / "kit_empty"
    (fixture / "glossary").mkdir(parents=True)
    (fixture / "extrefs").mkdir(parents=True)
    page = {
        "k": "page",
        "t": "T",
        "b": ["## S {#s}\n\nSee [the paper](#x/Iceberg paper) and [travel](#g/Time travel).\n"],
    }
    issues = cli.check_pages([(tmp_path / "page.json", page)], tmp_path, kit_dir=fixture)
    x = _issues_of(issues, code="unresolved-extref")
    assert len(x) == 1 and "Iceberg paper" in x[0]["where"], x
    g = _issues_of(issues, code="unresolved-glossary")
    assert len(g) == 1 and "Time travel" in g[0]["where"], g


# ---------- stray demo pages ----------


def test_stray_demo_filename_flagged(tmp_path: Path) -> None:
    page = {"kind": "page", "title": "T", "blocks": []}
    issues = cli.check_pages([(tmp_path / "table-demo.json", page)], tmp_path)
    stray = _issues_of(issues, code="stray-demo")
    assert len(stray) == 1
    assert stray[0]["severity"] == "error"


def test_markdown_demo_filename_is_allowed(tmp_path: Path) -> None:
    page = {"kind": "page", "title": "T", "blocks": []}
    issues = cli.check_pages([(tmp_path / "markdown-demo.json", page)], tmp_path)
    assert _issues_of(issues, code="stray-demo") == []


# ---------- metadata nudges ----------


def test_missing_summary_is_info(tmp_path: Path) -> None:
    page = {"kind": "page", "title": "T", "blocks": []}
    issues = cli.check_pages([(tmp_path / "p.json", page)], tmp_path)
    summary = _issues_of(issues, code="no-summary")
    assert len(summary) == 1
    assert summary[0]["severity"] == "info"


def test_no_summary_skipped_for_materialised_pages(tmp_path: Path) -> None:
    """Materialised repo markdown (README & friends — no front-matter)
    can't carry meta.summary; the nudge applies to authored pages only."""
    materialised = {
        "k": "page",
        "t": "README",
        "m": {"_materialised_by": "oku-init"},
        "b": ["intro prose"],
    }
    authored = {"k": "page", "t": "T", "b": ["intro prose"]}
    issues = _run(materialised, tmp_path=tmp_path)
    assert _issues_of(issues, code="no-summary") == []
    issues = _run(authored, tmp_path=tmp_path)
    assert len(_issues_of(issues, code="no-summary")) == 1


def test_code_block_without_language_is_info(tmp_path: Path) -> None:
    page = {
        "kind": "page",
        "title": "T",
        "meta": {"summary": "..."},
        "blocks": [
            {
                "kind": "section",
                "id": "s",
                "title": "S",
                "blocks": [{"kind": "code", "source": "foo"}],
            },
        ],
    }
    issues = _issues_of(_run(page, tmp_path=tmp_path), code="code-no-language")
    assert len(issues) == 1


# ---------- end-to-end against the live repo ----------


def test_project_docs_pass_check_strict(repo_root: Path) -> None:
    """The kit's own docs must pass `oku check --strict`.

    This is the canonical regression net for the oku skill's
    auto-verify step: the kit's own dogfooding must remain clean."""
    import importlib

    importlib.reload(cli)  # ensure fresh schema cache for the run
    pages = cli.find_json_pages(repo_root)
    assert pages, "Expected to find at least one page-JSON under repo_root"
    issues = cli.check_pages(pages, repo_root)
    errors = [i for i in issues if i["severity"] == "error"]
    warnings = [i for i in issues if i["severity"] == "warning"]
    assert errors == [], f"Doctree has errors: {errors}"
    assert warnings == [], f"Doctree has warnings (run `oku check`): {warnings}"


# ---------- find_unparseable_json + cmd_check JSON-parse hard-fail ----------
#
# Regression net for an actual incident: design-review.json silently
# disappeared from the site nav for a session because a single missing
# comma made json.loads raise — find_json_pages caught it and dropped
# the page without surfacing the error. We now scan separately and
# fold parse failures into the issue stream as `json-parse-failed`
# errors. The tests below pin that behaviour.


def test_find_unparseable_json_returns_bad_file(tmp_path: Path) -> None:
    """A page-shaped .json with a syntax error must surface from
    find_unparseable_json so cmd_check can promote it to a hard error."""
    bad = tmp_path / "page-broken.json"
    # Missing comma between two object literals — same shape as the
    # incident that hid design-review.html.
    bad.write_text(
        '{"kind": "page", "title": "T", "blocks": [{"kind": "paragraph"} {"kind": "paragraph"}]}',
        encoding="utf-8",
    )
    out = cli.find_unparseable_json(tmp_path)
    paths = [str(p) for p, _ in out]
    assert str(bad) in paths
    # Error message should be specific, not generic.
    err_for_bad = next(err for p, err in out if p == bad)
    assert "line" in err_for_bad.lower()


def test_find_unparseable_json_skips_sidecars(tmp_path: Path) -> None:
    """site-manifest.json / package.json / tsconfig.json are NOT page
    sources and belong to other tools; the scanner must not surface
    parse errors in them. (User-authored pages fail loud; a framework
    sidecar that happens to sit beside a docs tree stays quiet.)

    `kit.json` is the exception, and it is on the other side of the
    line: it is the kit's OWN config, every reader of it catches
    JSONDecodeError and returns a default, so a trailing comma in it
    silently reverts the accent, the domains, the languages and the
    reader placeholders for the whole tree. See the case below.
    """
    (tmp_path / "package.json").write_text("{ bad", encoding="utf-8")
    (tmp_path / "tsconfig.json").write_text("{ bad", encoding="utf-8")
    (tmp_path / "site-manifest.json").write_text("{ bad", encoding="utf-8")
    (tmp_path / "real-page.json").write_text(
        '{"kind": "page", "title": "ok", "blocks": []}', encoding="utf-8"
    )
    out = cli.find_unparseable_json(tmp_path)
    assert out == [], f"Expected no findings for sidecars, got: {out}"


def test_find_unparseable_json_reports_a_malformed_kit_json(tmp_path: Path) -> None:
    """The one sidecar that is not somebody else's file."""
    (tmp_path / "kit.json").write_text("{ bad json", encoding="utf-8")
    assert [p.name for p, _ in cli.find_unparseable_json(tmp_path)] == ["kit.json"]


def test_find_unparseable_json_returns_empty_when_clean(tmp_path: Path) -> None:
    (tmp_path / "page.json").write_text('{"kind": "page", "title": "T", "blocks": []}', encoding="utf-8")
    assert cli.find_unparseable_json(tmp_path) == []


class TestAJsonThatWillNotParse:
    """A `.json` that will not parse is reported everywhere, and its
    severity follows what can be KNOWN.

    Two defects, and the second is why the first could not simply be
    fixed. `oku build` never ran this scan: `find_json_pages` catches
    JSONDecodeError and moves on, so a legacy page with a trailing
    comma — with its own `.html` stub beside it — was dropped from the
    site, the nav, the manifest and the search index, and the build
    printed `Doctree check: 1 page(s) clean` and exited 0. And the
    severity was `error` for EVERY unparseable `.json`, which a real
    tree is full of: measured on a research tree of 73 markdown pages,
    104 `.json` files, three of them saved HTTP error responses kept
    deliberately as evidence. Making the build honour the scan without
    fixing the severity would have refused to build that site over
    files that were never in it.

    A file that will not parse cannot be shape-tested, and shape is
    what `_is_page` decides page-ness by. Two facts survive that: the
    name `kit.json`, and an `.html` stub of the same stem.
    """

    class _Args:
        json = False
        strict = False
        verbose = False
        errors_only = False
        fix = False

    @staticmethod
    def _page(dirpath: Path, stem: str = "good") -> None:
        (dirpath / f"{stem}.md").write_text(
            f"---\ntitle: {stem}\nsummary: Fine.\n---\n\n## Bir {{#bir}}\n\nProse.\n", encoding="utf-8"
        )

    @staticmethod
    def _broken(dirpath: Path, name: str) -> Path:
        p = dirpath / name
        p.write_text('{"kind": "page", "title": "T", "blocks": [] "extra": "bad"}', encoding="utf-8")
        return p

    def test_a_broken_page_beside_its_stub_is_an_error(self, tmp_path, capsys, monkeypatch) -> None:
        monkeypatch.chdir(tmp_path)
        self._page(tmp_path)
        self._broken(tmp_path, "legacy.json")
        (tmp_path / "legacy.html").write_text("<!doctype html><html></html>", encoding="utf-8")
        rc = cli.cmd_check(self._Args())
        out = capsys.readouterr().out
        assert rc == 1, "a stub names this file as a page, so a page is missing from the build"
        assert "json-parse-failed" in out and "legacy.json" in out
        assert "legacy.html" in out, "the message has to say which page went"

    def test_a_json_nothing_claims_as_a_page_is_a_warning(self, tmp_path, capsys, monkeypatch) -> None:
        """An evidence file, a fixture, a saved response. The tool
        cannot know it was meant to be a page, so it does not say so —
        and it does not refuse to build a site over it."""
        monkeypatch.chdir(tmp_path)
        self._page(tmp_path)
        self._broken(tmp_path, "saved-response.json")
        rc = cli.cmd_check(self._Args())
        out = capsys.readouterr().out
        assert rc == 0
        assert "json-parse-failed" in out and "saved-response.json" in out

    def test_and_strict_still_fails_on_it(self, tmp_path, capsys, monkeypatch) -> None:
        monkeypatch.chdir(tmp_path)
        self._page(tmp_path)
        self._broken(tmp_path, "saved-response.json")
        args = self._Args()
        args.strict = True
        assert cli.cmd_check(args) == 1
        assert "json-parse-failed" in capsys.readouterr().out

    def test_a_broken_kit_json_is_an_error_by_its_name(self, tmp_path, capsys, monkeypatch) -> None:
        """No stub can vouch for kit.json and it needs none: a
        malformed one reverts the accent, the domains, the languages
        and the reader placeholders for the whole tree, in silence."""
        monkeypatch.chdir(tmp_path)
        self._page(tmp_path)
        (tmp_path / "kit.json").write_text('{"languages": ["tr","en"],}', encoding="utf-8")
        assert cli.cmd_check(self._Args()) == 1
        assert "json-parse-failed" in capsys.readouterr().out

    def test_the_build_runs_the_same_scan_and_refuses(self, tmp_path, capsys, monkeypatch) -> None:
        """The defect itself. Before this, the build reported the
        pages that SURVIVED discovery and said nothing about the one
        that did not."""
        monkeypatch.chdir(tmp_path)
        self._page(tmp_path)
        self._broken(tmp_path, "legacy.json")
        (tmp_path / "legacy.html").write_text("<!doctype html><html></html>", encoding="utf-8")
        rc = cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True))
        out = capsys.readouterr().out
        assert rc != 0, "the build shipped a tree with a page missing from it"
        assert "json-parse-failed" in out
        assert not (tmp_path / "dist" / "standalone" / "legacy.html").exists()

    def test_the_build_still_ships_over_a_json_that_is_not_a_page(
        self, tmp_path, capsys, monkeypatch
    ) -> None:
        """The other half, and the reason the severity rule exists: a
        tree that keeps data beside its pages still builds."""
        monkeypatch.chdir(tmp_path)
        self._page(tmp_path)
        self._broken(tmp_path, "saved-response.json")
        rc = cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True))
        assert rc == 0, capsys.readouterr().out
        assert (tmp_path / "dist" / "standalone" / "good.html").exists()

    def test_a_fix_does_not_lose_what_it_did_not_fix(self, tmp_path, capsys, monkeypatch) -> None:
        """`--fix` checked the tree again after rewriting and left this scan
        out of the second look: exit 0 over a kit.json that does not parse."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".git").mkdir()
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "x.py").write_text("x = 1\n", encoding="utf-8")
        self._page(tmp_path)
        with (tmp_path / "good.md").open("a", encoding="utf-8") as fh:
            fh.write("\nSee `src/x.py`.\n")
        (tmp_path / "kit.json").write_text('{"name": "P",}', encoding="utf-8")
        args = self._Args()
        args.fix = True
        assert cli.cmd_check(args) == 1
        out = capsys.readouterr().out
        assert "rewrote 1 path(s)" in out and "json-parse-failed" in out

    def test_the_build_refuses_a_source_its_json_shadows(self, tmp_path, capsys, monkeypatch) -> None:
        """`oku check` calls it an error; the build drew the old page and
        said the tree was clean."""
        monkeypatch.chdir(tmp_path)
        self._page(tmp_path)
        (tmp_path / "good.json").write_text('{"k":"page","t":"Old","m":{},"b":["## Old"]}', encoding="utf-8")
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 1
        assert "shadowed-source" in capsys.readouterr().out
        assert not (tmp_path / "dist").exists()

    def test_a_reference_link_to_a_missing_page_is_reported(self, tmp_path, capsys, monkeypatch) -> None:
        """`[words][label]` goes where its definition says, and only the
        inline spelling was ever resolved."""
        monkeypatch.chdir(tmp_path)
        self._page(tmp_path)
        with (tmp_path / "good.md").open("a", encoding="utf-8") as fh:
            fh.write("\nSee [it][z] and [that][y].\n\n[z]: nowhere.md\n[y]: good.md\n")
        cli.cmd_check(self._Args())
        out = capsys.readouterr().out
        assert "unresolved-link" in out and "nowhere.md" in out
        assert "good.md)" not in out


# ---------- find_kit_json placement priority ----------
#
# kit.json belongs next to the docs root per the schema description.
# A prior fix accidentally moved it to the project root; that worked
# for `oku build` but broke `oku serve` against the source tree
# because chrome.js resolves kit.json from /docs/ (the parent of
# _oku/). find_kit_json probes docs/ first, falls back to root, so
# both authoring locations work and both serve paths succeed.


def test_find_kit_json_prefers_docs_subdir(tmp_path: Path) -> None:
    """When kit.json sits at docs/kit.json AND root/kit.json, the
    docs/ copy wins. This is the canonical home per the schema."""
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "kit.json").write_text('{"name": "docs-copy"}', encoding="utf-8")
    (tmp_path / "kit.json").write_text('{"name": "root-copy"}', encoding="utf-8")
    p = cli.find_kit_json(tmp_path)
    assert p is not None
    assert p == docs / "kit.json"
    # And the contents reflect the docs/ copy, not the root one.
    import json as _json

    assert _json.loads(p.read_text(encoding="utf-8"))["name"] == "docs-copy"


def test_find_kit_json_falls_back_to_root(tmp_path: Path) -> None:
    """When only root/kit.json exists (legacy authoring location,
    or a project where root IS the docs root), the helper returns
    that path."""
    (tmp_path / "kit.json").write_text('{"name": "root-only"}', encoding="utf-8")
    p = cli.find_kit_json(tmp_path)
    assert p == tmp_path / "kit.json"


def test_find_kit_json_returns_none_when_absent(tmp_path: Path) -> None:
    assert cli.find_kit_json(tmp_path) is None


def test_shadowed_source_flagged(tmp_path: Path, repo_root: Path) -> None:
    """A real .json page sitting next to a .md source must be flagged —
    it silently wins discovery and the rendered page stops following
    the source (the stale-global-init incident class)."""
    import subprocess
    import sys

    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "page.md").write_text("---\ntitle: P\n---\n\nbody\n", encoding="utf-8")
    (docs / "page.json").write_text(
        '{"k":"page","t":"P","m":{"summary":"s"},"b":["## S {#s}\\n\\nstale shadow"]}',
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(repo_root / "bin" / "oku"), "check", "--json"],
        cwd=docs,
        capture_output=True,
        text=True,
    )
    assert '"shadowed-source"' in proc.stdout, proc.stdout + proc.stderr
    assert proc.returncode == 1, "shadowed-source must be an error"


# ---------- reference forms (footnotes, reference links) ----------


def test_undefined_footnote_and_link_reference_are_flagged(tmp_path: Path) -> None:
    """Both forms resolve page-wide at render time; an undefined one is
    invisible in the output (it renders as its own source text), so the
    linter is where the author has to hear about it."""
    page = {
        "k": "page",
        "t": "T",
        "b": [
            "## S {#s}\n\nA note[^ok] and a bad one[^missing].\n\n"
            "A [good][site] and a [bad][nope] link.\n\n"
            "[^ok]: defined\n[site]: https://example.com\n"
        ],
    }
    issues = cli.check_pages([(tmp_path / "page.json", page)], tmp_path)
    fn = _issues_of(issues, code="undefined-footnote")
    ln = _issues_of(issues, code="undefined-link-reference")
    assert len(fn) == 1 and "missing" in fn[0]["message"], fn
    assert len(ln) == 1 and "nope" in ln[0]["message"], ln


@pytest.mark.parametrize(
    "sample",
    [
        pytest.param(
            "It prints `Reference link [id][0] has no [0]:\ndefinition, so [id][0] is literal`.",
            id="code-span-across-two-lines",
        ),
        pytest.param(
            "- An entry.\n\n  ````markdown\n  var first = map[id][0];\n  ````",
            id="fence-indented-under-a-list-item",
        ),
        pytest.param(
            "<div id=\"probe\"></div>\n<script>\nvar map = {a: [1]}, id = 'a';\n\n"
            "var first = map[id][0]; // and a[^1]\n</script>",
            id="script-island",
        ),
        pytest.param("<pre>\nmap[id][0]\n</pre>", id="pre-island"),
    ],
)
def test_reference_shaped_code_is_not_a_reference(tmp_path: Path, sample: str) -> None:
    """Program text is not markdown, wherever it is written. The line after
    each sample holds a real undefined reference, so a scan that drops too
    much fails here as well, and its line number must not move."""
    page = {"k": "page", "t": "T", "b": [f"## S {{#s}}\n\n{sample}\n\nA [bad][nope] link.\n"]}
    issues = cli.check_pages([(tmp_path / "page.json", page)], tmp_path)
    refs = _issues_of(issues, code="undefined-link-reference")
    assert [r["message"].split(" has ")[0] for r in refs] == ["Reference link [bad][nope]"], refs
    assert not _issues_of(issues, code="undefined-footnote"), issues
    expected_line = page["b"][0].split("\n").index("A [bad][nope] link.") + 1
    assert refs[0]["where"] == f"b[0] line {expected_line}", refs


# ---------- empty layout payloads ----------


@pytest.mark.parametrize(
    ("kind", "field"),
    [("kpi-grid", "tiles"), ("step-flow", "steps"), ("compare-grid", "cards"), ("chart-grid", "charts")],
)
def test_empty_layout_primitive_is_an_error(tmp_path: Path, kind: str, field: str) -> None:
    """These render to literally nothing — zero height, no message, no
    console warning — so the author sees a gap and has to guess. The
    linter is the only place the mistake can surface."""
    page = {"k": "page", "t": "T", "b": ["## S {#s}\n", {"k": kind, field: []}]}
    issues = cli.check_pages([(tmp_path / "p.json", page)], tmp_path)
    flagged = _issues_of(issues, code=f"empty-{kind}")
    assert len(flagged) == 1 and flagged[0]["severity"] == "error", issues


def test_table_without_rows_is_only_an_info(tmp_path: Path) -> None:
    """A header-only table is a legitimate empty state, so it is a nudge
    rather than an error."""
    page = {"k": "page", "t": "T", "b": ["## S {#s}\n", {"k": "table", "headers": ["a"], "rows": []}]}
    issues = cli.check_pages([(tmp_path / "p.json", page)], tmp_path)
    empty = _issues_of(issues, code="empty-table")
    assert len(empty) == 1 and empty[0]["severity"] == "info"


def test_a_table_with_nothing_in_it_is_an_error(tmp_path: Path) -> None:
    """No columns and no rows renders a `<table>` with nothing inside.

    The header-only case above is a legitimate empty state and stays an
    info; this one cannot be, and at info severity `--strict` could not
    tell the two apart. Found by mutating every typed fence in the doc
    tree and asking which mutations no gate reported.
    """
    page = {"k": "page", "t": "T", "b": ["## S {#s}\n", {"k": "table"}]}
    issues = cli.check_pages([(tmp_path / "p.json", page)], tmp_path)
    empty = _issues_of(issues, code="empty-table")
    assert len(empty) == 1 and empty[0]["severity"] == "error", issues


def test_a_grouped_table_is_not_reported_empty(tmp_path: Path) -> None:
    """Rows live in `rows` OR under `groups[].rows`, and counting only
    the first called every grouped table on the page empty."""
    page = {
        "k": "page",
        "t": "T",
        "b": ["## S {#s}\n", {"k": "table", "headers": ["a"], "groups": [{"t": "G", "rows": [["x"]]}]}],
    }
    issues = cli.check_pages([(tmp_path / "p.json", page)], tmp_path)
    assert _issues_of(issues, code="empty-table") == [], issues


# ---------- link destinations ----------


def _other_page(tmp_path: Path) -> tuple[Path, dict]:
    """A second page carrying exactly one anchor, `#real`."""
    (tmp_path / "other.md").write_text("---\ntitle: Other\n---\n\n## Real {#real}\n\nx\n", encoding="utf-8")
    return tmp_path / "other.json", {"k": "page", "t": "Other", "b": ["## Real {#real}\n\nx\n"]}


@pytest.mark.parametrize(
    ("href", "code"),
    [
        ("#nope", "unresolved-anchor"),
        ("other.md#ghost", "unresolved-anchor"),
        ("other.html#ghost", "unresolved-anchor"),
        ("missing.md", "unresolved-link"),
    ],
)
def test_a_link_that_lands_nowhere_is_reported(tmp_path: Path, href: str, code: str) -> None:
    """Glossary and ext-ref ids were resolved; every other local
    destination was not, so renaming a heading left dead links across
    the tree with nothing to report them.

    `other.md` and `other.html` name the same page — renderLink rewrites
    the first to the second, so both must resolve to the same anchors.
    """
    page = {"k": "page", "t": "A", "b": [f"## S {{#s}}\n\nA [link]({href}) here.\n"]}
    issues = cli.check_pages([(tmp_path / "a.json", page), _other_page(tmp_path)], tmp_path)
    flagged = _issues_of(issues, code=code)
    assert len(flagged) == 1 and flagged[0]["severity"] == "warning", issues


@pytest.mark.parametrize("href", ["#s", "other.md#real", "other.md", "https://example.com#x", "#g/iceberg"])
def test_a_link_that_resolves_is_silent(tmp_path: Path, href: str) -> None:
    """Anything off this origin, and anything the registries own, is not
    this check's business — a linter that cries over an external URL it
    never fetched is one authors switch off."""
    page = {"k": "page", "t": "A", "b": [f"## S {{#s}}\n\nA [link]({href}) here.\n"]}
    issues = cli.check_pages([(tmp_path / "a.json", page), _other_page(tmp_path)], tmp_path)
    assert _issues_of(issues, code="unresolved-anchor") == [], issues
    assert _issues_of(issues, code="unresolved-link") == [], issues


def test_an_href_inside_a_typed_block_is_checked_too(tmp_path: Path) -> None:
    """`compare-grid`'s preview clones the figure after the card's
    anchor, so an href landing nowhere costs a picture, not just a
    click."""
    page = {
        "k": "page",
        "t": "A",
        "b": ["## S {#s}\n", {"k": "compare-grid", "cards": [{"t": "C", "href": "#missing"}]}],
    }
    issues = cli.check_pages([(tmp_path / "a.json", page)], tmp_path)
    flagged = _issues_of(issues, code="unresolved-anchor")
    assert len(flagged) == 1 and "compare-grid" in flagged[0]["where"], issues


def test_a_link_inside_inline_code_is_a_quotation(tmp_path: Path) -> None:
    """Backticks around a link make it a sample of the syntax, not a
    link — the same rule the glossary and ext-ref passes already use."""
    page = {"k": "page", "t": "A", "b": ["## S {#s}\n\nType `[label](#some-id)` to link.\n"]}
    issues = cli.check_pages([(tmp_path / "a.json", page)], tmp_path)
    assert _issues_of(issues, code="unresolved-anchor") == [], issues


# ---------- translation anchor parity ----------


def _bilingual(tmp_path: Path, en_body: str, tr_body: str) -> list[dict]:
    (tmp_path / "kit.json").write_text(
        json.dumps({"languages": ["en", "tr"], "defaultLanguage": "en"}), encoding="utf-8"
    )
    en = {"k": "page", "t": "A", "b": [en_body]}
    tr = {"k": "page", "t": "A", "b": [tr_body]}
    return cli.check_pages([(tmp_path / "a.json", en), (tmp_path / "a.tr.json", tr)], tmp_path)


def test_a_translation_with_different_anchors_is_flagged(tmp_path: Path) -> None:
    """The switch carries the reader's #fragment across, so an id that
    exists on one side only lands them at the top of a page they were
    already deep inside — silently, since both pages render fine alone."""
    issues = _bilingual(
        tmp_path,
        "## Setup {#setup}\n\nx\n",
        "## Kurulum {#kurulum}\n\nx\n",
    )
    flagged = _issues_of(issues, code="translation-anchor-drift")
    assert len(flagged) == 1, issues
    assert flagged[0]["severity"] == "warning"
    assert "setup" in flagged[0]["message"] and "kurulum" in flagged[0]["message"]


def test_the_drift_names_the_original_by_the_file_the_author_has(tmp_path: Path) -> None:
    """A markdown page is checked under a virtual `.json` name, and the
    message built the original's name from that suffix — telling an
    author to compare against `a.json`, a file that does not exist."""
    (tmp_path / "kit.json").write_text(
        json.dumps({"languages": ["en", "tr"], "defaultLanguage": "en"}), encoding="utf-8"
    )
    (tmp_path / "a.md").write_text("---\ntitle: A\n---\n\n## Setup {#setup}\n\nx\n", encoding="utf-8")
    (tmp_path / "a.tr.md").write_text("---\ntitle: A\n---\n\n## Kurulum\n\nx\n", encoding="utf-8")
    issues = cli.check_pages(cli.find_json_pages(tmp_path), tmp_path)
    flagged = _issues_of(issues, code="translation-anchor-drift")
    assert len(flagged) == 1, issues
    assert "differ from a.md" in flagged[0]["message"], flagged[0]["message"]


def test_a_translation_that_pins_the_same_anchors_is_clean(tmp_path: Path) -> None:
    """`slugify` strips non-ASCII, so a Turkish heading cannot produce
    its original's id by accident — it is pinned by hand, and this is
    the check that keeps it pinned."""
    issues = _bilingual(
        tmp_path,
        "## Setup {#setup}\n\nx\n",
        "## Kurulum {#setup}\n\nx\n",
    )
    assert _issues_of(issues, code="translation-anchor-drift") == [], issues


def test_a_monolingual_tree_is_not_paired(tmp_path: Path) -> None:
    """Without a `languages` key nothing here runs, and a page whose
    name merely ends in a dotted word is not a translation."""
    page = {"k": "page", "t": "A", "b": ["## Setup {#setup}\n\nx\n"]}
    other = {"k": "page", "t": "B", "b": ["## Other {#other}\n\nx\n"]}
    issues = cli.check_pages([(tmp_path / "a.json", page), (tmp_path / "a.tr.json", other)], tmp_path)
    assert _issues_of(issues, code="translation-anchor-drift") == [], issues


def test_a_translation_with_no_original_is_not_paired(tmp_path: Path) -> None:
    """`_fold_language_variants` keeps such a page as its own entry for
    the same reason: it is a page, not a translation of anything."""
    (tmp_path / "kit.json").write_text(
        json.dumps({"languages": ["en", "tr"], "defaultLanguage": "en"}), encoding="utf-8"
    )
    orphan = {"k": "page", "t": "A", "b": ["## Kurulum {#kurulum}\n\nx\n"]}
    issues = cli.check_pages([(tmp_path / "solo.tr.json", orphan)], tmp_path)
    assert _issues_of(issues, code="translation-anchor-drift") == [], issues


def test_heading_level_skip_is_flagged(tmp_path: Path) -> None:
    """The outline is what a screen reader announces and what the TOC
    nests by, so h2 → h4 is a structural defect. Levels are tracked
    across the whole page: a typed fence starts a new b[] string, and
    the heading before it still counts."""
    page = {
        "k": "page",
        "t": "T",
        "b": [
            "## A {#a}\n\nprose\n",
            {"k": "kpi-grid", "tiles": [{"num": "1", "label": "x"}]},
            "#### D {#d}\n\nprose\n",
        ],
    }
    issues = cli.check_pages([(tmp_path / "p.json", page)], tmp_path)
    skips = _issues_of(issues, code="heading-level-skip")
    assert len(skips) == 1 and "h2 → h4" in skips[0]["message"], issues


def test_heading_levels_in_order_pass(tmp_path: Path) -> None:
    page = {"k": "page", "t": "T", "b": ["## A {#a}\n\nx\n\n### B {#b}\n\ny\n\n#### C {#c}\n\nz\n"]}
    issues = cli.check_pages([(tmp_path / "p.json", page)], tmp_path)
    assert _issues_of(issues, code="heading-level-skip") == []


class TestATypedFenceInsideAnIsland:
    """An island holding a typed fence closes like any other one.

    A typed fence is LIFTED to its own `b[]` entry — which is what gets
    it validated, drawn by a typed renderer and marked on the rail — and
    that cuts the surrounding markdown in two. The island audit walked
    each `b[]` string from an empty stack, so a `<details>` opened before
    the fence and closed after it was reported as never closed, at ERROR
    severity, which refused to build every other page in the tree as
    well. The tags were balanced and both sat at column 0; replacing the
    typed fence with a ```bash fence and changing nothing else made the
    page clean, which is what said the fence was the variable.

    The renderer carries the same state across the same boundary
    (`emitMarkdown`'s `carry`), and the two describe one document, so
    they have to draw the line in the same place. `browser/
    test_html_island_spans_blank_lines.py::test_a_typed_block_between_the
    _tags_lands_inside_the_island` is the other half.
    """

    HEAD = "---\ntitle: Island\nsummary: An island with a fence in it.\n---\n\n"

    def _check(self, tmp_path: Path, body: str) -> list[dict]:
        (tmp_path / "kit.json").write_text('{"name":"probe"}', encoding="utf-8")
        src = tmp_path / "island.md"
        src.write_text(self.HEAD + body, encoding="utf-8")
        page = cli._page_from_source_file(src)
        assert page is not None
        return cli.check_pages([(src, page)], tmp_path)

    CLOSED = (
        "## S {#s}\n\n"
        '<details class="card"><summary>Open me</summary>\n\n'
        "Prose inside.\n\n"
        '```oku-insight\n{"b":"A typed fence living inside an island."}\n```\n\n'
        "</details>\n\n"
        "After the island.\n"
    )

    def test_an_island_closed_after_the_fence_is_clean(self, tmp_path: Path) -> None:
        assert _issues_of(self._check(tmp_path, self.CLOSED), code="island-unclosed") == []

    def test_a_plain_fence_was_always_clean(self, tmp_path: Path) -> None:
        """The control that isolated the defect: same island, a fence
        that does not lift. It passed before the fix and must still."""
        body = self.CLOSED.replace(
            '```oku-insight\n{"b":"A typed fence living inside an island."}\n```',
            "```bash\necho hi\n```",
        )
        assert _issues_of(self._check(tmp_path, body), code="island-unclosed") == []

    def test_an_island_that_never_closes_is_still_an_error(self, tmp_path: Path) -> None:
        """The half that must NOT be silenced. Carrying the stack across
        blocks makes the check stop crying wolf; it must still bite when
        the tag really is missing, and name the line that opened it."""
        body = self.CLOSED.replace("</details>\n\n", "")
        issues = _issues_of(self._check(tmp_path, body), code="island-unclosed")
        assert len(issues) == 1, issues
        assert issues[0]["severity"] == "error"
        assert "details" in issues[0]["message"]

        # The line must be the one that OPENED the island, and it must be
        # the same line the check reports for the same island with no
        # fence in it at all. Asserted against that control rather than
        # against a literal, because the two differ only in whether the
        # stack was carried — which is exactly what could shift the
        # number without anyone noticing.
        plain = self.CLOSED.replace(
            '```oku-insight\n{"b":"A typed fence living inside an island."}\n```\n\n', ""
        ).replace("</details>\n\n", "")
        control = _issues_of(self._check(tmp_path, plain), code="island-unclosed")
        assert len(control) == 1, control
        assert issues[0]["line"] == control[0]["line"], (issues[0], control[0])

    def test_an_island_open_across_a_heading_is_still_an_error(self, tmp_path: Path) -> None:
        """`##` ends the run of blocks the renderer emits in one pass, so
        an island still open there does not reach its own closing tag
        either — and the renderer clears its stack at the same boundary."""
        body = self.CLOSED.replace("</details>\n\n", "## T {#t}\n\n")
        issues = _issues_of(self._check(tmp_path, body), code="island-unclosed")
        assert len(issues) == 1, issues
        assert issues[0]["severity"] == "error"
        assert "## T" in issues[0]["message"]

    def test_two_fences_and_a_nested_island_stay_clean(self, tmp_path: Path) -> None:
        """The stack is a stack: an island inside an island, with a fence
        on either side of the inner one's middle, closes in order."""
        body = (
            "## S {#s}\n\n"
            '<div class="okt-card">\n\n'
            "<details><summary>Inner</summary>\n\n"
            "Prose.\n\n"
            '```oku-insight\n{"b":"One."}\n```\n\n'
            "Between.\n\n"
            '```oku-insight\n{"b":"Two."}\n```\n\n'
            "</details>\n\n"
            "</div>\n\n"
            "After everything.\n"
        )
        assert _issues_of(self._check(tmp_path, body), code="island-unclosed") == []


class TestACodeFenceNamesAGrammarTheKitCarries:
    """`oku check` says when a code block will render as plain text.

    The kit vendors Prism's grammars and points the autoloader at that
    directory, which takes ONE base — so a grammar that is not there
    cannot fall back to the CDN per language. Measured before this rule
    existed: a ```hcl fence produced one `net::ERR_FILE_NOT_FOUND` in the
    reader's console, a block with zero syntax tokens, and a clean
    `oku check`.

    The vendor directory is a fixture here rather than the machine's.
    Whether `hcl` happens to be cached is a property of whoever built
    what last, and a rule about what a page will do must not depend on
    it.
    """

    HEAD = "---\ntitle: Fences\nsummary: A page with code blocks.\n---\n\n"

    def _check(self, tmp_path: Path, body: str, *, vendored: list[str] | None, monkeypatch) -> list[dict]:
        vendor = tmp_path / "vendor"
        if vendored is not None:
            (vendor / "prism" / "components").mkdir(parents=True)
            (vendor / "prism" / "prism.min.js").write_text("/* core */", encoding="utf-8")
            for ident in vendored:
                (vendor / "prism" / "components" / f"prism-{ident}.min.js").write_text(
                    "/**/", encoding="utf-8"
                )
        monkeypatch.setattr(cli, "vendor_dir", lambda: vendor)
        (tmp_path / "kit.json").write_text('{"name":"probe"}', encoding="utf-8")
        src = tmp_path / "fences.md"
        src.write_text(self.HEAD + body, encoding="utf-8")
        page = cli._page_from_source_file(src)
        assert page is not None
        # The VIRTUAL .json path, which is the key the source-line map is
        # registered under and the one the CLI reports with — pass the
        # .md and every issue loses its line.
        return cli.check_pages([(src.with_suffix(".json"), page)], tmp_path)

    def test_a_grammar_the_kit_does_not_carry_is_reported(self, tmp_path: Path, monkeypatch) -> None:
        body = '## S {#s}\n\n```hcl\nresource "x" "y" { a = 1 }\n```\n'
        issues = _issues_of(self._check(tmp_path, body, vendored=[], monkeypatch=monkeypatch))
        hits = _issues_of(issues, code="code-lang-missing")
        assert len(hits) == 1
        assert hits[0]["severity"] == "warning"
        assert "hcl" in hits[0]["message"]
        # The line, because a page can carry fifty fences and the author
        # needs the one that will not highlight.
        assert "line 8" in hits[0]["where"], hits[0]["where"]

    def test_a_grammar_the_kit_carries_is_not_reported(self, tmp_path: Path, monkeypatch) -> None:
        body = '## S {#s}\n\n```hcl\nresource "x" "y" { a = 1 }\n```\n'
        issues = self._check(tmp_path, body, vendored=["hcl"], monkeypatch=monkeypatch)
        assert _issues_of(issues, code="code-lang-missing") == []

    def test_a_name_that_is_not_a_grammar_is_left_alone(self, tmp_path: Path, monkeypatch) -> None:
        """```text, ```console and a pseudocode label are not Prism
        grammars, so there is nothing to vendor and nothing to say. This
        repo's own docs carry sixteen ```text fences; a rule that named
        them would fire on correct prose on every page."""
        body = "## S {#s}\n\n```text\nplain\n```\n\n```console\n$ ls\n```\n\n```pseudocode\ndo it\n```\n"
        issues = self._check(tmp_path, body, vendored=[], monkeypatch=monkeypatch)
        assert _issues_of(issues, code="code-lang-missing") == []

    def test_an_alias_is_judged_by_what_it_resolves_to(self, tmp_path: Path, monkeypatch) -> None:
        """The autoloader resolves ```rb to ruby before it builds a URL,
        so a rule reading the directory for a file called `prism-rb` would
        report a language that highlights perfectly well."""
        body = "## S {#s}\n\n```rb\nputs 1\n```\n"
        assert (
            _issues_of(
                self._check(tmp_path, body, vendored=["ruby"], monkeypatch=monkeypatch),
                code="code-lang-missing",
            )
            == []
        )

    def test_a_dependency_counts_as_missing(self, tmp_path: Path, monkeypatch) -> None:
        """cpp is on disk and c is not, so Prism loads neither — the
        block renders as plain text with the grammar it names sitting
        right there in the directory."""
        body = "## S {#s}\n\n```cpp\nint main() { return 0; }\n```\n"
        hits = _issues_of(
            self._check(tmp_path, body, vendored=["cpp"], monkeypatch=monkeypatch), code="code-lang-missing"
        )
        assert len(hits) == 1 and "needs c" in hits[0]["message"]

    def test_nothing_is_reported_where_there_is_no_vendored_prism(self, tmp_path: Path, monkeypatch) -> None:
        """With no local copy the pages load every component from the
        CDN, so every grammar resolves and there is nothing to warn
        about. A rule reading the empty directory would report every
        fence on the page — including bash and python."""
        body = '## S {#s}\n\n```hcl\nresource "x" "y" { a = 1 }\n```\n\n```bash\nls\n```\n'
        issues = self._check(tmp_path, body, vendored=None, monkeypatch=monkeypatch)
        assert _issues_of(issues, code="code-lang-missing") == []

    def test_a_typed_code_block_is_read_too(self, tmp_path: Path, monkeypatch) -> None:
        """A JSON page spells a code block as a typed object with `lang`,
        and it reaches Prism by the same path a fence does."""
        vendor = tmp_path / "vendor"
        (vendor / "prism" / "components").mkdir(parents=True)
        (vendor / "prism" / "prism.min.js").write_text("/* core */", encoding="utf-8")
        monkeypatch.setattr(cli, "vendor_dir", lambda: vendor)
        page = {
            "v": 2,
            "t": "Typed",
            "m": {"summary": "A typed code block."},
            "b": [{"k": "code", "lang": "hcl", "src": 'resource "x" "y" {}'}],
        }
        issues = cli.check_pages([(tmp_path / "typed.json", page)], tmp_path)
        assert len(_issues_of(issues, code="code-lang-missing")) == 1


class TestAFenceThatNeverCloses:
    """A stray ``` run in prose swallows the rest of the page.

    It is legal CommonMark — an unterminated fence runs to the end of the
    document — and it is almost never what the author meant. Measured
    while writing this repo's own CLI page: one triple-backtick run
    inside a sentence took the `## oku migrate` section whole, the page
    built, `oku check` said nothing, and the only thing that fired was a
    `translation-anchor-drift` warning on the OTHER language file,
    because the two stopped agreeing about which ids exist. On a
    monolingual page, or with the same slip in both languages, nothing
    would have said anything at all.
    """

    HEAD = "---\ntitle: Fences\nsummary: A page with a stray fence.\n---\n\n"

    def _check(self, tmp_path: Path, body: str) -> list[dict]:
        (tmp_path / "kit.json").write_text('{"name":"probe"}', encoding="utf-8")
        src = tmp_path / "stray.md"
        src.write_text(self.HEAD + body, encoding="utf-8")
        page = cli._page_from_source_file(src)
        assert page is not None
        return cli.check_pages([(src.with_suffix(".json"), page)], tmp_path)

    # The shape that did it, kept verbatim: a sentence wrapped so that
    # the next line BEGINS with the run. Mid-line it is nothing — a
    # fence opener has to start its line — which is why the slip is easy
    # to make and hard to see in a paragraph of prose.
    STRAY = "## One {#one}\n\nA name that is no grammar at all —\n```text, ```console — costs nothing.\n\n## Two {#two}\n\nMore prose.\n"

    def test_an_unclosed_fence_is_an_error(self, tmp_path: Path) -> None:
        hits = _issues_of(self._check(tmp_path, self.STRAY), code="fence-unclosed")
        assert len(hits) == 1
        assert hits[0]["severity"] == "error"
        assert "line 9" in hits[0]["where"], hits[0]["where"]

    def test_a_run_inside_a_line_is_not_a_fence(self, tmp_path: Path) -> None:
        """A fence opener starts its own line. Prose naming ```hcl in
        the middle of a sentence opens nothing, and a rule that fired on
        it would fire on half this repo's own documentation."""
        body = "## One {#one}\n\nA sentence naming ```hcl in the middle of it.\n\n## Two {#two}\n\nProse.\n"
        assert _issues_of(self._check(tmp_path, body), code="fence-unclosed") == []

    def test_the_swallowed_headings_are_the_damage(self, tmp_path: Path) -> None:
        """What makes it worth an error rather than a warning: the
        section after the stray run is not mis-styled, it is inside a
        code block. The heading it carried is not an id on the page any
        more, so every link to it lands nowhere."""
        src = tmp_path / "stray.md"
        src.write_text(self.HEAD + self.STRAY, encoding="utf-8")
        (tmp_path / "kit.json").write_text('{"name":"probe"}', encoding="utf-8")
        page = cli._page_from_source_file(src)
        ids = [
            hid
            for blk in page["b"]
            if isinstance(blk, str)
            for _l, hid in cli._lint_md_string(blk, skip_prose=True)[1]
        ]
        assert "one" in ids and "two" not in ids

    def test_a_closed_fence_says_nothing(self, tmp_path: Path) -> None:
        body = '## One {#one}\n\n```hcl\nresource "x" "y" {}\n```\n\n## Two {#two}\n\nProse.\n'
        assert _issues_of(self._check(tmp_path, body), code="fence-unclosed") == []

    def test_a_backtick_run_inside_a_code_span_is_not_a_fence(self, tmp_path: Path) -> None:
        """The remedy the message names has to be clean itself: `` ``` ``
        writes a literal triple-backtick run in prose."""
        body = "## One {#one}\n\nWrite it as `` ``` `` when you mean the characters.\n\n## Two {#two}\n\nProse.\n"
        issues = self._check(tmp_path, body)
        assert _issues_of(issues, code="fence-unclosed") == []
        assert _issues_of(issues, severity="error") == []


class TestAnIslandThatNamesAGrammar:
    """`<pre><code class="language-hcl">` in an HTML island is highlighted
    by the same page-level sweep a fence goes through, so it needs the
    same vendored grammar — and it is the one spelling the fence scanner
    could not see."""

    HEAD = "---\ntitle: Island\nsummary: An island with code in it.\n---\n\n"

    def _langs(self, body: str, tmp_path: Path) -> list[str]:
        src = tmp_path / "island.md"
        src.write_text(self.HEAD + body, encoding="utf-8")
        page = cli._page_from_source_file(src)
        assert page is not None
        return cli.page_code_langs(page)

    def test_the_class_is_read(self, tmp_path: Path) -> None:
        body = '## S {#s}\n\n<div class="okt-card">\n<pre><code class="language-hcl">x = 1</code></pre>\n</div>\n'
        assert "hcl" in self._langs(body, tmp_path)

    def test_a_sample_in_a_fence_is_not_read(self, tmp_path: Path) -> None:
        """A page documenting islands shows that attribute inside a
        fence. Reporting it would fire on the documentation of the
        feature — which is how this repo's own reference page is written."""
        body = '## S {#s}\n\n```html\n<pre><code class="language-nim">x</code></pre>\n```\n'
        assert self._langs(body, tmp_path) == ["html"]

    def test_a_sample_in_a_code_span_is_not_read(self, tmp_path: Path) -> None:
        body = '## S {#s}\n\nWrite `<code class="language-nim">` to tag a block.\n'
        assert self._langs(body, tmp_path) == []


def test_an_island_image_with_no_file_is_reported(tmp_path):
    """`<img src>` naming a file that is not there built a page with a hole
    in it, past a clean check. A path a script builds is not a path yet, and
    a sample in a code block names nobody's file."""
    (tmp_path / "var olan.png").write_bytes(b"x")
    md = tmp_path / "p.md"
    md.write_text(
        "---\ntitle: T\nsummary: s\n---\n\n## A {#a}\n\n"
        '<div style="background: url(zemin.png)">\n'
        '<img src="yok.png" alt="a"><img src="var%20olan.png" alt="b"><img src="var olan.png" alt="c">\n'
        '<img src="https://example.com/x.png" alt="d"><svg><image href="#g"/></svg>\n'
        "<script>\nel.innerHTML = '<img src=\"' + name + '.png\">' + `<img src=\"${n}.png\">`;\n</script>\n</div>\n\n"
        "![md](md-yok.png) and [a page](var%20olan.png)\n\n"
        '```html\n<img src="ornek.png">\n```\n\n'
        '```oku-live-snippet\n{"language":"html","code":"<img src=\\"canli.png\\">"}\n```\n',
        encoding="utf-8",
    )
    found = [
        i for i in cli.check_pages(cli.find_json_pages(tmp_path), tmp_path) if i["code"] == "unresolved-link"
    ]
    assert sorted(i["where"].split()[-1] for i in found) == ["md-yok.png", "yok.png", "zemin.png"], found
    assert {i["line"] for i in found} == {8, 9, 16}, found


class TestAChartGridDrawnFlat:
    """Panels share one scale, so one in another unit is a straight line."""

    BARS = [("Memory (MB)", [1000, 487, 446]), ("Processes", [8, 5, 4])]

    @staticmethod
    def _found(tmp_path: Path, grid: dict) -> list[dict]:
        page = {
            "k": "page",
            "t": "T",
            "m": {"summary": "s"},
            "b": ["## A\n\nWords.", {"k": "chart-grid", **grid}],
        }
        return [i for i in _run(page, tmp_path=tmp_path) if i["code"] == "chart-grid-flattened"]

    def _bars(self, **more) -> dict:
        panels = [
            {"label": n, "rows": [{"label": str(i), "value": v} for i, v in enumerate(vs)]}
            for n, vs in self.BARS
        ]
        return {"child_type": "bar", "panels": panels, **more}

    def test_the_flat_panel_is_named_with_the_way_out(self, tmp_path):
        (found,) = self._found(tmp_path, self._bars())
        assert found["severity"] == "warning"
        assert "'Processes' uses 0.8% of it" in found["message"] and "Memory" not in found["message"]
        assert '"scales":"separate"' in found["message"]

    @pytest.mark.parametrize("scales", ["separate", "shared"])
    def test_an_author_who_chose_is_not_asked_again(self, tmp_path, scales):
        assert self._found(tmp_path, self._bars(scales=scales)) == []

    def test_a_panel_with_its_own_end_is_not_on_the_shared_scale(self, tmp_path):
        grid = self._bars()
        grid["panels"][1]["max"] = 10
        assert self._found(tmp_path, grid) == []

    def test_panels_of_two_types_do_not_share(self, tmp_path):
        grid = self._bars()
        grid["panels"].append({"type": "sparkline", "label": "x", "values": [1, 2]})
        assert "'x'" not in self._found(tmp_path, grid)[0]["message"]

    @pytest.mark.parametrize(
        ("kind", "small", "flat"),
        [("line", [93, 135], False), ("line", [201, 203], True), ("line", [7, 7], False)],
    )
    def test_a_line_is_measured_by_its_own_rise(self, tmp_path, kind, small, flat):
        """A panel that moves a tenth of the scale is the comparison the grid
        is for; one that never moves is flat on any scale."""
        panels = [
            {"label": n, "series": [{"label": n, "data": [{"x": i, "y": y} for i, y in enumerate(ys)]}]}
            for n, ys in (("big", [200, 470]), ("small", small))
        ]
        assert bool(self._found(tmp_path, {"child_type": kind, "panels": panels})) is flat
