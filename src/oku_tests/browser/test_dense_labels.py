"""A chart with four times the data keeps its labels apart.

Found by the figure sweep growing every list in the shipped examples four
times: labels written where each point put them, with nothing looking at
the neighbours. Across 48 loads (390 and 1440px, four variants) the
sweep counted connected-scatter 480 overlaps, pareto 108, slope 46,
polar-area 8. The shipped payloads are too small to show any of it.

The detector is `tools/text_fit_audit.py`'s, imported rather than
copied, scoped to one figure at a time on a shared page.
"""

from __future__ import annotations

from collections import Counter

import pytest

from ._dense import CHARTS, ROOT, load_tool, open_page, serve, variant

pytestmark = pytest.mark.browser

_audit = load_tool("_text_fit_audit", ROOT / "tools" / "text_fit_audit.py")

DENSE_LABELS = ["connected-scatter", "slope", "pareto", "polar-area"]
FIGURES = {f"{kind}-{v}": variant(CHARTS[kind], v) for kind in DENSE_LABELS for v in ("many", "manywordy")}


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    with serve(tmp_path_factory.mktemp("denselabels").resolve(), {"labels": FIGURES}) as url:
        yield url


@pytest.mark.parametrize("width", [390, 1440])
def test_dense_labels_do_not_run_into_each_other(browser, served, width):
    pg = open_page(browser, f"{served}/labels.html", width)
    try:
        findings, looked = [], 0
        for name in FIGURES:
            got = pg.evaluate(_audit.AUDIT, f"#c-{name}")
            assert "error" not in got, f"{name}: {got}"
            looked += got.get("texts", 0)
            findings += [{"figure": name, **f} for f in got["findings"] if f["cls"] == "overlap"]
    finally:
        pg.close()
    assert looked > 200, f"only {looked} labels seen — the dense fixture stopped being dense"
    assert not findings, (
        f"{len(findings)} overlapping labels at {width}px: "
        f"{Counter(f['figure'] for f in findings).most_common(6)}; "
        + "; ".join(f"{f['figure']} {f.get('where')} {f.get('text', '')[:50]!r}" for f in findings[:6])
    )
