"""A gantt for a period that is not now is drawn at the column's size.

Mermaid draws a line at today's date and sizes the drawing to
everything drawn. A one-week plan in January, read in December, put the
line far to the right: measured, a viewBox 66079 units wide drawn in a
738px column, 2px tall. `__okuTrimGanttToday` drops a today line that
falls outside the plan's own span and measures the width again; a today
inside the span keeps its line.
"""

from __future__ import annotations

import datetime as dt

from ._wait import diagram_drawn, until

MOUNT = """([id, src]) => {
  const el = document.createElement('oku-diagram');
  el.id = id;
  const s = document.createElement('script');
  s.type = 'text/x-mermaid';
  s.textContent = src;
  el.appendChild(s);
  document.querySelector('main section').appendChild(el);
}"""

SHAPE = """(el) => {
  const svg = [...el.querySelectorAll('svg')].sort((a, b) => b.getBoundingClientRect().width - a.getBoundingClientRect().width)[0];
  const r = svg.getBoundingClientRect();
  return { vbw: svg.viewBox.baseVal.width, w: r.width, h: r.height, today: !!svg.querySelector('line.today'),
           host: el.getBoundingClientRect().width, tasks: svg.querySelectorAll('rect.task').length };
}"""


def _gantt(start: dt.date) -> str:
    return (
        "gantt\n  dateFormat YYYY-MM-DD\n  section Bir\n"
        f"  Görev A :a1, {start.isoformat()}, 3d\n  Görev B :after a1, 4d\n"
    )


def _draw(page, site_url, start):
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(f"{site_url}/docs/index.html")
    page.wait_for_selector("main section")
    page.evaluate(MOUNT, ["g", _gantt(start)])
    diagram_drawn(page, "#g")
    until(page, "() => document.querySelector('#g')._rendered === true", what="the gantt rendered")
    return page.evaluate(SHAPE, page.locator("#g").element_handle())


def test_a_plan_in_the_past_is_drawn_at_the_columns_size(page, site_url):
    shape = _draw(page, site_url, dt.date.today() - dt.timedelta(days=400))
    assert shape["tasks"] == 2, shape
    assert not shape["today"], f"the today line was kept outside the plan: {shape}"
    assert shape["vbw"] <= 2 * shape["host"], (
        f"drawing {shape['vbw']:.0f} units wide in a {shape['host']:.0f}px host"
    )
    assert shape["h"] >= 60, f"the gantt is drawn {shape['h']:.0f}px tall"


def test_a_plan_in_the_future_is_drawn_at_the_columns_size(page, site_url):
    shape = _draw(page, site_url, dt.date.today() + dt.timedelta(days=400))
    assert not shape["today"], shape
    assert shape["vbw"] <= 2 * shape["host"], shape
    assert shape["h"] >= 60, shape


def test_a_plan_that_spans_today_keeps_its_today_line(page, site_url):
    """The opposite case, so the file cannot pass on a kit that drops
    the line always."""
    shape = _draw(page, site_url, dt.date.today() - dt.timedelta(days=2))
    assert shape["today"], f"the today line went though today is inside the plan: {shape}"
    assert shape["h"] >= 60, shape
