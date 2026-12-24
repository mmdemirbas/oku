// Rendering audit for one figure host. Called as (sel) => {...}.
// Returns { kind, findings: [...], stats: {...} }. Every finding is a
// measurement: a box, an attribute value, a contrast ratio.
(sel) => {
  const sec = document.querySelector(sel);
  const host = sec && sec.querySelector('oku-chart, oku-diagram');
  if (!host) return { error: 'no host' };
  const F = [];
  const isDiagram = host.tagName.toLowerCase() === 'oku-diagram';

  // ---------- colour ----------
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', { willReadFrequently: true });
  const rgba = (s) => {
    if (!s || s === 'none' || s.startsWith('url(')) return null;
    cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = s;
    const probe = cx.fillStyle; cx.fillRect(0, 0, 1, 1);
    const d = cx.getImageData(0, 0, 1, 1).data;
    if (d[3] === 0) return [0, 0, 0, 0];
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const lin = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
  const lum = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const blend = (top, under) => {
    const a = top[3];
    return [top[0] * a + under[0] * (1 - a), top[1] * a + under[1] * (1 - a), top[2] * a + under[2] * (1 - a), 1];
  };
  const hex = (c) => c ? '#' + c.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, '0')).join('') : null;

  const shown = (e) => {
    for (let n = e; n && n.nodeType === 1; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.display === 'none' || cs.visibility === 'hidden') return false;
      if (parseFloat(cs.opacity) === 0) return false;
    }
    return true;
  };
  const effOpacity = (e, stop) => {
    let o = 1;
    for (let n = e; n && n.nodeType === 1 && n !== stop; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity || '1');
    return o;
  };
  // HTML background: first non-transparent ancestor background, blended down.
  const pageBg = () => {
    let c = rgba(getComputedStyle(document.body).backgroundColor);
    if (!c || c[3] === 0) c = rgba(getComputedStyle(document.documentElement).backgroundColor);
    if (!c || c[3] === 0) c = [255, 255, 255, 1];
    return c;
  };
  const htmlBg = (el) => {
    const stack = [];
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const c = rgba(getComputedStyle(n).backgroundColor);
      if (c && c[3] > 0) { stack.push(c); if (c[3] >= 0.99) break; }
    }
    let bg = pageBg();
    for (let i = stack.length - 1; i >= 0; i--) bg = blend(stack[i], bg);
    return bg;
  };
  const SKIP_ANC = 'defs, clipPath, mask, marker, pattern, symbol, .okt-bar, .okc-tooltip';
  const SHAPES = 'rect, circle, ellipse, path, polygon';
  // The SVG shape painted under screen point (x, y), before `textEl` in paint order.
  const shapeUnder = (svg, x, y, textEl) => {
    let best = null;
    const svgR = svg.getBoundingClientRect();
    const area = svgR.width * svgR.height;
    for (const s of svg.querySelectorAll(SHAPES)) {
      if (s.closest(SKIP_ANC)) continue;
      if (textEl && !(s.compareDocumentPosition(textEl) & Node.DOCUMENT_POSITION_FOLLOWING)) continue;
      if (textEl && s.contains(textEl)) continue;
      const r = s.getBoundingClientRect();
      if (x < r.left || x > r.right || y < r.top || y > r.bottom) continue;
      const cs = getComputedStyle(s);
      const fill = rgba(cs.fill);
      if (!fill || fill[3] === 0) continue;
      const op = parseFloat(cs.fillOpacity || '1') * effOpacity(s, svg);
      if (op < 0.05) continue;
      let inside = true;
      try {
        const m = s.getScreenCTM();
        if (m && s.isPointInFill) {
          const p = svg.createSVGPoint(); p.x = x; p.y = y;
          inside = s.isPointInFill(p.matrixTransform(m.inverse()));
        }
      } catch (e) {}
      if (!inside) continue;
      best = { el: s, fill: [fill[0], fill[1], fill[2], fill[3] * op], big: r.width * r.height > 0.6 * area };
    }
    return best;
  };
  const bgAt = (svg, x, y, textEl) => {
    let bg = htmlBg(svg);
    // collect every shape under the point in paint order and blend them
    const under = [];
    for (const s of svg.querySelectorAll(SHAPES)) {
      if (s.closest(SKIP_ANC)) continue;
      if (textEl && !(s.compareDocumentPosition(textEl) & Node.DOCUMENT_POSITION_FOLLOWING)) continue;
      if (textEl && s.contains(textEl)) continue;
      const r = s.getBoundingClientRect();
      if (x < r.left || x > r.right || y < r.top || y > r.bottom) continue;
      if (!shown(s)) continue;
      const cs = getComputedStyle(s);
      const fill = rgba(cs.fill);
      if (!fill || fill[3] === 0) continue;
      const op = parseFloat(cs.fillOpacity || '1') * effOpacity(s, svg);
      if (op < 0.05) continue;
      let inside = true;
      try {
        const m = s.getScreenCTM();
        if (m && s.isPointInFill) { const p = svg.createSVGPoint(); p.x = x; p.y = y; inside = s.isPointInFill(p.matrixTransform(m.inverse())); }
      } catch (e) {}
      if (!inside) continue;
      under.push({ s, c: [fill[0], fill[1], fill[2], fill[3] * op] });
    }
    for (const u of under) bg = blend(u.c, bg);
    return { bg, top: under.length ? under[under.length - 1].s : null };
  };
  const desc = (e) => {
    if (!e) return null;
    const c = (e.getAttribute && e.getAttribute('class')) || '';
    return e.tagName.toLowerCase() + (c ? '.' + String(c).trim().split(/\s+/).slice(0, 2).join('.') : '');
  };
  const txt = (e) => {
    let out = '';
    const walk = (n) => { for (const k of n.childNodes) { if (k.nodeType === 3) out += k.textContent; else if (k.nodeType === 1 && !/^(title|desc|metadata|style|script)$/i.test(k.tagName)) walk(k); } };
    walk(e); return out.replace(/\s+/g, ' ').trim();
  };

  // ---------- which svg is the figure ----------
  const svgs = [...host.querySelectorAll('svg')].filter((s) => !s.closest('.okt-bar') && !s.parentElement.closest('svg'));
  let main = host.querySelector('svg.okc-svg');
  if (!main) { let best = 0; for (const s of svgs) { const r = s.getBoundingClientRect(); if (r.width * r.height > best) { best = r.width * r.height; main = s; } } }
  const hostR = host.getBoundingClientRect();
  const stats = { hostW: Math.round(hostR.width), hostH: Math.round(hostR.height), svgs: svgs.length };

  // ---------- error / blank ----------
  const errCard = host.querySelector('.okd-error-card, [role="alert"]');
  if (errCard) F.push({ cls: 'error-card', text: (errCard.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 220) });
  const htmlBars = host.querySelectorAll('.okt-bar-row, [data-hover-payload]').length;
  if (main) {
    const r = main.getBoundingClientRect();
    stats.svgW = Math.round(r.width); stats.svgH = Math.round(r.height);
    const vb = main.viewBox && main.viewBox.baseVal;
    if (vb && vb.width) { stats.vb = [vb.x, vb.y, vb.width, vb.height].map((v) => +v.toFixed(1)); stats.scale = +(r.width / vb.width).toFixed(3); }
    if (vb && vb.width && vb.width <= 16 && vb.height <= 16) F.push({ cls: 'blind', vb: stats.vb });
    if (!errCard && (r.width < 40 || r.height < 40)) F.push({ cls: 'tiny', w: Math.round(r.width), h: Math.round(r.height) });
    if (r.right > hostR.right + 1.5 || r.left < hostR.left - 1.5) {
      // overflow of the figure past its host: only a defect when no scroller holds it
      let scroller = null;
      for (let n = main.parentElement; n && n !== host.parentElement; n = n.parentElement) {
        const cs = getComputedStyle(n);
        if (/(auto|scroll)/.test(cs.overflowX) && n.scrollWidth > n.clientWidth + 1) { scroller = n; break; }
      }
      if (!scroller) F.push({ cls: 'svg-past-host', px: +Math.max(r.right - hostR.right, hostR.left - r.left).toFixed(1) });
      else stats.scrolls = true;
    }
  } else if (!errCard && !htmlBars) {
    F.push({ cls: 'blank', text: txt(host).slice(0, 120) });
  }
  if (document.scrollingElement.scrollWidth > innerWidth + 1) F.push({ cls: 'page-hscroll', px: document.scrollingElement.scrollWidth - innerWidth });

  // ---------- attributes: NaN / Infinity / undefined / negative sizes ----------
  const BADV = /(NaN|Infinity|undefined|\[object)/;
  const sizeAttrs = ['width', 'height', 'r', 'rx', 'ry'];
  let nBad = 0;
  for (const e of host.querySelectorAll('*')) {
    if (e.closest('script, .okd-error-card, .okd-error-source')) continue;
    for (const a of e.attributes) {
      if (/^(data-|aria-|class|id|href|xlink)/.test(a.name) && !/^data-hover-payload$/.test(a.name)) continue;
      if (BADV.test(a.value)) { if (nBad++ < 6) F.push({ cls: 'bad-attr', el: desc(e), attr: a.name, value: a.value.slice(0, 120) }); }
      if (sizeAttrs.includes(a.name) && e.namespaceURI === 'http://www.w3.org/2000/svg' && parseFloat(a.value) < 0) {
        if (nBad++ < 6) F.push({ cls: 'neg-size', el: desc(e), attr: a.name, value: a.value });
      }
    }
  }
  for (const t of host.querySelectorAll('text, tspan, span, div, td, li, p')) {
    if (t.closest('script, .okd-error-card, .okd-error-source, .okc-tooltip, title')) continue;
    if (t.children.length && t.tagName.toLowerCase() !== 'text') continue;
    const s = txt(t);
    if (/(^|\W)(NaN|Infinity|undefined|null)(\W|$)|\[object Object\]/.test(s) && shown(t)) {
      if (nBad++ < 8) F.push({ cls: 'bad-text', el: desc(t), text: s.slice(0, 80) });
    }
  }
  stats.bad = nBad;

  // ---------- marks ----------
  let marks = 0, outside = 0, outsideEx = [];
  if (main) {
    const sr = main.getBoundingClientRect();
    for (const s of main.querySelectorAll(SHAPES + ', line, polyline')) {
      if (s.closest(SKIP_ANC)) continue;
      if (!shown(s)) continue;
      const r = s.getBoundingClientRect();
      if (r.width < 0.3 && r.height < 0.3) continue;
      marks++;
      const out = Math.max(sr.left - r.left, r.right - sr.right, sr.top - r.top, r.bottom - sr.bottom);
      if (out > 2) {
        // clipped by a clip-path inside the svg? then the svg clip is moot
        let clipped = false;
        for (let n = s; n && n !== main; n = n.parentElement) if (n.getAttribute('clip-path') || getComputedStyle(n).clipPath !== 'none') { clipped = true; break; }
        if (!clipped) { outside++; if (outsideEx.length < 3) outsideEx.push({ el: desc(s), px: +out.toFixed(1) }); }
      }
    }
    if (outside) F.push({ cls: 'mark-outside-svg', n: outside, ex: outsideEx });
    stats.marks = marks;
    if (!errCard && marks < 2 && !htmlBars) F.push({ cls: 'no-marks', marks });
  }

  // ---------- text: contrast, overflow of its shape, size ----------
  const leaves = [];
  for (const t of host.querySelectorAll('svg text')) {
    if (t.closest(SKIP_ANC)) continue;
    const spans = [...t.querySelectorAll('tspan')].filter((s) => txt(s));
    for (const leaf of (spans.length ? spans : [t])) { if (txt(leaf) && shown(leaf)) leaves.push({ el: leaf, svg: leaf.closest('svg'), html: false }); }
  }
  // HTML text: mermaid foreignObject labels and the kit's own HTML (legends, html bars)
  const walker = document.createTreeWalker(host, NodeFilter.SHOW_TEXT);
  const htmlEls = new Set();
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (!n.textContent.trim()) continue;
    const p = n.parentElement;
    if (!p || p.closest('svg text, script, style, title, .okt-bar, .okc-tooltip, .okd-error-card, .okd-error-source, .okd-source, pre, details:not([open])')) continue;
    if (p.namespaceURI === 'http://www.w3.org/2000/svg' && !p.closest('foreignObject')) continue;
    htmlEls.add(p);
  }
  for (const p of htmlEls) if (shown(p)) leaves.push({ el: p, svg: p.closest('foreignObject') ? p.closest('svg') : null, html: true });

  let low = [], aa = [], minRatio = 99, nLow45 = 0, fontPx = [], overflow = [];
  for (const { el, svg, html } of leaves) {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (r.bottom < 0 || r.top > innerHeight * 3) {}
    const cs = getComputedStyle(el);
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    let fg = html ? rgba(cs.color) : rgba(cs.fill);
    if (!fg) continue;
    fg = [fg[0], fg[1], fg[2], fg[3] * parseFloat(cs.fillOpacity || '1') * effOpacity(el, host)];
    let bg, topShape = null;
    const stroke = !html ? rgba(cs.stroke) : null;
    const sw = parseFloat(cs.strokeWidth || '0');
    if (stroke && stroke[3] > 0.5 && sw >= 1.5 && /stroke/.test(cs.paintOrder)) {
      bg = stroke; // halo
    } else if (svg) {
      // an HTML label inside a foreignObject may carry its own background
      let own = null;
      if (html) { for (let n = el; n && n.tagName.toLowerCase() !== 'foreignobject'; n = n.parentElement) { const c = rgba(getComputedStyle(n).backgroundColor); if (c && c[3] > 0.5) { own = c; break; } } }
      const u = bgAt(svg, x, y, el.closest('foreignObject') || el);
      bg = own ? blend(own, u.bg) : u.bg; topShape = u.top;
    } else {
      bg = htmlBg(el);
    }
    const fgB = blend(fg, bg);
    const rt = ratio(fgB, bg);
    const s = txt(el).slice(0, 40);
    if (rt < minRatio) minRatio = rt;
    if (rt < 4.5) nLow45++;
    const row = { text: s, ratio: +rt.toFixed(2), fg: hex(fgB), bg: hex(bg), on: desc(topShape), el: desc(el) };
    if (rt < 3) low.push(row); else if (rt < 4.5) aa.push(row);
    // effective font size in CSS px on screen
    const fs = parseFloat(cs.fontSize) || 0;
    const scr = svg && !html ? (svg.getBoundingClientRect().width / ((svg.viewBox && svg.viewBox.baseVal && svg.viewBox.baseVal.width) || svg.getBoundingClientRect().width)) : 1;
    fontPx.push(+(fs * scr * (html ? 1 : 1)).toFixed(1));
    // text running out of the shape it sits on (a node, a cell, a box)
    if (svg && topShape && /^(rect|polygon|circle|ellipse)$/i.test(topShape.tagName)) {
      const sr = topShape.getBoundingClientRect();
      const svgR = svg.getBoundingClientRect();
      if (sr.width * sr.height < 0.5 * svgR.width * svgR.height) {
        const ox = Math.max(sr.left - r.left, r.right - sr.right);
        const oy = Math.max(sr.top - r.top, r.bottom - sr.bottom);
        if (ox > 2 || oy > 3) overflow.push({ text: s, ox: +ox.toFixed(1), oy: +oy.toFixed(1), shape: desc(topShape), shapeW: Math.round(sr.width), textW: Math.round(r.width) });
      }
    }
  }
  if (low.length) F.push({ cls: 'low-contrast', n: low.length, min: +minRatio.toFixed(2), ex: low.slice(0, 5) });
  if (aa.length) F.push({ cls: 'low-contrast-aa', n: aa.length, min: +minRatio.toFixed(2), ex: aa.slice(0, 5) });
  if (overflow.length) F.push({ cls: 'text-overflows-shape', n: overflow.length, ex: overflow.slice(0, 5) });
  fontPx.sort((a, b) => a - b);
  stats.texts = leaves.length;
  stats.minRatio = +minRatio.toFixed(2);
  stats.low45 = nLow45;
  stats.fontMedian = fontPx.length ? fontPx[Math.floor(fontPx.length / 2)] : null;
  stats.fontMin = fontPx.length ? fontPx[0] : null;

  // ---------- gridlines and marks vs background ----------
  if (main) {
    const bg = htmlBg(main);
    let gmax = 0, gn = 0;
    for (const g of main.querySelectorAll('[class*="grid"] line, line[class*="grid"], path[class*="grid"], [class*="gridline"]')) {
      if (!shown(g)) continue;
      const cs = getComputedStyle(g);
      const c = rgba(cs.stroke); if (!c) continue;
      const op = parseFloat(cs.strokeOpacity || '1') * effOpacity(g, main);
      const rt = ratio(blend([c[0], c[1], c[2], c[3] * op], bg), bg);
      gn++; if (rt > gmax) gmax = rt;
    }
    stats.grid = gn ? +gmax.toFixed(2) : null;
    let faint = 0, faintEx = [];
    const sr = main.getBoundingClientRect();
    for (const s of main.querySelectorAll('rect, circle, path, polygon, ellipse')) {
      if (s.closest(SKIP_ANC) || !shown(s)) continue;
      const r = s.getBoundingClientRect();
      if (r.width * r.height > 0.5 * sr.width * sr.height || r.width < 2 || r.height < 2) continue;
      const cs = getComputedStyle(s);
      const f = rgba(cs.fill); if (!f || f[3] === 0) continue;
      const st = rgba(cs.stroke);
      const op = parseFloat(cs.fillOpacity || '1') * effOpacity(s, main);
      if (op < 0.6) continue;
      const rtF = ratio(blend([f[0], f[1], f[2], f[3] * op], bg), bg);
      const rtS = st && st[3] > 0 && parseFloat(cs.strokeWidth) >= 1 ? ratio(blend(st, bg), bg) : 0;
      if (Math.max(rtF, rtS) < 1.25) { faint++; if (faintEx.length < 3) faintEx.push({ el: desc(s), fill: hex(f), ratio: +rtF.toFixed(2) }); }
    }
    if (faint) F.push({ cls: 'mark-near-bg', n: faint, ex: faintEx });
  }
  return { kind: isDiagram ? 'diagram' : 'chart', type: host.getAttribute('type') || '', findings: F, stats };
}
