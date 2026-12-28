"""An insight cannot be taken for a callout, whatever its section's hue.

It was a pale plate of the section's hue. The fifth hue is a pink, and in
that section the page's main takeaway was drawn as a danger callout is.
"""

from __future__ import annotations

import json

import pytest

from ._trees import built
from ._wait import page_quiet

pytestmark = pytest.mark.browser


def _fence(tag: str, payload: dict) -> str:
    return f"```{tag}\n{json.dumps(payload)}\n```\n\n"


BODY = "".join(
    f"## S{i}\n\nWords.\n\n" + _fence("oku-insight", {"b": "One thing to **keep**."}) for i in range(8)
) + "".join(f"> [!{kind}]\n> Words.\n\n" for kind in ("DANGER", "WARNING", "TIP", "NOTE", "IMPORTANT"))


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    return built(tmp_path_factory.mktemp("t"), BODY)


PLATES = """() => {
  const ctx = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgb = (v, on) => { ctx.fillStyle = on; ctx.fillRect(0, 0, 1, 1); ctx.fillStyle = v; ctx.fillRect(0, 0, 1, 1);
    return [...ctx.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const card = getComputedStyle(document.documentElement).getPropertyValue('--surface').trim();
  const of = (s) => [...document.querySelectorAll(s)].map((e) => { const c = getComputedStyle(e);
    return { plate: rgb(c.backgroundColor, card), edge: c.borderLeftWidth === '0px' ? null : rgb(c.borderLeftColor, card),
      icon: getComputedStyle(e, '::before').content !== 'none', px: parseFloat(c.fontSize) }; });
  return { insight: of('.insight'), callout: of('.callout'), text: parseFloat(getComputedStyle(document.querySelector('main p')).fontSize) }; }"""


def _spread(rgb: list[int]) -> int:
    return max(rgb) - min(rgb)


@pytest.mark.parametrize("accent", ["rose", "teal"])
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("style", ["spectrum", "calm", "cards"])
def test_its_plate_has_no_hue_and_it_has_no_icon(browser, tmp_path, style, theme, accent):
    dist = built(tmp_path, BODY, f"accent: {accent}\nstyle: {style}\n")
    page = browser.new_page(viewport={"width": 1280, "height": 800}, color_scheme=theme)
    page.goto((dist / "standalone" / "p.html").as_uri())
    page_quiet(page)
    got = page.evaluate(PLATES)
    page.close()
    assert len(got["insight"]) == 8 and len(got["callout"]) == 5
    assert len({tuple(i["plate"]) for i in got["insight"]}) == 1, "the same plate in every section"
    danger = got["callout"][0]
    for i in got["insight"]:
        # The kit's quiet surfaces lean a little to the blue of its canvas.
        assert _spread(i["plate"]) <= 30 and i["plate"][0] <= i["plate"][2] + 4, i
        assert i["edge"] is None or _spread(i["edge"]) <= 50, i
        assert not i["icon"] and danger["icon"]
        assert i["px"] > got["text"], "it is set larger than the text, which no callout is"
