"""A chip's file written beside the site arrives when the reader asks.

The build half is `test_carried_sidecars.py` beside this package: in
`dist/site` a chip's text and pictures are files under `_oku-files/`,
and the page JSON names them. This half is the reader's. Loading the
page asks for none of them; hovering a chip fetches the one it names and
the card fills in; the viewer shows the file, a note's own chips and
picture included; and when the server does not send the bytes the
viewer and the card say so, in words, rather than staying blank.
"""

from __future__ import annotations

import http.server
import re
import threading

import pytest

from .. import test_carried_sidecars as build_half
from ._wait import page_quiet, until

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    dist = build_half.build(build_half.make_project(tmp_path_factory.mktemp("sidecars-browser")))
    directory = str(dist / "site")
    handler = type(
        "H",
        (http.server.SimpleHTTPRequestHandler,),
        {
            "__init__": lambda s, *a, **k: http.server.SimpleHTTPRequestHandler.__init__(
                s, *a, directory=directory, **k
            ),
            "log_message": lambda *a: None,
        },
    )
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture()
def opened(site, browser):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.asked = []
    page.on("request", lambda r: page.asked.append(r.url) if "/_oku-files/" in r.url else None)
    yield page
    context.close()


def _load(page, site: str) -> None:
    page.goto(f"{site}/index.html", wait_until="load")
    page_quiet(page)


def _chip(page, label: str, scope: str = "main"):
    return page.locator(
        f"{scope} .okt-fp[data-status='ok'] .okt-fp-label", has_text=re.compile("^" + re.escape(label) + "$")
    ).first


SHOWN = """() => { const w = document.querySelector('.okt-mdview'); if (!w) return '';
  const items = [...w.querySelectorAll('.okt-mdview-body > *')].filter((n) => n.offsetParent !== null);
  return items.length ? items[items.length - 1].textContent : ''; }"""


def test_the_page_asks_for_no_carried_file_until_a_chip_is_used(opened, site) -> None:
    _load(opened, site)
    assert opened.asked == []
    _chip(opened, "big.py").hover()
    until(
        opened,
        "() => { const c = document.querySelector('.oku-tooltip .okt-fp-card code');"
        " return c && c.textContent.includes('def f0'); }",
        what="the card fills in with the file's first lines",
    )
    assert len(opened.asked) == 1 and opened.asked[0].endswith(".txt")


def test_the_viewer_shows_a_text_fetched_on_open(opened, site) -> None:
    _load(opened, site)
    _chip(opened, "big.py").click()
    until(opened, f"() => ({SHOWN})().includes('return x * 59')", what="the whole file in the viewer")


def test_a_note_its_chip_and_its_picture_all_arrive(opened, site) -> None:
    _load(opened, site)
    _chip(opened, "big.md").click()
    until(opened, f"() => ({SHOWN})().includes('A long note.')", what="the note rendered")
    until(
        opened,
        "() => [...document.querySelectorAll('.okt-mdview img')].some((i) => i.complete && i.naturalWidth === 32)",
        what="the note's own picture, from beside the site",
    )
    _chip(opened, "deep.py", ".okt-mdview-body").click()
    until(opened, f"() => ({SHOWN})().includes('DEEP_59')", what="the file the note names")


def test_a_picture_chip_opens_its_picture(opened, site) -> None:
    _load(opened, site)
    _chip(opened, "pic.png").click()
    until(
        opened,
        "() => [...document.querySelectorAll('.okt-lightbox img')].some((i) => i.complete && i.naturalWidth === 40)",
        what="the picture in the lightbox",
    )


def test_bytes_that_do_not_arrive_are_named_not_left_blank(opened, site) -> None:
    refused = []

    def refuse(route):
        refused.append(route.request.url)
        route.fulfill(status=404, body="gone")

    opened.route("**/_oku-files/**", refuse)
    _load(opened, site)
    _chip(opened, "big.py").hover()
    until(
        opened,
        "() => { const c = document.querySelector('.oku-tooltip .okt-fp-card');"
        " return c && /404/.test(c.textContent) && !c.querySelector('.okt-fp-card-loading'); }",
        what="the card names the failure",
    )
    opened.mouse.move(0, 0)
    _chip(opened, "big.py").click()
    until(
        opened,
        "() => { const f = document.querySelector('.okt-mdview .okt-mdview-fail');"
        " return f && f.textContent.includes('big.py') && /404/.test(f.textContent); }",
        what="the viewer names the file and the failure",
    )
    assert opened.locator(".okt-mdview .okt-mdview-loading").count() == 0
    assert refused, "the route must have refused something, or this tested nothing"
