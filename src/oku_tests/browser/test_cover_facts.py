"""The key facts stand on the cover in one quiet line, in every style."""

from __future__ import annotations

import pytest

from oku import cli

from ._trees import built, tree_url
from ._wait import page_quiet

pytestmark = pytest.mark.browser

LONG = "a_very_long_identifier_that_has_no_place_to_break_in_it_at_all_whatever_the_screen"
FRONT = f"summary: What happened.\ndate: 2026-03-12\nfacts: Durum=Çözüldü; Süre=3 saat 40 dk; Yer={LONG}\n"

READ = """() => { const c = document.querySelector('header.cover'), d = c.querySelector('.okt-facts');
  const t = c.querySelector('h1').getBoundingClientRect();
  const rows = [...d.children].map(r => { const a = r.children[0].getBoundingClientRect(), b = r.children[1].getBoundingClientRect();
    return { text: r.children[0].textContent + '=' + r.children[1].textContent, apart: b.left - a.right, level: Math.abs(a.top - b.top), right: b.right }; });
  return { rows, under: d.getBoundingClientRect().top > t.bottom, edge: c.getBoundingClientRect().right,
    scroll: document.documentElement.scrollWidth - innerWidth,
    ink: getComputedStyle(d.querySelector('dt')).color !== getComputedStyle(d.querySelector('dd')).color }; }"""


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    root = tmp_path_factory.mktemp("facts")
    (root / "note.txt.md").write_text(
        "---\ntitle: Note\nfacts:\n  Durum: Açık\n  Sahip: Depo\n---\n\nWords.\n", encoding="utf-8"
    )
    return built(root, "## A\n\n[note](#f/note.txt.md)\n", FRONT)


@pytest.mark.parametrize("mode", ["standalone", "site"])
@pytest.mark.parametrize("style", [s["name"] for s in cli.kit_styles()])
@pytest.mark.parametrize("width", [320, 390, 1280])
def test_a_label_stays_with_its_value_and_nothing_leaves_the_cover(browser, dist, mode, style, width):
    page = browser.new_page(viewport={"width": width, "height": 700})
    page.add_init_script(
        f"localStorage.setItem('oku-style', '{style}'); localStorage.setItem('oku-text-scale', '1.25')"
    )
    with tree_url(dist, mode) as url:
        page.goto(url.format("p"))
        page_quiet(page)
        got = page.evaluate(READ)
    page.close()
    assert [r["text"] for r in got["rows"]] == ["Durum=Çözüldü", "Süre=3 saat 40 dk", f"Yer={LONG}"]
    assert got["under"] and got["ink"] and got["scroll"] <= 0, got
    for row in got["rows"]:
        assert 0 < row["apart"] < 14 and row["level"] < 2 and row["right"] <= got["edge"] + 0.5, got


def test_a_file_in_the_viewer_shows_its_own(browser, dist):
    page = browser.new_page()
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    page.locator("oku-filepath [role=button], oku-filepath .okt-fp-label").first.click()
    page.wait_for_selector(".okt-mdview .okt-facts")
    got = page.eval_on_selector_all(
        ".okt-mdview .okt-facts > div", "n => n.map(e => e.innerText.split(/\\s+/).join(' '))"
    )
    page.close()
    assert got == ["Durum Açık", "Sahip Depo"]
