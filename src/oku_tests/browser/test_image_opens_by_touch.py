"""An image can be opened large by a reader with no mouse.

The button that enlarges an image came out on hover or focus alone, so a
phone never showed it. It stands on the image there now, at a finger's
size, and a tap on the image itself opens it too. An image that is a link
still goes where the link goes.
"""

from __future__ import annotations

import struct
import zlib

import pytest

from ._trees import built, tree_url
from ._wait import page_quiet, until

pytestmark = pytest.mark.browser


def _png(width: int, height: int) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    raw = b"".join(b"\0" + b"\x78\xa0\xbe" * width for _ in range(height))
    head = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    )


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    root = tmp_path_factory.mktemp("t")
    (root / "pic.png").write_bytes(_png(600, 300))
    body = "## Resim\n\nSöz.\n\n![](pic.png)\n\n[![alan](pic.png)](#baska)\n\n## Başka {#baska}\n\nSöz.\n"
    return built(root, body, front="lang: tr\n")


@pytest.fixture(params=["standalone", "site"])
def page(browser, dist, request):
    context = browser.new_context(viewport={"width": 390, "height": 664}, has_touch=True, is_mobile=True)
    page = context.new_page()
    with tree_url(dist, request.param) as url:
        page.goto(url.format("p"))
        until(
            page, "() => document.querySelectorAll('.okt-img-expand').length === 2", what="the images wired"
        )
        page_quiet(page)
        yield page
    context.close()


def _open(page) -> str | None:
    return page.evaluate(
        "() => { const o = document.querySelector('.okt-lightbox.open'); return o && o.getAttribute('aria-label'); }"
    )


def test_the_button_is_there_without_a_pointer(page):
    got = page.evaluate(
        """() => { const b = document.querySelector('.okt-img-expand'), r = b.getBoundingClientRect();
          return { seen: +getComputedStyle(b).opacity, w: r.width, h: r.height, label: b.getAttribute('aria-label'), title: b.title }; }"""
    )
    assert got["seen"] == 1 and got["w"] >= 44 and got["h"] >= 44, got
    assert got["label"] == got["title"] == "Görseli büyüt"


def test_a_tap_on_the_image_opens_it(page):
    page.locator(".okt-img-host img").first.tap()
    until(
        page, "() => !!document.querySelector('.okt-lightbox.open .okt-lightbox-img')", what="the image open"
    )
    assert _open(page) == "Büyütülmüş görünüm", "the frame says what it is in the page's language"


def test_a_linked_image_stays_a_link(page):
    page.locator("a .okt-img-host img, .okt-img-host a img").first.tap(position={"x": 20, "y": 100})
    until(page, "() => location.hash === '#baska'", what="the link followed")
    assert _open(page) is None
