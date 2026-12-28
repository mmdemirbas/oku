"""Images on consecutive lines stand side by side; two labelled ones open
as a before/after pair with a line the reader moves."""

from __future__ import annotations

import pytest

from oku import cli

from ._trees import built, tree_url
from ._wait import page_quiet

pytestmark = pytest.mark.browser

BODY = """## Groups

![First](wide.svg)
![Second, with words enough that they run onto a second line in a narrow column](tall.svg "The title wins")

*Both of them* {#both}

See [](#both).

![A](wide.svg)
![B](wide.svg)
![C](wide.svg)

## Not groups

![Apart](wide.svg)

![From this one](wide.svg)

![Stacked](wide.svg)  
![By a hard break](wide.svg)

![Followed](wide.svg)
![by](wide.svg)
words.

[![one](badge.svg)](https://example.com)
[![two](badge.svg)](https://example.com)

![Sales | Q1](wide.svg)

## Badges

![one](badge.svg)
![two](badge.svg)

## Pair

![Önce | Meydan *otoparktı*](wide.svg)
![Sonra | Ağaçlar geldi](wide2.svg)

![2019 || x](wide.svg)
![2026 || y](tall.svg)

## Not a pair

![Sales | Q1](wide.svg)
![Sales | Q2](wide2.svg)

Words.
"""


def _svg(w: int, h: int, fill: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
        f'<rect width="{w}" height="{h}" fill="{fill}"/></svg>'
    )


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    root = tmp_path_factory.mktemp("images")
    for name, w, h, fill in (
        ("wide", 960, 600, "#c33"),
        ("wide2", 960, 600, "#36c"),
        ("tall", 300, 500, "#393"),
        ("badge", 90, 20, "#555"),
    ):
        (root / f"{name}.svg").write_text(_svg(w, h, fill), encoding="utf-8")
    return built(root, BODY, "lang: tr\n")


def _open(browser, dist, *, width=1280, height=800, mode="standalone", style="spectrum", **more):
    page = browser.new_page(viewport={"width": width, "height": height}, **more)
    page.add_init_script(f"localStorage.setItem('oku-style', '{style}')")
    page.goto((dist / mode / "p.html").as_uri())
    page_quiet(page)
    page.evaluate(
        "() => Promise.all([...document.images].map(i => { i.loading = 'eager'; return i.decode().catch(() => 0); }))"
    )
    return page


ROWS = """() => [...document.querySelectorAll('.okt-images-row')].map(r => ({
  small: r.classList.contains('okt-images-small'),
  imgs: [...r.querySelectorAll('img')].map(i => { const b = i.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; }),
  caps: [...r.querySelectorAll('figcaption')].filter(c => c.offsetHeight).map(c => [c.textContent, c.getBoundingClientRect().top]) }))"""


@pytest.mark.parametrize("style", [s["name"] for s in cli.kit_styles()])
@pytest.mark.parametrize("width", [390, 1280])
def test_a_group_stands_in_a_row_with_its_words_on_one_line(browser, dist, width, style):
    page = _open(browser, dist, width=width, style=style)
    rows = page.evaluate(ROWS)
    scroll = page.evaluate("document.documentElement.scrollWidth - innerWidth")
    number = page.evaluate("document.getElementById('both').getAttribute('data-oku-num')")
    page.close()
    assert scroll <= 0 and number == "1"
    assert [len(r["imgs"]) for r in rows] == [2, 3, 2, 2]
    first, three, badges, sales = rows
    a, b = first["imgs"]
    assert a[2] < b[0] and abs((a[2] - a[0]) - (b[2] - b[0])) < 1, "two equal columns"
    assert [c[0] for c in first["caps"]] == ["First", "The title wins"]
    assert abs(first["caps"][0][1] - first["caps"][1][1]) < 1, "the words start on one line"
    assert abs(a[3] - b[3]) < 1, "and each picture stands on its own words"
    tops = {round(i[1]) for i in three["imgs"]}
    assert len(tops) == (2 if width == 390 else 1), three
    assert badges["small"] and not badges["caps"] and badges["imgs"][0][3] - badges["imgs"][0][1] <= 21
    assert [c[0] for c in sales["caps"]] == ["Sales | Q1", "Sales | Q2"]


def test_what_was_a_paragraph_stays_one(browser, dist):
    page = _open(browser, dist)
    got = page.evaluate(
        """() => { const s = [...document.querySelectorAll('main > section')].find(s => /Not groups/.test(s.querySelector('h2').textContent));
        return { figures: s.querySelectorAll('figure').length, paras: [...s.querySelectorAll(':scope > p')].map(p => p.querySelectorAll('img').length) }; }"""
    )
    page.close()
    assert got == {"figures": 0, "paras": [1, 1, 2, 2, 2, 1]}


LINE = """n => { const f = document.querySelectorAll('.okt-ba-frame')[n], g = f.querySelector('.okt-ba-grip');
  const r = f.getBoundingClientRect(), b = g.getBoundingClientRect();
  return { at: +g.getAttribute('aria-valuenow'), text: g.getAttribute('aria-valuetext'), name: g.getAttribute('aria-label'),
    drawn: Math.round(((b.left + b.right) / 2 - r.left) / r.width * 100), size: [b.width, g.firstChild.getBoundingClientRect().height],
    clip: getComputedStyle(f.querySelectorAll('img')[1]).clipPath, tags: [...f.querySelectorAll('.okt-ba-tag')].map(t => t.textContent),
    alts: [...f.querySelectorAll('img')].map(i => i.alt), ratio: r.width / r.height, y: scrollY }; }"""


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_the_arrow_keys_move_the_line_and_say_where_it_is(browser, dist, mode):
    page = browser.new_page()
    with tree_url(dist, mode) as url:
        page.goto(url.format("p"))
        page_quiet(page)
        grip = page.locator(".okt-ba-grip").first
        grip.focus()
        start = page.evaluate(LINE, 0)
        page.keyboard.press("ArrowRight")
        page.keyboard.press("Shift+ArrowRight")
        moved = page.evaluate(LINE, 0)
        page.keyboard.press("Home")
        home = page.evaluate(LINE, 0)
    page.close()
    assert start["at"] == 50 and start["text"] == "%50 Önce" and start["name"] == "İki resim arasındaki çizgi"
    assert start["tags"] == ["Önce", "Sonra"] and start["alts"] == [
        "Önce: Meydan otoparktı",
        "Sonra: Ağaçlar geldi",
    ]
    assert moved["at"] == 62 and moved["drawn"] == 62 and "62%" in moved["clip"]
    assert home["at"] == 0


def test_any_other_label_takes_two_bars(browser, dist):
    page = _open(browser, dist)
    got = page.evaluate(LINE, 1)
    frames = page.locator(".okt-ba-frame").count()
    page.close()
    assert frames == 2 and got["tags"] == ["2019", "2026"]
    assert abs(got["ratio"] - 1.6) < 0.02, "the first picture sets the frame's shape"


def test_the_pointer_drags_it(browser, dist):
    page = _open(browser, dist)
    frame = page.locator(".okt-ba-frame").first
    frame.scroll_into_view_if_needed()
    box = frame.bounding_box()
    y = box["y"] + box["height"] / 2
    page.mouse.move(box["x"] + box["width"] / 2, y)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.2, y, steps=5)
    page.mouse.up()
    page.mouse.move(box["x"] + box["width"] * 0.9, y)
    got = page.evaluate(LINE, 0)
    page.close()
    assert got["at"] == 20 and got["drawn"] == 20


def test_a_finger_scrolls_the_page_over_it_and_drags_it_sideways(browser, dist):
    page = _open(browser, dist, width=390, height=664, has_touch=True, is_mobile=True)
    frame = page.locator(".okt-ba-frame").first
    page.evaluate(
        "document.querySelector('.okt-ba-frame').scrollIntoView({ block: 'center', behavior: 'instant' })"
    )
    page.wait_for_timeout(200)
    box = frame.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    cdp = page.context.new_cdp_session(page)

    def swipe(dx: float, dy: float) -> None:
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        for k in range(1, 9):
            cdp.send(
                "Input.dispatchTouchEvent",
                {"type": "touchMove", "touchPoints": [{"x": x + dx * k / 8, "y": y + dy * k / 8}]},
            )
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(300)

    before = page.evaluate(LINE, 0)
    swipe(0, -120)
    scrolled = page.evaluate(LINE, 0)
    assert scrolled["y"] > before["y"] + 60 and scrolled["at"] == 50, (before, scrolled)
    page.evaluate(
        "document.querySelector('.okt-ba-frame').scrollIntoView({ block: 'center', behavior: 'instant' })"
    )
    page.wait_for_timeout(200)
    swipe(-box["width"] * 0.3, 0)
    dragged = page.evaluate(LINE, 0)
    button = page.locator(".okt-ba-frame > .okt-img-expand").first.bounding_box()
    page.close()
    assert abs(dragged["at"] - 20) <= 2, dragged
    assert dragged["size"] == [44, 44] and button["width"] >= 44 and button["height"] >= 44


def test_a_small_picture_is_not_under_its_button_on_a_phone(browser, dist):
    page = _open(browser, dist, width=390, height=664, has_touch=True, is_mobile=True)
    button = page.locator(".okt-image .okt-img-expand").first
    seen = button.evaluate("b => getComputedStyle(b).opacity")
    page.locator(".okt-image img").first.tap()
    page.wait_for_selector(".okt-lightbox.open img")
    page.close()
    assert seen == "0"


def test_it_opens_large_with_its_line_and_closes_back(browser, dist):
    page = _open(browser, dist)
    page.locator(".okt-ba-grip").first.press("Home")
    page.locator(".okt-ba-frame > .okt-img-expand").first.click()
    big = page.locator(".okt-lightbox.open .okt-ba-frame")
    page.wait_for_function("document.querySelector('.okt-lightbox .okt-ba-frame img').naturalWidth > 0")
    small, large = page.locator("figure .okt-ba-frame").first.bounding_box(), big.bounding_box()
    at = big.locator(".okt-ba-grip").get_attribute("aria-valuenow")
    big.locator(".okt-ba-grip").press("End")
    kept = page.evaluate(LINE, 0)["at"]
    page.keyboard.press("Escape")
    left = page.locator(".okt-lightbox.open").count()
    page.close()
    assert at == "0" and kept == 0 and left == 0
    assert large["width"] > small["width"] and large["height"] <= 800


def test_on_paper_the_two_stand_side_by_side(browser, dist):
    page = _open(browser, dist)
    page.emulate_media(media="print")
    got = page.evaluate(
        """() => { const f = document.querySelector('.okt-ba-frame'), [a, b] = [...f.querySelectorAll('img')].map(i => i.getBoundingClientRect());
        const s = getComputedStyle(f.querySelectorAll('img')[1]);
        return { apart: b.left - a.right, clip: s.clipPath, grip: getComputedStyle(f.querySelector('.okt-ba-grip')).display,
          caps: [...f.parentElement.querySelectorAll('.okt-ba-caps > span')].map(c => c.textContent) }; }"""
    )
    page.close()
    assert got["apart"] > 0 and got["clip"] == "none" and got["grip"] == "none"
    assert got["caps"] == ["Önce. Meydan otoparktı", "Sonra. Ağaçlar geldi"]


def test_both_files_travel_with_the_page(dist):
    page = (dist / "standalone" / "p.html").read_text(encoding="utf-8")
    assert "wide2.svg" not in page.split('id="__oku_page__"')[1].split("</script")[0]
    assert (dist / "site" / "wide2.svg").is_file()


RUNS = [
    "![a](a.png)\n![b](b.png)",
    "![a](a.png)\n![b](b.png)\n\nwords",
    "![a](a.png)\n![b](b.png)\nwords",
    "words\n![a](a.png)\n![b](b.png)",
    "## H\n![a](a.png)\n![b](b.png)\n## H2",
    "![a](a.png)  \n![b](b.png)",
    "![a](a.png)\n![b](b.png)\n*cap*",
    "[![a](a.png)](x)\n![b](b.png)\n![c](c.png)",
    "![a](a.png)\n\n![b](b.png)",
]


def test_the_check_and_the_renderer_agree_on_what_a_group_is(browser, dist):
    page = _open(browser, dist)
    drawn = page.evaluate(
        """runs => runs.map(r => { const h = document.createElement('div'); OkuRenderer.renderMarkdownInto(r, h, {}); return h.querySelectorAll('.okt-images').length; })""",
        RUNS,
    )
    page.close()
    assert drawn == [len(cli._md_image_runs(r.split("\n"))) for r in RUNS]
