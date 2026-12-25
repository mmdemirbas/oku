"""A long page offers to continue where the reader left off, and never
moves by itself.

iOS Safari discards background tabs, and a link without a hash opens at
the top, so a reader working through a long page over several sittings
lost the place every time. The kit keeps it per page in localStorage and
the cover offers a link to the section on the next open. CLAUDE.md rules
out the other design: no auto-redirect on load, so the first assertion
of every offer case is that the page is still at the top.

Over file:// one localStorage serves every page of a tree, so the place
is keyed by the page's path; the two-page case holds that.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import os
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import measured, page_quiet

pytestmark = pytest.mark.browser


def _long_md(title: str, lang: str = "") -> str:
    para = (
        "Synthetic prose that only has to take up room. A reader works through it over "
        "several sittings, which is the case the offer exists for. "
    ) * 4
    sections = "\n".join(
        f"## Part {n} {{#part-{n}}}\n\n" + "\n\n".join([para] * 5) + "\n" for n in range(1, 13)
    )
    front = f"---\ntitle: {title}\nsummary: A long page.\n" + (f"lang: {lang}\n" if lang else "") + "---\n\n"
    return front + sections


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("resume") / "docs"
    docs.mkdir()
    (docs / "kit.json").write_text('{"name":"resume"}', encoding="utf-8")
    for stem, title, lang in (("long", "Long", ""), ("other", "Other", ""), ("uzun", "Uzun", "tr")):
        (docs / f"{stem}.md").write_text(_long_md(title, lang), encoding="utf-8")
        (docs / f"{stem}.html").write_text(cli._stub_for(title), encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist"


@pytest.fixture(scope="module")
def site_server(built):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(built / "site"))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _open(page, url: str) -> None:
    # Through a blank page, so a URL differing only by its hash is a
    # real load and not a same-document scroll.
    page.goto("about:blank")
    page.goto(url, wait_until="load")
    page.wait_for_function("() => window.__okuRendered === true", timeout=20000)
    page_quiet(page)
    # The offer is chained to the string table's promise. `load()` hands
    # back that same promise, so a callback added now runs after the
    # offer's.
    page.evaluate("() => window.__okuI18n.load().then(() => true, () => true)")


def _read_to(page, section: str) -> None:
    # Sections lay out lazily (content-visibility), so one scrollIntoView
    # lands on an estimate; repeat until the section stays put near the top.
    for _ in range(6):
        page.evaluate("id => document.getElementById(id).scrollIntoView({block: 'start'})", section)
        top = measured(
            page, "id => [document.getElementById(id).getBoundingClientRect().top, scrollY]", section
        )[0]
        if 0 <= top <= 120:
            break
    page.evaluate("() => __okuResume.save()")


def _offer(page) -> dict | None:
    return page.evaluate(
        """() => {
          const box = document.querySelector('.okt-resume');
          if (!box) return null;
          const go = box.querySelector('.okt-resume-go').getBoundingClientRect();
          const x = box.querySelector('.okt-resume-x').getBoundingClientRect();
          return {
            text: box.querySelector('.okt-resume-go').textContent,
            href: box.querySelector('.okt-resume-go').getAttribute('href'),
            goH: go.height, xW: x.width, xH: x.height,
            // Below the opaque band behind the corner row (68px) and its
            // 8px fade: an offer under the band could not be read or tapped.
            inView: go.top >= 76 && go.bottom <= innerHeight && go.right <= innerWidth,
            inCover: !!box.closest('.cover'),
          };
        }"""
    )


def _settle(page) -> None:
    """The page scrolls smoothly; wait until it has stopped."""
    page.wait_for_function(
        """() => new Promise(res => { let last = -1, same = 0;
             const tick = () => { if (scrollY === last) { if (++same >= 4) return res(true); }
                                  else { same = 0; last = scrollY; }
                                  requestAnimationFrame(tick); };
             tick(); })""",
        timeout=5000,
    )


def _base(url: str) -> str:
    return url.split("#", 1)[0]


@pytest.fixture(params=["standalone", "site"])
def long_url(request, built):
    if request.param == "standalone":
        return (built / "standalone" / "long.html").as_uri()
    return request.getfixturevalue("site_server") + "/long.html"


def test_the_return_offers_the_section_and_does_not_jump(page, long_url):
    page.set_viewport_size({"width": 1440, "height": 900})
    _open(page, long_url)
    _read_to(page, "part-7")
    _open(page, _base(long_url))

    assert page.evaluate("scrollY") == 0, "the page moved by itself"
    offer = _offer(page)
    assert offer is not None, "no offer on return to a long page read to part 7"
    assert "Part 7" in offer["text"], offer
    assert offer["href"] == "#part-7"
    assert offer["inCover"] and offer["inView"], offer
    assert offer["goH"] >= 44 and offer["xW"] >= 44 and offer["xH"] >= 44, offer

    page.click(".okt-resume-go")
    _settle(page)
    top = page.evaluate("document.getElementById('part-7').getBoundingClientRect().top")
    assert -5 <= top <= 200, f"the link did not land on the section: top={top}"
    assert page.query_selector(".okt-resume") is None


def test_close_forgets_the_place(page, built):
    url = (built / "standalone" / "long.html").as_uri()
    page.set_viewport_size({"width": 1440, "height": 900})
    _open(page, url)
    _read_to(page, "part-5")
    _open(page, url)
    assert _offer(page) is not None
    page.click(".okt-resume-x")
    assert page.query_selector(".okt-resume") is None
    _open(page, url)
    assert _offer(page) is None, "a dismissed place came back"


def test_near_the_top_and_a_deep_link_offer_nothing(page, built):
    url = (built / "standalone" / "long.html").as_uri()
    page.set_viewport_size({"width": 1440, "height": 900})
    _open(page, url)
    page.evaluate("() => localStorage.removeItem('oku-resume')")
    _read_to(page, "part-1")
    _open(page, url)
    assert _offer(page) is None, "offered a place that was barely in"

    _read_to(page, "part-9")
    _open(page, url + "#part-2")
    assert _offer(page) is None, "a link to a section must win over the kept place"


def test_one_storage_two_pages_each_keeps_its_own(page, built):
    """file:// shares one localStorage across the tree."""
    long_url = (built / "standalone" / "long.html").as_uri()
    other_url = (built / "standalone" / "other.html").as_uri()
    page.set_viewport_size({"width": 1440, "height": 900})
    _open(page, other_url)
    page.evaluate("() => localStorage.removeItem('oku-resume')")
    _open(page, long_url)
    _read_to(page, "part-8")
    _open(page, other_url)
    assert _offer(page) is None, "another page's place was offered here"
    _open(page, long_url)
    assert "Part 8" in (_offer(page) or {}).get("text", "")


def test_a_removed_section_on_a_changed_page_is_dropped(page, built):
    url = (built / "standalone" / "long.html").as_uri()
    page.set_viewport_size({"width": 1440, "height": 900})
    _open(page, url)
    page.evaluate(
        """() => localStorage.setItem('oku-resume', JSON.stringify({
             [location.pathname]: {id: 'gone', frac: 0.5, sig: '1:1', at: Date.now()}}))"""
    )
    _open(page, url)
    assert _offer(page) is None
    kept = page.evaluate("() => JSON.parse(localStorage.getItem('oku-resume') || '{}')[location.pathname]")
    assert kept is None, "a place that can no longer be found was kept"


def test_a_removed_section_on_an_unchanged_page_offers_the_fraction(page, built):
    url = (built / "standalone" / "long.html").as_uri()
    page.set_viewport_size({"width": 1440, "height": 900})
    _open(page, url)
    sig = page.evaluate(
        """() => { const m = document.getElementById('main-content') || document.querySelector('main');
             return m.querySelectorAll('section[id]').length + ':' + Math.round(m.textContent.length / 400); }"""
    )
    page.evaluate(
        """sig => localStorage.setItem('oku-resume', JSON.stringify({
             [location.pathname]: {id: 'renamed', frac: 0.5, sig, at: Date.now()}}))""",
        sig,
    )
    _open(page, url)
    offer = _offer(page)
    assert offer is not None and "50%" in offer["text"], offer
    page.click(".okt-resume-go")
    _settle(page)
    frac = page.evaluate("scrollY / (document.documentElement.scrollHeight - innerHeight)")
    assert 0.45 <= frac <= 0.55, frac


def test_the_offer_speaks_the_pages_language(page, built, site_server):
    for url in ((built / "standalone" / "uzun.html").as_uri(), f"{site_server}/uzun.html"):
        page.set_viewport_size({"width": 1440, "height": 900})
        _open(page, url)
        _read_to(page, "part-6")
        _open(page, url)
        offer = _offer(page)
        assert offer is not None, url
        assert offer["text"].startswith("Okumaya devam: "), offer


def test_at_390_the_offer_is_reachable_and_covers_nothing(page, built):
    url = (built / "standalone" / "long.html").as_uri()
    page.set_viewport_size({"width": 390, "height": 664})
    _open(page, url)
    _read_to(page, "part-4")
    _open(page, url)
    offer = _offer(page)
    assert offer is not None and offer["inView"], offer
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    # In flow: no fixed or absolute box, so nothing it could sit on top of.
    assert page.evaluate("getComputedStyle(document.querySelector('.okt-resume')).position") in (
        "static",
        "relative",
    )


def test_garbage_in_storage_breaks_nothing(page, built):
    url = (built / "standalone" / "long.html").as_uri()
    _open(page, url)
    page.evaluate("() => localStorage.setItem('oku-resume', '[not json')")
    _open(page, url)
    assert _offer(page) is None
    assert page.query_selector("page-chrome") is not None
