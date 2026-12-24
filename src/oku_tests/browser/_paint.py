"""What the eye receives under a label in an SVG figure, measured in the page.

Contrast arithmetic on tokens (test_colour_contrast.py) cannot see what
a renderer actually paints: Mermaid derives most of its palette at run
time, applies opacities, and stacks shapes. `LABELS` walks every text
leaf of a figure — SVG text and the HTML inside a foreignObject — finds
every filled shape painted before it under its centre (`isPointInFill`,
so a path's bounding box does not count as its fill), composites them
over the page, and returns the ratio of the label's own colour on that.

`STROKES` answers the other question a figure asks: is a line or a mark
visible on the page it is drawn on.
"""

from __future__ import annotations

_COLOUR = r"""
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', { willReadFrequently: true });
  const rgba = (s) => {
    if (!s || s === 'none' || s.startsWith('url(')) return null;
    cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = s; cx.fillRect(0, 0, 1, 1);
    const d = cx.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
  const lum = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const blend = (t, u) => [t[0] * t[3] + u[0] * (1 - t[3]), t[1] * t[3] + u[1] * (1 - t[3]), t[2] * t[3] + u[2] * (1 - t[3]), 1];
  const hex = (c) => '#' + c.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
  const opacityOf = (e, stop) => {
    let o = 1;
    for (let n = e; n && n.nodeType === 1 && n !== stop; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity || '1');
    return o;
  };
  const behind = (el) => {
    const stack = [];
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const c = rgba(getComputedStyle(n).backgroundColor);
      if (c && c[3] > 0) { stack.push(c); if (c[3] >= 0.99) break; }
    }
    let bg = rgba(getComputedStyle(document.body).backgroundColor);
    if (!bg || bg[3] === 0) bg = [255, 255, 255, 1];
    for (let i = stack.length - 1; i >= 0; i--) bg = blend(stack[i], bg);
    return bg;
  };
"""

LABELS = (
    "(root) => {"
    + _COLOUR
    + r"""
  const svg = [...root.querySelectorAll('svg')].sort((a, b) => b.getBoundingClientRect().width - a.getBoundingClientRect().width)[0];  // the figure, not a toolbar icon
  if (!svg) return [];
  const SHAPES = 'rect, circle, ellipse, path, polygon';
  const SKIP = 'defs, clipPath, mask, marker, pattern, symbol, .okt-bar';
  const leaves = [];
  for (const t of svg.querySelectorAll('text')) {
    if (t.closest(SKIP)) continue;
    const spans = [...t.querySelectorAll('tspan')].filter((s) => s.textContent.trim());
    for (const l of (spans.length ? spans : [t])) if (l.textContent.trim()) leaves.push({ el: l, html: false });
  }
  for (const fo of svg.querySelectorAll('foreignObject')) {
    const w = document.createTreeWalker(fo, NodeFilter.SHOW_TEXT);
    const seen = new Set();
    for (let n = w.nextNode(); n; n = w.nextNode()) if (n.textContent.trim() && !seen.has(n.parentElement)) { seen.add(n.parentElement); leaves.push({ el: n.parentElement, html: true, fo }); }
  }
  const out = [];
  for (const { el, html, fo } of leaves) {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || opacityOf(el, svg) < 0.05) continue;
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const anchor = fo || el;
    let bg = behind(svg);
    for (const s of svg.querySelectorAll(SHAPES)) {
      if (s.closest(SKIP) || s.contains(anchor)) continue;
      if (!(s.compareDocumentPosition(anchor) & Node.DOCUMENT_POSITION_FOLLOWING)) continue;
      const b = s.getBoundingClientRect();
      if (x < b.left || x > b.right || y < b.top || y > b.bottom) continue;
      const scs = getComputedStyle(s);
      const fill = rgba(scs.fill);
      if (!fill || fill[3] === 0 || scs.visibility === 'hidden') continue;
      const op = fill[3] * parseFloat(scs.fillOpacity || '1') * opacityOf(s, svg);
      if (op < 0.05) continue;
      const m = s.getScreenCTM();
      if (m) { const p = svg.createSVGPoint(); p.x = x; p.y = y; if (!s.isPointInFill(p.matrixTransform(m.inverse()))) continue; }
      bg = blend([fill[0], fill[1], fill[2], op], bg);
    }
    if (html) {
      // a foreignObject label may carry its own plate (an edge label)
      const own = [];
      for (let n = el; n && n !== fo; n = n.parentElement) { const c = rgba(getComputedStyle(n).backgroundColor); if (c && c[3] > 0) own.push(c); }
      for (let i = own.length - 1; i >= 0; i--) bg = blend(own[i], bg);
    }
    let fg = rgba(html ? cs.color : cs.fill);
    if (!fg) continue;
    fg = blend([fg[0], fg[1], fg[2], fg[3] * opacityOf(el, svg)], bg);
    out.push({ text: el.textContent.trim().slice(0, 40), fg: hex(fg), bg: hex(bg), ratio: +ratio(fg, bg).toFixed(2) });
  }
  return out;
}"""
)

STROKES = (
    "([root, sel, prop]) => {"
    + _COLOUR
    + r"""
  const svg = [...root.querySelectorAll('svg')].sort((a, b) => b.getBoundingClientRect().width - a.getBoundingClientRect().width)[0];  // the figure, not a toolbar icon
  if (!svg) return [];
  const page = behind(svg);
  return [...svg.querySelectorAll(sel)].map((e) => {
    const c = rgba(getComputedStyle(e)[prop]);
    if (!c) return null;
    const seen = blend([c[0], c[1], c[2], c[3] * opacityOf(e, svg)], page);
    return { cls: (e.getAttribute('class') || e.tagName).slice(0, 40), colour: hex(seen), page: hex(page), ratio: +ratio(seen, page).toFixed(2) };
  }).filter(Boolean);
}"""
)
