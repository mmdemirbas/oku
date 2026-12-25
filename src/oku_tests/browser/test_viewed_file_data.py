"""A viewed markdown file's table and chart draw the rows their `src` names.

Opened from a `#f/` chip in all three delivery modes. The table and the
chart naming `data/orders.csv` beside the note draw its rows; the table
naming a file that is not there draws a card that says which file and
why, in place of the generic "missing a required field" one.
"""

from __future__ import annotations

import argparse
import http.server
import os
import threading
from pathlib import Path

import pytest

from oku import cli

from .. import test_viewed_file_data as build_half
from ._wait import page_quiet

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = build_half.make_project(tmp_path_factory.mktemp("vieweddata"))
    cwd = Path.cwd()
    os.chdir(root / "docs")
    try:
        assert cli.cmd_build(argparse.Namespace(no_search=True, no_vendor=True)) == 0
    finally:
        os.chdir(cwd)
    return root


def _static(directory: Path):
    return type(
        "H",
        (http.server.SimpleHTTPRequestHandler,),
        {
            "__init__": lambda s, *a, **k: http.server.SimpleHTTPRequestHandler.__init__(
                s, *a, directory=str(directory), **k
            ),
            "log_message": lambda *a: None,
        },
    )


@pytest.fixture(params=["standalone", "site", "serve"])
def opened(request, project, browser):
    docs = project / "docs"
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    httpd = None
    if request.param == "standalone":
        url = (docs / "dist" / "standalone" / "index.html").as_uri()
    else:
        handler = (
            _static(docs / "dist" / "site") if request.param == "site" else cli._make_serve_handler(docs)
        )
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{httpd.server_address[1]}/index.html"
    try:
        page.goto(url, wait_until="load")
        page_quiet(page)
        yield page
    finally:
        context.close()
        if httpd:
            httpd.shutdown()


def test_the_viewed_file_draws_its_rows_and_names_what_it_could_not_read(opened):
    opened.click("main .okt-fp[data-status='ok'] .okt-fp-label")
    opened.wait_for_function(
        "() => { const b = document.querySelector('.okt-mdview .okt-mdview-rendered');"
        " return b && b.querySelector('table') && b.querySelector('.bar-chart'); }",
        timeout=8000,
    )
    got = opened.evaluate(
        """() => {
          const b = document.querySelector('.okt-mdview .okt-mdview-rendered');
          return {
            cells: [...b.querySelectorAll('table tbody td')].map((td) => td.textContent.trim()),
            heads: [...b.querySelectorAll('table thead th')].map((th) => th.textContent.trim()).filter(Boolean),
            // A bar chart draws as HTML; its labels are the file's rows.
            chart: [...b.querySelectorAll('.bar-chart')].map((c) => c.textContent.includes('south')),
            errors: [...b.querySelectorAll('.okt-block-error')].map((e) => e.textContent),
          };
        }"""
    )
    assert got["cells"][:4] == ["north", "3", "south", "5"], got
    assert got["heads"][:2] == ["label", "value"], got
    assert got["chart"] == [True], got
    assert len(got["errors"]) == 1, got
    assert "data/gone.csv" in got["errors"][0] and "no file at that path" in got["errors"][0], got
