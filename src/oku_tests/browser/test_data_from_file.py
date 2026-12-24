"""A table and a chart whose rows sit in a CSV draw those rows, in both
delivered trees.

The Python half (test_data_from_file.py) shows the rows reach the page
dict. This is the half a reader sees: the table has the file's rows as
real `<tr>`s, the chart one bar per record, and neither tree asked the
network for the CSV — the build put the rows in the page.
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

from ._wait import page_quiet

pytestmark = pytest.mark.browser

PAGE_MD = """---
title: Data
summary: Rows from a file.
---

## Table {#table}

```oku-table
{"src":"data/orders.csv"}
```

## Chart {#chart}

```oku-chart
{"type":"bar","src":"data/minutes.csv"}
```
"""

ORDERS = "Region,Orders\nNorth,1240\nSouth,980\nEast,610\n"
MINUTES = "label,value\n2024,11\n2025,8\n2026,6\n"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    docs = tmp_path_factory.mktemp("data") / "docs"
    (docs / "data").mkdir(parents=True)
    (docs / "data" / "orders.csv").write_text(ORDERS, encoding="utf-8")
    (docs / "data" / "minutes.csv").write_text(MINUTES, encoding="utf-8")
    (docs / "page.md").write_text(PAGE_MD, encoding="utf-8")
    (docs / "page.html").write_text(cli._stub_for("Data"), encoding="utf-8")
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


MEASURE = """() => ({
  cells: [...document.querySelectorAll('main table tbody tr')]
    .map(tr => tr.querySelector('td') && tr.querySelector('td').textContent.trim()),
  barText: (document.getElementById('chart') || {}).textContent || '',
})"""


def _open(page, url):
    asked = []
    page.on("request", lambda r: asked.append(r.url))
    page.goto(url, wait_until="load")
    page.wait_for_function("() => window.__okuRendered === true", timeout=20000)
    page_quiet(page)
    return page.evaluate(MEASURE), asked


def _assert_drawn(seen, asked):
    assert seen["cells"][:3] == ["North", "South", "East"], seen
    for year in ("2024", "2025", "2026"):
        assert year in seen["barText"], seen
    assert [u for u in asked if u.endswith(".csv")] == [], asked


def test_the_standalone_page_draws_the_files_rows(page, built):
    seen, asked = _open(page, (built / "standalone" / "page.html").as_uri())
    _assert_drawn(seen, asked)


def test_the_site_page_draws_the_files_rows(page, site_server):
    seen, asked = _open(page, f"{site_server}/page.html")
    _assert_drawn(seen, asked)
