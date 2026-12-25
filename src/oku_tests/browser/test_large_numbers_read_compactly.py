"""A chart of values in the millions says `80M`, not `80000k`.

`fmtNum` and `fmtTicks` knew one unit, k, so the figure sweep's `huge`
variant — every shipped example's values times ten million — drew axes
reading `1200000k` and labels reading `60000k`: seven digits and a suffix,
longer than the number and harder to read. They know M and B now.

Every chart type in `kit/schema/examples.json`, so a renderer that prints
a number its own way is caught the day it lands.
"""

from __future__ import annotations

import re
from collections import Counter

import pytest

from ._dense import CHARTS, open_page, serve, variant

pytestmark = pytest.mark.browser

# A k-number of four or more digits: a value a larger unit should carry.
LONG_K = re.compile(r"(?<![\w.])-?\d{4,}(?:\.\d+)?k\b")

TEXTS = r"""() => [...document.querySelectorAll('svg.okc-svg text, .bar-chart *')]
  .filter((t) => t.checkVisibility({ visibilityProperty: true }))
  .map((t) => {
    const sec = t.closest('section');
    const own = [...t.childNodes].filter((n) => n.nodeType === 3).map((n) => n.nodeValue).join('');
    return [sec && sec.id ? sec.id.replace(/^c-/, '') : '?', own];
  })"""


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    pages = {"huge": {kind: variant(payload, "huge") for kind, payload in CHARTS.items()}}
    with serve(tmp_path_factory.mktemp("largenumbers").resolve(), pages) as url:
        yield url


def test_no_label_spells_millions_in_thousands(browser, served):
    pg = open_page(browser, f"{served}/huge.html", 1440)
    try:
        texts = pg.evaluate(TEXTS)
    finally:
        pg.close()
    assert len(texts) > 500, f"only {len(texts)} labels read — the page stopped drawing charts"
    bad = [(chart, s) for chart, s in texts if LONG_K.search(s)]
    assert not bad, (
        f"{len(bad)} labels in thousands past 999k: {Counter(c for c, _ in bad).most_common(8)}; "
        + "; ".join(f"{c} {s!r}" for c, s in bad[:8])
    )
