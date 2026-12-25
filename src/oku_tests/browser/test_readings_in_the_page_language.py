"""A chart reading speaks the page's language in the kit's words, and the
author's words in the author's.

A reading is a list of rows, and a row's name had two owners. `median`,
`share`, `count`, `start` are the kit's names for a statistic it
computed; a series name, an axis label, a column key are the author's.
Every row was `{ k: 'median' }`, so the kit's words were English on
every page, and nothing could translate them without also translating
an author's column that happened to be called `value`. The payload now
says which is which: `k` is the author's and is shown verbatim, `kit`
is the kit's and is looked up under `reading:`.

Both halves are held here, in both delivery modes (standalone inlines
the string table; the site fetches it, so a payload serialised at render
can predate it):

  - the kit's words come out Turkish — a box plot's five numbers, a bar
    chart's footer, a mark's `<title>`;
  - the author's words come through unchanged, even when they are a
    word the table translates (`Close`, `Copy`) and even after a localize
    pass runs over the open reading.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import threading
from pathlib import Path

import pytest

from oku import cli

from ._wait import page_quiet
from .test_i18n_runtime import _TABLE

pytestmark = pytest.mark.browser

# `Close` and `Copy` are table keys (the kit's buttons), so an author's
# box or column named that way is exactly what the walk would rewrite.
BOX = {
    "type": "box-plot",
    "title": "Gecikme",
    "boxes": [{"label": "Close", "min": 18, "q1": 32, "median": 48, "q3": 60, "max": 86}],
}
PARCOORD = {
    "type": "parallel-coordinates",
    "title": "Derleme",
    "variables": [{"key": "copy", "label": "Copy"}, {"key": "value", "label": "value"}],
    "records": [{"copy": 1, "value": 3, "_label": "a"}, {"copy": 2, "value": 1, "_label": "b"}],
}
BAR = {"type": "bar", "rows": [{"label": "Spark", "value": 95}, {"label": "Flink", "value": 80}]}
NETWORK = {
    "type": "network",
    "title": "Bağlar",
    "nodes": [{"id": "index"}, {"id": "cli"}],
    "links": [{"source": "index", "target": "cli"}],
}


def _fence(spec: dict) -> str:
    return "```oku-chart\n" + json.dumps(spec, ensure_ascii=False) + "\n```\n"


PAGE_MD = (
    "---\ntitle: Okumalar\nsummary: Bir grafiğin okuması.\nlang: tr\n---\n\n## Grafikler {#grafikler}\n\n"
    + "\n".join(_fence(s) for s in (BOX, PARCOORD, BAR, NETWORK))
)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("readings") / "docs"
    docs.mkdir(parents=True)
    (docs / "page.md").write_text(PAGE_MD, encoding="utf-8")
    (docs / "page.html").write_text(cli._stub_for("Page"), encoding="utf-8")
    (docs / "kit.json").write_text('{"rebuild_command": false}', encoding="utf-8")
    cwd = Path.cwd()
    os.chdir(docs)
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return docs / "dist"


@pytest.fixture(scope="module")
def served(built):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):  # noqa: D401
            pass

    srv = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Quiet, directory=str(built / "site"))
    )
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/page.html"
    srv.shutdown()


# Show a mark's reading by focus (the same `showRich` a hover reaches),
# then run a localize pass over the open reading, as a late table would.
READ = """(sel) => {
  const el = document.querySelector(sel);
  el.focus();
  window.__okuI18n.localize(document);
  const tip = el.closest('oku-chart').querySelector(':scope > .okc-tooltip');
  const text = (s) => [...tip.querySelectorAll(s)].map((e) => e.textContent.trim());
  return { label: text('.okc-tt-label'), keys: text('.okc-tt-kv dt'), title: (el.querySelector('title') || {}).textContent || '' };
}"""


def _readings(browser, url):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    try:
        page.goto(url, wait_until="load")
        page_quiet(page)
        page.evaluate("() => window.__okuI18n.load()")
        page_quiet(page)
        out = {
            "box": page.evaluate(READ, ".okc-boxplot-iqr"),
            "parcoord": page.evaluate(READ, ".okc-parcoord-line"),
            "network": page.evaluate(
                "() => { window.__okuI18n.localize(document); return document.querySelector('.okc-network-node title').textContent; }"
            ),
        }
        fill = page.locator(".bar-fill").first
        fill.hover()
        page.wait_for_selector(".okc-tooltip.visible .okc-tt-coords")
        out["barFooter"] = page.evaluate(
            "() => document.querySelector('.okc-tooltip.visible .okc-tt-coords').textContent.trim()"
        )
        return out
    finally:
        context.close()


@pytest.mark.parametrize("mode", ["standalone", "site"])
def test_a_reading_is_in_the_page_language_and_the_author_s_words_are_not(mode, built, served, browser):
    url = (built / "standalone" / "page.html").as_uri() if mode == "standalone" else served
    got = _readings(browser, url)
    tr = {k: _TABLE["reading:" + k] for k in ("min", "q1", "median", "q3", "max")}

    # The kit's words: the five numbers it computed, in Turkish.
    assert got["box"]["keys"] == list(tr.values()), (mode, got["box"])
    # The author's box is `Close`, which the table translates as a
    # button; as a reading's label it is the author's and stays.
    assert got["box"]["label"] == ["Close"], (mode, got["box"])
    # The mark's own title is the kit's sentence around the author's name.
    assert got["box"]["title"].startswith("Close: " + tr["min"] + " 18"), (mode, got["box"])
    assert "min" not in got["box"]["title"] and "med " not in got["box"]["title"], (mode, got["box"])

    # The author's field names, two of them words the kit also uses.
    assert got["parcoord"]["keys"] == ["Copy", "value"], (mode, got["parcoord"])

    # A footer the kit composed, and a title drawn at render.
    assert got["barFooter"].startswith(_TABLE["reading:of {0}"].split("{0}")[0]), (mode, got)
    assert got["network"].endswith(" · derece 1"), (mode, got)
    assert got["network"].split(" · ")[0] in {"index", "cli"}, (mode, got)
