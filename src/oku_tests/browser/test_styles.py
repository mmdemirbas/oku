"""The author picks a style, the reader has the last word.

What `<html>` is stamped with and where it comes from is
`test_styles.py`'s; this file reads the rendered page: that the stamp is a
different page, that the menu's choice wins and is remembered, and that a
page drawn in place of another brings its own.
"""

from __future__ import annotations

import http.server
import json
import threading

import pytest

from oku import cli

from ._wait import page_quiet, until

pytestmark = pytest.mark.browser

BODY = """
> [!TLDR]
> One line.

## First {#first}

A paragraph with a [link to the other page](OTHER.md).

> [!WARNING] Mind this
> A warning.
"""


@pytest.fixture(scope="module")
def docs(tmp_path_factory):
    docs = tmp_path_factory.mktemp("styles") / "docs"
    docs.mkdir()
    (docs / "kit.json").write_text(json.dumps({"style": "calm", "accent": "teal"}), encoding="utf-8")
    for name, other, front in (("one", "two", ""), ("two", "one", "style: cards\n")):
        body = BODY.replace("OTHER", other)
        (docs / f"{name}.md").write_text(f"---\ntitle: {name}\n{front}---\n{body}", encoding="utf-8")
    return docs


@pytest.fixture(scope="module")
def base(docs):
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(docs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture(scope="module")
def standalone(docs, tmp_path_factory):
    out = tmp_path_factory.mktemp("styles-built")
    pages = cli.find_json_pages(docs)
    srcs = [(p.with_suffix(".html"), cli._stub_for(cli._page_title(page)), page) for p, page in pages]
    cli.build_standalone(srcs, out, docs)
    return out


LOOK = """() => {
  const css = (s) => getComputedStyle(document.querySelector(s));
  return {
    style: document.documentElement.dataset.okuStyle,
    prose: css('main > section#first > p').fontFamily.split(',')[0].replace(/['"]/g, ''),
    heading: css('main > section#first > h2').fontFamily.split(',')[0].replace(/['"]/g, ''),
    section: css('main > section#first').backgroundColor,
    cover: css('header.cover').backgroundImage,
    summary: css('.tldr').backgroundImage,
    page: css('body').backgroundColor,
    loaded: [...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family.replace(/['"]/g, '')),
  };
}"""


def _open(page, url: str) -> dict:
    page.goto(url, wait_until="load")
    page_quiet(page)
    page.evaluate("() => document.fonts.ready")
    return page.evaluate(LOOK)


def _choose(page, style: str) -> None:
    page.locator(".menu-toggle").click()
    page.locator(f'[data-style-choice="{style}"]').click()
    page.keyboard.press("Escape")


@pytest.mark.parametrize("mode", ["served", "standalone"])
def test_each_style_is_a_different_page(page, base, standalone, mode) -> None:
    at = base if mode == "served" else standalone.as_uri()
    calm, cards = _open(page, f"{at}/one.html"), _open(page, f"{at}/two.html")
    _choose(page, "spectrum")
    spectrum = _open(page, f"{at}/one.html")
    assert [x["style"] for x in (calm, cards, spectrum)] == ["calm", "cards", "spectrum"]

    # The default: a coloured cover, section cards, one sans face.
    assert "gradient" in spectrum["cover"]
    assert spectrum["prose"] == "Atkinson Hyperlegible Next"
    assert spectrum["heading"] == "Bricolage Grotesque"
    # Calm: nothing around the prose, a serif to read.
    assert calm["cover"] == "none" and calm["section"] == "rgba(0, 0, 0, 0)"
    assert (calm["prose"], calm["heading"]) == ("Literata", "Inter")
    # Cards: a white section on the same field, the summary the coloured one.
    assert cards["section"] == "rgb(255, 255, 255)" and "gradient" in cards["summary"]
    assert calm["page"] == cards["page"] != spectrum["page"]
    # A page asks for its own style's faces and for no other's.
    assert "Literata" in calm["loaded"] and "Bricolage Grotesque" not in calm["loaded"], calm["loaded"]
    assert "Literata" not in spectrum["loaded"] and "Inter" not in spectrum["loaded"], spectrum["loaded"]


def test_the_readers_choice_wins_and_is_remembered(page, base) -> None:
    assert _open(page, f"{base}/one.html")["style"] == "calm"
    pressed = "() => document.querySelector('[data-style-choice][aria-pressed=\"true\"]').dataset.styleChoice"
    page.locator(".menu-toggle").click()
    assert page.evaluate(pressed) == ""
    page.locator('[data-style-choice="spectrum"]').click()
    # In place, on the open page, with the panel still open to compare.
    assert page.evaluate(LOOK)["style"] == "spectrum"
    assert page.evaluate(pressed) == "spectrum"
    # On every page, over the one that names its own.
    assert _open(page, f"{base}/two.html")["style"] == "spectrum"
    # Auto forgets it, and each page is the author's again.
    _choose(page, "")
    assert page.evaluate(LOOK)["style"] == "cards"
    assert page.evaluate("localStorage.getItem('oku-style')") is None
    assert _open(page, f"{base}/one.html")["style"] == "calm"


def test_a_page_drawn_in_place_brings_its_own_style(page, base) -> None:
    _open(page, f"{base}/one.html")
    page.evaluate("() => { window.__same = true; }")
    page.locator("main > section#first > p a").click()
    until(page, "() => document.title.startsWith('two')")
    page_quiet(page)
    assert page.evaluate("window.__same") is True, "the page was loaded, not drawn in place"
    assert page.evaluate(LOOK)["style"] == "cards"
    page.go_back()
    until(page, "() => document.title.startsWith('one')")
    page_quiet(page)
    assert page.evaluate(LOOK)["style"] == "calm"


def test_a_stored_name_the_kit_no_longer_has_is_passed_over(page, base) -> None:
    page.add_init_script("localStorage.setItem('oku-style', 'gone')")
    assert _open(page, f"{base}/one.html")["style"] == "calm"


@pytest.mark.parametrize("width", [1280, 390])
def test_the_style_row_fits_the_menu(browser, base, width) -> None:
    """Four stops and room for more: the row wraps rather than pushing the
    panel, in the longer of the two languages the kit speaks."""
    ctx = browser.new_context(viewport={"width": width, "height": 700}, has_touch=width < 500)
    page = ctx.new_page()
    try:
        _open(page, f"{base}/one.html")
        page.evaluate("() => { document.querySelector('.menu-toggle').click(); }")
        got = page.evaluate(
            """() => { const p = document.querySelector('.okt-chrome-menu').getBoundingClientRect();
              const row = document.querySelector('[data-row="style"]');
              row.querySelectorAll('button').forEach((b) => { b.textContent += ' longer'; });
              const r = [...row.querySelectorAll('button, .okt-menu-label')].map((b) => b.getBoundingClientRect());
              return { left: p.left, right: p.right, view: innerWidth,
                       out: r.filter((b) => b.right > p.right || b.left < p.left).length,
                       heights: r.slice(1).map((b) => b.height) }; }"""
        )
        assert got["out"] == 0 and got["right"] <= got["view"], got
        if width < 500:
            assert min(got["heights"]) >= 44, got
    finally:
        ctx.close()
