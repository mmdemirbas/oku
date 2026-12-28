"""A code block that names no language has no empty strip over its code.

The row that holds the label and the buttons stood there with neither: the
buttons come with the pointer. With a mouse they stand beside the code
now, where they cover none of it.
"""

from __future__ import annotations

import pytest

from ._trees import built
from ._wait import page_quiet

pytestmark = pytest.mark.browser


BODY = """
## A

Words.

```
one
```

```
a line of plain text that is long enough to reach the far end of the block and go on past it, and on, and on
second
third
```

```python
x = 1
```
"""


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("t"), BODY)


def _open(browser, dist, width: int, **more):
    page = browser.new_page(viewport={"width": width, "height": 800}, **more)
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    return page


BLOCKS = """() => [...document.querySelectorAll('.okt-pre-host')].map((h) => {
  const box = h.getBoundingClientRect(), pre = h.querySelector('pre').getBoundingClientRect(), r = document.createRange();
  r.selectNodeContents(h.querySelector('pre code'));
  const words = [...r.getClientRects()].filter((q) => q.width);
  const hits = [...h.querySelectorAll('.okt-code-bar button')].map((b) => b.getBoundingClientRect()).filter((b) => b.width)
    .filter((b) => words.some((q) => Math.min(q.right, pre.right) > b.left + 0.5 && q.left < b.right && q.bottom > b.top + 0.5 && q.top < b.bottom - 0.5));
  return { over: Math.min(...words.map((q) => q.top)) - box.top, hits: hits.length, buttons: h.querySelectorAll('.okt-code-bar button').length,
    label: !!h.querySelector('.okt-code-lang') }; })"""


def test_no_strip_and_no_button_on_the_code(browser, dist):
    page = _open(browser, dist, 1280)
    page.hover(".okt-pre-host")
    one, long, python = page.evaluate(BLOCKS)
    page.close()
    assert not one["label"] and python["label"]
    assert one["over"] <= 24 and long["over"] <= 24, (one, long)
    assert [b["hits"] for b in (one, long, python)] == [0, 0, 0]
    assert one["buttons"] >= 1


def test_a_finger_keeps_its_row(browser, dist):
    page = _open(browser, dist, 390, has_touch=True, is_mobile=True)
    blocks = page.evaluate(BLOCKS)
    page.close()
    assert [b["hits"] for b in blocks] == [0, 0, 0]
