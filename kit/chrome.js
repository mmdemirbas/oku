/* oku · chrome.js
 * Web Components, theme cycler, TOC builder, scroll-spy, reading aids.
 * Loaded with defer; chrome-boot.js handles pre-paint state.
 */

/* ──────────────────────────────────────────────────────────────────
 * oku · chrome.js
 *
 *   Web Components, theme cycler, TOC builder, scroll-spy, tooltips,
 *   site nav, charts, diagrams, snippets, warnings, search.
 *
 *   Loaded via `defer`; chrome-boot.js handles pre-paint state.
 *   Pairs with renderer.js (JSON → Custom-Element DOM walker).
 *
 *   Section map — line numbers in the source listing of this file:
 *     SVG icons                                ~6
 *     Theme cycler                            ~13
 *     TOC toggle (legacy v1)                  ~46
 *     <page-chrome>                           ~61
 *     <page-toc>                              ~91
 *     TOC builder + scroll-spy               ~130
 *     Reading aids (progress, copy buttons)  ~258
 *     Docs-root discovery                    ~341
 *     escapeHTML helper                      ~360
 *     Visual Viewport pinch-zoom tracker     ~369
 *     Tooltip controller                     ~388
 *     kit.json + glossary loader             ~513
 *     <glossary-term>                        ~685
 *     <ext-ref>                              ~725
 *     <oku-chart>                       ~756
 *     <oku-diagram> (Mermaid)           ~874
 *     <oku-snippet>                     ~971
 *     <page-nav>                            ~1013
 *     Forward-compat warning indicator      ~1187
 *     Pagefind search                       ~1275
 *     Event hookups (theme, render, warn)   ~1455
 *
 *   Conventions:
 *     - Custom Element classes:  class FooBar extends HTMLElement { ... }
 *     - Shared controllers:      var __okuFoo = (function () { ... })();
 *     - Public helpers:          plain top-level function
 *     - Internal helpers:        nested inside their controller IIFE
 * ────────────────────────────────────────────────────────────────── */

/* Every custom element is DEFINED at the foot of this file, not where its
   class is written. Served, this script is deferred and runs over a body
   that is already parsed, so a define upgrades any matching element on the
   spot — its connectedCallback runs mid-file, before the top-level state
   declared below it is initialised. A page with its own HTML met that:
   `page-chrome` wired a table and threw on a constant set 1,300 lines
   later, and a chart read its label width as undefined. Queued, the
   upgrades run once everything they can reach exists, in source order. */
var __okuPendingDefines = [];
function __okuDefine(name, cls) {
  if (customElements.get(name)) return;
  if (__okuPendingDefines) __okuPendingDefines.push([name, cls]);
  else customElements.define(name, cls);
}

/* The kit version used to be a constant here, told to track
 * pyproject.toml "in lockstep". It did not: the footer read v0.4.0 for
 * as long as the package read 0.6.5, and nothing failed, because a
 * second copy of a fact with no authority rule drifts silently and
 * only a reader comparing the two would ever notice.
 *
 * What replaced it: `__okuKitBuild` below, which the build reads out of
 * this very file so there is one copy; and the package version, which
 * the tool writes into the manifest at build time. Neither is
 * hand-maintained. See PageNav._renderBuild. */

/* ============ SVG icon set ============ */
const ICON_MENU = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="4" y1="6" x2="20" y2="6"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="18" x2="20" y2="18"/></svg>';
const ICON_SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><line x1="12" y1="2" x2="12" y2="5"/><line x1="12" y1="19" x2="12" y2="22"/><line x1="2" y1="12" x2="5" y2="12"/><line x1="19" y1="12" x2="22" y2="12"/><line x1="4.5" y1="4.5" x2="6.6" y2="6.6"/><line x1="17.4" y1="17.4" x2="19.5" y2="19.5"/><line x1="4.5" y1="19.5" x2="6.6" y2="17.4"/><line x1="17.4" y1="6.6" x2="19.5" y2="4.5"/></svg>';
const ICON_MOON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>';
const ICON_DISPLAY = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="4" width="20" height="13" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>';
const ICON_UP = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>';
/* Three-segment width indicator, one segment per mode. Outline boxes;
   CSS fills them left-to-right from body[data-content-width=...] so the
   icon reads as a level meter: 1 filled = narrow, 2 = comfortable,
   3 = max. Segment count and mode count are the same number on purpose —
   a half-filled segment standing in for a fourth mode is what this
   replaced, and nobody reads a 50%-opacity rectangle as a state. */
const ICON_CLIPBOARD = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/></svg>';
const ICON_FILE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>';
const ICON_FILE_OFF = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="3" y1="3" x2="21" y2="21"/></svg>';
const ICON_CHECK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>';
const ICON_CROSS = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>';
const ICON_BRACES = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 3a2 2 0 0 0-2 2v4a2 2 0 0 1-2 2 2 2 0 0 1 2 2v4a2 2 0 0 0 2 2"/><path d="M16 3a2 2 0 0 1 2 2v4a2 2 0 0 0 2 2 2 2 0 0 0-2 2v4a2 2 0 0 1-2 2"/></svg>';
const ICON_CAMERA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>';
const ICON_RESET = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="1 4 1 10 7 10"/><path d="M3.51 15A9 9 0 1 0 6 5.3L1 10"/></svg>';
const ICON_SLIDERS = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="3" y1="7" x2="21" y2="7"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="17" x2="21" y2="17"/><circle cx="9" cy="7" r="2.2" fill="var(--ctrl-bg)"/><circle cx="15" cy="12" r="2.2" fill="var(--ctrl-bg)"/><circle cx="7" cy="17" r="2.2" fill="var(--ctrl-bg)"/></svg>';
const ICON_GEAR = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>';
/* Wrap toggle icon: horizontal line with a return arrow — visual cue
   that long lines wrap to the next line instead of scrolling. */
const ICON_WRAP = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 21 6"/><path d="M3 12h15a3 3 0 0 1 0 6h-4"/><polyline points="16 15 13 18 16 21"/><polyline points="3 18 10 18"/></svg>';
/* Expand-to-fullscreen icon (Feather: maximize). Used by image / chart /
   diagram / mermaid expand buttons — same affordance everywhere. */
const ICON_EXPAND = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/></svg>';

/* ============ Justify only where the browser hyphenates ============ *
 * Running prose is justified and the hyphenation is part of it — the
 * rule in chrome.css says why. But hyphenation is a dictionary the
 * BROWSER carries per language, and it does not carry one for every
 * language: measured in Chromium, `hyphens: auto` breaks no Turkish
 * word at all, so a justified Turkish paragraph can only stretch its
 * word spaces — gaps several letters wide on a phone. Whether this
 * page's language is hyphenated is asked of the browser itself, once
 * per language: one long word in a narrow box, set both ways, and a
 * taller box means the word was broken. The answer goes on <html> as
 * `data-oku-hyphens` and the justify rule reads it. With no answer — no
 * script — prose is ragged-right, which is never wrong.
 * ---------------------------------------------------------------- */
var __okuHyphenation = (function () {
  var asked = {};
  // A word long enough to need a break in a 3em box, in the language
  // asked about where it matters: patterns are per language, and a
  // dictionary that knows no Turkish should not get credit for breaking
  // an English word under `lang="tr"`.
  var SAMPLE = { tr: 'kaynaklandırılabilirlik', de: 'Silbentrennungsregeln', fr: 'internationalisation' };

  function probe(lang) {
    var word = SAMPLE[lang.split('-')[0]] || 'internationalization';
    var box = document.createElement('div');
    box.lang = lang;
    box.setAttribute('aria-hidden', 'true');
    box.style.cssText = 'position:absolute;left:-9999px;top:0;width:3em;font:16px/20px serif;' +
      'visibility:hidden;white-space:normal;overflow-wrap:normal;word-break:normal;' +
      '-webkit-hyphens:manual;hyphens:manual';
    box.textContent = word;
    document.body.appendChild(box);
    var whole = box.getBoundingClientRect().height;
    box.style.webkitHyphens = 'auto';
    box.style.hyphens = 'auto';
    var broken = box.getBoundingClientRect().height;
    box.remove();
    return broken > whole;
  }

  function apply() {
    if (!document.body) return;
    var lang = (document.documentElement.lang || 'en').toLowerCase();
    if (!Object.prototype.hasOwnProperty.call(asked, lang)) asked[lang] = probe(lang);
    document.documentElement.setAttribute('data-oku-hyphens', asked[lang] ? 'on' : 'off');
  }

  // Before the content paints where possible: a standalone page runs
  // this mid-<head>, so the first chance is DOMContentLoaded, which is
  // registered here ahead of the renderer's own. Re-asked on every
  // render, because an in-place navigation can change the language.
  if (document.body) apply();
  else document.addEventListener('DOMContentLoaded', apply);
  window.addEventListener('oku:rendered', apply);
  return { apply: apply, probe: probe };
})();

/* ============ Lightbox / fullscreen overlay ============ *
 * A single shared overlay used by image, chart, diagram, and mermaid
 * expand buttons. Open with __okuLightbox.open(content, { title })
 * where `content` is an Element or HTML string. Returns immediately;
 * the overlay traps focus until closed via Escape, the close button,
 * or backdrop click. Same affordance everywhere — one mental model.
 * ---------------------------------------------------------------- */
var __okuLightbox = (function () {
  /* One overlay per OPEN, stacked. An open() while the lightbox was
     already open used to drain the one holder and overwrite its options:
     a table expanded from inside a viewed file took the viewer's whole
     frame with it, and the viewer's onClose never ran — so the viewer
     still believed it was open, and the next .md link the reader clicked
     drew into a frame that was no longer on the page. Each open now gets
     its own overlay on top of the last, and a close takes down only the
     top one. The covered frame is never moved or hidden, so it keeps its
     scroll position and its live elements. */
  var levels = [];
  var spare = null;          // the first overlay, kept for reuse
  var keysBound = false;

  function makeOverlay() {
    var overlay = document.createElement('div');
    overlay.className = 'okt-lightbox';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-label', okuT('Expanded view'));
    overlay.innerHTML =
      '<div class="okt-lightbox-backdrop"></div>' +
      '<div class="okt-lightbox-frame">' +
      '  <button type="button" class="okt-lightbox-close" aria-label="' + escapeXml(okuT('Close')) + '" title="' + escapeXml(okuT('Close (Esc)')) + '">' + ICON_CROSS + '</button>' +
      '  <div class="okt-lightbox-content" tabindex="-1"></div>' +
      '</div>';
    overlay.querySelector('.okt-lightbox-backdrop').addEventListener('click', close);
    overlay.querySelector('.okt-lightbox-close').addEventListener('click', close);
    // The dialog says `aria-modal="true"` and the comment at the top of
    // this module says focus is trapped. It was not. The close button is
    // drawn BEFORE the content inside the frame, so tabbing forward from
    // anywhere in the content walked past the frame and into the page
    // behind — measured at 39 presses on a 20-point chart, with the
    // close button reachable only by Shift+Tab. Wrapping at both ends is
    // the whole trap, and it is a trap only in name: Escape, the
    // backdrop and the close button all still let go.
    overlay.addEventListener('keydown', function (e) {
      if (e.key !== 'Tab' || !overlay.classList.contains('open')) return;
      var items = Array.prototype.filter.call(
        overlay.querySelectorAll('button, a[href], input, select, textarea, [tabindex]:not([tabindex="-1"])'),
        function (n) { return !n.disabled && n.getClientRects().length; }
      );
      if (!items.length) return;
      var first = items[0], last = items[items.length - 1];
      var here = document.activeElement;
      if (e.shiftKey && (here === first || !overlay.contains(here))) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && here === last) { e.preventDefault(); first.focus(); }
    });
    if (!keysBound) {
      keysBound = true;
      // Escape takes down the top overlay only: the reader is closing
      // the thing in front of them, not the trail behind it.
      document.addEventListener('keydown', function (e) {
        if (!levels.length || e.key !== 'Escape') return;
        e.preventDefault();
        close();
      });
    }
    return overlay;
  }

  function open(content, opts) {
    var el;
    if (!levels.length && spare) el = spare;
    else el = makeOverlay();
    if (!spare) spare = el;
    document.body.appendChild(el);   // last in the body is on top
    var holder = el.querySelector('.okt-lightbox-content');
    while (holder.firstChild) holder.removeChild(holder.firstChild);
    var level = { el: el, opts: opts || {}, lastFocus: document.activeElement };
    levels.push(level);
    // Where focus lands on open. The holder unless there is a stage:
    // the stage owns the zoom and pan keys, and they only fire while it
    // has focus. Measured before the change — open a chart and press
    // `+` and the transform stayed `scale(1)`, because focus was on the
    // holder and a keydown there bubbles UP, away from the stage
    // sitting inside it. The reader had to know to press Tab first,
    // which nothing said. Escape is unaffected: it is bound on
    // `document`, not on the holder.
    var focusTarget = holder;
    // Pan/zoom wrapping — when caller asks for it, wrap the content
    // in a transformable stage with mouse / wheel / touch handlers
    // and a small inline toolbar (zoom in, zoom out, fit, 1:1). The
    // wrap is undone on close so the content returns to its origin
    // unmolested.
    if (level.opts.panZoom !== false) {
      var stage = document.createElement('div');
      stage.className = 'okt-lightbox-pz';
      var inner = document.createElement('div');
      inner.className = 'okt-lightbox-pz-inner';
      if (content instanceof Node) inner.appendChild(content);
      else inner.innerHTML = String(content || '');
      stage.appendChild(inner);
      var toolbar = document.createElement('div');
      toolbar.className = 'okt-lightbox-pz-toolbar';
      // Looked up at the call, not inside the helper: the coverage test
      // finds a kit string by its literal okuT('…'), and a variable hides it.
      var pzBtn = function (pz, title, label, glyph) {
        return '<button type="button" data-pz="' + pz + '" title="' + escapeXml(title) +
               '" aria-label="' + escapeXml(label) + '">' + glyph + '</button>';
      };
      toolbar.innerHTML =
        pzBtn('out', okuT('Zoom out (-)'), okuT('Zoom out'), '−') +
        pzBtn('reset', okuT('Reset / fit (0)'), okuT('Reset zoom'), '⤢') +
        pzBtn('in', okuT('Zoom in (+)'), okuT('Zoom in'), '+');
      stage.appendChild(toolbar);
      holder.appendChild(stage);
      __okuPanZoom.attach(stage, inner, toolbar);
      focusTarget = stage;
    } else {
      if (content instanceof Node) holder.appendChild(content);
      else holder.innerHTML = String(content || '');
    }
    el.setAttribute('aria-label', level.opts.title || 'Expanded view');
    el.classList.add('open');
    document.documentElement.classList.add('okt-lightbox-open');
    setTimeout(function () { focusTarget.focus(); }, 0);
  }

  function close() {
    var level = levels.pop();
    if (!level) return;
    var overlay = level.el;
    overlay.classList.remove('open');
    if (!levels.length) document.documentElement.classList.remove('okt-lightbox-open');
    var holder = overlay.querySelector('.okt-lightbox-content');
    // Unwrap pan/zoom stage so the caller's onClose sees the
    // original content node (and can return it to the page).
    var stage = holder && holder.querySelector(':scope > .okt-lightbox-pz');
    if (stage) {
      // A drag still in flight has a window pair bound; the mouseup that
      // would release it is about to land on nothing.
      if (typeof stage._okuReleaseDrag === 'function') stage._okuReleaseDrag();
      var inner = stage.querySelector('.okt-lightbox-pz-inner');
      if (inner) {
        while (inner.firstChild) holder.appendChild(inner.firstChild);
      }
      stage.remove();
    }
    // onClose runs BEFORE innerHTML clear so callers can move their own
    // nodes back into the page (e.g. table fullscreen). Anything still
    // in holder after the callback gets wiped.
    if (typeof level.opts.onClose === 'function') {
      try { level.opts.onClose(holder); } catch (e) { console.warn('[oku] lightbox onClose failed', e); }
    }
    if (holder) holder.innerHTML = '';
    if (overlay !== spare) overlay.remove();
    var back = level.lastFocus;
    if (back && typeof back.focus === 'function' && back.isConnected) back.focus();
  }

  return { open: open, close: close, depth: function () { return levels.length; } };
})();

/* ============ Pan / zoom controller for the lightbox stage ============ *
 * Drag to pan. Wheel to zoom (anchored at the pointer so the content
 * under the cursor stays put). Pinch to zoom on touch. Double-click
 * resets. Buttons in the stage toolbar provide a discoverable path
 * for keyboard / mouse-only users. State lives on the stage so each
 * lightbox open() gets a fresh transform.
 * --------------------------------------------------------------------- */
var __okuPanZoom = (function () {
  function attach(stage, inner, toolbar) {
    var scale = 1, tx = 0, ty = 0;
    var min = 0.25, max = 12;
    // Picture-in-picture minimap — shows the inner content scaled
    // down with a viewport rect indicating the visible region of
    // the zoomed stage. Click-drag the rect to pan; the rest of
    // the minimap is non-interactive. Updates on every apply().
    var pip = document.createElement('div');
    pip.className = 'okt-lightbox-pip';
    pip.setAttribute('aria-hidden', 'true');
    var pipInner = document.createElement('div');
    pipInner.className = 'okt-lightbox-pip-inner';
    var pipViewport = document.createElement('div');
    pipViewport.className = 'okt-lightbox-pip-viewport';
    pip.appendChild(pipInner);
    pip.appendChild(pipViewport);
    stage.appendChild(pip);
    // Populate the minimap with a static clone of the inner SVG so
    // the reader sees a recognisable thumbnail (not just an empty
    // box). Deferred to the next frame so `inner` is already
    // populated by the caller. Cloning loses interactivity — that's
    // intentional; the live SVG is in the stage above.
    requestAnimationFrame(function () {
      var svg = inner.querySelector('svg:not(.okt-bar *)');
      if (!svg) return;
      var copy = svg.cloneNode(true);
      copy.removeAttribute('width');
      copy.removeAttribute('height');
      copy.style.width = '100%';
      copy.style.height = '100%';
      copy.style.pointerEvents = 'none';
      pipInner.appendChild(copy);
    });
    function updatePip() {
      // The minimap only adds value when the content is zoomed in
      // enough that the viewport doesn't cover the whole stage.
      // Hide it at scale ≤ 1.1 so the chrome stays quiet during
      // normal reads.
      if (scale <= 1.1) { pip.classList.remove('visible'); return; }
      pip.classList.add('visible');
      var sRect = stage.getBoundingClientRect();
      if (!sRect.width || !sRect.height) return;
      // Inner's effective size after transform.
      var iw = sRect.width * scale;
      var ih = sRect.height * scale;
      // What fraction of the inner is currently visible inside the
      // stage's viewport? (Position = -tx, -ty in inner coords.)
      var vx = Math.max(0, Math.min(1, -tx / iw));
      var vy = Math.max(0, Math.min(1, -ty / ih));
      var vw = Math.max(0.05, Math.min(1, sRect.width / iw));
      var vh = Math.max(0.05, Math.min(1, sRect.height / ih));
      pipViewport.style.left   = (vx * 100) + '%';
      pipViewport.style.top    = (vy * 100) + '%';
      pipViewport.style.width  = (vw * 100) + '%';
      pipViewport.style.height = (vh * 100) + '%';
    }
    function apply() {
      inner.style.transform = 'translate(' + tx + 'px, ' + ty + 'px) scale(' + scale + ')';
      updatePip();
    }
    function zoomAt(cx, cy, factor) {
      var nextScale = Math.max(min, Math.min(max, scale * factor));
      var r = stage.getBoundingClientRect();
      var lx = cx - r.left;
      var ly = cy - r.top;
      // Anchor zoom so the point under the cursor stays under the cursor.
      tx = lx - (lx - tx) * (nextScale / scale);
      ty = ly - (ly - ty) * (nextScale / scale);
      scale = nextScale;
      apply();
    }
    function reset() { scale = 1; tx = 0; ty = 0; apply(); }
    // Wheel zoom — factor scales smoothly with deltaY so trackpad
    // and mouse-wheel both feel proportional. Earlier code used a
    // flat ×1.15 step per tick, which on a trackpad (many high-
    // frequency ticks) compounded to ×4-6 per gesture and made
    // precision impossible. Exponential mapping `exp(-deltaY *
    // 0.0025)` gives ~1.05 for a typical wheel notch and tiny
    // increments for trackpad scrolls.
    stage.addEventListener('wheel', function (ev) {
      ev.preventDefault();
      // Normalize deltaMode (lines vs pixels) to a pixel-ish quantity.
      var dy = ev.deltaY;
      if (ev.deltaMode === 1) dy *= 16; // line → px
      if (ev.deltaMode === 2) dy *= 100; // page → px
      // Cap per-event delta so a single huge wheel event doesn't
      // jump 2× — keeps the gesture feel predictable.
      dy = Math.max(-120, Math.min(120, dy));
      var factor = Math.exp(-dy * 0.0025);
      zoomAt(ev.clientX, ev.clientY, factor);
    }, { passive: false });
    /* Drag to pan. The window pair is bound on press and released on
       release — the kit's rule for every drag, and here it is a leak
       as well as a cost: attach() runs on EVERY lightbox open, so the
       permanent version added one mousemove and one mouseup per open
       (measured 1 -> 11 over ten open/close cycles), each holding this
       stage and its cloned figure alive for the rest of the session. */
    var dragging = false, lastX = 0, lastY = 0;
    function onPanMove(ev) {
      if (!dragging) return;
      tx += ev.clientX - lastX;
      ty += ev.clientY - lastY;
      lastX = ev.clientX; lastY = ev.clientY;
      apply();
    }
    function onPanUp() {
      dragging = false;
      stage.classList.remove('panning');
      releasePan();
    }
    function releasePan() {
      window.removeEventListener('mousemove', onPanMove);
      window.removeEventListener('mouseup', onPanUp);
    }
    // Escape closes the lightbox mid-drag, and the mouseup that would
    // have released the pair arrives on a stage that is gone. close()
    // calls this.
    stage._okuReleaseDrag = releasePan;
    stage.addEventListener('mousedown', function (ev) {
      if (ev.button !== 0) return;
      if (ev.target.closest('.okt-lightbox-pz-toolbar')) return;
      dragging = true; lastX = ev.clientX; lastY = ev.clientY;
      stage.classList.add('panning');
      window.addEventListener('mousemove', onPanMove);
      window.addEventListener('mouseup', onPanUp);
      ev.preventDefault();
    });
    // Touch — single-finger drag, two-finger pinch.
    var pointers = new Map();
    var pinchPrevDist = 0;
    stage.addEventListener('pointerdown', function (ev) {
      if (ev.pointerType !== 'touch') return;
      pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
      if (pointers.size === 2) {
        var p = Array.from(pointers.values());
        var dx = p[1].x - p[0].x, dy = p[1].y - p[0].y;
        pinchPrevDist = Math.sqrt(dx * dx + dy * dy);
      }
    });
    stage.addEventListener('pointermove', function (ev) {
      if (ev.pointerType !== 'touch') return;
      if (!pointers.has(ev.pointerId)) return;
      var prev = pointers.get(ev.pointerId);
      pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
      if (pointers.size === 1) {
        tx += ev.clientX - prev.x;
        ty += ev.clientY - prev.y;
        apply();
      } else if (pointers.size === 2) {
        var p = Array.from(pointers.values());
        var dx = p[1].x - p[0].x, dy = p[1].y - p[0].y;
        var dist = Math.sqrt(dx * dx + dy * dy);
        if (pinchPrevDist > 0) {
          var cx = (p[0].x + p[1].x) / 2;
          var cy = (p[0].y + p[1].y) / 2;
          zoomAt(cx, cy, dist / pinchPrevDist);
        }
        pinchPrevDist = dist;
      }
    });
    stage.addEventListener('pointerup', function (ev) {
      pointers.delete(ev.pointerId);
      pinchPrevDist = 0;
    });
    stage.addEventListener('pointercancel', function (ev) {
      pointers.delete(ev.pointerId);
      pinchPrevDist = 0;
    });
    // Double-click resets.
    stage.addEventListener('dblclick', function () { reset(); });
    // Toolbar buttons.
    toolbar.addEventListener('click', function (ev) {
      var btn = ev.target.closest('button[data-pz]');
      if (!btn) return;
      var r = stage.getBoundingClientRect();
      var cx = r.left + r.width / 2;
      var cy = r.top + r.height / 2;
      var act = btn.getAttribute('data-pz');
      // Toolbar +/- buttons use a softer ×1.2 step so a casual
      // multi-click doesn't blow past the content's natural size.
      // Earlier the buttons used ×1.4 — felt like skipping zoom
      // ticks instead of stepping through them.
      if (act === 'in')         zoomAt(cx, cy, 1.2);
      else if (act === 'out')   zoomAt(cx, cy, 1 / 1.2);
      else if (act === 'reset') reset();
    });
    // Keyboard shortcuts while the stage is focused — which is on open,
    // since `open()` sends focus here when a stage exists. A focusable
    // element with no name is announced as nothing, so the label is
    // also where the shortcuts are stated: they are not written
    // anywhere else, and the toolbar's three buttons only cover zoom.
    stage.tabIndex = 0;
    stage.setAttribute('role', 'group');
    stage.setAttribute('aria-label', okuT('Zoomable figure. Arrow keys pan, + and - zoom, 0 resets.'));
    stage.addEventListener('keydown', function (ev) {
      var r = stage.getBoundingClientRect();
      var cx = r.left + r.width / 2;
      var cy = r.top + r.height / 2;
      // +/- key zoom factor matched to the toolbar buttons.
      if (ev.key === '+' || ev.key === '=') { ev.preventDefault(); zoomAt(cx, cy, 1.2); }
      else if (ev.key === '-')              { ev.preventDefault(); zoomAt(cx, cy, 1 / 1.2); }
      else if (ev.key === '0')              { ev.preventDefault(); reset(); }
      else if (ev.key === 'ArrowLeft')      { ev.preventDefault(); tx += 40; apply(); }
      else if (ev.key === 'ArrowRight')     { ev.preventDefault(); tx -= 40; apply(); }
      else if (ev.key === 'ArrowUp')        { ev.preventDefault(); ty += 40; apply(); }
      else if (ev.key === 'ArrowDown')      { ev.preventDefault(); ty -= 40; apply(); }
    });
    apply();
  }
  return { attach: attach };
})();

/* ============ Chrome strings ============ *
 * The kit writes ~80 strings of its own onto a page — button labels,
 * tooltips, aria-labels, placeholders. On a translated page every one
 * of them stayed English, so a reader who switched to Turkish got
 * Turkish prose inside English furniture.
 *
 * Keyed by the ENGLISH STRING, not by an invented id. Two reasons: the
 * call sites already read as English, so nothing has to be rewritten to
 * `okuT('btn.close')` and re-verified; and a key with no entry falls
 * back to itself, so a missing translation degrades to exactly what
 * shipped before rather than to a blank or a raw key.
 *
 * `{0}` placeholders exist because five of these were CONCATENATED
 * fragments — `'Toggle ' + label + ' series'`. Turkish puts the verb
 * last, so translating the fragment produces broken Turkish however
 * good the fragment is. Whole string, substituted, or nothing.
 * ---------------------------------------------------------------- */
var __okuI18n = (function () {
  var table = null;
  var loading = null;
  /* The language `loading` was asked for. The site tree asks for the
   * table as soon as the manifest is in hand, which on a tree's front
   * door is before the page has said its language — and the answer used
   * to be kept for the life of the page, so a Turkish front door kept
   * the English one. A different language is a different table. */
  var loadingFor = null;

  /* The language the kit's own strings are written in. It is a property
   * of the kit, not of the site: the table keys are English sentences,
   * so an `en` table could only ever be an identity map. */
  var KIT_SOURCE_LANG = 'en';

  /* `data-lang` once the switch has run, and before that the page's own
   * filename — `reference.tr.html` is a Turkish page whether or not a
   * manifest has arrived yet. Deriving it here is what lets the table
   * load at boot instead of waiting on the manifest, which matters
   * because the chrome buttons are built long before that. */
  function lang() {
    var attr = document.documentElement.getAttribute('data-lang');
    if (attr) return attr;
    /* The build stamps the page's own language on <html>, which is the
       only source that answers for a MONOLINGUAL document: a Turkish
       page in a project with one language has no `.tr` in its name and
       no manifest variant to read. Skipped when it is the language the
       table keys are already written in, since an `en` table could only
       be an identity map. */
    var html = (document.documentElement.lang || '').toLowerCase().split('-')[0];
    if (html && html !== KIT_SOURCE_LANG) return html;
    var m = (window.location.pathname.split('/').pop() || '').match(/\.([a-z]{2})\.html$/i);
    return m ? m[1].toLowerCase() : '';
  }

  function t(en) {
    var out = (table && table[en]) || en;
    for (var i = 1; i < arguments.length; i++) {
      out = out.split('{' + (i - 1) + '}').join(arguments[i]);
    }
    return out;
  }

  /* Attributes and leaf text on kit-owned elements, and everything
   * underneath them.
   *
   * That second half is the part to keep in mind. The walk descends into
   * every descendant of an `.okt-*` host, and an author's content lives
   * there too — a table cell, a timeline entry, a label inside a
   * diagram. Measured on this repo's own docs: the single word "Charts"
   * as a table key would rewrite 18 places, among them a page title in
   * the tree, an `<h2>` and a `<tspan>`. So the exact-match table is the
   * ONLY thing keeping author prose safe, and what may go in it is
   * decided by that: a string the kit composed, not a common noun.
   * A word the kit needs that a reader might also write gets a
   * namespaced key instead — see `railKind`.
   *
   * Idempotent: translating an already-translated string is a miss,
   * which leaves it alone. */
  var SCOPES = [
    '.ctrl-btn', '.copy-btn', '[class^="okt-"]', '[class*=" okt-"]',
    '[class^="okc-"]', '[class*=" okc-"]', '[class^="okd-"]', '[class*=" okd-"]',
    'page-chrome', 'page-nav', 'page-toc', '.callout-personalize',
    '[data-oku-t]',
  ];
  var ATTRS = ['aria-label', 'title', 'placeholder'];

  function localize(root) {
    if (!table) return;
    var scope = root || document;
    var seen = new Set();
    SCOPES.forEach(function (sel) {
      var hosts;
      try { hosts = scope.querySelectorAll(sel); } catch (e) { return; }
      Array.prototype.forEach.call(hosts, function (host) {
        if (seen.has(host)) return;
        seen.add(host);
        var els = [host].concat(Array.prototype.slice.call(host.querySelectorAll('*')));
        els.forEach(function (el) {
          /* Quoted content, not the kit's own words. A copy region
             holds text the reader is about to paste somewhere else, so
             translating a paragraph of it because it happens to match
             a table key would change what they carry away. */
          if (el.closest && el.closest('[data-oku-verbatim]')) return;
          /* A string the kit COMPOSED — `Last updated 2026-05-18` — is
             not a table key, so exact matching can never see it. The
             element carries its template and arguments instead, and is
             rebuilt from them here. */
          var tpl = el.getAttribute && el.getAttribute('data-oku-t');
          if (tpl) {
            var args = [tpl];
            for (var ai = 0; el.getAttribute('data-oku-t' + ai) !== null; ai++) {
              args.push(el.getAttribute('data-oku-t' + ai));
            }
            var next = t.apply(null, args);
            // A namespaced key the table lacks falls back to its English
            // word, as menuWord and railKind do — never to the key.
            if (next === tpl) next = tpl.replace(/^(?:menu|rail):/, '');
            if (el.children.length === 0) {
              el.textContent = next;
            } else if (el.firstChild && el.firstChild.nodeType === 3) {
              // A heading carries the permalink anchor buildTOC appended;
              // setting textContent would take it with the old string.
              el.firstChild.nodeValue = next;
            }
          }
          ATTRS.forEach(function (attr) {
            var v = el.getAttribute && el.getAttribute(attr);
            if (v && table[v]) el.setAttribute(attr, table[v]);
          });
          // Leaf text only: an element with element children is a
          // container, and replacing its textContent would flatten them.
          if (el.children.length === 0) {
            var txt = (el.textContent || '').trim();
            if (txt && table[txt]) el.textContent = table[txt];
          }
        });
      });
    });
  }

  /* Fetched, not inlined: a monolingual site should not carry a table it
   * never reads, and a standalone build inlines its own copy (see
   * build_standalone) because file:// cannot fetch. */
  function load() {
    var code = lang();
    if (loading && loadingFor === code) return loading;
    loadingFor = code;
    var inline = document.getElementById('__oku_i18n__');
    if (inline) {
      try { table = JSON.parse(inline.textContent); } catch (e) { table = null; }
      loading = Promise.resolve(table);
      return loading;
    }
    /* The kit's strings ARE English — that is what the table keys are —
     * so `en` has no table to fetch and never will. Asking for one 404s
     * on every English page of a bilingual site, in the console the
     * reader opens when something else goes wrong. A language that
     * declares itself and ships no table still 404s, and should: that
     * one is a missing translation, which is worth saying out loud. */
    if (!code || code === KIT_SOURCE_LANG || window.location.protocol === 'file:') {
      /* No table is the answer, so the previous language's table goes:
         left in place, every word built after this would be looked up
         in it, and an English page would draw Turkish controls. */
      table = null;
      loading = Promise.resolve(null);
      return loading;
    }
    var wa = (window.__okuWithAuth || function (u) { return u; });
    loading = fetch(wa(__okuKitBase + 'i18n/' + code + '.json'), { cache: 'no-cache' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .catch(function () { return null; })
      .then(function (data) { table = data; return table; });
    return loading;
  }

  return { t: t, load: load, localize: localize, lang: lang, table: function () { return table; } };
})();

/* One door for the TOC's fold state. The scroll-spy folds sections as
 * the reader moves through the page, and the button's `aria-expanded`
 * has to say what the class says — two call sites setting the class
 * directly is how the two drift, and the one that drifts is the one
 * nobody can see. */
function __okuTocExpand(li, on) {
  li.classList.toggle('expanded', on);
  var chev = li.querySelector(':scope > .toc-head > .chevron');
  if (chev && chev.tagName === 'BUTTON') chev.setAttribute('aria-expanded', String(!!on));
}

function okuT(en) {
  return __okuI18n.t.apply(null, arguments);
}

/* Two passes, both at points where the DOM is known to be complete
 * rather than after a guessed delay: `oku:rendered` fires when the
 * renderer has finished the page, and the reading-aids pass is what
 * builds the per-block chrome (copy buttons, table controls, code
 * toolbars). Idempotent — a string already translated is a miss. */
/* NOT called at module scope: `__okuDocsRoot` is a `var` assigned some
 * 3,700 lines below, so a load() up here builds `undefined_oku/i18n/…`,
 * 404s, and memoises the failure for the rest of the page. */
window.addEventListener('oku:rendered', function () {
  __okuI18n.load().then(function () { __okuI18n.localize(document); });
});

/* ============ Language switch ============ *
 * A page and its translation are the same page in two languages, so the
 * switch is a property of the PAGE, not of the site: it appears only
 * where there is somewhere to go.
 *
 * Authoring is `<page>.md` + `<page>.<lang>.md` side by side — no new
 * syntax, each file a complete markdown document that still renders on
 * GitHub. `kit.json` declares which codes count (`languages`,
 * `defaultLanguage`); without that key nothing here runs, so a
 * monolingual site pays nothing.
 *
 * The manifest is what carries the pairing (`lang` + a `variants` map
 * per entry), and it is the right carrier because it already reaches
 * every page in all three modes — fetched under `oku serve` and
 * `dist/site`, inlined in a standalone file. A second config fetch
 * would have worked in two of the three.
 *
 * No auto-redirect. A reader who lands on a URL gets the page at that
 * URL: sending them somewhere else on load breaks the back button and
 * makes a shared link mean different things to different people. The
 * button switches; nothing switches on its own.
 * ---------------------------------------------------------------- */
var __okuLangSwitch = (function () {
  /* Manifest paths are relative to the root the manifest was BUILT
   * from, and that root is not the same thing in every mode:
   *
   *   oku serve        reference.html        (docs root is the tree root)
   *   dist/site        docs/reference.html   (built from the repo root)
   *   standalone       docs/reference.html   (inline, same origin root)
   *
   * while `location.pathname` is `/docs/reference.html` in the first
   * two and an absolute filesystem path in the third. Comparing the
   * manifest path to a bare filename matched under `oku serve` and
   * nowhere else — the button appeared in development and was missing
   * from both things a reader actually receives.
   *
   * Resolving against `__okuDocsRoot` does not fix it either: it would
   * turn `docs/reference.html` into `…/docs/docs/reference.html` in the
   * two modes whose manifest already carries the prefix.
   *
   * The suffix is the one relation true in all three. It also gives the
   * navigation target for free: strip the matched suffix off the
   * current pathname and the remainder is the prefix every variant
   * hangs from. */
  function suffixMatch(entryPath) {
    if (!entryPath) return null;
    var pathname = window.location.pathname;
    var tail = '/' + entryPath;
    return pathname.length >= tail.length && pathname.slice(-tail.length) === tail
      ? pathname.slice(0, pathname.length - tail.length)
      : null;
  }

  function entryFor(manifest) {
    var pages = (manifest && manifest.pages) || [];
    for (var i = 0; i < pages.length; i++) {
      var p = pages[i];
      if (!p || !p.path) continue;
      var prefix = suffixMatch(p.path);
      if (prefix !== null) return { entry: p, prefix: prefix, path: p.path };
      // A reader already ON a translation is not at any entry's own
      // path — only the variants map knows where they are.
      if (p.variants) {
        for (var code in p.variants) {
          prefix = suffixMatch(p.variants[code]);
          if (prefix !== null) return { entry: p, prefix: prefix, path: p.variants[code] };
        }
      }
    }
    return null;
  }

  function labelFor(code) {
    return String(code || '').toUpperCase();
  }

  function build(manifest) {
    // Cleared FIRST, before any of the reasons to give up below. The row
    // is a claim about this page — "there is somewhere to go" — and a
    // manifest that no longer supports the claim has to retract it, not
    // leave the previous one standing.
    __okuChromeMenu.unregister('language');
    var found = entryFor(manifest);
    if (!found) return;
    var entry = found.entry;
    var variants = entry.variants;
    if (!variants) return;
    var codes = Object.keys(variants);
    if (codes.length < 2) return;

    // Which of the variants is the page we are looking at? Not
    // entry.lang — that is the base page's language, and the reader may
    // be on the translation.
    var here = entry.lang;
    for (var code in variants) {
      if (variants[code] === found.path) here = code;
    }
    document.documentElement.setAttribute('data-lang', here);

    /* One segment per variant, in the presentation menu. The corner
       version was a cycler showing the code of the page you were ON and
       navigating to the next one, which reads backwards the moment
       there are three languages: the button said EN and went to TR.
       A row of stops has no such ambiguity — the pressed one is where
       you are, the others are where you can go.

       Two letters per segment, never a flag (which names a country) and
       never a word (which would have to be written in the language the
       reader has not chosen). */
    __okuChromeMenu.register({
      id: 'language', order: 40,
      html: function () {
        return '<div class="okt-menu-row" data-row="language">' +
          '<span class="okt-menu-label">' + menuWord('Language') + '</span>' +
          '<div class="okt-menu-seg okt-menu-seg-code" role="group">' +
            codes.map(function (c) {
              return '<button type="button" data-lang="' + escapeHTML(c) + '"' +
                     ' aria-pressed="' + (c === here ? 'true' : 'false') + '"' +
                     ' title="' + escapeHTML(okuT('Read this page in {0}', labelFor(c))) + '">' +
                     escapeXml(labelFor(c)) + '</button>';
            }).join('') +
          '</div>' +
        '</div>';
      },
      wire: function (root) {
        root.querySelectorAll('[data-lang]').forEach(function (b) {
          b.addEventListener('click', function () {
            var code = b.getAttribute('data-lang');
            if (code === here) return;
            // The hash is the reader's position in the document. A
            // translation keeps its anchors, so carrying it over lands
            // them at the same section rather than at the top. The
            // prefix comes from the suffix match, so the target is right
            // whichever root the manifest was built from.
            window.location.href = found.prefix + '/' + variants[code] + (window.location.hash || '');
          });
        });
      }
    });
  }

  // `locate` is public because the site tree needs the same answer in a
  // standalone build: which manifest entry is this file, and what does
  // the rest of the tree hang from. Two copies of the suffix rule is how
  // one of them drifts.
  return { build: build, locate: entryFor };
})();

/* ============ Fuzzy filter ============ *
 * The sidebar's filter: type and the two lists narrow to what matches,
 * with the matched letters marked. A filter, not a ranking — the lists
 * keep their order, because their order is the document's shape.
 *
 * Folding is one character in, one character out: lowercase, accents
 * off, and the Turkish dotted and dotless i both to `i`. So `turkiye`
 * finds `Türkiye`, `ISIK` finds `ışık`, and an index into the folded
 * text is an index into the original, made true by never changing
 * the length. The table filter and the in-page search fold the same way.
 *
 * A token matches as a substring first. Failing that, three letters or
 * more may match as a subsequence, but only a COMPACT one (spanning at
 * most twice the token plus one): `tkt` finds `tüketici`, and does not
 * find a t, a k and a t scattered across a sentence. Every token has to
 * match somewhere; that is what typing a second word means.
 * ---------------------------------------------------------------- */
/* Sorting follows the language the page says it is in (`<html lang>`),
 * not the reader's browser: an en-US browser put `ılıca` after `İzmir`
 * and the dotless `I` of `IRMAK` among the i-words on a Turkish page.
 * The same goes for a number's separators — `4.400.000` in Turkish is
 * `4,400,000` in English, and `parseFloat` read the latter as 4. */
var __okuCollators = {};
function __okuPageCollator() {
  var lang = document.documentElement.lang || '';
  if (!__okuCollators[lang]) {
    __okuCollators[lang] = new Intl.Collator(lang || undefined, { numeric: true, sensitivity: 'base' });
  }
  return __okuCollators[lang];
}

/* A cell read as a number in the page's language, or NaN when the cell is
   not only a number (an optional sign, currency `$`, digits with that
   language's separators, an optional `%`). */
function __okuPageNumber(s) {
  var m = /^\s*(-?)\$?([\d.,\s\u00a0\u202f]*\d[\d.,]*)\s*%?\s*$/.exec(s);
  if (!m) return NaN;
  var lang = document.documentElement.lang || undefined;
  var parts = new Intl.NumberFormat(lang).formatToParts(12345.6);
  var dec = '.', grp = ',';
  parts.forEach(function (p) {
    if (p.type === 'decimal') dec = p.value;
    if (p.type === 'group') grp = p.value;
  });
  var body = m[2].replace(/[\s\u00a0\u202f]/g, '').split(grp).join('');
  if (dec !== '.') body = body.split(dec).join('.');
  if (!/^\d*\.?\d+$|^\d+\.$/.test(body)) return NaN;
  return (m[1] ? -1 : 1) * parseFloat(body);
}

var __okuFuzzy = (function () {
  function foldChar(c) {
    if (c === 'İ' || c === 'I' || c === 'ı') return 'i';
    var d = c.normalize ? c.normalize('NFD').charAt(0) : c;
    var l = d.toLowerCase();
    return l.length === 1 ? l : d;
  }

  function fold(s) {
    var out = '';
    for (var i = 0; i < s.length; i++) out += foldChar(s.charAt(i));
    return out;
  }

  function tokens(query) {
    return fold(String(query || '')).split(/\s+/).filter(Boolean);
  }

  function matchToken(hay, token) {
    var at = hay.indexOf(token);
    var i;
    if (at !== -1) {
      var run = [];
      for (i = 0; i < token.length; i++) run.push(at + i);
      return run;
    }
    if (token.length < 3) return null;
    var best = null;
    for (var s = hay.indexOf(token.charAt(0)); s !== -1; s = hay.indexOf(token.charAt(0), s + 1)) {
      var idx = [s];
      for (var k = s + 1, j = 1; k < hay.length && j < token.length; k++) {
        if (hay.charAt(k) === token.charAt(j)) { idx.push(k); j++; }
      }
      // Starting later only finds a subset of what this start could.
      if (idx.length < token.length) break;
      var span = idx[idx.length - 1] - s + 1;
      if (span <= token.length * 2 + 1 && (!best || span < best.span)) best = { idx: idx, span: span };
    }
    return best ? best.idx : null;
  }

  /* Each token in any one of the fields. Returns, per field, the
     indices to mark — or null when some token matched nowhere. */
  function matchFields(fields, query) {
    var ts = tokens(query);
    if (!ts.length) return null;
    var hays = fields.map(function (f) { return fold(String(f || '')); });
    var marks = fields.map(function () { return []; });
    for (var t = 0; t < ts.length; t++) {
      var found = false;
      for (var f = 0; f < hays.length; f++) {
        var m = matchToken(hays[f], ts[t]);
        if (m) { marks[f] = marks[f].concat(m); found = true; break; }
      }
      if (!found) return null;
    }
    return marks;
  }

  /* The element's text with the matched characters in <mark>, and back.
     The original string is kept on the element, so marking twice never
     reads its own marks back as text. Nodes, never innerHTML: these are
     the author's titles. */
  function mark(el, indices) {
    if (!el) return;
    if (el._okuText == null) el._okuText = el.textContent;
    var text = el._okuText;
    var on = {};
    (indices || []).forEach(function (i) { on[i] = true; });
    el.textContent = '';
    var i = 0;
    while (i < text.length) {
      var hit = !!on[i];
      var j = i;
      while (j < text.length && !!on[j] === hit) j++;
      var part = text.slice(i, j);
      if (hit) {
        var m = document.createElement('mark');
        m.className = 'okt-hit';
        m.textContent = part;
        el.appendChild(m);
      } else {
        el.appendChild(document.createTextNode(part));
      }
      i = j;
    }
  }

  function unmark(el) {
    if (!el || el._okuText == null) return;
    el.textContent = el._okuText;
    el._okuText = null;
  }

  return { fold: fold, matchFields: matchFields, mark: mark, unmark: unmark };
})();

/* ============ File viewer ============ *
 * A link from an oku page to a .md FILE used to hand the reader off to
 * the browser's plain-text rendering: no typography, no theme, no way
 * back except the back button. The file is markdown and the kit already
 * renders markdown, so it renders it here instead — in the shared
 * lightbox frame, over the page the reader came from. A path chip opens
 * here too, for every kind it can show: markdown rendered, text as code,
 * an image, a clip, a recording.
 *
 * Read-only, and deliberately so. Two views of a markdown file:
 *   rendered — the kit's own block pipeline (headings, tables, callouts,
 *              typed fences, mermaid — everything a page gets)
 *   source   — the bytes, in a <pre>, which is what the reader came for
 *              when they wanted to copy or check exact whitespace
 *
 * ONE FRAME, A STACK OF FILES. A file opened from a file opens in the
 * same frame, with a way back and a trail saying how the reader got
 * there. The lightbox holds one thing at a time — opening a second one
 * over the first dropped the first's close handler — so nesting lives
 * here, inside the one thing it holds. Each file keeps its own DOM, its
 * own view and its own scroll position while the reader is elsewhere.
 *
 * ONE FRAME SIZE. Every file fills the frame. A code file used to sit
 * in a 1100 x 774 box in the middle of a screen that had room for three
 * of it, and to need its own scrollbar for no reason the screen could
 * see; a markdown file filled the frame. Two previews, two rules.
 *
 * WHERE THE BYTES COME FROM is the part that shapes everything else.
 * A page opened over file:// has an opaque origin, so fetch() cannot
 * read the file sitting next to it — the same wall renderFromUrl hits.
 * So the build carries them: a linked .md in `__oku_local_docs__`
 * (keyed by the href as authored), a chip's file in `m._files` (keyed
 * the same way), and the files THOSE reference in `m._files_more`,
 * keyed by their place in the project. Over HTTP a link the build did
 * not carry is fetched. The reader cannot tell which supply line ran.
 * ---------------------------------------------------------------- */

/* Where a carried file sits — in the project, and on this machine.
 *
 * Every carried file says `rel`: its path from the project root. That
 * is enough to find a file a viewed file references (its own directory
 * first, then the root — the build's two bases), and enough to say
 * where it is on disk, given where the PAGE is on disk. A built page
 * works that out from its own URL, so the artifact names a layout and
 * never an account: `…/dist/standalone/<page>.html` is the docs root
 * plus the page, and `m._rel` says where the page sits in the project.
 * Under `oku serve` the server says where the docs root is, and only
 * while bound to loopback. On a deployed site nothing says, and the
 * viewer shows the project path instead of a full one. */
var __okuFileStore = (function () {
  var cache = null, cachedFor = null, cachedMore = null;

  function index() {
    var files = window.__okuFiles || {};
    var more = window.__okuFilesMore || {};
    if (cache && cachedFor === files && cachedMore === more) return cache;
    cache = {}; cachedFor = files; cachedMore = more;
    Object.keys(files).forEach(function (k) {
      var r = files[k];
      if (r && r.rel && !cache[r.rel]) cache[r.rel] = r;
    });
    Object.keys(more).forEach(function (k) { if (!cache[k]) cache[k] = more[k]; });
    return cache;
  }

  function norm(p) {
    var out = [];
    String(p).split('/').forEach(function (s) {
      if (!s || s === '.') return;
      if (s === '..') { if (out.length && out[out.length - 1] !== '..') out.pop(); else out.push('..'); return; }
      out.push(s);
    });
    return out.join('/');
  }

  function dirOf(rel) {
    var s = String(rel || '');
    var i = s.lastIndexOf('/');
    return i < 0 ? '' : s.slice(0, i);
  }

  function decoded(href) {
    var h = String(href || '').split('#')[0];
    try { return decodeURIComponent(h); } catch (e) { return h; }
  }

  // A relative href, from a file at `fromRel`: that file's own place.
  function relFrom(fromRel, href) {
    var h = decoded(href);
    if (!h || /^[a-z][a-z0-9+.-]*:/i.test(h) || h.charAt(0) === '/' || h.charAt(0) === '~') return null;
    var d = dirOf(fromRel);
    return norm(d ? d + '/' + h : h);
  }

  function lookup(fromRel, href) {
    var idx = index();
    var a = relFrom(fromRel, href);
    if (a && idx[a]) return idx[a];
    var b = relFrom('', href);
    return (b && idx[b]) || null;
  }

  /* An image a file at `fromRel` shows, from the bytes the page carries
     for it (`m._file_assets`), or null. Keyed the way the build keys it
     (collect_file_assets): the path the href names, from that file's
     own directory, or from the project root for a leading slash. Never
     the root as a second try, as `lookup` does for a chip: an image is
     resolved from one place by every browser, and a fallback would show
     a picture the file does not. The fragment stays: an SVG view or
     sprite id means something on the data: URI too. */
  function asset(fromRel, href) {
    var carried = window.__okuFileAssets || {};
    var h = String(href || '');
    var hash = h.indexOf('#');
    var frag = hash < 0 ? '' : h.slice(hash);
    h = h.split('#')[0].split('?')[0];
    try { h = decodeURIComponent(h); } catch (e) { /* as written */ }
    if (!h || /^[a-z][a-z0-9+.-]*:/i.test(h) || h.slice(0, 2) === '//') return null;
    var d = dirOf(fromRel);
    var key = h.charAt(0) === '/' ? norm(h) : norm(d ? d + '/' + h : h);
    return carried[key] ? carried[key] + frag : null;
  }

  /* The page's own path on disk and its project-relative path, set
     against each other. Both directions occur: a docs tree inside its
     project (`docs/` in a repo) and a build run above the project. */
  function pageOnDisk() {
    var pageRel = window.__okuPageRel;
    var docsAbs = null, htmlRel = null;
    var path;
    try { path = decodeURIComponent(window.location.pathname); } catch (e) { path = window.location.pathname; }
    if (window.location.protocol === 'file:') {
      var m = /^(.*)\/dist\/standalone\/(.+)\.html$/.exec(path);
      if (m) { docsAbs = m[1]; htmlRel = m[2]; }
      else {
        // A page written somewhere other than its tree's dist/ — `oku
        // preview` writes into an editor's own directory — says where its
        // tree is in the inlined manifest, and where in the tree this page
        // sits is the manifest path its URL ends with. Without this an
        // editor's preview knew no full path: no path in the viewer, no
        // editor to open a file in.
        var inl = window.__okuManifest;
        if (inl && inl.root_abs && inl.pages) {
          var best = null;
          inl.pages.forEach(function (pg) {
            if (!pg || !pg.path) return;
            var tail = '/' + pg.path;
            if (path.slice(-tail.length) === tail && (!best || pg.path.length > best.length)) best = pg.path;
          });
          if (best) { docsAbs = String(inl.root_abs).replace(/\/$/, ''); htmlRel = best.replace(/\.html$/, ''); }
        }
      }
    } else {
      var mf = window.__okuSiteManifest;
      var rootPath;
      try { rootPath = decodeURIComponent(new URL(__okuDocsRoot).pathname); } catch (e) { rootPath = null; }
      if (mf && mf.root_abs && rootPath && path.indexOf(rootPath) === 0 && /\.html$/.test(path)) {
        docsAbs = String(mf.root_abs).replace(/\/$/, '');
        htmlRel = path.slice(rootPath.length).replace(/\.html$/, '');
      }
    }
    if (docsAbs == null) return null;
    docsAbs = docsAbs.replace(/^\/([A-Za-z]:)/, '$1');
    return { docsAbs: docsAbs, htmlRel: htmlRel, pageRel: pageRel || null };
  }

  function projectRootAbs() {
    var d = pageOnDisk();
    if (!d || !d.pageRel) return null;
    var relNoExt = d.pageRel.replace(/\.[^./]+$/, '');
    if (relNoExt === d.htmlRel) return d.docsAbs;
    if (relNoExt.slice(-(d.htmlRel.length + 1)) === '/' + d.htmlRel) {
      var docsRel = relNoExt.slice(0, relNoExt.length - d.htmlRel.length - 1);
      return d.docsAbs.slice(-(docsRel.length + 1)) === '/' + docsRel
        ? d.docsAbs.slice(0, d.docsAbs.length - docsRel.length - 1)
        : null;
    }
    if (d.htmlRel.slice(-(relNoExt.length + 1)) === '/' + relNoExt) {
      return d.docsAbs + '/' + d.htmlRel.slice(0, d.htmlRel.length - relNoExt.length - 1);
    }
    return null;
  }

  function absPath(rel) {
    var root = rel ? projectRootAbs() : null;
    return root == null ? null : root + '/' + rel;
  }

  /* The tree this page belongs to, set against the project: where its
     docs root sits in the project, and the URL its pages hang from. The
     page's manifest entry comes from the language switch's suffix rule,
     and the root from that entry's path set against `m._rel`, the way
     projectRootAbs sets the two against each other on disk. */
  function tree() {
    var mf = window.__okuSiteManifest || window.__okuManifest;
    var pageRel = window.__okuPageRel;
    var found = mf && pageRel ? __okuLangSwitch.locate(mf) : null;
    if (!found) return null;
    var page;
    try { page = decodeURIComponent(found.path); } catch (e) { page = found.path; }
    page = page.replace(/\.html$/, '');
    var self = pageRel.replace(/\.[^./]+$/, '');
    var root;
    if (self === page) root = '';
    else if (self.slice(-(page.length + 1)) === '/' + page) root = self.slice(0, self.length - page.length - 1);
    else return null;
    return { pages: mf.pages || [], root: root, prefix: found.prefix };
  }

  function inTree(t, rel) {
    if (!t.root) return rel;
    return rel.indexOf(t.root + '/') === 0 ? rel.slice(t.root.length + 1) : null;
  }

  // The built page a file of this tree became, or null: the manifest
  // entry whose `source` it is, or a translation at its path.
  function pageUrl(rel) {
    var t = rel ? tree() : null;
    var src = t ? inTree(t, rel) : null;
    if (src == null) return null;
    var html = src.replace(/\.md$/i, '.html');
    for (var i = 0; i < t.pages.length; i++) {
      var p = t.pages[i];
      if (!p || !p.path) continue;
      if (p.source === src) return t.prefix + '/' + p.path;
      var variants = p.variants || {};
      for (var code in variants) {
        var v;
        try { v = decodeURIComponent(variants[code]); } catch (e) { v = variants[code]; }
        if (v === html) return t.prefix + '/' + variants[code];
      }
    }
    return null;
  }

  // Where the server has a file of this tree, or null: over file:// and
  // for a file outside the tree there is nothing to fetch.
  function servedUrl(rel) {
    if (!rel || window.location.protocol === 'file:') return null;
    var t = tree();
    var src = t ? inTree(t, rel) : null;
    return src == null ? null : t.prefix + '/' + src.split('/').map(encodeURIComponent).join('/');
  }

  // A link's target on disk, from the file the link was written in: a
  // relative href is that file's own place, a root-absolute one the tree's.
  function absOfLink(fromRel, href) {
    var h = decoded(href);
    if (h.charAt(0) === '/' && h.charAt(1) !== '/') {
      var d = pageOnDisk();
      return d ? d.docsAbs + h : null;
    }
    return absPath(relFrom(fromRel, href));
  }

  // A file the page linked by URL rather than carried by place.
  function absFromUrl(url) {
    var u;
    try { u = new URL(url, window.location.href); } catch (e) { return null; }
    var path;
    try { path = decodeURIComponent(u.pathname); } catch (e) { path = u.pathname; }
    if (u.protocol === 'file:') return path.replace(/^\/([A-Za-z]:)/, '$1');
    var d = pageOnDisk();
    if (!d || u.origin !== window.location.origin) return null;
    var rootPath;
    try { rootPath = decodeURIComponent(new URL(__okuDocsRoot).pathname); } catch (e) { return null; }
    return path.indexOf(rootPath) === 0 ? d.docsAbs + '/' + path.slice(rootPath.length) : null;
  }

  /* Where "open in a new tab" goes for a carried file. A markdown file
     that is a page of this tree opens as that page; any other file,
     on a page opened from disk, opens as itself. A served page cannot
     hand the browser a file:// URL, and a deployed site has no file to
     point at — so there it is not offered, rather than offered broken. */
  function newTabHref(rel) {
    if (!rel) return null;
    var d = pageOnDisk();
    var root = projectRootAbs();
    if (!d || root == null) return null;
    var mf = window.__okuSiteManifest || window.__okuManifest;
    var abs = root + '/' + rel;
    if (/\.(md|markdown)$/i.test(rel) && mf && mf.pages && abs.indexOf(d.docsAbs + '/') === 0) {
      var src = abs.slice(d.docsAbs.length + 1);
      for (var i = 0; i < mf.pages.length; i++) {
        var p = mf.pages[i];
        if (p && p.source === src && p.path) {
          return window.location.protocol === 'file:'
            ? fileUrl(d.docsAbs + '/dist/standalone/') + p.path
            : __okuDocsRoot + p.path;
        }
      }
    }
    return window.location.protocol === 'file:' ? fileUrl(abs) : null;
  }

  function fileUrl(abs) {
    var s = String(abs);
    var lead = /^[A-Za-z]:/.test(s) ? 'file:///' : 'file://';
    return lead + s.split('/').map(function (seg, i) {
      return i === 0 && /^[A-Za-z]:$/.test(seg) ? seg : encodeURIComponent(seg);
    }).join('/');
  }

  return {
    lookup: lookup, asset: asset, relFrom: relFrom, pageUrl: pageUrl, servedUrl: servedUrl,
    absPath: absPath, absFromUrl: absFromUrl,
    absOfLink: absOfLink, newTabHref: newTabHref, fileUrl: fileUrl, dirOf: dirOf,
  };
})();

/* ---- Open a file in the reader's editor ----
   A viewed file is usually one the reader is about to change, and the
   viewer could show it and copy its path but not hand it to the tool
   that edits it. Each editor registers a URL scheme on install; the
   link is that scheme with the file's full path in it.

   Offered only where the full path is KNOWN — a standalone page derives
   it, `oku serve` on loopback states it — which is exactly where the
   file is on the reader's own disk. A deployed site knows neither and
   shows nothing, rather than a link to a path on someone else's machine.

   The editor is the reader's choice and nothing guesses it: until one
   is picked the control is a menu, and the pick is remembered under
   `oku-editor`. The menu's rows are real links, so the first choice
   opens the file in the same click that records it. */
var __okuEditors = (function () {
  var KEY = 'oku-editor';

  // A path as a URL path: forward slashes, a leading slash, and every
  // segment percent-encoded, so a space, a `#` or a Turkish letter in a
  // folder name arrives as the folder name. A drive letter keeps its
  // colon (`/C:/…`), which is how both schemes below spell Windows.
  function urlPath(abs) {
    var s = String(abs).replace(/\\/g, '/');
    if (s.charAt(0) !== '/') s = '/' + s;
    return s.split('/').map(function (seg, i) {
      return i === 1 && /^[A-Za-z]:$/.test(seg) ? seg : encodeURIComponent(seg);
    }).join('/');
  }

  function onMac() {
    var ua = navigator.userAgentData;
    return ua && ua.platform ? ua.platform === 'macOS' : /^Mac/.test(navigator.platform || '');
  }

  function drive(abs) { return /^[A-Za-z]:[\\/]/.test(String(abs)); }

  /* Each format as the editor's own source reads it, and offered only
     where that source says it opens a file:
       - VS Code: `vscode://file/<path>`, percent-decoded, `/C:/…` on
         Windows (src/vs/code/electron-main/app.ts). It asks before
         opening until the reader allows local paths.
       - IntelliJ: `idea://open?file=…&line=…` is rewritten into an open
         command by the macOS launcher only (MacOSApplicationProvider.kt);
         elsewhere the IDE reports the URL unsupported. Without `line` it
         takes the open-a-project path, so `line=1` is not decoration.
       - Zed: `zed://file<path>`, percent-decoded (open_listener.rs).
         Nothing strips the slash in front of a drive letter, so a
         Windows path is not offered rather than offered broken. */
  var list = [
    { id: 'vscode', name: 'VS Code',
      href: function (abs, line) { return 'vscode://file' + urlPath(abs) + (line ? ':' + line : ''); } },
    { id: 'idea', name: 'IntelliJ IDEA',
      when: function () { return onMac(); },
      href: function (abs, line) { return 'idea://open?file=' + encodeURIComponent(String(abs)) + '&line=' + (line || 1); } },
    { id: 'zed', name: 'Zed',
      when: function (abs) { return !drive(abs); },
      href: function (abs, line) { return 'zed://file' + urlPath(abs) + (line ? ':' + line : ''); } },
  ];

  function forPath(abs) {
    return list.filter(function (ed) { return !ed.when || ed.when(abs); });
  }

  // A choice made on another machine — file:// shares one localStorage
  // per browser profile, not per OS — is no choice where it cannot open.
  function chosen(abs) {
    var id;
    try { id = localStorage.getItem(KEY); } catch (e) { return null; }
    var eds = forPath(abs);
    for (var i = 0; i < eds.length; i++) if (eds[i].id === id) return eds[i];
    return null;
  }

  function choose(id) {
    try { localStorage.setItem(KEY, id); } catch (e) { /* private mode: the link still opens */ }
  }

  return { forPath: forPath, chosen: chosen, choose: choose };
})();

var ICON_EDITOR = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m16 18 6-6-6-6"/><path d="m8 6-6 6 6 6"/></svg>';
var ICON_CARET = '<svg class="okt-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';
var ICON_BACK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5"/><path d="m12 19-7-7 7-7"/></svg>';
var ICON_EXTERNAL = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>';

/* The three column-width stops, drawn as what they do: lines of text at
   three lengths inside one frame. */
var ICON_WIDTH = {
  narrow: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9.5 9h5M9.5 12h5M9.5 15h5"/></svg>',
  comfortable: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7.5 9h9M7.5 12h9M7.5 15h9"/></svg>',
  max: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M6 9h12M6 12h12M6 15h12"/></svg>'
};

var __okuMdViewer = (function () {
  // Ids emitted by the viewed file are prefixed with this. They land in
  // the same document as the page's own ids, and a viewed file whose
  // heading slugifies to one the page already used would otherwise make
  // getElementById reach into the overlay for the rest of the session.
  var ID_PREFIX = 'okv-';
  var seq = 0;
  // { wrap, stack: [item], at } while the frame is open, else null.
  var state = null;

  /* The standalone build's inlined map, hydrated on first use rather
     than at boot: a page that never links to a .md should not pay for
     parsing it, and reading it late means the script tag's position in
     the document cannot matter. */
  function docMap() {
    if (window.__okuLocalDocs) return window.__okuLocalDocs;
    var el = document.getElementById('__oku_local_docs__');
    if (!el) return null;
    try {
      window.__okuLocalDocs = JSON.parse(el.textContent);
    } catch (e) {
      window.__okuLocalDocs = {};
    }
    return window.__okuLocalDocs;
  }

  function localDoc(keys) {
    var map = docMap();
    if (!map) return null;
    for (var i = 0; i < keys.length; i++) {
      if (keys[i] && Object.prototype.hasOwnProperty.call(map, keys[i])) return map[keys[i]];
    }
    return null;
  }

  /* The path as the reader thinks of it: what the author typed, not the
     resolved URL. */
  function displayPath(href, url) {
    if (href && !/^[a-z][a-z0-9+.-]*:/i.test(href)) return href;
    try {
      return decodeURIComponent(String(url).split('#')[0].split('/').pop());
    } catch (e) { return String(url); }
  }

  function baseName(path) {
    var s = String(path);
    return s.slice(s.lastIndexOf('/') + 1);
  }

  function stripHash(s) {
    var at = String(s).indexOf('#');
    return at < 0 ? String(s) : String(s).slice(0, at);
  }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  function iconButton(cls, icon, label) {
    var b = el('button', cls);
    b.type = 'button';
    b.innerHTML = icon;
    b.title = label;
    b.setAttribute('aria-label', label);
    return b;
  }

  /* The frame: a bar saying which file and how the reader got there, a
     line saying where it is, and a body. Built once per opening; every
     file in the stack is drawn into it. Words are looked up here, where
     they are built, because the frame is built after localize ran. */
  function shell() {
    var wrap = el('div', 'okt-mdview');
    var bar = el('div', 'okt-mdview-bar');
    var nav = el('nav', 'okt-viewer-nav');
    nav.setAttribute('aria-label', okuT('Opened files'));
    var back = iconButton('okt-viewer-back', ICON_BACK, menuWord('Back'));
    back.hidden = true;
    nav.appendChild(back);
    nav.appendChild(el('ol', 'okt-viewer-crumbs'));
    bar.appendChild(nav);
    bar.appendChild(el('div', 'okt-mdview-actions'));
    wrap.appendChild(bar);

    var where = el('div', 'okt-viewer-where');
    var path = el('code', 'okt-mdview-path');
    path.appendChild(el('span', 'okt-mdview-dir'));
    path.appendChild(el('span', 'okt-mdview-file'));
    where.appendChild(path);
    where.appendChild(iconButton('okt-viewer-copypath', ICON_CLIPBOARD, okuT('Copy the full path')));
    where.appendChild(el('span', 'okt-viewer-meta'));
    wrap.appendChild(where);

    var body = el('div', 'okt-mdview-body');
    var spying = false;
    body.addEventListener('scroll', function () {
      if (spying) return;
      spying = true;
      requestAnimationFrame(function () { spying = false; spyContents(current()); });
    }, { passive: true });
    wrap.appendChild(body);
    wrap.addEventListener('click', onClick);
    wrap.addEventListener('keydown', onKey);
    return wrap;
  }

  function current() { return state && state.stack[state.at]; }

  function flash(btn) {
    btn.classList.add('copied');
    setTimeout(function () { btn.classList.remove('copied'); }, 1400);
  }

  function copyText(text, btn) {
    __okuClipboardWrite(text).then(function () { flash(btn); }, function () {
      btn.classList.add('failed');
      setTimeout(function () { btn.classList.remove('failed'); }, 1400);
    });
  }

  function onClick(e) {
    var t = e.target.closest ? e.target : null;
    if (!t || !state) return;
    if (t.closest('.okt-viewer-back')) { go(state.at - 1); return; }
    var crumb = t.closest('.okt-viewer-crumb');
    if (crumb) { go(+crumb.getAttribute('data-at')); return; }
    var view = t.closest('.okt-mdview-view');
    if (view) { setView(current(), view.getAttribute('data-view')); return; }
    var stop = t.closest('.okt-mdview-width');
    if (stop) { setContentWidth(stop.getAttribute('data-width')); return; }
    var entry = t.closest('.okt-viewer-toc a');
    if (entry) {
      // The heading is in this file, not on the page: the page's address
      // keeps its own fragment.
      e.preventDefault();
      e.stopPropagation();
      jumpTo(current(), +entry.getAttribute('data-i'));
      return;
    }
    var copy = t.closest('.okt-mdview-copy');
    if (copy) { copyText(current().text || '', copy); return; }
    var cp = t.closest('.okt-viewer-copypath');
    if (cp) { copyText(where(current()).copy, cp); }
  }

  // Alt+Left is "back" in every browser; inside the frame it means the
  // frame's own history, not the page's.
  function onKey(e) {
    if (e.altKey && e.key === 'ArrowLeft' && state && state.at > 0) {
      e.preventDefault();
      go(state.at - 1);
    }
  }

  function go(i) {
    if (!state || i < 0 || i >= state.stack.length || i === state.at) return;
    var body = state.wrap.querySelector('.okt-mdview-body');
    var leaving = current();
    if (leaving) leaving.scroll = body.scrollTop;
    state.at = i;
    render();
  }

  /* Where the file is, said three ways in falling order of use: the
     full path on this machine, the path in the project, the path as
     the author wrote it. The copy button hands over the first that is
     known, because that is the one a reader pastes into a terminal. */
  function where(item) {
    var abs = item.rel ? __okuFileStore.absPath(item.rel) : (item.url ? __okuFileStore.absFromUrl(item.url) : null);
    var shown = abs || item.rel || item.path;
    return { shown: shown, copy: shown, abs: abs };
  }

  /* The editor control: one link to the chosen editor and a caret that
     lists all of them, or — before anything is chosen — the list alone. */
  function editorControl(abs, line) {
    var box = el('div', 'okt-mdview-editor');
    var pick = __okuEditors.chosen(abs);
    if (pick) {
      var go = el('a', 'okt-mdview-editor-go');
      go.href = pick.href(abs, line);
      go.title = okuT('Open in {0}', pick.name);
      go.setAttribute('aria-label', go.title);
      go.innerHTML = ICON_EDITOR;
      go.appendChild(el('span', null, pick.name));
      box.appendChild(go);
    }
    var toggle = el('button', 'okt-mdview-editor-pick');
    toggle.type = 'button';
    toggle.setAttribute('aria-haspopup', 'menu');
    toggle.setAttribute('aria-expanded', 'false');
    if (pick) {
      toggle.setAttribute('aria-label', okuT('Choose an editor'));
      toggle.title = okuT('Choose an editor');
    } else {
      toggle.innerHTML = ICON_EDITOR;
      toggle.appendChild(el('span', null, okuT('Open in editor')));
    }
    toggle.insertAdjacentHTML('beforeend', ICON_CARET);
    box.appendChild(toggle);

    var menu = el('div', 'okt-mdview-editor-menu');
    menu.setAttribute('role', 'menu');
    menu.hidden = true;
    __okuEditors.forPath(abs).forEach(function (ed) {
      var a = el('a', 'okt-mdview-editor-item', ed.name);
      a.setAttribute('role', 'menuitemradio');
      a.setAttribute('aria-checked', String(!!pick && pick.id === ed.id));
      a.setAttribute('data-editor', ed.id);
      a.href = ed.href(abs, line);
      a.addEventListener('click', function () {
        __okuEditors.choose(ed.id);
        // Redrawn after the navigation has been handed off, so the bar
        // shows the new choice when the reader comes back to the page.
        setTimeout(function () { var item = current(); if (item) relabelActions(item); }, 0);
      });
      menu.appendChild(a);
    });
    box.appendChild(menu);

    function setOpen(on) {
      menu.hidden = !on;
      toggle.setAttribute('aria-expanded', String(on));
      if (on) {
        // Hung from the control's right edge, which on a phone sits near
        // the LEFT of the screen when the bar holds only this and Open
        // file: measured at 360px, the list began at x=-58. Measured
        // and pushed back in, rather than guessed per breakpoint.
        menu.style.right = '';
        var r = menu.getBoundingClientRect();
        if (r.left < 8) menu.style.right = -(8 - r.left) + 'px';
        var first = menu.querySelector('[aria-checked="true"]') || menu.firstChild;
        if (first) first.focus();
      }
    }
    toggle.addEventListener('click', function (e) {
      e.stopPropagation();
      setOpen(menu.hidden);
    });
    // On the box, so it runs before the lightbox's own Escape listener on
    // the document and can keep that press: the menu is what is in front.
    box.addEventListener('keydown', function (e) {
      if (menu.hidden) return;
      if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        setOpen(false);
        toggle.focus();
      } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        var items = Array.prototype.slice.call(menu.querySelectorAll('a'));
        var at = items.indexOf(document.activeElement);
        var next = items[(at + (e.key === 'ArrowDown' ? 1 : items.length - 1)) % items.length];
        if (next) { e.preventDefault(); next.focus(); }
      }
    });
    // Focus leaving the control closes it — a click anywhere else moves
    // focus, and a document listener would outlive the bar it was for,
    // which is rebuilt for every file.
    box.addEventListener('focusout', function (e) {
      if (!menu.hidden && !(e.relatedTarget && box.contains(e.relatedTarget))) setOpen(false);
    });
    return box;
  }

  function relabelActions(item) {
    var oldActions = state.wrap && state.wrap.querySelector('.okt-mdview-actions');
    if (!oldActions) return;
    oldActions.parentNode.replaceChild(actionsFor(item), oldActions);
    if (item.kind === 'markdown') setView(item, item.view || 'rendered');
  }

  function setView(item, view) {
    if (!item) return;
    item.view = view;
    state.wrap.setAttribute('data-view', view);
    state.wrap.querySelectorAll('.okt-mdview-view').forEach(function (b) {
      var on = b.getAttribute('data-view') === view;
      b.setAttribute('aria-pressed', String(on));
      b.classList.toggle('active', on);
    });
  }

  function actionsFor(item) {
    var box = el('div', 'okt-mdview-actions');
    if (item.kind === 'markdown') {
      // Same segmented control the table chrome uses — one shape for
      // "pick one of these views" everywhere in the kit.
      var group = el('div', 'okt-view-group');
      group.setAttribute('role', 'group');
      group.setAttribute('aria-label', okuT('View'));
      [['rendered', okuT('Rendered')], ['source', okuT('Source')]].forEach(function (v) {
        var b = el('button', 'okt-view-btn okt-mdview-view', v[1]);
        b.type = 'button';
        b.setAttribute('data-view', v[0]);
        group.appendChild(b);
      });
      box.appendChild(group);
      // The page's column width, here because the presentation menu is
      // under the overlay. It is the page's setting and not a copy of it,
      // so the page the reader returns to is the width they chose here.
      var widths = el('div', 'okt-view-group okt-mdview-widths');
      widths.setAttribute('role', 'group');
      widths.setAttribute('aria-label', menuWord('Column width'));
      WIDTH_MODES.forEach(function (m) {
        var b = iconButton('okt-view-btn okt-mdview-width', ICON_WIDTH[m], menuWord(m.charAt(0).toUpperCase() + m.slice(1)));
        b.setAttribute('data-width', m);
        widths.appendChild(b);
      });
      box.appendChild(widths);
      var copy = el('button', 'okt-mdview-copy');
      copy.type = 'button';
      copy.title = okuT('Copy the source');
      copy.innerHTML = ICON_CLIPBOARD;
      copy.appendChild(el('span', null, okuT('Copy')));
      box.appendChild(copy);
    }
    var href = item.rel ? __okuFileStore.newTabHref(item.rel) : (item.url && item.text == null ? item.url : null);
    if (href) {
      var open = el('a', 'okt-mdview-open');
      open.href = href;
      open.target = '_blank';
      open.rel = 'noopener';
      open.title = okuT('Open the file itself in a new tab');
      open.innerHTML = ICON_EXTERNAL;
      open.appendChild(el('span', null, okuT('Open file')));
      box.appendChild(open);
    }
    var abs = where(item).abs;
    if (abs) box.appendChild(editorControl(abs, item.line));
    syncWidths(box);
    return box;
  }

  function syncWidths(root) {
    var now = contentWidth();
    root.querySelectorAll('.okt-mdview-width').forEach(function (b) {
      var on = b.getAttribute('data-width') === now;
      b.setAttribute('aria-pressed', String(on));
      b.classList.toggle('active', on);
    });
  }

  /* The file's own headings, in the gutter beside its column. The frame
     is the whole screen and the column is the page's reading measure, so
     a wide screen leaves a band of nothing either side of the text; this
     is what goes in the left one. Built per file, so a file the reader
     goes back to keeps its own list. Two headings at least: one is not
     something to navigate. */
  function buildContents(item) {
    var host = item.node.querySelector('.okt-mdview-rendered');
    var heads = Array.prototype.slice.call(host.querySelectorAll(':scope > section > :is(h2, h3)'));
    if (heads.length < 2) return;
    var nav = el('nav', 'okt-viewer-toc');
    nav.setAttribute('aria-label', okuT('Contents'));
    var list = el('ol');
    heads.forEach(function (h, i) {
      var copy = h.cloneNode(true);
      copy.querySelectorAll('[aria-hidden="true"]').forEach(function (n) { n.remove(); });
      var a = el('a', null, copy.textContent.trim());
      if (h.id) a.href = '#' + h.id;
      a.setAttribute('data-i', String(i));
      var li = el('li', h.tagName === 'H3' ? 'okt-viewer-toc-sub' : null);
      li.appendChild(a);
      list.appendChild(li);
    });
    nav.appendChild(list);
    item.node.insertBefore(nav, item.node.firstChild);
    item.toc = { nav: nav, heads: heads, links: nav.querySelectorAll('a'), at: -1 };
  }

  /* Drawn only where it fits beside the column, never over it. Measured
     rather than set by breakpoint, because the room depends on three
     things the reader sets: the window, the width stop and the text
     scale. Max gives the gutter to the text, and the list goes with it. */
  function fitContents(item) {
    if (!item || !item.toc || !item.node.isConnected) return;
    var rendered = item.node.querySelector('.okt-mdview-rendered');
    var room = rendered.getBoundingClientRect().left - item.node.getBoundingClientRect().left;
    item.node.setAttribute('data-toc', room >= TOC_MIN_ROOM ? 'on' : 'off');
    // Its own scroll once it is taller than the frame. In the body's own
    // units: the body is zoomed by the text scale, and a rect is not.
    var body = state.wrap.querySelector('.okt-mdview-body');
    var z = __okuZoomOf(body);
    item.toc.nav.style.maxHeight = Math.max(120, body.clientHeight - 56 / z) + 'px';
  }
  var TOC_MIN_ROOM = 200;

  /* The section being read is the last heading at or above the top of
     the frame; before the first heading, the first. */
  function spyContents(item) {
    if (!item || !item.toc || item.node.getAttribute('data-toc') !== 'on') return;
    var top = state.wrap.querySelector('.okt-mdview-body').getBoundingClientRect().top + 24;
    var at = 0;
    for (var i = 0; i < item.toc.heads.length; i++) {
      if (item.toc.heads[i].getBoundingClientRect().top <= top) at = i;
      else break;
    }
    if (at === item.toc.at) return;
    item.toc.at = at;
    item.toc.links.forEach(function (a, i) {
      if (i === at) a.setAttribute('aria-current', 'true');
      else a.removeAttribute('aria-current');
    });
    // Keep the marked entry in view inside the list, by arithmetic on the
    // list's own scroll: scrollIntoView would move the frame too.
    var nav = item.toc.nav;
    var link = item.toc.links[at];
    var lt = link.offsetTop - nav.offsetTop;
    if (lt < nav.scrollTop || lt + link.offsetHeight > nav.scrollTop + nav.clientHeight) {
      nav.scrollTop = Math.max(0, lt - nav.clientHeight / 3);
    }
  }

  function jumpTo(item, i) {
    if (!item || !item.toc || !item.toc.heads[i]) return;
    var body = state.wrap.querySelector('.okt-mdview-body');
    var z = __okuZoomOf(body);
    var delta = item.toc.heads[i].getBoundingClientRect().top - body.getBoundingClientRect().top;
    body.scrollTop += delta / z - 12;
    spyContents(item);
  }

  ['oku:content-width-changed', 'oku:text-scale-changed', 'resize'].forEach(function (ev) {
    window.addEventListener(ev, function () {
      if (!isOpen()) return;
      syncWidths(state.wrap);
      fitContents(current());
      spyContents(current());
    });
  });

  /* The path line and the actions both depend on WHERE the file is, and
     under `oku serve` that is known only once the manifest has arrived —
     it carries `root_abs`. Measured under load: a viewer opened before
     then showed `/docs/` as the file's directory and offered no editor,
     and kept both for as long as it stayed open. So this half is drawn
     on its own, and drawn again when the manifest lands. */
  function drawWhere(item) {
    var wrap = state.wrap;
    var w = where(item);
    var dirLen = w.shown.length - baseName(w.shown).length;
    wrap.querySelector('.okt-mdview-dir').textContent = w.shown.slice(0, dirLen);
    wrap.querySelector('.okt-mdview-file').textContent = w.shown.slice(dirLen);
    wrap.querySelector('.okt-mdview-path').title = w.shown;
    wrap.querySelector('.okt-viewer-meta').textContent = item.ref ? __okuFileMeta(item.ref) : '';

    var oldActions = wrap.querySelector('.okt-mdview-actions');
    oldActions.parentNode.replaceChild(actionsFor(item), oldActions);
    wrap.setAttribute('data-kind', item.kind);
    if (item.kind === 'markdown') setView(item, item.view || 'rendered');
    else wrap.removeAttribute('data-view');
  }
  window.addEventListener('oku:manifest', function () {
    var item = state && state.wrap && state.wrap.isConnected ? current() : null;
    if (item) drawWhere(item);
  });

  function render() {
    var item = current();
    var wrap = state.wrap;

    var crumbs = wrap.querySelector('.okt-viewer-crumbs');
    crumbs.innerHTML = '';
    for (var i = 0; i <= state.at; i++) {
      var it = state.stack[i];
      var li = el('li');
      if (i === state.at) {
        li.setAttribute('aria-current', 'page');
        li.appendChild(el('span', 'okt-viewer-crumb-here', it.name));
      } else {
        var b = el('button', 'okt-viewer-crumb', it.name);
        b.type = 'button';
        b.setAttribute('data-at', String(i));
        b.title = it.rel || it.path;
        li.appendChild(b);
      }
      crumbs.appendChild(li);
    }
    wrap.querySelector('.okt-viewer-back').hidden = state.at === 0;
    wrap.setAttribute('data-depth', String(state.at + 1));

    drawWhere(item);

    var body = wrap.querySelector('.okt-mdview-body');
    while (body.firstChild) body.removeChild(body.firstChild);
    var fresh = !item.node;
    if (fresh) item.node = el('div', 'okt-viewer-file');
    body.appendChild(item.node);
    if (fresh) draw(item);
    else if (item.drawnDetached && typeof initReadingAids === 'function') {
      // Filled while the reader was on another file, so the page's
      // enhancement pass never saw it.
      item.drawnDetached = false;
      initReadingAids();
    }
    body.scrollTop = item.scroll || 0;
    mirror(item);
    fitContents(item);
    spyContents(item);
    var lb = state.wrap.closest('.okt-lightbox');
    if (lb) lb.setAttribute('aria-label', item.rel || item.path);
  }

  // The frame answers for the file on top: its ids' prefix and its bytes.
  function mirror(item) {
    if (!state || current() !== item) return;
    state.wrap._idPrefix = item.idPrefix;
    state.wrap._source = item.text;
  }

  function draw(item) {
    if (item.kind === 'markdown') { drawMarkdown(item); return; }
    if (item.kind === 'media') {
      var media = __okuFileMedia(item.ref, false);
      if (media) item.node.appendChild(media);
      return;
    }
    drawText(item);
  }

  function drawText(item) {
    // No copy button in the bar: the reading-aids pass puts one on every
    // `pre code`, and two controls for one action read as two actions.
    var pre = el('pre', 'okt-fp-view-pre');
    var code = el('code');
    if (item.ref && item.ref.lang) code.className = 'language-' + item.ref.lang;
    // One trailing newline is how a text file ends, not a fourth line.
    code.textContent = String(item.text || '').replace(/\n$/, '');
    pre.appendChild(code);
    item.node.appendChild(pre);
    // highlightOnce, never highlightAll: the block gains a line-number
    // gutter and fold markers from initReadingAids, and a second Prism
    // pass reads those back as program text (see the annotated-code
    // note above `__prismLoader`).
    var lang = item.ref && item.ref.lang;
    if (lang && typeof __prismLoader !== 'undefined') {
      __prismLoader.highlightOnce(pre, lang).then(function () {
        if (typeof initReadingAids === 'function') initReadingAids();
      });
    } else if (typeof initReadingAids === 'function') {
      initReadingAids();
    }
    if (item.line) revealLine(item, pre);
  }

  /* Mark the named line and bring it into view. The rows exist only
     once the line-numbering pass has split the block, which happens
     after Prism's `complete` and therefore not on any schedule this
     function can name — so it waits for them, and gives up after a few
     seconds with the file shown from the top rather than at a guess. */
  function revealLine(item, pre) {
    var tries = 0;
    (function look() {
      var rows = pre.querySelectorAll('code > .okt-code-line');
      if (!rows.length) {
        if (++tries < 120) requestAnimationFrame(look);
        return;
      }
      var first = rows[Math.min(item.line, rows.length) - 1];
      for (var n = item.line; n <= Math.min(item.lineEnd || item.line, rows.length); n++) {
        rows[n - 1].classList.add('okt-line-hit');
      }
      var body = state && state.wrap.querySelector('.okt-mdview-body');
      if (!body || current() !== item) return;
      // A client distance, and scrollTop is in the zoomed body's own px.
      var top = (first.getBoundingClientRect().top - body.getBoundingClientRect().top) / __okuZoomOf(body) + body.scrollTop;
      body.scrollTop = Math.max(0, top - body.clientHeight / 3);
      item.scroll = body.scrollTop;
    })();
  }

  function drawMarkdown(item) {
    item.node.innerHTML =
      '<div class="okt-mdview-rendered"></div>' +
      '<pre class="okt-mdview-source"><code></code></pre>';
    // A chip inside this file is relative to this file, not to the page.
    if (item.rel) item.node.querySelector('.okt-mdview-rendered').setAttribute('data-oku-file-base', item.rel);
    var done = function (text) {
      item.text = text;
      fill(item, text);
      if (!item.node.isConnected) item.drawnDetached = true;
      if (item.line) revealLine(item, item.node.querySelector('.okt-mdview-source'));
      if (item.frag) {
        var target = document.getElementById(item.idPrefix + item.frag);
        if (target) target.scrollIntoView();
      }
    };
    // A caller that already holds the bytes says so. The path chip
    // does: the build read the file to build its preview, and asking
    // the viewer to find it again would fail in exactly the case the
    // chip exists for — a file outside the served tree.
    if (item.text != null) { done(item.text); return; }
    // A link in a viewed file is looked up by its place only: the page's
    // linked files are keyed by the PAGE's hrefs, and the same string
    // written in another directory names another file.
    var inline = item.inFile ? null : localDoc([stripHash(item.href || ''), item.url, item.path]);
    if (inline == null && item.rel) {
      var carried = __okuFileStore.lookup('', item.rel);
      if (carried && carried.text != null) inline = carried.text;
    }
    if (inline != null) { done(inline); return; }
    if (window.location.protocol === 'file:') {
      // Not a fetch we can retry — a file:// origin is opaque, so the
      // browser refuses before a request is made. Calling fetch anyway
      // only adds a console error the reader cannot act on.
      fail(item,
        okuT('A page opened from disk cannot read the file beside it, and the build did not carry this one.'));
      return;
    }
    if (!item.url) {
      fail(item, okuT('The build did not carry this file, and it is outside the tree this server serves.'));
      return;
    }
    fetch(item.url, { cache: 'no-cache' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.text();
      })
      .then(done)
      .catch(function (e) { fail(item, e.message); });
  }

  function fail(item, reason) {
    var body = item.node.querySelector('.okt-mdview-rendered');
    // `warning`, not `callout-warning`: the stylesheet keys the type
    // off a bare class, and the hyphenated spelling matched no rule.
    var box = el('div', 'callout warning okt-mdview-fail');
    var p1 = el('p');
    p1.appendChild(el('strong', null, item.path));
    p1.appendChild(document.createTextNode(' ' + okuT('could not be read.')));
    box.appendChild(p1);
    box.appendChild(el('p', null, reason));
    if (item.url) {
      var p3 = el('p');
      var a = el('a', null, okuT('Open it directly'));
      a.href = item.url;
      a.target = '_blank';
      a.rel = 'noopener';
      p3.appendChild(a);
      box.appendChild(p3);
    }
    body.innerHTML = '';
    body.appendChild(box);
  }

  /* One scalar out of a front-matter block. Not a YAML parser and not
     pretending to be one — the viewer wants the two keys every oku
     source carries, and a file whose `title` is a nested structure is
     not a file whose title we should be guessing at. */
  function frontMatterValue(meta, key) {
    if (!meta) return '';
    var m = new RegExp('^[ \\t]*' + key + '[ \\t]*:[ \\t]*(.+?)[ \\t]*$', 'm').exec(meta);
    if (!m) return '';
    var v = m[1];
    if (/^"[\s\S]*"$/.test(v) || /^'[\s\S]*'$/.test(v)) v = v.slice(1, -1);
    return v;
  }

  function fill(item, text) {
    var node = item.node;
    node.querySelector('.okt-mdview-source code').textContent = text;
    var host = node.querySelector('.okt-mdview-rendered');

    /* The file's own title, which renderMarkdownInto strips with the
       rest of the front-matter. A reader who clicked "the plan" should
       see what the document calls itself, not only what the filesystem
       calls it. */
    if (window.OkuRenderer && window.OkuRenderer.splitFrontMatter) {
      var meta = window.OkuRenderer.splitFrontMatter(text).meta;
      var title = frontMatterValue(meta, 'title');
      var summary = frontMatterValue(meta, 'summary');
      if (title || summary) {
        var head = el('div', 'okt-mdview-head');
        if (title) head.appendChild(el('h1', 'okt-mdview-title', title));
        if (summary) head.appendChild(el('p', 'okt-mdview-summary', summary));
        host.appendChild(head);
      }
    }
    if (!window.OkuRenderer || typeof window.OkuRenderer.renderMarkdownInto !== 'function') {
      // renderer.js is a separate file and a page can be built without
      // it. Say so rather than showing an empty pane.
      setView(item, 'source');
      var r = state && state.wrap.querySelector('[data-view="rendered"]');
      if (r) r.disabled = true;
      return;
    }
    item.idPrefix = ID_PREFIX + (++seq) + '-';
    mirror(item);
    try {
      var warnings = window.OkuRenderer.renderMarkdownInto(text, host, {
        idPrefix: item.idPrefix,
        base: item.url || item.path,
        // Its images are relative to it, and the page carries them by
        // its place; without a place there is nothing to look up.
        asset: item.rel ? function (href) { return __okuFileStore.asset(item.rel, href); } : null,
        // This file is not this page. See makeInert in renderer.js.
        inert: true,
        // Nor a page of the tree: its `.md` links are its own.
        viewed: true,
      });
      noteInert(host, warnings);
    } catch (e) {
      setView(item, 'source');
      return;
    }
    // The viewed file's code blocks and tables are new DOM in a page
    // whose enhancement pass has been and gone. initReadingAids is the
    // kit's own re-entry point for exactly that (it already runs again
    // on `oku:rendered`) and every sub-pass guards on what it emitted,
    // so the page's existing chrome is left alone. Notably it does NOT
    // rebuild the TOC or the rail: the viewed file's headings belong to
    // the file, not to the page the reader is on.
    if (typeof initReadingAids === 'function') initReadingAids();
    buildContents(item);
    fitContents(item);
    spyContents(item);
  }

  /* Say where something was removed. An author whose island stopped
     working needs to know it was a rule and not a bug, and a reader
     deserves to know the document they were handed had a piece taken
     out of it. Placed at the top of the rendered pane, and only when
     something actually went — a notice on every file is one nobody
     reads on the file that matters. */
  function noteInert(host, warnings) {
    var removed = 0;
    var scoped = 0;
    (warnings || []).forEach(function (w) {
      if (!w || w.code !== 'inert-document' || !w.payload) return;
      removed += w.payload.removed || 0;
      scoped += w.payload.scoped || 0;
    });
    if (!removed && !scoped) return;
    // Built as nodes rather than one innerHTML string: the sentences go
    // through okuT, and a translator handed markup inside a key is a
    // translator who can break the markup.
    var note = el('div', 'callout warning okt-mdview-inert');
    var p = el('p');
    var say = function (text) {
      if (p.childNodes.length) p.appendChild(document.createTextNode(' '));
      p.appendChild(document.createTextNode(text));
    };
    if (removed) {
      say(
        removed === 1
          ? okuT('One item was left out: a linked document is rendered, not run.')
          : okuT('{0} items were left out: a linked document is rendered, not run.', removed)
      );
    }
    if (scoped) {
      say(
        scoped === 1
          ? okuT('One stylesheet was confined to this document so it cannot restyle the page.')
          : okuT('{0} stylesheets were confined to this document so they cannot restyle the page.', scoped)
      );
    }
    if (removed) {
      say(okuT('Switch to Source to read what they were.'));
    }
    note.appendChild(p);
    host.insertBefore(note, host.firstChild);
  }

  function isOpen() {
    return !!(state && state.wrap.isConnected);
  }

  /* Into the open frame if there is one, on top of what the reader is
     looking at; otherwise a fresh frame. Opening from partway back
     along the trail drops what was ahead of it, as a browser does. */
  function present(item) {
    if (isOpen()) {
      var body = state.wrap.querySelector('.okt-mdview-body');
      var leaving = current();
      if (leaving) leaving.scroll = body.scrollTop;
      state.stack = state.stack.slice(0, state.at + 1);
      state.stack.push(item);
      state.at = state.stack.length - 1;
      render();
      return;
    }
    var wrap = shell();
    state = { wrap: wrap, stack: [item], at: 0 };
    __okuLightbox.open(wrap, {
      panZoom: false,
      title: item.rel || item.path,
      onClose: function () { if (state && state.wrap === wrap) state = null; },
    });
    render();
  }

  /* A link to a .md. `from` is the place, in the project, of the file
     the link was written in — the page's own, or the viewed file's. */
  function open(url, opts) {
    opts = opts || {};
    var href = opts.href || url;
    // The fragment names a heading INSIDE the file, so it is part of the
    // request but not part of the file's identity — strip it for the
    // path, the lookup and the fetch, and honour it once rendered.
    var frag = String(href).split('#')[1] || '';
    var fileUrl = stripHash(url);
    var path = displayPath(stripHash(href), fileUrl);
    var rel = opts.rel || (opts.from != null ? __okuFileStore.relFrom(opts.from, href) : null);
    present({
      kind: 'markdown', name: baseName(path), path: path, rel: rel, href: href,
      url: opts.text != null ? null : fileUrl, text: opts.text, frag: frag, ref: opts.ref || null,
      inFile: !!opts.inFile,
    });
  }

  // A path chip's file: markdown, text or media, by what the build found.
  function openRef(ref) {
    var kind = ref.kind === 'markdown' ? 'markdown'
      : (ref.kind === 'image' || ref.kind === 'video' || ref.kind === 'audio') ? 'media' : 'text';
    // A line in a markdown file is a line of its SOURCE, so that is the
    // view it opens in.
    present({
      kind: kind, name: ref.name || baseName(ref.path), path: ref.path, rel: ref.rel || null,
      text: ref.text, ref: ref, frag: '', line: ref.line || null, lineEnd: ref.lineEnd || ref.line || null,
      view: ref.line && kind === 'markdown' ? 'source' : undefined,
    });
  }

  return { open: open, openRef: openRef, isOpen: isOpen };
})();

/* ---- The page's host ----
   A page shown inside an editor — the IntelliJ plugin's preview — has a
   better place to open a file than the kit's viewer: the editor itself,
   on the right line. The embedder says so by setting

     window.__okuHost = { name: 'IntelliJ IDEA', openFile: function (path, line) { … return true; } }

   and the kit asks it first wherever a reader opens a file: a file chip,
   and a link to a local .md. `path` is the file's full path on this
   machine, `line` the line a `#f/path:120` reference names or null.
   Returning anything but `true` keeps the kit's own behaviour, and so
   does a throw, which is logged: a host that cannot open one file must
   not leave the reader with nothing. Read at click time, so a host may
   arrive after the page has rendered. */
function __okuHostOpen(abs, line, anchor) {
  var host = window.__okuHost;
  if (!abs || !host || typeof host.openFile !== 'function') return false;
  try {
    return host.openFile(abs, line || null, anchor || null) === true;
  } catch (e) {
    console.error('[oku] the host could not open ' + abs, e);
    return false;
  }
}

/* A double-click on the page shows its source line in the host's editor.
   The editor beside a preview scrolls the page to follow it; this is the
   way back. Only where the host can take it (`revealLine`) and the page
   knows its lines (`oku preview` writes them) — anywhere else a
   double-click is the browser's, selecting a word. Never on something
   that answers a double-click of its own (a chart resets its zoom) or on
   a control, where the reader meant the control. */
document.addEventListener('dblclick', function (e) {
  var host = window.__okuHost;
  if (!host || typeof host.revealLine !== 'function') return;
  if (!window.OkuRenderer || typeof OkuRenderer.lineAt !== 'function') return;
  var t = e.target;
  if (!t || !t.closest || !t.closest('main') || t.closest('.okt-lightbox')) return;
  if (t.closest('a, button, input, textarea, select, summary, label, [role="button"], oku-chart')) return;
  var line = OkuRenderer.lineAt(e.clientY);
  if (line == null) return;
  try {
    host.revealLine(Math.max(1, Math.floor(line)));
  } catch (err) {
    console.error('[oku] the host could not reveal line ' + line, err);
  }
});

/* A plain left-click on a link to a local .md opens it in the viewer.
 *
 * Only a plain one. Cmd / Ctrl / Shift / middle-click, a `target`, and
 * `download` all mean "give me the file, not your reading of it" — those
 * keep the browser's behaviour, and so does any link the page has
 * already handled (defaultPrevented).
 *
 * Relative .md links written in PROSE never arrive here: renderLink
 * rewrites `foo.md` to `foo.html` because that file is a page in this
 * tree and the whole page is the better answer. What arrives is what
 * that rewrite deliberately leaves alone — a root-absolute path, a link
 * inside an HTML island, a .md that is not a page in this site. */
document.addEventListener('click', function (e) {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  var a = e.target.closest && e.target.closest('a[href]');
  if (!a || a.hasAttribute('download')) return;
  var target = a.getAttribute('target');
  if (target && target !== '_self') return;
  var href = a.getAttribute('href');
  if (!href || /^(#|mailto:|tel:|javascript:)/i.test(href)) return;
  var url;
  try { url = new URL(a.href, window.location.href); } catch (err) { return; }
  if (!/\.md$/i.test(url.pathname)) return;
  // A .md on someone else's origin is their page to serve, not ours to
  // re-render — and fetching it would fail on CORS anyway.
  if (url.protocol !== 'file:' && url.origin !== window.location.origin) return;
  e.preventDefault();
  // The file the link was written in: a viewed file's own place when the
  // link is inside one, else the page's. That is what a relative href
  // inside a viewed file is relative to.
  var base = a.closest('[data-oku-file-base]');
  var from = base ? base.getAttribute('data-oku-file-base') : (window.__okuPageRel || null);
  // The heading the link names goes with it: `other.md#setup` should land
  // the editor on that heading, not on the top of the file. The host maps
  // the id to a line; the kit knows the ids of the page it is showing only.
  var anchor = null;
  if (url.hash.length > 1) {
    try { anchor = decodeURIComponent(url.hash.slice(1)); } catch (err) { anchor = url.hash.slice(1); }
  }
  // In a file shown over the page, a relative link is that file's: it was
  // drawn as written (renderer.js, `viewed`), and `url` above resolved it
  // against the page. A page of this tree opens as the page, as a link to
  // it in the page's own prose does; anything else opens in the viewer by
  // its place, from the bytes the build carried or the server's copy.
  var rel = base ? __okuFileStore.relFrom(from, href) : null;
  var built = rel ? __okuFileStore.pageUrl(rel) : null;
  if (built) { window.location.href = built + url.hash; return; }
  if (__okuHostOpen(__okuFileStore.absOfLink(from, href), null, anchor)) return;
  if (rel) { __okuMdViewer.open(__okuFileStore.servedUrl(rel) || '', { href: href, rel: rel, inFile: true }); return; }
  __okuMdViewer.open(url.href, { href: href, from: from });
});

/* ============ Chart-config popover ============ *
 * Opens a floating panel anchored to a chart's toolbar button.
 * Initial controls: type switch (compatible types derived from the
 * chart's data shape — no `compatible_with` field needed). Changing
 * the type rebuilds the chart in place by replacing the host with a
 * new <oku-chart> carrying the new attributes + same data scripts.
 *
 * Why a fresh host instead of re-running connectedCallback in place:
 * OkuChart's `_initialized` guard means a single host renders once.
 * The cleaner path is to swap the host so the new instance walks the
 * normal init path. The popover stays open and re-anchors.
 * --------------------------------------------------------------------- */
var __okuChartConfig = (function () {
  var popover = null;
  var currentHost = null;
  var anchorBtn = null;

  /* Derive the list of chart types that consume the host's data
     shape. Lives in code (per the design-review decision) rather
     than on each chart's schema. Returns a list of {type, label}. */
  function getCompatibleTypes(host) {
    var extras = host._extras || {};
    var series = host._series || [];
    // Slice-based shapes — pie / donut share a payload via extras.slices.
    if (extras.slices && extras.slices.length) {
      return [
        { type: 'donut', label: 'donut' },
        { type: 'pie',   label: 'pie' },
      ];
    }
    // Cartesian — series of {x, y} points. Every Cartesian shape
    // (scatter / line / area / bubble / quadrant) consumes the same
    // {x, y, ...} payload, so each is a valid alternative for the
    // others. Quadrant is included because it just adds dividing
    // lines + corner labels on top of the same scatter payload —
    // the user's complaint was that switching scatter → line lost
    // the round-trip to quadrant.
    var hasXY = series.length && (series[0].data || []).some(function (p) {
      return p && p.x != null && p.y != null;
    });
    if (hasXY) {
      var hasSize = (series[0].data || []).some(function (p) { return p && p.size != null; });
      var opts = [
        { type: 'scatter',  label: 'scatter' },
        { type: 'line',     label: 'line' },
        { type: 'area',     label: 'area' },
        { type: 'quadrant', label: 'quadrant' },
      ];
      if (hasSize) opts.unshift({ type: 'bubble', label: 'bubble' });
      return opts;
    }
    // Distribution-leaning shapes: extras.histogram and extras['box-plot']
    // each consume a different sub-payload but represent the same kind of
    // "one column of values" question. We don't auto-convert payloads
    // across them in v1 — list only the current type as compatible.
    if (extras.histogram)   return [{ type: 'histogram',   label: 'histogram' }];
    if (extras['box-plot']) return [{ type: 'box-plot',    label: 'box-plot' }];
    if (extras.ridgeline)   return [{ type: 'ridgeline',   label: 'ridgeline' }];
    if (extras.sparkline)   return [{ type: 'sparkline',   label: 'sparkline' }];
    if (extras.gauge)       return [{ type: 'gauge',       label: 'gauge' }];
    if (extras.bullet)      return [{ type: 'bullet',      label: 'bullet' }];
    if (extras.radar)       return [{ type: 'radar',       label: 'radar' }];
    if (extras.heatmap)     return [{ type: 'heatmap',     label: 'heatmap' }];
    if (extras['calendar-heatmap']) return [{ type: 'calendar-heatmap', label: 'calendar-heatmap' }];
    if (extras.treemap)     return [{ type: 'treemap',     label: 'treemap' }];
    if (extras.waffle)      return [{ type: 'waffle',      label: 'waffle' }];
    if (extras.funnel)      return [{ type: 'funnel',      label: 'funnel' }];
    if (extras.sankey)      return [{ type: 'sankey',      label: 'sankey' }];
    if (extras.network)     return [{ type: 'network',     label: 'network' }];
    if (extras.chord)       return [{ type: 'chord',       label: 'chord' }];
    if (extras['scatter-matrix']) return [{ type: 'scatter-matrix', label: 'scatter-matrix' }];
    if (extras['parallel-coordinates']) return [{ type: 'parallel-coordinates', label: 'parallel-coordinates' }];
    if (extras.geo)         return [{ type: 'geo',         label: 'geo' }];
    if (extras.slope)       return [{ type: 'slope',       label: 'slope' }];
    // Fallback: just the current type.
    return [{ type: host._type, label: host._type }];
  }

  function build() {
    if (popover) return popover;
    popover = document.createElement('div');
    popover.className = 'okc-config-popover';
    popover.setAttribute('role', 'dialog');
    popover.setAttribute('aria-modal', 'false');
    popover.setAttribute('aria-label', okuT('Chart configuration'));
    popover.hidden = true;
    document.body.appendChild(popover);
    document.addEventListener('keydown', function (e) {
      if (popover.hidden) return;
      if (e.key === 'Escape') { e.preventDefault(); close(); }
    });
    document.addEventListener('click', function (e) {
      if (popover.hidden) return;
      if (popover.contains(e.target)) return;
      if (anchorBtn && anchorBtn.contains(e.target)) return;
      close();
    }, true);
    window.addEventListener('resize', function () { if (!popover.hidden) position(); });
    window.addEventListener('scroll', function () { if (!popover.hidden) position(); }, true);
    return popover;
  }

  function position() {
    if (!anchorBtn || !popover) return;
    var r = anchorBtn.getBoundingClientRect();
    var pad = 8;
    var pr = popover.getBoundingClientRect();
    // Anchor below the button by default; flip to above if it would
    // overflow the viewport bottom.
    var top  = r.bottom + 6;
    var left = r.right - pr.width;
    if (top + pr.height > window.innerHeight - pad) top = r.top - pr.height - 6;
    if (left < pad) left = pad;
    if (left + pr.width > window.innerWidth - pad) left = window.innerWidth - pr.width - pad;
    if (top < pad) top = pad;
    popover.style.left = left + 'px';
    popover.style.top  = top  + 'px';
  }

  /* Populate the popover with the current chart's config — title,
     type dropdown, mode/marks if applicable. Bind handlers that
     mutate the chart on change. */
  function render(host) {
    if (!popover) return;
    var compat = getCompatibleTypes(host);
    var rows = [];
    rows.push(
      '<div class="okc-cfg-head">' +
        '<span class="okc-cfg-title">' + escapeXml(okuT('Configure chart')) + '</span>' +
        '<button type="button" class="okc-cfg-close" aria-label="' + escapeXml(okuT('Close')) + '">' + ICON_CROSS + '</button>' +
      '</div>'
    );
    if (compat.length > 1) {
      rows.push('<label class="okc-cfg-row">' +
        '<span class="okc-cfg-label">' + escapeXml(okuT('Type')) + '</span>' +
        '<select class="okc-cfg-select" data-cfg="type">' +
          compat.map(function (c) {
            var sel = c.type === host._type ? ' selected' : '';
            return '<option value="' + c.type + '"' + sel + '>' + c.label + '</option>';
          }).join('') +
        '</select>' +
      '</label>');
    } else {
      rows.push('<div class="okc-cfg-row okc-cfg-hint">' +
        escapeXml(okuT('Type {0} has no shape-compatible alternatives yet.'))
          .split('{0}').join('<code>' + escapeXml(host._type) + '</code>') +
      '</div>');
    }
    // Cartesian — marks combo. Bubble + quadrant share the same
    // Cartesian payload so marks also applies to them.
    if (host._type === 'scatter' || host._type === 'line' || host._type === 'area' || host._type === 'plot' || host._type === 'bubble' || host._type === 'quadrant') {
      var marks = host._marks || (host._type === 'scatter' ? ['dots'] : host._type === 'line' ? ['line'] : host._type === 'area' ? ['line', 'area'] : ['dots']);
      rows.push('<div class="okc-cfg-row">' +
        '<span class="okc-cfg-label">' + escapeXml(okuT('Marks')) + '</span>' +
        '<div class="okc-cfg-chips" data-cfg="marks">' +
          [['dots', menuWord('Dots')], ['line', menuWord('Line')], ['area', menuWord('Area')]].map(function (pair) {
            var m = pair[0], on = marks.indexOf(m) !== -1;
            return '<button type="button" class="okc-cfg-chip' + (on ? ' on' : '') + '" data-mark="' + m + '">' + escapeXml(pair[1]) + '</button>';
          }).join('') +
        '</div>' +
      '</div>');
    }
    // Bar — mode (single / stacked / grouped) + orientation switch.
    // The renderer already wires the same data attributes for all
    // three modes; the popover just surfaces them.
    if (host._type === 'bar' || host._type === 'stacked-bar' || host._type === 'grouped-bar') {
      var barMode = host._type === 'stacked-bar' ? 'stacked' : host._type === 'grouped-bar' ? 'grouped' : 'single';
      rows.push('<div class="okc-cfg-row">' +
        '<span class="okc-cfg-label">' + escapeXml(okuT('Mode')) + '</span>' +
        '<div class="okc-cfg-chips" data-cfg="bar-mode">' +
          [['single', 'bar', menuWord('Single')], ['stacked', 'stacked-bar', menuWord('Stacked')], ['grouped', 'grouped-bar', menuWord('Grouped')]].map(function (pair) {
            var on = pair[0] === barMode;
            return '<button type="button" class="okc-cfg-chip' + (on ? ' on' : '') + '" data-bar-mode="' + pair[1] + '">' + escapeXml(pair[2]) + '</button>';
          }).join('') +
        '</div>' +
      '</div>');
      var barOrient = host.getAttribute('orientation') || 'horizontal';
      rows.push('<div class="okc-cfg-row">' +
        '<span class="okc-cfg-label">' + escapeXml(okuT('Orientation')) + '</span>' +
        '<div class="okc-cfg-chips" data-cfg="bar-orient">' +
          [['horizontal', menuWord('Horizontal')], ['vertical', menuWord('Vertical')]].map(function (pair) {
            var o = pair[0], on = o === barOrient;
            return '<button type="button" class="okc-cfg-chip' + (on ? ' on' : '') + '" data-orient="' + o + '">' + escapeXml(pair[1]) + '</button>';
          }).join('') +
        '</div>' +
      '</div>');
    }
    // Arc — mode + arc start/end.
    if (host._type === 'donut' || host._type === 'pie') {
      var mode = host._type === 'pie' ? 'pie' : 'donut';
      rows.push('<div class="okc-cfg-row">' +
        '<span class="okc-cfg-label">' + escapeXml(okuT('Mode')) + '</span>' +
        '<div class="okc-cfg-chips" data-cfg="arc-mode">' +
          [['pie', menuWord('Pie')], ['donut', menuWord('Donut')]].map(function (pair) {
            var m = pair[0], on = m === mode;
            return '<button type="button" class="okc-cfg-chip' + (on ? ' on' : '') + '" data-mode="' + m + '">' + escapeXml(pair[1]) + '</button>';
          }).join('') +
        '</div>' +
      '</div>');
      rows.push('<div class="okc-cfg-row">' +
        '<span class="okc-cfg-label">' + escapeXml(menuWord('Arc start (deg)')) + '</span>' +
        '<input type="number" class="okc-cfg-num" data-cfg="arc-start" min="-360" max="720" step="15" value="' + (host._arcStart !== null && host._arcStart !== undefined ? host._arcStart : 0) + '">' +
      '</div>');
      rows.push('<div class="okc-cfg-row">' +
        '<span class="okc-cfg-label">' + escapeXml(menuWord('Arc end (deg)')) + '</span>' +
        '<input type="number" class="okc-cfg-num" data-cfg="arc-end" min="-360" max="720" step="15" value="' + (host._arcEnd !== null && host._arcEnd !== undefined ? host._arcEnd : 360) + '">' +
      '</div>');
      rows.push('<div class="okc-cfg-row">' +
        '<span class="okc-cfg-label">' + escapeXml(okuT('Inner radius')) + '</span>' +
        '<input type="number" class="okc-cfg-num" data-cfg="inner-radius" min="0" max="0.95" step="0.05" value="' + (host._innerRadius !== null && host._innerRadius !== undefined ? host._innerRadius : (host._type === 'pie' ? 0 : 0.55)) + '">' +
      '</div>');
    }
    popover.innerHTML = rows.join('');
    wire(host);
  }

  function wire(host) {
    var closeBtn = popover.querySelector('.okc-cfg-close');
    if (closeBtn) closeBtn.addEventListener('click', close);
    var sel = popover.querySelector('select[data-cfg="type"]');
    if (sel) sel.addEventListener('change', function () { applyChange(host, { type: sel.value }); });
    popover.querySelectorAll('.okc-cfg-chip[data-mark]').forEach(function (chip) {
      chip.addEventListener('click', function () {
        var marks = Array.from(popover.querySelectorAll('.okc-cfg-chip[data-mark].on')).map(function (c) { return c.getAttribute('data-mark'); });
        var m = chip.getAttribute('data-mark');
        var idx = marks.indexOf(m);
        if (idx === -1) marks.push(m); else marks.splice(idx, 1);
        if (!marks.length) marks.push(m); // never empty
        applyChange(host, { marks: marks });
      });
    });
    popover.querySelectorAll('.okc-cfg-chip[data-mode]').forEach(function (chip) {
      chip.addEventListener('click', function () {
        applyChange(host, { type: chip.getAttribute('data-mode') });
      });
    });
    // Bar mode chip — type swap among bar / stacked-bar / grouped-bar.
    popover.querySelectorAll('.okc-cfg-chip[data-bar-mode]').forEach(function (chip) {
      chip.addEventListener('click', function () {
        applyChange(host, { type: chip.getAttribute('data-bar-mode') });
      });
    });
    // Bar orientation chip — horizontal ↔ vertical (column).
    popover.querySelectorAll('.okc-cfg-chip[data-orient]').forEach(function (chip) {
      chip.addEventListener('click', function () {
        applyChange(host, { orientation: chip.getAttribute('data-orient') });
      });
    });
    var arcEnd = popover.querySelector('input[data-cfg="arc-end"]');
    if (arcEnd) arcEnd.addEventListener('input', function () {
      applyChange(host, { arcEnd: arcEnd.value });
    });
    var arcStart = popover.querySelector('input[data-cfg="arc-start"]');
    if (arcStart) arcStart.addEventListener('input', function () {
      applyChange(host, { arcStart: arcStart.value });
    });
    var innerRadius = popover.querySelector('input[data-cfg="inner-radius"]');
    if (innerRadius) innerRadius.addEventListener('input', function () {
      applyChange(host, { innerRadius: innerRadius.value });
    });
  }

  /* Apply a partial config delta by building a new oku-chart host
     with merged attributes + the same data <script> children, then
     swap it in place. The popover re-renders against the new host.

     Type vs marks coupling: a marks change implies a type switch
     because OkuChart's dispatcher maps `type=plot` + marks to one
     of scatter / line / area based on mark precedence (area > line
     > dots). So a marks delta is normalised to `type=plot` + the
     new marks attr. Conversely, a pure type change must DROP any
     prior `marks` attr — otherwise switching from line back to
     quadrant would carry the old marks="line" and OkuChart would
     re-resolve to type=line. */
  function applyChange(oldHost, delta) {
    var newHost = document.createElement('oku-chart');
    // Copy purely-presentation attrs that don't interact with
    // type / marks resolution.
    var copyAttrs = ['title', 'x-label', 'y-label', 'x-scale', 'y-scale', 'inner-radius', 'arc-start'];
    copyAttrs.forEach(function (a) {
      var v = oldHost.getAttribute(a);
      if (v !== null) newHost.setAttribute(a, v);
    });
    if (delta.marks) {
      // Marks change → canonical plot form, fresh marks list.
      newHost.setAttribute('type', 'plot');
      newHost.setAttribute('marks', delta.marks.join(','));
    } else if (delta.type !== undefined) {
      // Pure type change → fresh type, NO inherited marks.
      newHost.setAttribute('type', delta.type);
    } else {
      // Neither type nor marks in delta → preserve both as-is.
      newHost.setAttribute('type', oldHost.getAttribute('type'));
      var oldMarks = oldHost.getAttribute('marks');
      if (oldMarks) newHost.setAttribute('marks', oldMarks);
    }
    // Mode (arc / bar grouping) — carry through unless replaced.
    var oldMode = oldHost.getAttribute('mode');
    if (oldMode) newHost.setAttribute('mode', oldMode);
    // Arc-end can be overridden via delta or preserved.
    if (delta.arcEnd !== undefined) {
      newHost.setAttribute('arc-end', String(delta.arcEnd));
    } else {
      var oldArcEnd = oldHost.getAttribute('arc-end');
      if (oldArcEnd) newHost.setAttribute('arc-end', oldArcEnd);
    }
    // Arc-start mirrors arc-end's preserve-or-override pattern.
    if (delta.arcStart !== undefined) {
      newHost.setAttribute('arc-start', String(delta.arcStart));
    } else {
      var oldArcStart = oldHost.getAttribute('arc-start');
      if (oldArcStart) newHost.setAttribute('arc-start', oldArcStart);
    }
    // Inner-radius likewise.
    if (delta.innerRadius !== undefined) {
      newHost.setAttribute('inner-radius', String(delta.innerRadius));
    } else {
      var oldInner = oldHost.getAttribute('inner-radius');
      if (oldInner) newHost.setAttribute('inner-radius', oldInner);
    }
    // Orientation — bar mode + distribution-shape charts both
    // read this attribute. Preserve unless replaced.
    if (delta.orientation !== undefined) {
      newHost.setAttribute('orientation', String(delta.orientation));
    } else {
      var oldOrient = oldHost.getAttribute('orientation');
      if (oldOrient) newHost.setAttribute('orientation', oldOrient);
    }
    // Carry over data + extras scripts.
    Array.from(oldHost.querySelectorAll('script[type="application/json"]')).forEach(function (s) {
      newHost.appendChild(s.cloneNode(true));
    });
    oldHost.parentNode.replaceChild(newHost, oldHost);
    currentHost = newHost;
    // Re-anchor the popover to the new toolbar's gear button after init.
    requestAnimationFrame(function () {
      var bar = newHost.querySelector(':scope > .okt-bar');
      var gear = bar && bar.querySelector('button[title="Configure chart"]');
      if (gear) anchorBtn = gear;
      render(newHost);
      position();
    });
  }

  function open(host, btn) {
    build();
    currentHost = host;
    anchorBtn = btn;
    popover.hidden = false;
    render(host);
    requestAnimationFrame(position);
  }

  function close() {
    if (!popover) return;
    popover.hidden = true;
    currentHost = null;
    anchorBtn = null;
  }

  return { open: open, close: close, getCompatibleTypes: getCompatibleTypes };
})();

/* ============ Table-config popover ============ *
 * Same pattern as the chart-config popover: gear button on a
 * table's toolbar opens a floating panel anchored to the gear.
 * The panel hosts the configuration knobs that don't need to be
 * always-visible — view mode, group-by, sort, per-column filters.
 *
 * Implementation note: instead of cloning the controls (which
 * would lose event listeners), the popover MOVES the live
 * elements from the stashed area in ctrl into itself. A marker
 * tracks where they belong; close restores them.
 * --------------------------------------------------------------------- */
var __okuTableConfig = (function () {
  var popover = null;
  var currentWrap = null;
  var anchorBtn = null;
  // [{ node, markerComment }] — what we moved out of ctrl.
  var movedNodes = [];

  function build() {
    if (popover) return popover;
    popover = document.createElement('div');
    popover.className = 'okt-config-popover';
    popover.setAttribute('role', 'dialog');
    popover.setAttribute('aria-modal', 'false');
    popover.setAttribute('aria-label', 'Table configuration');
    popover.hidden = true;
    document.body.appendChild(popover);
    document.addEventListener('keydown', function (e) {
      if (popover.hidden) return;
      if (e.key === 'Escape') { e.preventDefault(); close(); }
    });
    document.addEventListener('click', function (e) {
      if (popover.hidden) return;
      if (popover.contains(e.target)) return;
      if (anchorBtn && anchorBtn.contains(e.target)) return;
      close();
    }, true);
    window.addEventListener('resize', function () { if (!popover.hidden) position(); });
    window.addEventListener('scroll', function () { if (!popover.hidden) position(); }, true);
    return popover;
  }

  function position() {
    if (!anchorBtn || !popover) return;
    var r = anchorBtn.getBoundingClientRect();
    var pad = 8;
    var pr = popover.getBoundingClientRect();
    var top  = r.bottom + 6;
    var left = r.right - pr.width;
    if (top + pr.height > window.innerHeight - pad) top = r.top - pr.height - 6;
    if (left < pad) left = pad;
    if (left + pr.width > window.innerWidth - pad) left = window.innerWidth - pr.width - pad;
    if (top < pad) top = pad;
    popover.style.left = left + 'px';
    popover.style.top  = top  + 'px';
  }

  /* Move a stashed inline control into a labelled popover row. */
  function moveInto(stashed, popoverRoot, label) {
    if (!stashed) return null;
    var marker = document.createComment('table-config-slot');
    stashed.parentNode.insertBefore(marker, stashed);
    var row = document.createElement('label');
    row.className = 'okt-cfg-row';
    if (label) {
      var lbl = document.createElement('span');
      lbl.className = 'okt-cfg-label';
      lbl.textContent = label;
      row.appendChild(lbl);
    }
    var holder = document.createElement('span');
    holder.className = 'okt-cfg-field';
    // Unhide the stashed element + drop its data-hidden flag now
    // that it's inside the popover.
    stashed.removeAttribute('hidden');
    holder.appendChild(stashed);
    row.appendChild(holder);
    popoverRoot.appendChild(row);
    movedNodes.push({ node: stashed, marker: marker });
    return row;
  }

  function open(wrap, btn) {
    build();
    currentWrap = wrap;
    anchorBtn = btn;
    popover.hidden = false;
    // Every word below is translated HERE, at build time. The panel is
    // built on open, which is after the page's one-shot localize pass,
    // so a word left for that pass is English on a Turkish page — and
    // measured, the whole panel was: title, row labels, the filter
    // subtitle and its placeholder, although three of them had entries
    // in the table. The coverage test was green throughout, because it
    // holds the TABLE. Localizing the panel as a subtree instead would
    // be wrong: its filter rows are labelled with the author's column
    // names, and a column called `View` would come back as `Görünüm`.
    // Words new to this panel, or used nowhere else, go through
    // `menuWord` for the reason the presentation menu's do: `Group by`
    // and `Cells` are words an author writes — a SQL clause in a table
    // cell among them — and a bare key is matched against author
    // content. `Configure table`, `Close` and `View` keep the bare keys
    // they already had, because the gear, four other close buttons and
    // the markdown viewer's own view group still use them; moving those
    // is its own change, and a word may not be both.
    popover.innerHTML =
      '<div class="okc-cfg-head">' +
        '<span class="okc-cfg-title">' + escapeXml(okuT('Configure table')) + '</span>' +
        '<button type="button" class="okc-cfg-close" aria-label="' + escapeXml(okuT('Close')) + '">' + ICON_CROSS + '</button>' +
      '</div>';
    var closeBtn = popover.querySelector('.okc-cfg-close');
    closeBtn.addEventListener('click', close);
    // Pull the stashed controls out and into popover rows. View
    // toggle first (most common change), then group-by.
    var stash = wrap.querySelector('.okt-config-stashed');
    if (stash) {
      var viewGroup = stash.querySelector('.okt-view-group');
      var groupby   = stash.querySelector('.okt-groupby');
      // The empty .okt-ctrl-sep used inline between view and groupby
      // can stay in ctrl — only move the meaningful controls.
      moveInto(viewGroup, popover, okuT('View'));
      moveInto(groupby,   popover, menuWord('Group by'));
      moveInto(stash.querySelector('.okt-cells-group'), popover, menuWord('Cells'));
      // Words set at wiring time may predate the string table on a
      // served page, so they are set again here — after ALL the rows
      // are in, because the relabel reads the popover and a row not yet
      // moved is a row it cannot see. Keys, never text: the group-by
      // options also list the author's column names, and those are not
      // looked up.
      var W = okuTableWords();
      popover.querySelectorAll('[data-view], [data-cells]').forEach(function (b) {
        var w = W[b.getAttribute('data-view') || b.getAttribute('data-cells')];
        if (!w) return;
        b.setAttribute('title', w);
        b.setAttribute('aria-label', w);
      });
      [['.okt-view-group', W.view], ['.okt-cells-group', W.cells]].forEach(function (g) {
        var el = popover.querySelector(g[0]);
        if (el) el.setAttribute('aria-label', g[1]);
      });
      popover.querySelectorAll('select option[value="none"], select option[value="author"]').forEach(function (o) {
        o.textContent = W[o.value];
      });
    }
    // Per-column filters. Lives in code under wrap.__oktState so the
    // popover can write into the wrap's filter map + trigger a
    // re-render without coupling to its closures.
    var state = wrap.__oktState;
    if (state && state.headers && state.headers.length) {
      var section = document.createElement('div');
      section.className = 'okt-cfg-section';
      section.innerHTML = '<div class="okt-cfg-subtitle">' + escapeXml(menuWord('Filter columns')) + '</div>';
      state.headers.forEach(function (label, idx) {
        var row = document.createElement('label');
        row.className = 'okt-cfg-row';
        var lbl = document.createElement('span');
        lbl.className = 'okt-cfg-label';
        // The column's own name is the AUTHOR's and is never looked up;
        // only the fallback for an unnamed column is a kit word.
        lbl.textContent = label || menuWord('Column {0}').split('{0}').join(String(idx + 1));
        var input = document.createElement('input');
        input.type = 'search';
        input.className = 'okt-cfg-colfilter';
        input.placeholder = menuWord('contains…');
        input.value = state.columnFilters[idx] || '';
        input.addEventListener('input', function () {
          state.columnFilters[idx] = input.value;
          state.render();
        });
        var holder = document.createElement('span');
        holder.className = 'okt-cfg-field';
        holder.appendChild(input);
        row.appendChild(lbl);
        row.appendChild(holder);
        section.appendChild(row);
      });
      popover.appendChild(section);
    }
    requestAnimationFrame(position);
  }

  function close() {
    if (!popover || popover.hidden) return;
    // Put the moved nodes back where they came from.
    for (var i = movedNodes.length - 1; i >= 0; i--) {
      var m = movedNodes[i];
      if (m.marker && m.marker.parentNode) {
        m.node.setAttribute('hidden', '');
        m.marker.parentNode.insertBefore(m.node, m.marker);
        m.marker.parentNode.removeChild(m.marker);
      }
    }
    movedNodes = [];
    popover.hidden = true;
    currentWrap = null;
    anchorBtn = null;
  }

  function toggle(wrap, btn) {
    if (popover && !popover.hidden && currentWrap === wrap) {
      close();
    } else {
      if (popover && !popover.hidden) close();
      open(wrap, btn);
    }
  }

  return { open: open, close: close, toggle: toggle };
})();

/* ============ Theme: three stops, one of which is the OS ============ *
 * System, Light, Dark. `data-theme-mode` is the stop the reader chose
 * and `data-theme` is what the page is painted in; for System the
 * second follows the first through `systemTheme()`, and for the other
 * two they are the same word.
 *
 * This replaces a two-stop control where following the OS was a policy
 * rather than a stop, re-entered by picking whichever theme the OS was
 * already showing, and where an explicit choice EXPIRED at the next OS
 * flip. Both of those existed to fit the rule into one corner button
 * that could show one of two icons; the panel has room to draw three,
 * so neither is needed, and both cost the reader something real. The
 * expiry meant "always dark" could not be pinned past an OS flip — a
 * reader whose OS runs on a schedule re-picked it once a day. The
 * hand-back gesture meant the way to auto was to know that clicking a
 * theme you were already in did something other than nothing.
 *
 * So a choice now holds until the reader changes it, and `theme-pref`
 * stores the bare mode. The `<theme>@<os-at-choice>` form an older kit
 * wrote is read for its first field and rewritten, because under this
 * rule that reader's pin is simply still their pin.
 */
function systemTheme() {
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}
function getThemeMode() {
  return document.documentElement.getAttribute('data-theme-mode') || 'system';
}
function applyTheme(mode, persist) {
  var actual = mode === 'system' ? systemTheme() : mode;
  // Suppress every transition during the swap so the whole page
  // flips themes in one paint instead of cascading element-by-
  // element (each independent transition: color / background /
  // border the kit declares would otherwise animate independently
  // and produce a visible "part-by-part" wipe).
  var doc = document.documentElement;
  doc.classList.add('okt-theme-swapping');
  doc.setAttribute('data-theme', actual);
  doc.setAttribute('data-theme-mode', mode);
  // Force reflow so the class actually takes effect before the
  // theme repaint runs.
  void doc.offsetHeight;
  // Re-enable transitions after two frames — one for the paint,
  // one to be safe before subsequent transitions are honoured again.
  requestAnimationFrame(function () {
    requestAnimationFrame(function () {
      doc.classList.remove('okt-theme-swapping');
    });
  });
  if (persist) {
    try {
      // System is the absence of a choice, so it is stored as the
      // absence of a key — which is also what a reader who has never
      // touched the control has, so the two states cannot diverge.
      if (mode === 'system') localStorage.removeItem('theme-pref');
      else localStorage.setItem('theme-pref', mode);
    } catch (e) {}
  }
}
function announceTheme() {
  // Subscribers re-render against the new tokens (<oku-diagram> reruns
  // Mermaid). Every path that changes the theme goes through here,
  // including the OS flip — a diagram left on the previous theme's
  // palette is the same bug whether the reader or the clock caused it.
  window.dispatchEvent(new CustomEvent('oku:theme-changed', {
    detail: {
      mode: getThemeMode(),
      theme: document.documentElement.getAttribute('data-theme')
    }
  }));
}
/* The OS moved. A page on System follows it; a page the reader pinned
   does not, which is the whole difference between the three stops and
   the two they replaced. */
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () {
  if (getThemeMode() !== 'system') return;
  applyTheme('system', true);
  announceTheme();
});

/* ============ Contents drawer — three states ============ *
 * The sidebar (page-nav, with page-toc adopted into it) has one button
 * and three states, because "show me the contents" is two different
 * requests that used to share one answer.
 *
 *   peek    hover the Contents button. The panel slides in over the
 *           page, you find the section you wanted, you click it and it
 *           is gone. Nothing about the page moves. This is the old
 *           behaviour, reached without a click.
 *   pinned  CLICK the Contents button. The panel stays while you read,
 *           the content column insets to make room for it, and the
 *           scroll-spy highlight tracks your position down the page.
 *           Clicking a heading navigates and the panel STAYS.
 *   modal   the narrow-viewport case (< 900px), where there is no room
 *           to inset anything. Click opens it over the page with a
 *           scrim, exactly as before; there is no pinned state to
 *           reach, because a pinned panel on a phone IS the page.
 *
 * `drawer-open` is set for all three, so every existing rule keyed off
 * it keeps working; the other three classes select the differences.
 *
 * On the inset. CLAUDE.md removes the permanent sidebar column, and the
 * reason it gives is that a line down the page reflowed the text every
 * time it was used. That reason is about a control the reader never
 * asked for — an edge handle that both resized and collapsed, always
 * present, moving the measure as a side effect. This is the opposite
 * shape: nothing moves unless the reader asks for a panel that has to
 * live somewhere, it moves once when they ask, and it moves back when
 * they unpin. Peek — the state you land in without deciding anything —
 * still moves nothing at all.
 * ---------------------------------------------------------------- */
var DRAWER_PIN_KEY = 'oku-drawer-pinned';
// Below this the inset has nowhere to come from: at 900px the panel is
// 320px and what is left is already narrower than the narrow measure.
var DRAWER_PIN_MIN_PX = 900;
// The pointer has to clear the panel's right edge by this much before a
// peek closes. Without slack, a pointer resting on the boundary flickers
// the panel in and out at pointermove frequency.
var DRAWER_PEEK_SLACK_PX = 24;

var __okuDrawerState = 'closed';

function canPinDrawer() {
  return window.matchMedia('(min-width: ' + DRAWER_PIN_MIN_PX + 'px)').matches;
}

// `remember` is false only when the WINDOW forced the change, never the
// reader: a laptop docked to a narrow screen must not erase a preference
// the reader set, or widening the window again comes back empty.
function setDrawerState(state, remember) {
  if (state === __okuDrawerState) return;
  var wasModal = __okuDrawerState === 'modal';
  __okuDrawerState = state;
  if (wasModal && state !== 'modal') __okuDrawerModal.leave();
  var body = document.body;
  body.classList.toggle('drawer-open', state !== 'closed');
  body.classList.toggle('drawer-peek', state === 'peek');
  body.classList.toggle('drawer-pinned', state === 'pinned');
  body.classList.toggle('drawer-modal', state === 'modal');
  document.querySelectorAll('.ctrl-btn.drawer-toggle, .okt-rail-open').forEach(function (btn) {
    btn.setAttribute('aria-expanded', state === 'closed' ? 'false' : 'true');
  });
  if (remember !== false) {
    try { localStorage.setItem(DRAWER_PIN_KEY, state === 'pinned' ? '1' : '0'); } catch (e) { /* private mode */ }
  }
  if (state === 'modal' && !wasModal) __okuDrawerModal.enter();
  // Pinning insets the reading column and the rail with it, so every
  // mark's x changes. Nothing fires a window resize for a class change.
  if (window.__okuRebuildRail) window.__okuRebuildRail();
}

/* The modal drawer is a dialog, so it behaves as one. The scrim alone
   covered the page for the eye only: Tab walked into the links behind
   it and a screen reader read the page under the panel. Now the page
   behind is `inert` (which also keeps Tab inside), the panel says it is
   a modal dialog, focus moves into it, and closing hands focus back to
   what opened it. "Behind" is what the scrim covers, so what is drawn
   above it stays live: the Contents button, which stands over the
   panel's top row and is how a phone reader closes it, the corner
   cluster, and any overlay already open. */
var DRAWER_SCRIM_Z = 90;   // body.drawer-modal::before in chrome.css
var __okuDrawerModal = (function () {
  var made = [];
  var opener = null;
  function keeps() {
    var out = [];
    var nav = document.querySelector('page-nav');
    if (nav) out.push(nav);
    document.querySelectorAll('.ctrl-btn.drawer-toggle').forEach(function (b) { out.push(b); });
    return out;
  }
  function aboveScrim(el) {
    var cs = getComputedStyle(el);
    if (cs.position === 'static') return false;
    var z = parseInt(cs.zIndex, 10);
    return z > DRAWER_SCRIM_Z;
  }
  function enter() {
    var nav = document.querySelector('page-nav');
    if (!nav) return;
    opener = document.activeElement;
    var path = new Set();
    keeps().forEach(function (k) {
      for (var n = k; n && n !== document.body && n !== document.documentElement; n = n.parentElement) path.add(n);
    });
    path.forEach(function (n) {
      var p = n.parentElement;
      if (!p) return;
      Array.prototype.forEach.call(p.children, function (c) {
        if (path.has(c) || c.inert || c.tagName === 'SCRIPT' || c.tagName === 'STYLE') return;
        if (aboveScrim(c)) return;
        c.inert = true;
        made.push(c);
      });
    });
    nav.setAttribute('role', 'dialog');
    nav.setAttribute('aria-modal', 'true');   // named by PageNav's own aria-label
    if (!nav.hasAttribute('tabindex')) {
      nav.setAttribute('tabindex', '-1');
      nav.dataset.okuModalTabindex = '1';
    }
    // The panel, not its filter: focusing an input on a phone raises the
    // keyboard over the list the reader opened the panel to see.
    try { nav.focus({ preventScroll: true }); } catch (e) { nav.focus(); }
  }
  function leave() {
    made.forEach(function (c) { c.inert = false; });
    made = [];
    var nav = document.querySelector('page-nav');
    if (nav) {
      nav.removeAttribute('role');
      nav.removeAttribute('aria-modal');
      if (nav.dataset.okuModalTabindex) { nav.removeAttribute('tabindex'); delete nav.dataset.okuModalTabindex; }
    }
    var active = document.activeElement;
    var lost = !active || active === document.body || (nav && nav.contains(active));
    if (lost && opener && opener.isConnected && typeof opener.focus === 'function') {
      try { opener.focus({ preventScroll: true }); } catch (e) { opener.focus(); }
    }
    opener = null;
  }
  return { enter: enter, leave: leave };
})();

// Compatibility with the call sites that only ever wanted "put it away
// after navigating". A pinned panel is not put away — that is the whole
// point of pinning it.
function setDrawer(open) {
  if (open) { setDrawerState(canPinDrawer() ? 'pinned' : 'modal'); return; }
  if (__okuDrawerState !== 'pinned') setDrawerState('closed');
}

function toggleTOC() {
  if (__okuDrawerState === 'pinned') { setDrawerState('closed'); return; }
  // From closed OR from peek, a click means "keep it". Reaching pinned
  // from a peek without having to move the pointer away first is the
  // path a reader actually takes: hover, see it is useful, click.
  setDrawerState(canPinDrawer() ? 'pinned' : 'modal');
}

function syncDrawerButton() {
  document.querySelectorAll('.ctrl-btn.drawer-toggle, .okt-rail-open').forEach(function (btn) {
    btn.setAttribute('aria-expanded', __okuDrawerState === 'closed' ? 'false' : 'true');
  });
}

/* Peek. Hover the button; the panel arrives without a click and leaves
   without one. Mouse and pen only — a touch pointer has no hover, and
   opening on tap would fight the click that follows it. */
function initDrawerPeek() {
  var btn = document.querySelector('.ctrl-btn.drawer-toggle');
  if (!btn || btn._okuPeekBound) return;
  btn._okuPeekBound = true;
  btn.addEventListener('pointerenter', function (e) {
    if (e.pointerType === 'touch') return;
    if (__okuDrawerState === 'closed') setDrawerState('peek');
  });
}

// A peek ends when the pointer commits to the page again — measured
// HORIZONTALLY, against the panel's own right edge. Vertical movement is
// how you read a list of sections, so it must not dismiss anything;
// crossing back out to the right is unambiguous.
document.addEventListener('pointermove', function (e) {
  if (__okuDrawerState !== 'peek') return;
  var nav = document.querySelector('page-nav');
  if (!nav) return;
  // Typing in the filter is reading the panel, wherever the pointer
  // wandered while the hands were on the keyboard. Escape, a click
  // outside or a link still end the peek.
  var typing = document.activeElement;
  if (typing && typing.classList && typing.classList.contains('page-nav-filter-input') && nav.contains(typing)) return;
  // `offsetWidth`, not the live rect's right edge. The panel slides in
  // over 250ms and the pointermove that OPENED the peek arrives while it
  // is still parked at left: -100% — measured live, its right edge is
  // off-screen to the left, every pointer position is "outside it", and
  // the peek closes on the same event that opened it. The width is the
  // one measurement the animation does not touch, and the panel is
  // anchored at x=0 whenever it is open, so width IS the right edge.
  if (e.clientX > nav.offsetWidth + DRAWER_PEEK_SLACK_PX) setDrawerState('closed');
}, { passive: true });

document.addEventListener('click', function (e) {
  if (__okuDrawerState === 'closed' || __okuDrawerState === 'pinned') return;
  var nav = document.querySelector('page-nav');
  var button = document.querySelector('.ctrl-btn.drawer-toggle');
  if (button && button.contains(e.target)) return;   // toggleTOC owns it
  if (e.target.closest && e.target.closest('.okt-rail-open')) return;   // so does the capsule
  // Inside the panel: a link is the reader saying "take me there", which
  // ends a peek. Clicking the panel's own chrome (a folder chevron) is
  // not, so the panel stays.
  if (nav && nav.contains(e.target)) {
    if (e.target.closest && e.target.closest('a[href]')) setDrawerState('closed');
    return;
  }
  setDrawerState('closed');
});

document.addEventListener('keydown', function (e) {
  // Escape dismisses the two transient states. A pinned panel is not a
  // dialog — no scrim, no focus trap, the page behind it is live — so
  // there is nothing for Escape to rescue the reader from, and losing
  // the state to a stray keypress is the worse failure.
  if (e.key === 'Escape' && __okuDrawerState !== 'pinned') setDrawerState('closed');
});

// A window that shrinks past the threshold has no room for the inset.
// Unpin rather than let the panel cover the column it was making room
// beside; the flag stays in storage, so widening restores it.
window.addEventListener('resize', function () {
  if (__okuDrawerState === 'pinned' && !canPinDrawer()) setDrawerState('closed', false);
  else if (__okuDrawerState === 'closed' && canPinDrawer() && drawerWasPinned()) setDrawerState('pinned', false);
}, { passive: true });

function drawerWasPinned() {
  try { return localStorage.getItem(DRAWER_PIN_KEY) === '1'; } catch (e) { return false; }
}

/* ============ Hash-based SPA navigation ========================== *
 * `oku init` only writes docs/index.html on disk. Sub-pages
 * (architecture.html, etc.) live as JSON sources with no .html
 * sibling. For the sidebar to navigate AND for refresh + middle-
 * click + copy-link to all stay robust under static file servers
 * (IntelliJ :63342, file://, plain http.server), the URL's pathname
 * always stays at index.html and the fragment carries the page:
 *
 *   /docs/index.html              → renders index.json
 *   /docs/index.html#architecture.html
 *                                 → renders architecture.json
 *   /docs/index.html#architecture.html:perf
 *                                 → renders architecture.json, then
 *                                   scrolls to #perf
 *
 * Why hash: the URL's pathname always points at an on-disk file
 * (index.html) so reload never 404s, regardless of which page the
 * reader is on. The renderer doesn't have to coordinate with any
 * server-side rewrite.
 * ------------------------------------------------------------------- */

// Parse "<pagePath>" or "<pagePath>:<anchor>" out of a raw hash string.
function __okuParseHash(rawHash) {
  var raw = (rawHash || '').replace(/^#/, '');
  if (!raw) return { page: null, anchor: null };
  var sep = raw.indexOf(':');
  var page = sep >= 0 ? raw.slice(0, sep) : raw;
  var anchor = sep >= 0 ? raw.slice(sep + 1) : '';
  if (!page.endsWith('.html')) {
    // Looks like a plain in-page anchor (e.g., "#perf"). Let the
    // browser handle it natively — we just scroll, not re-render.
    return { page: null, anchor: page || null };
  }
  return { page: page, anchor: anchor || null };
}

function __okuScrollToAnchor(anchor) {
  if (!anchor) { window.scrollTo(0, 0); return; }
  requestAnimationFrame(function () {
    var target = document.getElementById(anchor) || document.querySelector('[id="' + anchor + '"]');
    if (target) target.scrollIntoView();
  });
}

function __okuPagePathFromLocation() {
  var docsRootPath;
  try { docsRootPath = new URL(__okuDocsRoot, window.location.origin).pathname; } catch (e) { docsRootPath = '/'; }
  var p = window.location.pathname;
  var rel = p.indexOf(docsRootPath) === 0 ? p.slice(docsRootPath.length) : (p.split('/').pop() || '');
  return rel.endsWith('.html') ? rel : 'index.html';
}

function __okuRenderIfNeeded(pagePath, anchor) {
  if (typeof OkuRenderer === 'undefined') return Promise.reject(new Error('renderer not loaded'));
  // A standalone page IS its own rendered page — the data is inline and
  // there is no other page this file could render. Without this, every
  // hash change (a TOC row, a rail mark, any `#anchor` link in the prose)
  // reached __okuFetchAndRender for `<page>.json`, which file:// refuses,
  // and put "Fetch API cannot load … URL scheme file is not supported" on
  // the reader's console on their first click. The scroll worked, so the
  // only symptom was the error — which is exactly how it survived.
  if (document.getElementById('__oku_page__')) {
    __okuScrollToAnchor(anchor);
    return Promise.resolve();
  }
  if (window.__okuCurrentPage === pagePath) {
    __okuScrollToAnchor(anchor);
    return Promise.resolve();
  }
  return __okuFetchAndRender(pagePath, anchor);
}

// Which navigation is the current one. Two clicks in quick succession
// raced: the URL is pushed synchronously by the click handler, the JSON
// is fetched after, and whichever response landed LAST won the DOM.
// Measured with a 1.2s delay on the first page and an 80ms gap between
// clicks: the address bar said tables.html while the document title,
// the <h1>, the TOC and the highlighted nav row all said architecture,
// with no console error — and a refresh then showed a different page
// than the one on screen.
var __okuNavSeq = 0;

function __okuFetchAndRender(pagePath, anchor) {
  // A front door has no page to fetch: the request is known to 404, and
  // the fallback after it was a full reload. The renderer draws it from
  // the manifest instead, the way the door's own shell does.
  window.__okuCurrentPage = pagePath;
  // Another page is coming: what was wrong with this one goes with it.
  if (typeof __okuWarnings !== 'undefined') __okuWarnings.clear();
  if (window.OkuRenderer && OkuRenderer.renderFrontDoor && OkuRenderer.renderFrontDoor(pagePath.replace(/\.html$/, '.json'))) {
    ++__okuNavSeq;
    __okuRefreshActiveLink(pagePath);
    __okuScrollToAnchor(anchor);
    return Promise.resolve();
  }
  var wa = (window.__okuWithAuth || function (u) { return u; });
  var jsonUrl = wa(__okuDocsRoot + pagePath.replace(/\.html$/, '.json'));
  var token = ++__okuNavSeq;
  return fetch(jsonUrl, { cache: 'no-cache' })
    .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .then(function (page) {
      if (token !== __okuNavSeq) return;   // a later navigation owns the page now
      // A page in another language is loaded, not rendered in place. The
      // chrome around the page (the corner buttons, the menu rows, the
      // rail, the contents) was built and translated once, in this page's
      // language, and translation only maps English to the target, so a
      // Turkish control stayed Turkish over an English page. The address
      // bar already names the target, so a reload lands on it.
      var nextLang = ((page.m && page.m.lang) || (page.meta && page.meta.lang) || '').toLowerCase();
      var hereLang = (document.documentElement.lang || '').toLowerCase();
      if (nextLang && hereLang && nextLang !== hereLang) {
        window.location.reload();
        return;
      }
      // Set BEFORE calling render so the oku:rendered handlers
      // (buildTOC, etc.) see the right "current page" when they fire
      // — they need it to namespace TOC hrefs.
      window.__okuCurrentPage = pagePath;
      new OkuRenderer({}).render(page);
      __okuRefreshActiveLink(pagePath);
      __okuScrollToAnchor(anchor);
    });
}

function __okuRefreshActiveLink(pagePath) {
  document.querySelectorAll('page-nav .page-nav-item.active').forEach(function (li) {
    li.classList.remove('active');
  });
  // Every link that said "you are here", the front door's among them,
  // which sits over the rows rather than in one.
  document.querySelectorAll('page-nav a[aria-current]').forEach(function (a) {
    a.removeAttribute('aria-current');
  });
  document.querySelectorAll('page-nav a[href]').forEach(function (a) {
    var href = a.getAttribute('href') || '';
    var hrefPage;
    if (href.charAt(0) === '#') {
      // Legacy hash-form entry ("#charts.html[:anchor]").
      hrefPage = __okuParseHash(href).page || '';
    } else {
      // Path-form entry — resolve and strip the docs root so nested
      // stubs compare correctly.
      try {
        var u = new URL(href, window.location.href);
        var rootPath = new URL(__okuDocsRoot, window.location.origin).pathname;
        hrefPage = u.pathname.indexOf(rootPath) === 0 ? u.pathname.slice(rootPath.length) : (u.pathname.split('/').pop() || '');
      } catch (e) { hrefPage = href; }
    }
    var match = hrefPage === pagePath || (!hrefPage && pagePath === 'index.html');
    if (match) {
      var li = a.closest('.page-nav-item');
      if (li) li.classList.add('active');
      a.setAttribute('aria-current', 'page');
    }
  });
}

// Hashchange covers: native hash-link clicks (sidebar), explicit
// location.hash assignments from the interceptor below, and the
// browser's Back/Forward buttons (which fire hashchange when only
// the fragment changes).
window.addEventListener('hashchange', function () {
  // Path-based routing: a plain "#anchor" hash is the browser's own
  // in-page scroll — nothing to do. Only the LEGACY hash-router form
  // ("#<page>.html[:anchor]") needs handling: normalise it to the real
  // page URL and render, so old bookmarks keep resolving.
  var parsed = __okuParseHash(window.location.hash);
  if (!parsed.page) return;
  try { window.dispatchEvent(new Event('oku:hash-routing')); } catch (e) { /* ignore */ }
  var target = __okuDocsRoot + parsed.page + (parsed.anchor ? '#' + parsed.anchor : '');
  try { history.replaceState(null, '', target); } catch (e2) { window.location.href = target; return; }
  __okuRenderIfNeeded(parsed.page, parsed.anchor).catch(function (err) {
    console.warn('[oku] navigation failed', err);
  });
  setDrawer(false);
});

// Back/Forward across pushState navigations: the pathname names the
// page; the hash is a plain section anchor. (History entries from the
// legacy hash-router era parse via __okuParseHash instead.)
window.addEventListener('popstate', function () {
  var parsed = __okuParseHash(window.location.hash);
  var pagePath = parsed.page || __okuPagePathFromLocation();
  var anchor = parsed.page ? parsed.anchor : (window.location.hash || '').replace(/^#/, '');
  try { window.dispatchEvent(new Event('oku:hash-routing')); } catch (e) { /* ignore */ }
  __okuRenderIfNeeded(pagePath, anchor).catch(function (err) {
    console.warn('[oku] navigation failed', err);
  });
  setDrawer(false);
});

// Intercept clicks on internal .html links that DON'T already use
// the hash form (e.g., inline cross-page links written as plain
// "architecture.html" inside JSON content). Convert them to hash
// navigation so refresh-on-page stays robust.
document.addEventListener('click', function (e) {
  if (e.defaultPrevented) return;
  // A standalone build is a DIRECTORY of self-contained files, so the
  // browser's own navigation is already the right one: the target page
  // carries its whole kit and its own data. SPA-rendering it instead
  // would fetch the target's JSON, which file:// refuses, and the catch
  // below would fall back to a full navigation one round trip later.
  // This fires on every row of the site tree now, so it is worth not
  // taking the long way round.
  if (document.getElementById('__oku_page__')) return;
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  if (e.button !== 0) return;
  var a = e.target && e.target.closest && e.target.closest('a[href]');
  if (!a) return;
  if (a.target && a.target !== '_self') return;
  if (a.hasAttribute('download')) return;
  var href = a.getAttribute('href');
  if (!href || href.charAt(0) === '#') return; // already hash — native handling
  var url;
  try { url = new URL(href, window.location.href); } catch (err) { return; }
  if (url.origin !== window.location.origin) return;
  if (!url.pathname.endsWith('.html')) return;
  // Compute pagePath relative to the docs root.
  var docsRootPath;
  try { docsRootPath = new URL(__okuDocsRoot, window.location.origin).pathname; } catch (e2) { docsRootPath = '/'; }
  if (url.pathname.indexOf(docsRootPath) !== 0) {
    // Different docs root (e.g. a docs/ page linking into examples/):
    // SPA-rendering would fetch the JSON from the wrong root and 404.
    // Let the browser navigate natively — the target has its own stub.
    return;
  }
  var pagePath = url.pathname.slice(docsRootPath.length);
  e.preventDefault();
  var anchor = url.hash.replace(/^#/, '');
  var target = url.pathname + (anchor ? '#' + anchor : '');
  try {
    history.pushState({ okuPage: pagePath }, '', target);
  } catch (err2) {
    // file:// or a sandboxed host that refuses pushState — fall back
    // to a normal full navigation; every page has a real stub.
    window.location.href = target;
    return;
  }
  try { window.dispatchEvent(new Event('oku:hash-routing')); } catch (e3) { /* ignore */ }
  __okuRenderIfNeeded(pagePath, anchor).catch(function (err4) {
    console.warn('[oku] navigation failed', err4);
    window.location.href = target;
  });
  setDrawer(false);
});
// PINNED is the one state worth remembering, and only because it insets
// the column rather than covering it. Peek and modal both start closed:
// a remembered overlay would sit on top of the text the reader came for,
// which is why this used to be "always starts closed".
// The pre-drawer layout persisted a collapse flag and a width; drop both
// on sight — they belong to the removed resize handle, not to this.
try { localStorage.removeItem('sidebarCollapsed'); localStorage.removeItem('sidebarWidth'); } catch (e) {}

// Restoring the pin writes classes onto <body>, so it has to wait for a
// <body> to exist. The stub loads this file with `defer`, which promises
// exactly that — but a STANDALONE page inlines the file instead, and an
// inline script ignores `defer`. There the same statement ran mid-<head>
// against a null body, threw, and took every top-level statement after
// it with it: no chrome cluster, no sidebar, not one control. Only a
// reader who had pinned the drawer saw it, on every standalone page they
// opened afterwards — file:// shares one localStorage across the whole
// tree — and they could not undo it, because the button that unpins was
// one of the casualties. Every other init in this file already goes
// through the readyState check below; this line was the one that didn't.
function restorePinnedDrawer() {
  if (drawerWasPinned() && canPinDrawer()) setDrawerState('pinned', false);
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', restorePinnedDrawer);
} else {
  restorePinnedDrawer();
}

/* Content-width mode — the reader picks how wide the column runs, and
 * the choice persists. State lives on `<body data-content-width=...>`;
 * CSS does the rest via --content-width.
 *
 * THREE modes, one per thing a reader actually wants:
 *   narrow      — 860px, a prose measure, for reading
 *   comfortable — the default, 1100 → 1240 → 1400 as the screen grows
 *   max         — the whole viewport, for wide tables and matrices
 *
 * There were four. 'wide' (1400 → 1560 → 1760) sat between comfortable
 * and max and answered the same want as max — more room — so a reader
 * cycling through could not say which of the two they were in without
 * reading the icon. A stored 'wide' resolves to comfortable below, which
 * is the nearest surviving band at every breakpoint. Adding a fourth
 * step back is how the control stops being worth clicking. */
var WIDTH_MODES = ['narrow', 'comfortable', 'max'];
/* Retired modes → the surviving mode a reader who picked them meant. */
var WIDTH_ALIASES = { wide: 'comfortable' };
var DEFAULT_WIDTH = 'comfortable';
var WIDTH_KEY = 'oku-content-width';
var WIDTH_KEY_BEFORE_RENAME = 'htmldoc-content-width';
function contentWidth() {
  return document.body.getAttribute('data-content-width') || DEFAULT_WIDTH;
}
/* Three stops, and the reader picks one rather than cycling to it. The
 * control used to be a single button in the corner whose icon had three
 * segments, because the corner had no room for words; in the
 * presentation menu it has room, so the stop the page is in is the
 * segment that is pressed. Nothing has to keep a button's label in step
 * with the state any more — the label IS the state. */
function setContentWidth(mode) {
  if (WIDTH_MODES.indexOf(mode) === -1) return;
  document.body.setAttribute('data-content-width', mode);
  try { localStorage.setItem(WIDTH_KEY, mode); } catch (e) {}
  window.dispatchEvent(new CustomEvent('oku:content-width-changed', { detail: { mode: mode } }));
}
try {
  var savedWidth = localStorage.getItem(WIDTH_KEY);
  /* The key carried the kit's former name. A reader who chose a width
     under it keeps that choice: it moves to the new key once, and the
     old key goes. */
  var legacyWidth = localStorage.getItem(WIDTH_KEY_BEFORE_RENAME);
  if (legacyWidth !== null) {
    if (savedWidth === null) {
      savedWidth = legacyWidth;
      localStorage.setItem(WIDTH_KEY, savedWidth);
    }
    localStorage.removeItem(WIDTH_KEY_BEFORE_RENAME);
  }
  if (savedWidth && WIDTH_ALIASES[savedWidth]) {
    savedWidth = WIDTH_ALIASES[savedWidth];
    localStorage.setItem(WIDTH_KEY, savedWidth);
  }
  document.addEventListener('DOMContentLoaded', function () {
    if (savedWidth && WIDTH_MODES.indexOf(savedWidth) !== -1) {
      document.body.setAttribute('data-content-width', savedWidth);
    } else if (!document.body.getAttribute('data-content-width')) {
      document.body.setAttribute('data-content-width', DEFAULT_WIDTH);
    }
  });
} catch (e) {}

/* ============ Reader text scale ============ *
 * "The font size feels too small" is not a request for a bigger body
 * font. It is a request for a bigger DOCUMENT: a reader who cannot read
 * the prose cannot read a chart's axis labels either, and a control that
 * grew the paragraphs and left every figure where it was would answer
 * the half of the complaint that is easiest to answer.
 *
 * So the mechanism is `zoom` on the reading column, not `font-size`.
 * `zoom` is the one thing that takes text, inline SVG (every chart the
 * kit draws), Mermaid's output, images and rules together, and unlike
 * `transform: scale` it REFLOWS — a paragraph at 1.5 wraps at 1.5, it is
 * not a stretched picture of a paragraph.
 *
 * Four consequences, each of them a decision:
 *
 * - THE COLUMN KEEPS ITS PLACE. A zoomed element's available width is
 *   the parent's divided by the zoom, so `main` renders at the same
 *   physical width it had; the type inside is bigger and the measure
 *   narrows. Nothing in the layout moves, which is why this control and
 *   the width control do not fight over the same pixels.
 * - NO CHART IS RE-TYPESET. A chart's label gutter is fitted to its own
 *   labels at render time (okuFitLabelGutter) and then shortened after
 *   paint; `zoom` scales that fitted result whole, so a gutter measured
 *   at 1.0 is still right at 1.5. A font-size-based scale would have
 *   invalidated every fit on the page at every step.
 * - `100vw` DOES NOT SCALE. Viewport units resolve against the initial
 *   containing block, which zoom does not touch, so the `max` width mode
 *   is `100%` — a length that resolves against the zoom-adjusted
 *   containing block and therefore means the same thing at every scale.
 *   Left as `100vw` it rendered 125% of the viewport at 1.25 and the
 *   page scrolled sideways.
 * - A `position: fixed` DESCENDANT TAKES THE ZOOM WITH IT. The viewport
 *   coordinate written into `left` is multiplied before it lands, so a
 *   tooltip anchored to the pointer appears somewhere else. Three of the
 *   kit's tooltips live inside `main` (chart, bar-chart enhancer,
 *   annotated-code) and they go through `__okuSetFixedPos`, which
 *   divides the coordinate back out. Every other overlay the kit builds
 *   is appended to <body>, outside the zoomed subtree by construction —
 *   which is what made `zoom` viable here at all.
 *
 * THE CHROME IS NOT IN IT. The 44px buttons, the rail's 12px strip and
 * the sidebar's own width are the frame the document sits in, and their
 * geometry is asserted numerically across four test files. The sidebar's
 * SCROLL region IS in it, because the tree and the table of contents are
 * text a reader reads and the complaint covers them; the build footer is
 * not, so the sidebar surface's height contract is untouched.
 * ---------------------------------------------------------------- */
var TEXT_SCALES = [0.8, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2];
var DEFAULT_TEXT_SCALE = 1;
var TEXT_SCALE_KEY = 'oku-text-scale';

function textScale() {
  var v = parseFloat(document.documentElement.getAttribute('data-text-scale'));
  return v > 0 ? v : DEFAULT_TEXT_SCALE;
}
/* Snap to the ladder rather than trust the input. The value arrives from
   localStorage, where a reader with a console — or a kit old enough to
   have used a different ladder — can have left anything at all. */
function _nearestTextScale(v) {
  var best = TEXT_SCALES.indexOf(DEFAULT_TEXT_SCALE), bestD = Infinity;
  for (var i = 0; i < TEXT_SCALES.length; i++) {
    var d = Math.abs(TEXT_SCALES[i] - v);
    if (d < bestD) { bestD = d; best = i; }
  }
  return best;
}
function applyTextScale(v, persist) {
  var scale = TEXT_SCALES[_nearestTextScale(parseFloat(v))];
  var root = document.documentElement;
  root.style.setProperty('--oku-text-scale', String(scale));
  root.setAttribute('data-text-scale', String(scale));
  if (persist) {
    try { localStorage.setItem(TEXT_SCALE_KEY, String(scale)); } catch (e) {}
  }
  window.dispatchEvent(new CustomEvent('oku:text-scale-changed', { detail: { scale: scale } }));
  return scale;
}
function stepTextScale(dir) {
  var now = textScale();
  var i = _nearestTextScale(now);
  var next = TEXT_SCALES[Math.min(TEXT_SCALES.length - 1, Math.max(0, i + dir))];
  // `aria-disabled` is not a barrier to a real pointer, so a reader at
  // an end of the ladder can keep clicking. Without this the no-op
  // re-applies the same value, writes localStorage and fires the event
  // that rebuilds every mark on the rail — work with nothing to show.
  if (next === now) return now;
  return applyTextScale(next, true);
}
/* Restored at module scope, not on DOMContentLoaded: it writes only to
   <html>, which exists in every delivery mode including the standalone
   page that runs this file inline in <head> with no <body> yet. The
   pre-paint copy lives in chrome-boot.js so the column is never drawn at
   one scale and re-drawn at another; this is the fallback for a page
   that carries chrome.js without the boot script. */
try {
  var savedScale = parseFloat(localStorage.getItem(TEXT_SCALE_KEY));
  if (savedScale > 0) {
    /* Snapped, never merely compared against what is already on the
       element. chrome-boot.js has written the STORED value pre-paint —
       clamped, but not snapped, because the ladder lives here and a
       second copy of it there is a copy that drifts. So an off-ladder
       value equals what the attribute already says, and a test of the
       two lets it through: the page renders at `zoom: 1.37` while the
       readout says 125%, forever. It is reachable without a console —
       every reader's stored value goes off-ladder the day TEXT_SCALES
       changes, which is the WIDTH_ALIASES lesson in another costume.
       The correction is persisted so it converges in one load rather
       than being re-derived on every one. */
    var snapped = TEXT_SCALES[_nearestTextScale(savedScale)];
    if (snapped !== savedScale) applyTextScale(snapped, true);
    else if (snapped !== textScale()) applyTextScale(snapped, false);
  }
} catch (e) {}

/* Body skeleton injection. The per-page stub may carry as little as
 * <body></body> — chrome.js then fills in <page-chrome> + the layout
 * grid (page-nav, main, page-toc) on DOMContentLoaded. Authors who
 * want a custom layout can still write the elements themselves; this
 * function bails out the moment it sees an existing <page-chrome>. */
function ensureLayoutSkeleton() {
  if (document.querySelector('page-chrome')) return;
  var body = document.body;
  if (!body) return;
  body.insertAdjacentHTML('afterbegin',
    '<page-chrome></page-chrome>' +
    '<div class="layout">' +
      '<page-nav></page-nav>' +
      '<main id="main-content"></main>' +
      '<page-toc></page-toc>' +
    '</div>'
  );
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', ensureLayoutSkeleton);
} else {
  ensureLayoutSkeleton();
}

/* ============ The top-right chrome cluster ============ *
 * Every button that belongs in the top-right corner goes in here rather
 * than positioning itself. Five subsystems want that corner and three of
 * them initialise at different times (search when Pagefind loads, the
 * warning indicator when a forward-compat kind is hit, personalize when
 * a snippet declares placeholders), so no creator can know what else is
 * present. A flex row means none of them has to.
 *
 * It lives on <body>, deliberately NOT inside <page-chrome>: that
 * element rewrites its own innerHTML in connectedCallback, which fires
 * again on reparent, and would take a late-arriving search button with
 * it. Position is `fixed`, so the parent makes no visual difference.
 * ------------------------------------------------------------------ */
function okuChromeCluster() {
  var el = document.getElementById('oku-chrome-cluster');
  if (el) return el;
  el = document.createElement('div');
  el.id = 'oku-chrome-cluster';
  el.className = 'okt-chrome-cluster';
  document.body.appendChild(el);
  return el;
}

/* ============ The presentation menu ============ *
 * One button in the corner, and every choice about how the page is
 * presented behind it.
 *
 * The corner did not survive its own growth a second time. The flex row
 * below fixed the arithmetic — a button that is absent takes no space —
 * but it fixed the collisions, not the count: six buttons wanted that
 * corner (personalize, search, language, warning, theme, width) and a
 * seventh was about to. Six 44px boxes over the top of the reading
 * column is not a control surface, it is a toolbar the reader has to
 * read before every click, and five of the six are set once and never
 * touched again.
 *
 * So the split is by FREQUENCY, not by kind. What stays in the corner is
 * what a reader reaches for while reading — search, and the warning
 * indicator, which is not a control at all but an alarm and must never
 * hide itself. What moves in here is what a reader sets once: text size,
 * column width, theme, language, snippet placeholders.
 *
 * Moving them pays for itself twice. An icon-only cycler exists because
 * the corner has no room for words — the width control's three-segment
 * icon had to be hovered to be read, and it announced its stops in a
 * `title` nobody opens. A menu row has room for a label and for one
 * button per stop, so the state is visible instead of announced and the
 * reader picks a stop rather than cycling to it.
 *
 * Rows REGISTER rather than being listed here, for the same reason the
 * cluster is a flex row: language appears only where there is a
 * translation to go to, personalize only where a snippet declared
 * placeholders, and neither knows what else is present. A row that never
 * registers costs nothing and leaves no gap.
 *
 * The panel does not close when a control inside it is used. Stepping
 * the text size is the one thing here a reader does repeatedly — three
 * clicks to find the size that suits them — and a menu that closes on
 * the first click makes that nine.
 * ---------------------------------------------------------------- */
var __okuChromeMenu = (function () {
  var rows = [];
  var btn = null, panel = null, isOpen = false;

  /* Idempotent AND early-safe. The rows below register at module scope,
     and a standalone page inlines this file into <head>, where `defer`
     means nothing and <body> does not exist yet — appending there throws
     at the top level and takes every statement after it with it, which
     is the whole kit. So this returns null rather than reaching for a
     body that is not there; the readyState guard at the foot of the
     module calls it again once there is one, and PageChrome calls it a
     third time, which costs nothing because of the first line. */
  function ensureButton() {
    if (btn) return btn;
    if (!document.body) return null;
    btn = document.createElement('button');
    btn.className = 'ctrl-btn menu-toggle';
    btn.type = 'button';
    btn.setAttribute('aria-expanded', 'false');
    // `dialog`, not the bare `true` that means `menu`: what opens is a
    // panel of controls the reader operates and leaves, not a list of
    // commands one of which is chosen.
    btn.setAttribute('aria-haspopup', 'dialog');
    btn.setAttribute('aria-controls', 'oku-chrome-menu');
    var label = okuT('Display settings');
    btn.setAttribute('aria-label', label);
    btn.title = label;
    btn.innerHTML = ICON_SLIDERS;
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      toggle();
    });
    okuChromeCluster().appendChild(btn);
    return btn;
  }

  function register(row) {
    rows = rows.filter(function (r) { return r.id !== row.id; });
    rows.push(row);
    rows.sort(function (a, b) { return a.order - b.order; });
    ensureButton();
    if (panel) { build(); }
  }

  /* The other direction, and it is not symmetry for its own sake: a row
     is registered from what a page turned out to have, and that answer
     can change under it — a manifest replaced at runtime offers a
     translation and then does not. Without this the row that has nowhere
     left to go stays in the panel pointing at it. */
  function unregister(id) {
    var before = rows.length;
    rows = rows.filter(function (r) { return r.id !== id; });
    if (rows.length !== before && panel) build();
  }

  function build() {
    if (!panel) {
      panel = document.createElement('div');
      panel.className = 'okt-chrome-menu';
      panel.id = 'oku-chrome-menu';
      panel.setAttribute('role', 'dialog');
      panel.setAttribute('aria-label', okuT('Display settings'));
      panel.tabIndex = -1;
      panel.hidden = true;
      document.body.appendChild(panel);
      // A click inside is a click on a control, not a dismissal. The
      // document-level closer below sees every click; this one stops the
      // ones that started in here from reaching it.
      panel.addEventListener('click', function (e) { e.stopPropagation(); });
      // A panel the reader has tabbed out of is put away. It is a
      // non-modal dialog, so Tab may leave it; it used to stay open
      // behind the focus, covering the page the reader had moved on to.
      // No `relatedTarget` means the window lost focus or a node was
      // rebuilt under it, and neither is the reader leaving.
      panel.addEventListener('focusout', function (e) {
        var to = e.relatedTarget;
        if (!isOpen || !to) return;
        if (panel.contains(to) || (btn && btn.contains(to))) return;
        close(false);
      });
    }
    panel.innerHTML = rows.map(function (r) { return r.html(); }).join('');
    rows.forEach(function (r) { if (r.wire) r.wire(panel); });
    sync();
  }

  function sync() {
    if (!panel) return;
    rows.forEach(function (r) { if (r.sync) r.sync(panel); });
  }

  function open() {
    build();
    panel.hidden = false;
    isOpen = true;
    if (btn) btn.setAttribute('aria-expanded', 'true');
    panel.focus();
  }

  function close(refocus) {
    if (!panel) return;
    panel.hidden = true;
    isOpen = false;
    if (btn) {
      btn.setAttribute('aria-expanded', 'false');
      if (refocus) btn.focus();
    }
  }

  function toggle() { if (isOpen) close(true); else open(); }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', ensureButton);
  } else {
    ensureButton();
  }

  document.addEventListener('click', function () { if (isOpen) close(false); });
  /* CAPTURE, and that is the whole point of the option. The drawer's own
     Escape handler is registered earlier in this file and on the same
     node, so a bubble-phase listener here runs second and
     `stopPropagation` cannot reach a sibling on the node it is already
     on — Escape closed the menu AND the drawer under it, when the menu
     is the thing on top and the only thing the reader meant. A capture
     listener on `document` runs before every bubble listener on it, so
     stopping propagation here genuinely means "this press was mine". */
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && isOpen) { e.stopPropagation(); close(true); }
  }, true);

  /* ---- the rows the kit always has ---- */

  /* Text size. The readout is a button and resetting is what it does:
     a separate "Reset" would be a fourth box in a row that is already
     three, and at 100% it would be a control that does nothing, which
     is the disabled state this kit does not ship. */
  register({
    id: 'text-scale', order: 10,
    html: function () {
      return '<div class="okt-menu-row" data-row="text-scale">' +
        '<span class="okt-menu-label">' + menuWord('Text size') + '</span>' +
        '<div class="okt-menu-step">' +
          '<button type="button" class="okt-menu-btn text-scale-down" data-step="-1"' +
            ' aria-label="' + escapeHTML(okuT('Smaller text')) + '" title="' + escapeHTML(okuT('Smaller text')) + '">' +
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><line x1="5" y1="12" x2="19" y2="12"/></svg>' +
          '</button>' +
          '<button type="button" class="okt-menu-readout text-scale-reset"' +
            ' aria-label="' + escapeHTML(okuT('Reset text size')) + '" title="' + escapeHTML(okuT('Reset text size')) + '"></button>' +
          '<button type="button" class="okt-menu-btn text-scale-up" data-step="1"' +
            ' aria-label="' + escapeHTML(okuT('Larger text')) + '" title="' + escapeHTML(okuT('Larger text')) + '">' +
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><line x1="5" y1="12" x2="19" y2="12"/><line x1="12" y1="5" x2="12" y2="19"/></svg>' +
          '</button>' +
        '</div>' +
      '</div>';
    },
    wire: function (root) {
      root.querySelectorAll('[data-step]').forEach(function (b) {
        b.addEventListener('click', function () {
          stepTextScale(parseInt(b.getAttribute('data-step'), 10));
        });
      });
      root.querySelector('.text-scale-reset').addEventListener('click', function () {
        applyTextScale(DEFAULT_TEXT_SCALE, true);
      });
    },
    sync: function (root) {
      var scale = textScale();
      var out = root.querySelector('.text-scale-reset');
      if (out) out.textContent = Math.round(scale * 100) + '%';
      var i = _nearestTextScale(scale);
      var down = root.querySelector('.text-scale-down');
      var up = root.querySelector('.text-scale-up');
      // At an end of the ladder the button stops doing anything, and
      // saying so is the honest version of a step that silently no-ops.
      if (down) down.setAttribute('aria-disabled', i === 0 ? 'true' : 'false');
      if (up) up.setAttribute('aria-disabled', i === TEXT_SCALES.length - 1 ? 'true' : 'false');
    }
  });

  register({
    id: 'width', order: 20,
    html: function () {
      return '<div class="okt-menu-row" data-row="width">' +
        '<span class="okt-menu-label">' + menuWord('Column width') + '</span>' +
        '<div class="okt-menu-seg" role="group">' +
          WIDTH_MODES.map(function (m) {
            return '<button type="button" data-width="' + m + '" aria-pressed="false">' +
                   menuWord(m.charAt(0).toUpperCase() + m.slice(1)) + '</button>';
          }).join('') +
        '</div>' +
      '</div>';
    },
    wire: function (root) {
      root.querySelectorAll('[data-width]').forEach(function (b) {
        b.addEventListener('click', function () {
          setContentWidth(b.getAttribute('data-width'));
        });
      });
    },
    sync: function (root) {
      var now = contentWidth();
      root.querySelectorAll('[data-width]').forEach(function (b) {
        b.setAttribute('aria-pressed', b.getAttribute('data-width') === now ? 'true' : 'false');
      });
    }
  });

  /* Theme: System, Light, Dark, in that order because System is where
     a reader starts and the other two are the departures from it.
     Pressed is keyed off `data-theme-mode` — the stop the reader chose —
     and NOT off `data-theme`, which on System is whichever of the other
     two words the OS happens to be showing and would light the wrong
     segment. That is the one place these two attributes must not be
     confused, and the two-stop control it replaced read the other one
     for the same reason in reverse. */
  var THEME_MODES = [['system', ICON_DISPLAY, 'System'],
                     ['light', ICON_SUN, 'Light'],
                     ['dark', ICON_MOON, 'Dark']];
  register({
    id: 'theme', order: 30,
    html: function () {
      return '<div class="okt-menu-row" data-row="theme">' +
        '<span class="okt-menu-label">' + menuWord('Theme') + '</span>' +
        '<div class="okt-menu-seg" role="group">' +
          THEME_MODES.map(function (m) {
            return '<button type="button" data-theme-choice="' + m[0] + '" aria-pressed="false">' +
                   '<span class="okt-menu-glyph">' + m[1] + '</span>' + menuWord(m[2]) + '</button>';
          }).join('') +
        '</div>' +
      '</div>';
    },
    wire: function (root) {
      root.querySelectorAll('[data-theme-choice]').forEach(function (b) {
        b.addEventListener('click', function () {
          applyTheme(b.getAttribute('data-theme-choice'), true);
          announceTheme();
        });
      });
    },
    sync: function (root) {
      var now = getThemeMode();
      root.querySelectorAll('[data-theme-choice]').forEach(function (b) {
        b.setAttribute('aria-pressed', b.getAttribute('data-theme-choice') === now ? 'true' : 'false');
      });
    }
  });

  /* The panel follows the state through the events the setters already
     fire, and never through the click handler that happened to call
     one. The theme case is the one that proves the rule — the OS can
     move it under an open panel and no click was involved — but every
     row has the same shape, and a handler that syncs itself is a panel
     that goes stale the moment anything else sets what it displays. */
  ['oku:theme-changed', 'oku:content-width-changed', 'oku:text-scale-changed']
    .forEach(function (ev) { window.addEventListener(ev, sync); });

  /* Every word in here goes through okuT at BUILD time, so a panel built
     before the table arrived is an English panel that no later localize
     pass can reach — the walk matches table keys against leaf text, and
     these leaves are `menu:`-prefixed lookups that have already resolved
     to their fallback. Rebuilding is the only thing that re-runs them.
     In practice the table lands long before the first click; this is
     what makes that a fact rather than a bet. */
  window.addEventListener('oku:rendered', function () {
    __okuI18n.load().then(function () { if (panel) build(); });
  });

  return { register: register, unregister: unregister, open: open, close: close,
           sync: sync, button: ensureButton };
})();

/* ============ <page-chrome> Web Component ============ */
class PageChrome extends HTMLElement {
  connectedCallback() {
    var skipLabel = this.getAttribute('skip-label') || 'Skip to content';
    var drawerLabel = this.getAttribute('drawer-label') || 'Contents';
    var topLabel = this.getAttribute('top-label') || 'Back to top';

    // The Contents button is the sidebar's only affordance, at every
    // width. Icon only, like every other chrome button: the label was
    // the one control wearing a word, which made the top-left corner
    // the heaviest thing above the cover. The name still travels — as
    // `aria-label` for a screen reader and as `title` for the hover
    // tooltip — so nothing is lost except the ink.
    this.innerHTML =
      '<a class="skip-link" href="#main-content">' + skipLabel + '</a>' +
      '<div class="okt-top-veil" aria-hidden="true"></div>' +
      '<div class="okt-rail" id="oku-rail">' +
        '<span class="okt-rail-where" aria-hidden="true"></span>' +
        '<div class="okt-rail-track">' +
          '<div class="progress-bar" id="progress-bar"></div>' +
          '<div class="okt-rail-marks" role="navigation" aria-label="Page landmarks"></div>' +
          '<div class="okt-rail-tip" role="status" aria-live="off"></div>' +
        '</div>' +
        '<span class="okt-rail-pct" aria-hidden="true"></span>' +
        '<button class="okt-rail-open" type="button" aria-controls="oku-page-nav" aria-expanded="false"' +
          ' aria-label="' + drawerLabel + '" hidden></button>' +
      '</div>' +
      '<button class="ctrl-btn drawer-toggle" type="button" aria-expanded="false" aria-controls="oku-page-nav"' +
        ' aria-label="' + drawerLabel + '" title="' + drawerLabel + '">' + ICON_MENU + '</button>' +
      '<button class="ctrl-btn back-to-top" type="button" aria-label="' + topLabel + '" title="' + topLabel + '">' + ICON_UP + '</button>';

    this.querySelector('.drawer-toggle').addEventListener('click', toggleTOC);
    // A phone's capsule carries no marks, so the whole capsule is one
    // target, and what it opens is the map the marks would have been.
    // A second tap closes it: the capsule stays visible beside the panel.
    this.querySelector('.okt-rail-open').addEventListener('click', function () {
      if (__okuDrawerState === 'closed') toggleTOC();
      else setDrawerState('closed');
    });
    this.querySelector('.back-to-top').addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: __okuScrollBehavior() });
    });
    // The button is written with aria-expanded="false", but a remembered
    // pinned state was restored before this element existed. Wire hover
    // and re-sync aria here, where the button is finally in the DOM.
    initDrawerPeek();
    syncDrawerButton();

    // Text size, width and theme live in the presentation menu, whose
    // button belongs to the top-right cluster. The cluster is on <body>
    // and survives this element's innerHTML rewrite; the menu's own
    // ensureButton is idempotent, which is what makes this safe to call
    // again when connectedCallback fires on a reparent.
    __okuChromeMenu.button();

    initReadingAids();
  }
}
__okuDefine('page-chrome', PageChrome);

/* ============ <page-toc> Web Component ============ *
 * Renders inside the single left sidebar as a section under the site
 * tree. No edge tab — the unified top-left ctrl-btn (toggleTOC) handles
 * collapsing the whole sidebar.
 * --------------------------------------------------------------- */
class PageToc extends HTMLElement {
  connectedCallback() {
    // Header text mirrors the current page title — far less noise than
    // "On this page" and gives the reader a label when the sidebar is
    // visible on wide screens. Falls back to a custom attribute or
    // document.title if the renderer hasn't filled in either yet; an
    // oku:rendered listener below refreshes once the page mounts.
    var override = this.getAttribute('title');
    var initial = override || document.title || '';
    this.innerHTML =
      '<div class="page-toc-panel">' +
        '<div class="toc-header"><h2 class="page-toc-title"></h2></div>' +
        '<ol class="toc-list"></ol>' +
      '</div>';
    var self = this;
    var heading = self.querySelector('.page-toc-title');
    if (heading) heading.textContent = initial;
    function refreshTitle() {
      if (!heading) return;
      // The author-supplied attribute, if set, always wins.
      if (override) { heading.textContent = override; return; }
      var pageH1 = document.querySelector('main header.cover h1, main h1');
      heading.textContent = (pageH1 && pageH1.textContent.trim()) || document.title || '';
    }
    // The renderer dispatches oku:rendered on window after every
    // render (initial + each hash-nav re-render), which is exactly
    // when document.title and main's h1 are fresh.
    window.addEventListener('oku:rendered', refreshTitle);
    window.addEventListener('hashchange', function () {
      // Defensive: if a flow path swaps <main> faster than the
      // rendered event fires, the next microtask still picks up the
      // new title.
      setTimeout(refreshTitle, 0);
    });
    // If <main> already has section content (pre-rendered HTML), build
    // the TOC now. For renderer-driven pages, oku:rendered will
    // trigger the build later — avoid the wasted empty first pass.
    if (document.querySelector('main > section')) {
      var list = self.querySelector('.toc-list');
      if (list) buildTOC(list);
    }
  }
}
__okuDefine('page-toc', PageToc);

/* ============ TOC builder + scroll-spy ============ */
/* The same rule as renderer.js and `_md_slug`. It used to name six
   Turkish letters explicitly, which is what patching one language at
   a time looks like: every other script still collapsed to nothing,
   so two Chinese h3s under one section got the same id. */
function slugify(text) {
  return String(text).toLowerCase().normalize('NFC')
    .replace(/[^\p{L}\p{N}\s_-]+/gu, '')
    .trim()
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function appendPermalink(heading, id, label) {
  if (heading.querySelector('.permalink')) return;
  // Path-based routing: the pathname names the page, so the permalink
  // is a plain section anchor — copy-link gives "<page>.html#id".
  var a = document.createElement('a');
  a.className = 'permalink';
  a.href = '#' + id;
  a.textContent = '#';
  a.setAttribute('aria-label', label || 'Permalink');
  heading.appendChild(a);
}

/* A heading's own words, without the chrome the kit hangs off it.
 *
 * buildTOC appends `<a class="permalink">#</a>` to every heading and the
 * TOC prepends a `.num`. Six places need the clean string — the TOC's
 * h2 and h3 entries, the rail's title / section / sub-section labels,
 * and in-page search — and each grew its own copy of the same two
 * removals. The one that did NOT was search, which read textContent
 * straight and titled every result "Prose primitives#"; the h3 entry
 * patched the symptom with `.replace(/#$/, '')` instead. One helper, so
 * the next consumer inherits the rule instead of rediscovering it.
 */
function _okuHeadingText(el) {
  if (!el) return '';
  var clone = el.cloneNode(true);
  Array.prototype.forEach.call(clone.querySelectorAll('.permalink, .num'), function (n) {
    n.remove();
  });
  return (clone.textContent || '').replace(/\s+/g, ' ').trim();
}

/* buildTOC runs on every `oku:rendered` — the first render and every
   in-place navigation after it — and each run used to add one more
   window `scroll` and `oku:hash-routing` listener that nothing removed.
   A reader who moved between pages carried one scroll-spy per visit,
   every one of them reading headings on every scroll frame, and a spy
   for a page visited earlier held headings no longer in the document.
   Each run now aborts the previous run's listeners. */
var __okuTocSpy = null;
function buildTOC(tocList) {
  if (__okuTocSpy) __okuTocSpy.abort();
  var spy = __okuTocSpy = new AbortController();
  if (!tocList) return;
  var sections = document.querySelectorAll('main > section');
  if (sections.length === 0) return;
  tocList.innerHTML = '';

  // Path-based routing: the pathname names the page, so TOC entries
  // are plain section anchors — copy-link gives "<page>.html#sec-id".
  var hashPrefix = '#';

  // Count TOC-eligible sections separately so the numbering doesn't
  // jump when buildable sections precede in DOM order.
  var tocIndex = 0;
  sections.forEach(function (sec, i) {
    var h2 = sec.querySelector('h2');
    if (!h2) return;
    if (!_okuHeadingText(h2)) return;
    if (!sec.id) sec.id = 'sec-' + i;

    appendPermalink(h2, sec.id);

    tocIndex++;
    var numEl = h2.querySelector('.num');
    var num = numEl ? numEl.textContent.trim() : tocIndex;
    var title = _okuHeadingText(h2);

    var li = document.createElement('li');
    li.className = 'toc-h2';
    li.dataset.target = sec.id;

    var head = document.createElement('div');
    head.className = 'toc-head';
    // Nodes, not innerHTML. `title` comes from `_okuHeadingText`, which
    // returns `clone.textContent` — so it UN-escapes whatever the
    // renderer escaped for display, and a heading like `## The <img>
    // tag` became a live element in the sidebar while the body showed
    // it correctly as text. The h3 branch a few lines down was already
    // written this way; this one was the outlier.
    var h3s = sec.querySelectorAll('h3');
    var subOl = document.createElement('ol');
    subOl.className = 'toc-sub';
    subOl.id = sec.id + '-toc-sub';
    /* The fold control is a real button wherever there is something to
       fold. It was a <span> with the click handler on the row, so the
       only keyboard-reachable thing in a section header was the link,
       and the link navigates: a reader on a keyboard could open a
       section and never fold one, on a panel whose whole job is
       choosing what to look at.

       A section with no subsections gets a span, not a disabled
       button. It keeps the column alignment (`visibility: hidden`
       holds the 10px) without adding a tab stop that goes nowhere. */
    var chev;
    if (h3s.length > 0) {
      chev = document.createElement('button');
      chev.type = 'button';
      chev.className = 'chevron';
      chev.setAttribute('aria-expanded', 'false');
      chev.setAttribute('aria-controls', subOl.id);
      chev.setAttribute('aria-label', okuT('Subsections of {0}', title));
    } else {
      chev = document.createElement('span');
      chev.className = 'chevron hidden';
      chev.setAttribute('aria-hidden', 'true');
    }
    chev.textContent = '▸';
    var numEl = document.createElement('span');
    numEl.className = 'num';
    numEl.textContent = num + '.';
    var headLink = document.createElement('a');
    headLink.href = hashPrefix + sec.id;
    headLink.textContent = title;
    head.appendChild(chev);
    head.appendChild(numEl);
    head.appendChild(headLink);
    li.appendChild(head);

    h3s.forEach(function (h3) {
      if (!h3.id) h3.id = sec.id + '-' + slugify(h3.textContent).slice(0, 40);
      appendPermalink(h3, h3.id);
      var subLi = document.createElement('li');
      var a = document.createElement('a');
      a.href = hashPrefix + h3.id;
      a.textContent = _okuHeadingText(h3);
      subLi.appendChild(a);
      subOl.appendChild(subLi);
    });

    if (h3s.length > 0) {
      li.appendChild(subOl);
      // Enter and Space on a <button> fire click natively, and it
      // bubbles here — so the keyboard path and the pointer path are
      // one handler rather than two that can disagree.
      head.addEventListener('click', function (e) {
        if (e.target.tagName === 'A') return;
        e.preventDefault();
        __okuTocExpand(li, !li.classList.contains('expanded'));
      });
    }

    tocList.appendChild(li);
  });

  /* Scroll-spy */
  var tocItems = tocList.querySelectorAll('.toc-h2');
  var idToItem = {};
  tocItems.forEach(function (it) { idToItem[it.dataset.target] = it; });
  var allSubLinks = tocList.querySelectorAll('ol.toc-sub a');
  var idToSubLink = {};
  allSubLinks.forEach(function (a) { idToSubLink[a.getAttribute('href').slice(1)] = a; });

  /* A pinned panel is read WHILE the document scrolls, so the highlight
     has to stay somewhere the reader can see it. On a long page the
     active entry walks off the bottom of the panel within a few
     sections and the highlight becomes a thing you have to go looking
     for — which is the opposite of what a position indicator is for.
     Scrolls the panel's own container, never the page: `scrollIntoView`
     on a descendant of an overflow box will happily take the document
     with it, and the document's scroll position is what the reader is
     controlling. */
  var lastRevealed = null;
  function revealActive(el) {
    if (!el || el === lastRevealed) return;
    if (!document.body.classList.contains('drawer-open')) return;
    // The TOC list scrolls on its own; the whole column no longer does.
    var scroller = document.querySelector('page-nav page-toc .toc-list') ||
      document.querySelector('page-nav .page-nav-scroll');
    if (!scroller) return;
    lastRevealed = el;
    var r = el.getBoundingClientRect();
    var s = scroller.getBoundingClientRect();
    if (r.top >= s.top + 8 && r.bottom <= s.bottom - 8) return;   // already in view
    // Client px into the scroll of a list the text scale zooms.
    scroller.scrollTop += ((r.top - s.top) - (s.height - r.height) / 2) / __okuZoomOf(scroller);
  }

  function setActive(sectionId, h3Id) {
    tocItems.forEach(function (it) { it.classList.remove('active'); });
    allSubLinks.forEach(function (a) { a.classList.remove('active'); });
    var item = idToItem[sectionId];
    if (item) {
      item.classList.add('active');
      __okuTocExpand(item, true);
      tocItems.forEach(function (it) { if (it !== item) __okuTocExpand(it, false); });
    }
    var sub = h3Id && idToSubLink[h3Id];
    if (sub) sub.classList.add('active');
    revealActive(sub || item);
  }

  var headings = [];
  sections.forEach(function (sec) {
    headings.push({ el: sec, sectionId: sec.id, h3Id: null });
    sec.querySelectorAll('h3').forEach(function (h3) {
      headings.push({ el: h3, sectionId: sec.id, h3Id: h3.id });
    });
  });

  // Plain-anchor hashes match buildTOC above — the pathname already
  // names the page, so a scroll-stamped URL fully restores on refresh.
  var pageForHash = window.__okuCurrentPage;
  var hashPrefix = '#';
  var lastHash = null;
  // While the user is interacting with a hash-routed link (click on a
  // TOC entry, programmatic scroll triggered by the router), we let the
  // existing hash stand for one tick so we don't overwrite it before
  // the smooth scroll lands on the target.
  //
  // Start SUSPENDED: buildTOC is invoked from `oku:rendered`,
  // which fires after the renderer finishes but BEFORE the router has
  // scrolled to the deep-link section. If we let the first updateActive
  // fire eagerly it would see scrollY = 0 and clear the section anchor
  // from the URL — silently losing the deep link the reader pasted.
  // The 600 ms window matches the router's smooth-scroll budget.
  var suspendHashUpdate = true;
  setTimeout(function () { suspendHashUpdate = false; }, 600);
  window.addEventListener('oku:hash-routing', function () {
    suspendHashUpdate = true;
    setTimeout(function () { suspendHashUpdate = false; }, 600);
  }, { signal: spy.signal });

  function updateActive() {
    // After hash-routing, buildTOC re-runs on `oku:rendered` and a
    // fresh scroll-spy is attached. The OLD scroll listener stays bound
    // to `window` (closure refs the previous page's headings + page).
    // Gate: only the scroll-spy for the CURRENT page should act —
    // otherwise the old one races the new one and overwrites the URL
    // with the previous page's prefix, breaking refresh-restores-page.
    if (pageForHash !== window.__okuCurrentPage) return;
    var y = window.scrollY + 150;
    var current = headings[0];
    for (var k = 0; k < headings.length; k++) {
      var rect = headings[k].el.getBoundingClientRect();
      var top = rect.top + window.scrollY;
      if (top <= y) current = headings[k]; else break;
    }
    if (!current) return;
    setActive(current.sectionId, current.h3Id);

    // URL hash mirrors the heading nearest the viewport top so a refresh
    // restores the same reading position. Uses replaceState so we don't
    // pollute history with every scroll wheel tick. Only fires when the
    // hash would actually change AND we're not in the middle of routing.
    if (suspendHashUpdate) return;
    var anchorId = current.h3Id || current.sectionId;
    if (!anchorId) return;
    // The pathname names the page; the scroll spy only manages the
    // plain section anchor. At the very top the anchor drops entirely.
    var pageBase = '';
    // At the very top of the page (no section in view yet), drop only
    // the section anchor. On non-index pages, the page-prefix stays;
    // on index the hash collapses to empty.
    if (window.scrollY < 80) {
      if (window.location.hash !== pageBase) {
        try { history.replaceState(null, '', window.location.pathname + window.location.search + pageBase); } catch (e) { /* ignore */ }
        lastHash = pageBase;
      }
      return;
    }
    var nextHash = hashPrefix + anchorId;
    if (nextHash === lastHash || nextHash === window.location.hash) {
      lastHash = nextHash;
      return;
    }
    try {
      history.replaceState(null, '', window.location.pathname + window.location.search + nextHash);
      lastHash = nextHash;
    } catch (e) { /* ignore in environments without history API */ }
  }

  var ticking = false;
  window.addEventListener('scroll', function () {
    if (!ticking) { window.requestAnimationFrame(function () { updateActive(); ticking = false; }); ticking = true; }
  }, { passive: true, signal: spy.signal });
  updateActive();

  /* Close mobile drawer on link click */
  tocList.querySelectorAll('a').forEach(function (a) {
    a.addEventListener('click', function () {
      var nav = document.querySelector('page-toc, nav.toc');
      if (nav) nav.classList.remove('open');
    });
  });
}

/* ============ Page rail — landmarks on the progress strip ============ *
 * The progress bar knew how far down the page you were and nothing
 * else. The rail adds the two things a reader of a long document keeps
 * asking for: the shape of the page, and a way back to the figure they
 * remember seeing.
 *
 * Coordinates. A mark sits at `elementTop / maxScroll`, the same scale
 * the fill uses, so the fill edge reaches a mark at exactly the moment
 * that landmark arrives at the top of the viewport. Anything inside the
 * final viewport-height maps past 1 and clamps — unavoidable with this
 * mapping, and the alternative (measuring against scrollHeight) makes
 * the fill start at a non-zero width, which reads as broken.
 */

// What earns a dot. Plain <pre> deliberately does not: code is dense in
// a technical page and marking every block turns the rail into a dotted
// line, which is the "annoying" failure this is trying to avoid.
// `oku-annotated-code` IS here — that one is a figure, not an aside.
// selector · label · shape. The shape is what the reader sees; the
// label is what the tooltip says. Five shapes, not eleven, because a
// 4px mark can carry a silhouette and cannot carry an alphabet:
//   bar     headings — the page's own divisions, three thicknesses
//   square  a table: a grid of cells you read one at a time
//   round   a chart: something plotted on an axis
//   angle   a diagram: a topology, a square turned off its axis
//   hollow  every other figure — recognisably a figure, recognisably
//           not one of the three above
// The three that get a silhouette of their own are the three a reader
// hunts for by name ("where was that table"). Shapes this small are only
// half-legible at rest, which is what the hover expansion and the dock
// swell are for: the rail opens, the neighbourhood around the pointer
// grows, and the silhouettes resolve.
// ORDER IS THE PRIORITY. A figure that overlaps one already claimed is
// dropped, in either nesting direction, so whatever appears first here
// wins the position. That is what keeps a chart from being reported as
// "Example": on docs/charts.md every chart sits inside an .example-pair,
// and the pair starts a few pixels above the chart it wraps — so with
// both claiming a mark, the thinner dropped the chart and a page of 48
// charts drew no chart shape at all. Named kinds first, generic
// containers last.
/* The rail's landmark words — "Chart", "Table", "Section". Every one is
   a common noun, so as a plain string-table key it would be applied by
   the localize walk to any leaf that happens to match; on this repo's
   own docs "Charts" alone matches 18 of them. The table carries these
   under a `rail:` prefix, which no author writes, and the English word
   is the fallback rather than the key. The lookup is a variable so the
   prefix is not itself a string anyone has to translate. */
function railKind(en) {
  var key = 'rail:' + en;
  var out = okuT(key);
  return out === key ? en : out;
}

/* The presentation menu's vocabulary has the same hazard and takes the
   same answer. `Theme`, `Language`, `Light`, `Dark`, `Narrow` and `Max`
   are words an author writes — this repo's own docs write most of them
   in a table cell or a card title — and a bare table key is matched
   against the leaf text of author content. `menu:` is a prefix nobody
   types, the English word is the fallback rather than the key, and the
   lookup is built from a variable so the prefixed literal never appears
   at a call site. */
function menuWord(en) {
  var key = 'menu:' + en;
  var out = okuT(key);
  return out === key ? en : out;
}

/* The table toolbar's own words, in ONE place, keyed by the value each
   control already carries (`data-view`, `data-cells`, an option's
   `value`). Called twice, and the second call is the point: the view
   and cells buttons and the group-by options are built when the table
   is wired, and on a SERVED page that is before the string table has
   arrived — measured, the popover's own labels came out Turkish and
   every one of those came out English. Standalone inlines the table, so
   the same code was right there, which is how it looked finished. The
   popover sets them again on open, where the reader is about to read
   them. The words stay literal here so the coverage test can see them:
   it derives the required keys from the literal each call is handed,
   and a call handed a variable is one it would have to be taught. */
function okuTableWords() {
  return {
    view: okuT('View'),
    cells: menuWord('Cells'),
    table: menuWord('Table view'),
    list: menuWord('List view'),
    cards: menuWord('Cards view'),
    board: menuWord('Board view'),
    wrap: menuWord('Wrap text'),
    fit: menuWord('Fit to width'),
    nowrap: menuWord('One line'),
    none: menuWord('— no grouping —'),
    author: menuWord('Original groups'),
  };
}

var RAIL_FIGURES = [
  ['.okt-chart-grid', 'Charts', 'round'],
  ['.okt-table-wrap', 'Table', 'square'],
  ['oku-chart', 'Chart', 'round'],
  ['.bar-chart', 'Chart', 'round'],
  ['oku-diagram', 'Diagram', 'angle'],
  ['.kpi-grid', 'Figures', 'hollow'],
  ['.compare-grid', 'Comparison', 'hollow'],
  ['.step-cards', 'Steps', 'hollow'],
  ['.okt-timeline', 'Timeline', 'hollow'],
  ['oku-annotated-code', 'Annotated code', 'hollow'],
  ['oku-live-snippet', 'Snippet', 'hollow'],
  ['figure.okt-figure', 'Figure', 'hollow'],
  ['.example-pair', 'Example', 'hollow'],
  ['.okt-copy', 'Copy region', 'hollow'],
];

// How far from the pointer the swell reaches, and how much it swells.
// A dock magnifies its icons; this magnifies marks that are 3px tall,
// so the numbers are small and the falloff is a cosine — abrupt
// falloff reads as a jump when the pointer moves one pixel.
var RAIL_MAG_RADIUS_PX = 46;
// 1.6, not more. The swell only ever runs while the pointer is on the
// rail, which is also when the rail is open (12px -> 32px, marks x2), so
// the two multiply: the 9px title bar becomes 9 x 2 x 1.6 = 28.8px and
// grows downward from the top of the track. That fits the 32px open
// strip; past ~1.75 it hangs onto the page content underneath, which is
// the exact illegibility the strip is tall enough to prevent. Change
// RAIL_MAG_MAX, the open height or the open scale and the other two
// have to be re-checked against the 9px bar.
var RAIL_MAG_MAX = 1.6;

/* The stylesheet's `prefers-reduced-motion` block collapses every
   transition and animation duration, and it cannot reach this: the
   swell is a transform written from JS on every pointermove, which is
   neither. A reader who asked the OS for less movement still got a
   scale tracking their pointer.

   Read live rather than captured. A MediaQueryList's `.matches` is
   current at every read, so the predicate needs no listener to stay
   right — but a flip while marks are already swollen leaves them
   swollen until the next pointer event, so the flip also flattens
   them. */
var __okuMotionQuery =
  typeof window.matchMedia === 'function'
    ? window.matchMedia('(prefers-reduced-motion: reduce)')
    : { matches: false, addEventListener: function () {} };
function __okuReducedMotion() { return !!__okuMotionQuery.matches; }
/* The scroll behaviour to ask for. `@media (prefers-reduced-motion)`
   sets `scroll-behavior: auto !important` in the stylesheet, and per
   CSSOM-View an explicit `behavior: 'smooth'` on the call OVERRIDES the
   CSS property — so the CSS half was correct and every scripted jump
   animated anyway. Measured under `reduce`: a rail click moved through
   23 distinct positions in 24 frames. */
function __okuScrollBehavior() { return __okuReducedMotion() ? 'auto' : 'smooth'; }

// Set by buildRail so the existing rAF-throttled scroll handler can
// light the current mark without registering a second listener.
var __okuRailOnScroll = null;

/* The capsule stands between the Contents button and the corner
   cluster, and both of those move: the cluster gains a button when
   search or the warning indicator arrives, and a pinned drawer pushes
   the document — and the Contents button with it — to the right. So the
   two edges are measured rather than written down. */
function placeRail(rail) {
  var toggle = document.querySelector('page-chrome .drawer-toggle');
  var cluster = document.querySelector('.okt-chrome-cluster');
  var left = toggle ? toggle.getBoundingClientRect().right : 60;
  if (document.body.classList.contains('drawer-pinned')) {
    var nav = document.querySelector('page-nav');
    if (nav) left = Math.max(left, nav.getBoundingClientRect().right);
  }
  var right = cluster && cluster.getBoundingClientRect().width
    ? window.innerWidth - cluster.getBoundingClientRect().left : 60;
  var l = Math.round(left + 16) + 'px';
  var r = Math.round(right + 12) + 'px';
  if (rail.style.getPropertyValue('--okt-rail-left') !== l) rail.style.setProperty('--okt-rail-left', l);
  if (rail.style.getPropertyValue('--okt-rail-right') !== r) rail.style.setProperty('--okt-rail-right', r);
}

function buildRail() {
  var rail = document.getElementById('oku-rail');
  if (!rail) return;
  placeRail(rail);
  // The rail is rebuilt on every resize, render, text-scale step and
  // body resize, and the rail and its mark host outlive each build. Every
  // build used to add its nine listeners on top of the last build's, so
  // after a few rebuilds one ArrowRight was handled once per build and
  // moved focus that many marks, and one click jumped once per build.
  // The previous build's listeners go first, whatever this build does.
  if (rail._okuWiring) rail._okuWiring.abort();
  var wiring = rail._okuWiring = new AbortController();
  var on = { signal: wiring.signal };
  var onPassive = { passive: true, signal: wiring.signal };
  var host = rail.querySelector('.okt-rail-marks');
  var tip = rail.querySelector('.okt-rail-tip');
  if (!host || !tip) return;

  var doc = document.documentElement;
  var maxScroll = doc.scrollHeight - doc.clientHeight;
  rail.setAttribute('data-scrollable', maxScroll > 40 ? '1' : '0');
  var opener = rail.querySelector('.okt-rail-open');
  if (opener) opener.hidden = true;
  host.innerHTML = '';
  __okuRailOnScroll = null;
  if (maxScroll <= 40) return;

  var h1 = document.querySelector('main h1');
  // The name in the capsule is the SECTION being read, whatever mark is
  // current: a figure is a place in a section, not a place of its own.
  // The section list is every one the page has, not only the marks that
  // survived thinning, so a narrow track does not lose a name.
  var where = rail.querySelector('.okt-rail-where');
  var sections = [];
  document.querySelectorAll('main > section').forEach(function (sec) {
    var h2 = sec.querySelector('h2');
    if (!h2 || h2.classList.contains('okt-sr-only')) return;
    var t = _okuHeadingText(h2);
    if (t) sections.push({ top: sec.getBoundingClientRect().top + window.scrollY, label: t });
  });
  var title = h1 ? _okuHeadingText(h1) : '';
  var shown = null;
  function showWhere(pct) {
    // A section is the one being read once its heading is in the top
    // band of the window — the line the contents panel's scroll-spy
    // uses — not once it has scrolled off the top.
    var y = (pct / 100) * maxScroll + 150;
    var name = title;
    for (var k = 0; k < sections.length; k++) {
      if (sections[k].top <= y) name = sections[k].label; else break;
    }
    if (where && name !== shown) { where.textContent = name; shown = name; }
  }
  __okuRailOnScroll = showWhere;
  showWhere(maxScroll > 0 ? (doc.scrollTop / maxScroll) * 100 : 0);

  // A track narrower than this is a phone's: twelve ticks in a thumb's
  // width read as a barcode and no finger can pick one, so it carries
  // the fill and the number and no marks. The contents panel is the map
  // there.
  var compact = host.getBoundingClientRect().width < 200;
  rail.toggleAttribute('data-compact', compact);
  if (opener) opener.hidden = !compact;
  if (compact) return;

  // Landmarks in document order. A figure is labelled by its kind plus
  // the section holding it — "Table · C5" is what the reader is
  // actually looking for, and a caption is not always there.
  var marks = [];
  var seen = [];
  // The page title, at the top of the bar hierarchy. The rail's three
  // bar weights are h1 / h2 / h3, and without this the top weight never
  // appears on a page — the body of a markdown page starts at `##`, so
  // the only h1 is the cover's. It is worth a mark on its own terms
  // too: the leftmost tick is where the document starts.
  if (h1) {
    var htitle = _okuHeadingText(h1);
    if (htitle) {
      marks.push({ el: h1, kind: 'title', shape: 'bar', label: htitle, tipKind: railKind('Title') });
    }
  }
  document.querySelectorAll('main > section').forEach(function (sec) {
    var h2 = sec.querySelector('h2');
    var title = '';
    if (h2) {
      title = _okuHeadingText(h2);
    }
    // A section whose h2 is .okt-sr-only (an untitled TL;DR) has no
    // name to show and no shape to contribute.
    if (title && !(h2 && h2.classList.contains('okt-sr-only'))) {
      marks.push({ el: sec, kind: 'section', shape: 'bar', label: title, tipKind: railKind('Section') });
    }
    // Sub-headings get the same bar at two thirds the height. The page
    // outline is a hierarchy and the rail should show it as one —
    // otherwise a page of six sections and a page of six sections with
    // thirty sub-headings draw the same picture.
    sec.querySelectorAll(':scope > h3').forEach(function (h3) {
      var t = _okuHeadingText(h3);
      if (t) marks.push({ el: h3, kind: 'sub', shape: 'bar', label: t, tipKind: railKind('Sub-section') });
    });
    RAIL_FIGURES.forEach(function (spec) {
      sec.querySelectorAll(spec[0]).forEach(function (el) {
        // A comparison-card preview is a CLONE of a figure that already
        // has its own mark further down the page. Left in, it claims the
        // position first — `oku-chart` and `.bar-chart` outrank
        // `.compare-grid` in the list above — so the grid loses its mark
        // and the rail reports a Chart where the reader is looking at a
        // picker. Measured on this page as 49 Chart marks against 7
        // Comparison marks where there are 8 grids.
        if (el.closest('.okt-compare-preview')) return;
        // One dot per position. Overlap is rejected in BOTH nesting
        // directions — an outer container that wraps a claimed figure is
        // dropped exactly as an inner one under a claimed container is —
        // so the winner is decided by RAIL_FIGURES order, which is
        // specificity, rather than by which happens to be outermost.
        // Checking only `contains` let a wrapper claim its own mark a few
        // pixels above the figure inside it, and the thinner then dropped
        // the figure.
        for (var i = 0; i < seen.length; i++) {
          if (seen[i] === el || seen[i].contains(el) || el.contains(seen[i])) return;
        }
        seen.push(el);
        marks.push({
          el: el, kind: 'figure', shape: spec[2],
          label: title || railKind('Figure'), tipKind: railKind(spec[1]),
        });
      });
    });
  });
  if (!marks.length) return;

  marks.forEach(function (m) {
    m.top = m.el.getBoundingClientRect().top + window.scrollY;
    m.pct = Math.max(0, Math.min(100, (m.top / maxScroll) * 100));
  });
  marks.sort(function (a, b) { return a.top - b.top; });

  // Thinning. 49 landmarks across a 390px rail put marks 0px apart —
  // a smear, not a map. Sections are always placed: they ARE the shape
  // of the page, and there are few of them. Figures are placed only
  // where they clear their neighbours, and not at all on a rail too
  // narrow to separate them, where there is no pointer to hover with
  // anyway. A dropped figure always has a kept mark within a few
  // pixels of it, so nothing on the page becomes more than one screen
  // away from something the rail can reach.
  // The marks live on the track, which is the capsule less its name and
  // its number, so that is the width they are spread over.
  var railW = host.getBoundingClientRect().width || 1;
  var MIN_GAP_PX = 6;
  var FIGURES_NEED_PX = 420;
  // Two passes, not one: sections go down first and IN FULL, so a
  // figure is measured against every section rather than only the ones
  // that happen to precede it in document order. A single pass left a
  // figure sitting 1px from the next section heading.
  var placed = marks.filter(function (m) { return m.kind === 'section'; });
  // Title, then sub-headings, then figures, each measured against
  // everything already down. Priority is the order of the page's own
  // hierarchy — except that the TITLE is thinned rather than pinned:
  // it sits at pct 0 and the first section can be a pixel behind it on
  // a short page, and of the two the section is the one nothing else
  // can reach (back-to-top already goes where the title goes).
  ['title', 'sub', 'figure'].forEach(function (kind) {
    if (kind === 'figure' && railW < FIGURES_NEED_PX) return;
    marks.forEach(function (m) {
      if (m.kind !== kind) return;
      var x = (m.pct / 100) * railW;
      for (var i = 0; i < placed.length; i++) {
        if (Math.abs((placed[i].pct / 100) * railW - x) < MIN_GAP_PX) return;
      }
      placed.push(m);
    });
  });
  placed.sort(function (a, b) { return a.top - b.top; });
  rail.setAttribute('data-marks', placed.length);
  rail.setAttribute('data-dropped', marks.length - placed.length);
  marks = placed;

  marks.forEach(function (m, i) {
    var pct = m.pct;
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'okt-rail-mark';
    btn.dataset.kind = m.kind;
    btn.dataset.shape = m.shape;
    btn.style.left = pct + '%';
    btn.tabIndex = i === 0 ? 0 : -1;
    btn.setAttribute('aria-label',
      m.tipKind ? okuT('Jump to {0} in {1}', m.tipKind, m.label) : okuT('Jump to {0}', m.label));
    btn._okuMark = m;
    btn._okuPct = pct;
    host.appendChild(btn);
  });

  var buttons = Array.prototype.slice.call(host.children);

  /* What the figure IS, in the few words that help you decide whether
     it is the one you were looking for. A rendered SVG clones inertly —
     no scripts, no custom-element lifecycle — so a chart or a diagram
     can show its actual silhouette. Everything else gets its shape as
     a number, which is the next most useful thing about a table you
     are trying to find again. */
  function tipPreview(m) {
    if (m.kind !== 'figure') return null;
    // Only the shapes that ARE an SVG get the thumbnail. A blind
    // `querySelector('svg')` found the magnifier icon inside a table's
    // own filter box and previewed that — the kit's chrome is full of
    // inline icons, and any of them will match first.
    var svg = (m.shape === 'round' || m.shape === 'angle')
      ? (m.el.tagName === 'svg' ? m.el : m.el.querySelector('svg'))
      : null;
    if (svg) {
      var box = document.createElement('div');
      box.className = 'okt-rail-tip-thumb';
      // The id has to be rewritten, not just copied. Mermaid names its
      // root and then targets that name from a <style> inside the SVG
      // and from url(#…) fills; a straight clone puts a SECOND element
      // with that id in the document, and page-chrome sits before
      // <main>, so document.getElementById would start returning the
      // thumbnail instead of the real diagram. Renaming every
      // occurrence in one pass keeps the clone self-consistent and
      // leaves the original alone.
      var markup = svg.outerHTML;
      if (svg.id) {
        var uid = 'okrail-' + (++__okuClipSeq);
        markup = markup.split(svg.id).join(uid);
      }
      var holder = document.createElement('div');
      holder.innerHTML = markup;
      var copy = holder.firstElementChild;
      if (!copy) return null;
      copy.removeAttribute('width');
      copy.removeAttribute('height');
      copy.setAttribute('preserveAspectRatio', 'xMidYMid meet');
      copy.setAttribute('aria-hidden', 'true');
      box.appendChild(copy);
      return box;
    }
    var table = m.el.matches('table') ? m.el : m.el.querySelector('table');
    if (table) {
      var rows = table.querySelectorAll('tbody tr').length;
      var cols = (table.querySelector('tr') || { children: [] }).children.length;
      return document.createTextNode(rows + ' × ' + cols);
    }
    var n = m.el.querySelectorAll('.kpi-tile, .compare-card, .step-card').length;
    return n ? document.createTextNode(n + ' items') : null;
  }

  function showTip(btn) {
    var m = btn._okuMark;
    tip.textContent = '';
    var line = document.createElement('div');
    line.className = 'okt-rail-tip-line';
    if (m.tipKind) {
      var kindEl = document.createElement('span');
      kindEl.className = 'okt-rail-tip-kind';
      kindEl.textContent = m.tipKind;
      line.appendChild(kindEl);
    }
    line.appendChild(document.createTextNode(m.label));
    tip.appendChild(line);
    var preview = tipPreview(m);
    if (preview) {
      var wrap = document.createElement('div');
      wrap.className = 'okt-rail-tip-preview';
      wrap.appendChild(preview);
      tip.appendChild(wrap);
    }
    // Place, then pull back inside the viewport. Reading the box after
    // the content is set is a forced layout, but it happens once per
    // hover and the alternative is a label that runs off the edge.
    tip.style.left = btn._okuPct + '%';
    tip.classList.add('visible');
    var r = tip.getBoundingClientRect();
    var overshootRight = r.right - (window.innerWidth - 8);
    var overshootLeft = 8 - r.left;
    if (overshootRight > 0) tip.style.left = 'calc(' + btn._okuPct + '% - ' + overshootRight + 'px)';
    else if (overshootLeft > 0) tip.style.left = 'calc(' + btn._okuPct + '% + ' + overshootLeft + 'px)';
  }
  function hideTip() { tip.classList.remove('visible'); }

  /* Dock swell. Every mark within RAIL_MAG_RADIUS_PX of the pointer
     scales by a cosine falloff — 1.0 at the edge of the radius, full at
     the pointer. Two properties make this safe where a real dock is
     not: the scale is a `transform` on the mark's ::before, so no
     layout is recomputed and no BUTTON BOX MOVES. The thing you are
     aiming at stays exactly where it was when you decided to aim at
     it — which is the failure mode of a dock that reflows, and the
     reason the brief said "without making it hard to use". */
  function magnify(clientX) {
    var reduced = __okuReducedMotion();
    for (var i = 0; i < buttons.length; i++) {
      var b = buttons[i];
      var d = Math.abs(b._okuX - clientX);
      var m = (reduced || d >= RAIL_MAG_RADIUS_PX)
        ? 1
        : 1 + (RAIL_MAG_MAX - 1) * Math.cos((d / RAIL_MAG_RADIUS_PX) * Math.PI / 2);
      if (m === b._okuMag) continue;
      b._okuMag = m;
      b.style.setProperty('--okt-mag', m.toFixed(3));
    }
  }
  function unmagnify() {
    for (var i = 0; i < buttons.length; i++) {
      buttons[i]._okuMag = 1;
      buttons[i].style.removeProperty('--okt-mag');
    }
  }

  function goTo(btn) {
    var top = btn._okuMark.el.getBoundingClientRect().top + window.scrollY;
    // 80px matches the `:target` scroll-margin, so a rail jump and an
    // anchor jump land the heading in the same place.
    window.scrollTo({ top: Math.max(0, top - 80), behavior: __okuScrollBehavior() });
  }

  // Each mark's centre in viewport coordinates, cached so the
  // pointermove handler never touches the layout. Rebuilt with the
  // rail, which already happens on resize.
  buttons.forEach(function (b) {
    var r = b.getBoundingClientRect();
    b._okuX = r.x + r.width / 2;
    b._okuMag = 1;
  });

  var magPending = false;
  var lastX = 0;
  // The swell is a hover affordance and the rail is 12px tall, so the
  // listener goes on the RAIL rather than the marks — otherwise the
  // swell only starts once you are already on a target, which is
  // backwards. `pointermove` on a fixed 12px strip is cheap, and it is
  // rAF-throttled anyway.
  rail.addEventListener('pointermove', function (e) {
    if (e.pointerType === 'touch') return;   // no hover to respond to
    lastX = e.clientX;
    if (magPending) return;
    magPending = true;
    requestAnimationFrame(function () { magPending = false; magnify(lastX); });
  }, onPassive);
  rail.addEventListener('pointerleave', unmagnify, onPassive);
  // Turning the preference on mid-session would otherwise leave
  // whatever was swollen at the moment of the flip swollen until the
  // pointer moved again.
  __okuMotionQuery.addEventListener('change', function (e) {
    if (e.matches) unmagnify();
  }, on);

  // Which mark the pointer means. Every box is a 24px target and marks
  // can sit 6px apart, so the boxes overlap and the one on top is often
  // a neighbour's: a click on a mark's own x went to the next mark. The
  // nearest centre wins instead, from the x the swell already caches,
  // so the hit test reads no layout.
  function markNearest(clientX) {
    var best = null, bestD = Infinity;
    for (var i = 0; i < buttons.length; i++) {
      var d = Math.abs(buttons[i]._okuX - clientX);
      if (d < bestD) { bestD = d; best = buttons[i]; }
    }
    return best;
  }
  // The label follows the same choice, and moving across one box from
  // one mark's centre to the next has to move it too: no mouseover
  // fires inside a box. Rebuilt only when the nearest mark changes.
  var tipFor = null;
  function tipFollow(b) {
    if (!b || b === tipFor) return;
    tipFor = b;
    showTip(b);
  }
  function onMark(e) { return e.target.closest ? e.target.closest('.okt-rail-mark') : null; }
  // The mark an event means. One with no position at all (a keyboard
  // click, a scripted event) means the box it was sent to; the rail is
  // never at (0, 0), so no real pointer is mistaken for one.
  function meantBy(e, btn) {
    if (!e.clientX && !e.clientY) return btn;
    return markNearest(e.clientX) || btn;
  }

  host.addEventListener('mouseover', function (e) {
    var btn = onMark(e);
    if (btn) tipFollow(meantBy(e, btn));
  }, on);
  host.addEventListener('pointermove', function (e) {
    var btn = e.pointerType !== 'touch' && onMark(e);
    if (btn) tipFollow(meantBy(e, btn));
  }, onPassive);
  host.addEventListener('mouseout', function (e) {
    if (onMark(e)) { tipFor = null; hideTip(); }
  }, on);
  host.addEventListener('focusin', function (e) {
    if (e.target.classList.contains('okt-rail-mark')) { tipFor = e.target; showTip(e.target); }
  }, on);
  host.addEventListener('focusout', function () { tipFor = null; hideTip(); }, on);
  host.addEventListener('click', function (e) {
    var btn = onMark(e);
    if (!btn) return;
    var meant = meantBy(e, btn);
    if (meant !== btn && document.activeElement === btn) {
      buttons.forEach(function (b) { b.tabIndex = -1; });
      meant.tabIndex = 0;
      meant.focus({ preventScroll: true });
    }
    goTo(meant);
  }, on);

  // Roving tabindex: the rail is one tab stop, not one per landmark.
  // Fifty extra stops at the top of every page would make the keyboard
  // path through the document worse, and the drawer already lists the
  // sections — but the figures are reachable ONLY here, so the marks
  // cannot simply be hidden from the keyboard either.
  host.addEventListener('keydown', function (e) {
    var i = buttons.indexOf(document.activeElement);
    if (i < 0) return;
    var next = null;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = buttons[i + 1];
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = buttons[i - 1];
    else if (e.key === 'Home') next = buttons[0];
    else if (e.key === 'End') next = buttons[buttons.length - 1];
    else return;
    e.preventDefault();
    if (!next) return;
    buttons.forEach(function (b) { b.tabIndex = -1; });
    next.tabIndex = 0;
    next.focus();
  }, on);

  // Current landmark = the last one the fill edge has reached. Same
  // comparison the fill itself makes, so the highlight can never
  // disagree with the bar next to it.
  var currentBtn = null;
  __okuRailOnScroll = function (pct) {
    showWhere(pct);
    var found = null;
    for (var i = 0; i < buttons.length; i++) {
      if (buttons[i]._okuPct <= pct + 0.01) found = buttons[i]; else break;
    }
    if (found === currentBtn) return;
    if (currentBtn) currentBtn.classList.remove('is-current');
    if (found) found.classList.add('is-current');
    currentBtn = found;
  };
  __okuRailOnScroll(maxScroll > 0 ? (doc.scrollTop / maxScroll) * 100 : 0);
}

// Document height moves after the rail is built — mermaid renders
// async, fonts settle, the reader flips the width toggle, a table
// switches view. Every one of those invalidates every mark position.
(function () {
  var pending = false;
  function rebuild() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(function () { pending = false; buildRail(); });
  }
  window.__okuRebuildRail = rebuild;
  window.addEventListener('resize', rebuild, { passive: true });
  window.addEventListener('oku:rendered', rebuild);
  // A text-scale step reflows the whole column and fires no resize.
  window.addEventListener('oku:text-scale-changed', rebuild);
  window.addEventListener('oku:content-width-changed', rebuild);
  if (typeof ResizeObserver === 'function') {
    document.addEventListener('DOMContentLoaded', function () {
      var ro = new ResizeObserver(rebuild);
      ro.observe(document.body);
      // The capsule's right edge is the cluster's left: a button arriving
      // there (search, the warning indicator) moves it without resizing
      // the body.
      var cluster = document.querySelector('.okt-chrome-cluster');
      if (cluster) ro.observe(cluster);
    });
  }
})();

/* ============ Chrome buttons: proximity ============ *
 * The fixed chrome buttons are the only permanently-opaque things
 * floating over the reading column. They fade to a hint and come back up
 * as the pointer approaches, per button, on the same cosine falloff the
 * rail's dock swell uses — an abrupt threshold reads as a flicker when
 * the pointer moves one pixel across it.
 *
 * Distance is to the button's BOX, not its centre: point-to-rect, zero
 * inside. A 44px box measured from its centre is already 22px "away"
 * when the pointer is on its edge, which makes a button you are about to
 * click still visibly dim.
 *
 * Nothing here changes a bounding box or a layout property — opacity
 * only, driven by a custom property the stylesheet reads. The buttons
 * stay exactly where they are, at their full hit size, at every value.
 * ------------------------------------------------------------------ */
(function () {
  // The floor. Not zero: a control the reader cannot see is a control
  // the reader cannot find, and the whole point is to quiet these, not
  // to hide them.
  var CTRL_DIM_FLOOR = 0.32;
  // How far away the fade starts. Roughly "the pointer is heading for
  // the corner" rather than "the pointer is over the button" — by the
  // time you arrive it is already at full strength.
  var CTRL_NEAR_PX = 190;

  var rects = null;
  var buttons = [];
  var pending = false;
  var px = -1e4, py = -1e4;

  // position: fixed, so a rect only moves on resize or a visual-viewport
  // shift. Cached, and the pointermove path never touches the layout.
  function measure() {
    buttons = Array.prototype.slice.call(document.querySelectorAll('.ctrl-btn'));
    rects = buttons.map(function (b) { return b.getBoundingClientRect(); });
  }

  function apply() {
    if (!rects || rects.length !== document.querySelectorAll('.ctrl-btn').length) measure();
    for (var i = 0; i < buttons.length; i++) {
      var r = rects[i];
      if (!r || !r.width) continue;
      var dx = Math.max(r.left - px, 0, px - r.right);
      var dy = Math.max(r.top - py, 0, py - r.bottom);
      var d = Math.sqrt(dx * dx + dy * dy);
      var v = d >= CTRL_NEAR_PX
        ? CTRL_DIM_FLOOR
        : CTRL_DIM_FLOOR + (1 - CTRL_DIM_FLOOR) * Math.cos((d / CTRL_NEAR_PX) * Math.PI / 2);
      buttons[i].style.setProperty('--okt-ctrl-near', v.toFixed(3));
    }
  }

  function schedule() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(function () { pending = false; apply(); });
  }

  document.addEventListener('pointermove', function (e) {
    // A touch pointer has no hover, so there is no "approaching" to
    // respond to and dimming would just make the controls harder to hit.
    // The attribute is what arms the stylesheet, so until a mouse or a
    // pen actually moves, every button stays at full opacity.
    if (e.pointerType === 'touch') return;
    if (document.body.getAttribute('data-ctrl-proximity') !== '1') {
      document.body.setAttribute('data-ctrl-proximity', '1');
      measure();
    }
    px = e.clientX; py = e.clientY;
    schedule();
  }, { passive: true });

  // Pointer left the window: nothing is being approached.
  document.addEventListener('pointerleave', function () {
    px = -1e4; py = -1e4;
    schedule();
  }, { passive: true });

  window.addEventListener('resize', function () { rects = null; schedule(); }, { passive: true });
  window.addEventListener('oku:rendered', function () { rects = null; });
  // The cluster's contents move without the button COUNT changing: the
  // warning indicator ships `display: none` and flips to visible, which
  // slides every button left of it by 60px. Watching the cluster's own
  // width catches that; the count check in apply() only catches a
  // button arriving or leaving the DOM.
  if (typeof ResizeObserver === 'function') {
    var startObserving = function () {
      var cluster = document.getElementById('oku-chrome-cluster');
      if (cluster) new ResizeObserver(function () { rects = null; }).observe(cluster);
    };
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', startObserving);
    } else {
      startObserving();
    }
  }
})();

/* ============ Copy regions: three formats from one source ============ */
/* A reader takes a region away and picks the format. All three come
   from the markdown the author wrote, re-rendered HERE into a detached
   host — reading the visible region would hand over the line-number
   gutter, the fold markers, the kit's own copy button and, when the
   region says what it replaces, the diff marks. Rendering from source
   is what makes those marks safe to draw in the first place. */

var __OKU_COPY_KEEP_ATTR = {
  a: ['href', 'title'],
  img: ['src', 'alt', 'title'],
  td: ['colspan', 'rowspan'],
  th: ['colspan', 'rowspan', 'scope'],
  ol: ['start'],
  time: ['datetime'],
};

var __OKU_COPY_BLOCK_TAGS = [
  'p', 'div', 'section', 'article', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
  'blockquote', 'ul', 'ol', 'li', 'pre', 'table', 'dl', 'dt', 'dd',
  'figure', 'figcaption', 'hr', 'aside', 'details', 'summary',
];

function __okuCopyRender(src) {
  var host = document.createElement('div');
  if (window.OkuRenderer && typeof OkuRenderer.renderMarkdownInto === 'function') {
    try {
      OkuRenderer.renderMarkdownInto(src, host, { idPrefix: 'okucopy-' });
      return host;
    } catch (e) { /* fall through to the source itself */ }
  }
  host.textContent = src;
  return host;
}

/* Semantic HTML, stripped of everything that belongs to THIS page. The
   target applies its own styles — a wiki, a doc, a mail client all do —
   so carrying `class="okt-card"` and `style="color:var(--accent)"` into
   it produces text that looks pasted in and follows no theme at all. */
function __okuCopyHtml(host) {
  var clone = host.cloneNode(true);
  Array.prototype.forEach.call(
    clone.querySelectorAll('script, style, .okt-code-bar, .copy-btn, .okt-code-gutter, .okt-sr-only'),
    function (n) { n.parentNode.removeChild(n); }
  );
  var all = [clone].concat(Array.prototype.slice.call(clone.querySelectorAll('*')));
  all.forEach(function (el) {
    var keep = __OKU_COPY_KEEP_ATTR[el.tagName.toLowerCase()] || [];
    Array.prototype.slice.call(el.attributes || []).forEach(function (at) {
      if (keep.indexOf(at.name) < 0) el.removeAttribute(at.name);
    });
  });
  // A relative href means nothing once the text is in another system.
  Array.prototype.forEach.call(clone.querySelectorAll('a[href], img[src]'), function (el) {
    var attr = el.tagName === 'IMG' ? 'src' : 'href';
    var v = el.getAttribute(attr);
    if (!v || /^([a-z][a-z0-9+.-]*:|\/\/|#)/i.test(v)) return;
    try { el.setAttribute(attr, new URL(v, document.baseURI).href); } catch (e) {}
  });
  return clone.innerHTML.trim();
}

function __okuCopyInline(el) {
  var out = '';
  Array.prototype.forEach.call(el.childNodes, function (n) {
    if (n.nodeType === 3) { out += n.nodeValue.replace(/\s+/g, ' '); return; }
    if (n.nodeType !== 1) return;
    var tag = n.tagName.toLowerCase();
    if (tag === 'br') { out += '\n'; return; }
    if (tag === 'img') { out += n.getAttribute('alt') || ''; return; }
    var inner = __okuCopyInline(n);
    if (tag === 'a') {
      var href = n.getAttribute('href') || '';
      // A bare URL as its own link text does not need repeating, and a
      // fragment names a place on THIS page, which the target has not.
      out += href && href.charAt(0) !== '#' && href !== inner.trim()
        ? inner + ' (' + href + ')'
        : inner;
      return;
    }
    out += inner;
  });
  return out.replace(/[ \t]+/g, ' ').trim();
}

function __okuCopyTsv(table) {
  var rows = [];
  Array.prototype.forEach.call(table.querySelectorAll('tr'), function (tr) {
    var cells = Array.prototype.map.call(tr.querySelectorAll('th, td'), function (c) {
      return __okuCopyInline(c).replace(/[\t\n]/g, ' ');
    });
    if (cells.length) rows.push(cells.join('\t'));
  });
  return rows.join('\n');
}

function __okuCopyHasBlockChild(el) {
  return Array.prototype.some.call(el.children, function (c) {
    return __OKU_COPY_BLOCK_TAGS.indexOf(c.tagName.toLowerCase()) >= 0;
  });
}

function __okuCopyBlock(el) {
  var tag = el.tagName.toLowerCase();
  if (tag === 'pre') return el.textContent.replace(/\s+$/, '');
  // A table read line by line is one cell per line, which is no use to
  // anyone. TSV is what a spreadsheet and a plain field both take, and
  // it is already the kit's plain form for a table.
  if (tag === 'table') return __okuCopyTsv(el);
  if (tag === 'hr') return '---';
  if (tag === 'ul' || tag === 'ol') {
    var num = parseInt(el.getAttribute('start') || '1', 10);
    var items = [];
    Array.prototype.forEach.call(el.children, function (li) {
      if (li.tagName.toLowerCase() !== 'li') return;
      var bullet = tag === 'ol' ? num++ + '. ' : '- ';
      var body = __okuCopyHasBlockChild(li) ? __okuCopyContainer(li) : __okuCopyInline(li);
      items.push(body.split('\n').map(function (line, i) {
        return (i === 0 ? bullet : '  ') + line;
      }).join('\n'));
    });
    return items.join('\n');
  }
  var quote = tag === 'blockquote' ? '> ' : '';
  if (!__okuCopyHasBlockChild(el)) {
    var text = __okuCopyInline(el);
    return text ? quote + text : '';
  }
  var inner = __okuCopyContainer(el);
  if (!quote) return inner;
  return inner.split('\n').map(function (line) { return line ? quote + line : '>'; }).join('\n');
}

function __okuCopyContainer(el) {
  var parts = [];
  Array.prototype.forEach.call(el.childNodes, function (n) {
    if (n.nodeType === 3) {
      var text = n.nodeValue.replace(/\s+/g, ' ').trim();
      if (text) parts.push(text);
    } else if (n.nodeType === 1) {
      var block = __okuCopyBlock(n);
      if (block) parts.push(block);
    }
  });
  return parts.join('\n\n');
}

function __okuCopyPlain(host) {
  return (__okuCopyHasBlockChild(host) ? __okuCopyContainer(host) : __okuCopyInline(host)).trim();
}

/* Older engines have no ClipboardItem, and rich text is the whole point
   of that button. A selection copy carries text/html for free. */
function __okuCopyBySelection(html) {
  var holder = document.createElement('div');
  holder.setAttribute('data-oku-verbatim', '');
  holder.style.cssText = 'position:fixed;left:-9999px;top:0;width:1px;overflow:hidden;';
  holder.innerHTML = html;
  document.body.appendChild(holder);
  var sel = window.getSelection();
  var saved = sel && sel.rangeCount ? sel.getRangeAt(0).cloneRange() : null;
  var ok = false;
  try {
    var range = document.createRange();
    range.selectNodeContents(holder);
    sel.removeAllRanges();
    sel.addRange(range);
    ok = document.execCommand('copy');
  } catch (e) { ok = false; }
  if (sel) {
    sel.removeAllRanges();
    if (saved) sel.addRange(saved);
  }
  // Removed in the same task. A MutationObserver callback is a
  // microtask and runs after this returns, by which time the node is
  // gone and none of the kit's own decoration passes can reach it.
  holder.parentNode.removeChild(holder);
  return ok;
}

function __okuCopyWrite(format, src) {
  var writeText = __okuClipboardWrite;
  // The author's source, verbatim. Re-serialising the DOM would give
  // back A markdown, not THE markdown, and the round trip is the whole
  // reason to offer this format.
  if (format === 'markdown') return writeText(src);

  var host = __okuCopyRender(src);
  var text = __okuCopyPlain(host);
  if (format === 'plain') return writeText(text);

  var html = __okuCopyHtml(host);
  if (window.ClipboardItem && navigator.clipboard && navigator.clipboard.write) {
    try {
      return navigator.clipboard.write([
        new ClipboardItem({
          'text/html': new Blob([html], { type: 'text/html' }),
          // Rides along so a paste into a plain field still lands. The
          // receiving application picks the flavour it can use.
          'text/plain': new Blob([text], { type: 'text/plain' }),
        }),
      ]);
    } catch (e) { /* fall through to the selection copy */ }
  }
  return __okuCopyBySelection(html)
    ? Promise.resolve()
    : Promise.reject(new Error('no rich clipboard'));
}

/* Only the ICON changes. Swapping the label would resize the button and
   move the two beside it, and a control that moves under the pointer is
   the same defect as a card that does. */
function __okuCopyFeedback(btn, ok) {
  var icon = btn.querySelector('.okt-copy-icon');
  if (icon) icon.innerHTML = ok ? ICON_CHECK : ICON_CROSS;
  btn.classList.add(ok ? 'is-copied' : 'is-failed');
  window.setTimeout(function () {
    btn.classList.remove('is-copied', 'is-failed');
    if (icon) icon.innerHTML = ICON_CLIPBOARD;
  }, 1400);
}

function wireCopyRegions(root) {
  var scope = root || document;
  Array.prototype.forEach.call(scope.querySelectorAll('.okt-copy-region'), function (region) {
    if (region._okuCopyWired) return;
    region._okuCopyWired = true;
    var holder = region.querySelector('script[type="text/x-md"]');
    var src = holder ? holder.textContent : '';
    Array.prototype.forEach.call(region.querySelectorAll('.okt-copy-btn'), function (btn) {
      if (!btn.querySelector('.okt-copy-icon')) {
        var icon = document.createElement('span');
        icon.className = 'okt-copy-icon';
        icon.innerHTML = ICON_CLIPBOARD;
        btn.insertBefore(icon, btn.firstChild);
      }
      btn.addEventListener('click', function () {
        __okuCopyWrite(btn.getAttribute('data-copy-format') || 'plain', src).then(
          function () { __okuCopyFeedback(btn, true); },
          function () { __okuCopyFeedback(btn, false); }
        );
      });
    });
  });
}

/* ---- A URL or a path in a cell breaks where a reader expects it ----
   Chrome does not break a URL at its slashes: measured on a delivered
   research tree, 31 of the 47 tables still pushed sideways past their
   column were held open by one, the widest a 99-character Wiktionary
   address drawing as a 539px line in a 4-column table. `overflow-wrap:
   anywhere` would release it and would also release every word in the
   table, which is the reader's "Fit to width" and not a default.

   So the break opportunities go where the Chicago Manual of Style puts
   them (17th ed., 14.18): after `//` and a colon, before a single
   slash, `~ . , - _ ? # %`, and on either side of `=` and `&`. `<wbr>`
   is a break opportunity with no character in it, so textContent, the
   TSV and markdown copies, a selection copied by hand and the filter
   all read the address exactly as written. A run of punctuation is
   never split — that is what keeps `https://` and `?=` whole.

   Only what is SHAPED like a path takes them. Prose `and/or` or `1/2`
   stays one word. In a code span a slash is enough, because there it
   is a separator — a route, a relative path, a MIME type. */
var OKU_URL_SHAPED = /(?:[a-z][a-z0-9+.-]*:\/\/|^www\.|^[a-z0-9-]+(?:\.[a-z0-9-]+)+\/|^\.{0,2}\/[^\/\s]+\/|^~\/)/i;

function __okuPathShaped(tok, inCode) {
  if (inCode && tok.indexOf('/') !== -1) return true;
  return OKU_URL_SHAPED.test(tok.replace(/^[\[(<"'«]+/, ''));
}

/* A word inside a PHRASE breaks at its own joints too. A phrase already
   wraps, so its min-content is its longest word, and in an exception
   message that word is an identifier: `UnsupportedOperationException:`
   held a 6-column comparison table 90px past a 746px column and pushed
   the last two columns out of sight, the defect the phrase rule exists
   to prevent. The joints are the ones a reader sees in the word — a
   camel hump, and the separators a path breaks at.

   So does a token of OKU_LONG_TOKEN characters or more on its own. At
   the reading measure a table has about 746px, and a config key
   (`spark.sql.iceberg.planning.preserve-data-grouping`, 432px), a
   package id or a snake_case name held 7 of 336 tables in a research
   tree past their column by itself. A shorter token keeps its line —
   that rule is the date's and the short identifier's, which read as one
   word and fit — and a long one with nothing to break at (a digest) is
   what the reader's Fit to width is for. */
var OKU_LONG_TOKEN = 20;

function __okuWordJoints(s) {
  var at = __okuPathBreaks(s);
  for (var i = 1; i < s.length; i++) {
    if (/\p{Lu}/u.test(s[i]) && /\p{Ll}/u.test(s[i - 1]) && at.indexOf(i) === -1) at.push(i);
  }
  return at.sort(function (a, b) { return a - b; });
}

function __okuPathBreaks(s) {
  var at = [];
  var word = /[\p{L}\p{N}]/u;
  for (var i = 1; i < s.length; i++) {
    var c = s[i], p = s[i - 1];
    if (!word.test(c) && !word.test(p)) continue;
    if (c === '/' ? s[i + 1] !== '/' : '~.,-_?#%=&'.indexOf(c) !== -1) at.push(i);
    else if (':=&'.indexOf(p) !== -1 || (p === '/' && s[i - 2] === '/')) at.push(i);
  }
  return at;
}

/* Returns true when it inserted anything, so the caller can let a code
   span that was held to one line take the breaks it now carries. */
function __okuBreakPaths(root) {
  var nodes = [];
  // Text a later pass reads back as source is not prose: a diagram's
  // holder, a block Prism rewrites from its own text, a drawing.
  var walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: function (t) {
      return t.parentElement && t.parentElement.closest('script, style, pre, textarea, svg, noscript')
        ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
    }
  });
  var n;
  while ((n = walk.nextNode())) nodes.push(n);
  var any = false;
  nodes.forEach(function (node) {
    var inCode = !!(node.parentElement && node.parentElement.closest('code'));
    var inPhrase = !!(node.parentElement && node.parentElement.closest('code[data-oku-phrase]'));
    var parts = node.nodeValue.split(/(\s+)/);
    var frag = null;
    parts.forEach(function (tok, k) {
      var at = (k % 2 === 1 || !tok) ? []
        : inPhrase ? __okuWordJoints(tok)
        : __okuPathShaped(tok, inCode) ? __okuPathBreaks(tok)
        : tok.length >= OKU_LONG_TOKEN ? __okuWordJoints(tok) : [];
      if (!at.length && !frag) return;
      if (!frag) {
        frag = document.createDocumentFragment();
        if (k) frag.appendChild(document.createTextNode(parts.slice(0, k).join('')));
      }
      var from = 0;
      at.forEach(function (i) {
        frag.appendChild(document.createTextNode(tok.slice(from, i)));
        frag.appendChild(document.createElement('wbr'));
        from = i;
      });
      frag.appendChild(document.createTextNode(tok.slice(from)));
    });
    if (!frag) return;
    node.parentNode.replaceChild(frag, node);
    any = true;
  });
  return any;
}

/* ---- A live table, in the two shapes a reader takes it away in ----
   Filtered-out rows and group headers are chrome, not data, so neither
   format carries them: the clipboard holds what the reader is looking
   at. Both come off ONE reading of the table, because a spreadsheet
   copy and a pull-request copy that disagree about which rows are in
   the table is worse than either being wrong on its own. */
function __okuCellText(cell) {
  return (cell.textContent || '').trim().replace(/\s+/g, ' ');
}

function __okuTableData(table) {
  var head = [];
  var align = [];
  Array.prototype.forEach.call(table.querySelectorAll('thead th'), function (th) {
    head.push(__okuCellText(th));
    // The GFM parser writes the column alignment as an inline style, so
    // reading it back is what makes the copy round-trip.
    align.push(th.style.textAlign || '');
  });
  var rows = [];
  Array.prototype.forEach.call(table.querySelectorAll('tbody tr'), function (tr) {
    if (tr.classList.contains('group-header') ||
        tr.classList.contains('okt-row-hidden') ||
        tr.hidden) return;
    var cells = Array.prototype.map.call(tr.cells, __okuCellText);
    if (cells.length) rows.push(cells);
  });
  return { head: head, rows: rows, align: align };
}

function __okuTableTsv(table) {
  var d = __okuTableData(table);
  return [d.head.join('\t')]
    .concat(d.rows.map(function (r) { return r.join('\t'); }))
    .join('\n');
}

/* GFM. The pipe is the delimiter, so a pipe inside a cell is escaped the
   way GitHub documents it; and every row is padded to the widest one,
   because a row with fewer cells than the header silently drops its
   tail and a row with more ends the table early. */
function __okuTableMarkdown(table) {
  var d = __okuTableData(table);
  var width = d.rows.reduce(function (n, r) { return Math.max(n, r.length); }, d.head.length);
  if (!width) return '';
  var row = function (cells) {
    var out = cells.slice(0, width).map(function (s) { return String(s).replace(/\|/g, '\\|'); });
    while (out.length < width) out.push('');
    return '| ' + out.join(' | ') + ' |';
  };
  var rule = [];
  for (var i = 0; i < width; i++) {
    var a = d.align[i];
    rule.push(a === 'center' ? ':---:' : a === 'right' ? '---:' : a === 'left' ? ':---' : '---');
  }
  var lines = [row(d.head), '| ' + rule.join(' | ') + ' |'];
  d.rows.forEach(function (r) { lines.push(row(r)); });
  return lines.join('\n');
}

/* One writer for both buttons, so the failure path is the same one.
   The pre-clipboard-API branch used to report nothing at all — a reader
   on a file:// page clicked and could not tell whether it had worked. */
function __okuTableCopy(btn, text) {
  var flash = function (cls) {
    btn.classList.add(cls);
    window.setTimeout(function () { btn.classList.remove(cls); }, 1200);
  };
  __okuClipboardWrite(text).then(
    function () { flash('okt-flash-ok'); },
    function () { flash('okt-flash-fail'); }
  );
}

/* Every plain-text copy in the kit goes through here. `navigator.clipboard`
   exists only in a secure context, so a site served over plain http on a
   LAN name or address has none: the code blocks drew no copy button at
   all, and the path, chip, chart and rebuild buttons drew one that did
   nothing when pressed. A selected textarea and `execCommand('copy')`
   still work there. Resolves when one of the two copied, rejects when
   neither did, so every caller can show the reader which it was. */
function __okuClipboardWrite(text) {
  var bySelection = function () {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.cssText = 'position:fixed;opacity:0;left:-9999px;top:0;';
    document.body.appendChild(ta);
    var active = document.activeElement;
    ta.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    if (active && active !== document.body && typeof active.focus === 'function') {
      try { active.focus({ preventScroll: true }); } catch (e2) { /* gone */ }
    }
    return ok ? Promise.resolve() : Promise.reject(new Error('copy refused'));
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    return navigator.clipboard.writeText(text).catch(bySelection);
  }
  return bySelection();
}

/* ============ Reading aids: progress, back-to-top, copy-btn, glossary ============ */
// The once-only globals (scroll + keydown listeners) are registered the
// first time initReadingAids runs; subsequent calls only re-scan the DOM
// for new <pre> blocks needing copy buttons. Without this guard, every
// renderer-rendered event would attach a duplicate scroll + keydown
// closure that can't be removed.
var __okuAidsInited = false;

// Monotonic counter behind every per-instance SVG id the kit mints.
// SVG url(#…) references are document-scoped, so two charts sharing an
// id silently point at the same element.
var __okuClipSeq = 0;

function initReadingAids() {
  wireCopyRegions();
  if (!__okuAidsInited) {
    __okuAidsInited = true;

    /* Progress bar + back-to-top */
    (function () {
      var bar = document.getElementById('progress-bar');
      var btt = document.querySelector('.back-to-top');
      var pctEl = document.querySelector('.okt-rail-pct');
      var ticking = false;
      var fmt = null, fmtLang = null, said = null;
      function update() {
        var h = document.documentElement;
        var max = h.scrollHeight - h.clientHeight;
        var pct = max > 0 ? (h.scrollTop / max) * 100 : 0;
        if (bar) bar.style.width = pct + '%';
        if (pctEl) {
          // The page's own number format: `%33` in Turkish, `33%` in
          // English. Rebuilt only when the language changes.
          var lang = h.lang || 'en';
          if (lang !== fmtLang) {
            try { fmt = new Intl.NumberFormat(lang, { style: 'percent', maximumFractionDigits: 0 }); }
            catch (e) { fmt = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 0 }); }
            fmtLang = lang;
          }
          var text = fmt.format(Math.min(100, Math.max(0, Math.round(pct))) / 100);
          if (text !== said) { pctEl.textContent = text; said = text; }
        }
        if (btt) btt.classList.toggle('visible', h.scrollTop > 600);
        // Same number drives the rail's current mark, so the highlight
        // and the fill edge can never disagree.
        if (__okuRailOnScroll) __okuRailOnScroll(pct);
        ticking = false;
      }
      window.addEventListener('scroll', function () {
        if (!ticking) { window.requestAnimationFrame(update); ticking = true; }
      }, { passive: true });
      update();
    })();

    /* Escape closes mobile TOC */
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        var nav = document.querySelector('page-toc, nav.toc');
        if (nav) nav.classList.remove('open');
      }
    });
  }

  /* Wrap every <pre> in an .okt-pre-host: first the block's row
     (`.okt-code-bar`: language label, then wrap and copy), then the pre.
     Over the pre's corner the buttons covered the first line of code
     (the owner, 2026-12-08); inside the pre they scrolled away with it.
     CLAUDE.md, test_code_controls_cover_no_code.py. */
  function _hdtEnsurePreHost(pre) {
    if (!pre || !pre.parentNode) return pre.parentNode;
    var parent = pre.parentNode;
    if (parent.classList && parent.classList.contains('okt-pre-host')) return parent;
    // Skip pres that belong to a Custom Element rendering its own
    // toolbar (charts, diagrams, snippets, tooltip popovers).
    if (pre.closest('oku-chart, oku-diagram, oku-snippet, .oku-tooltip')) return parent;
    var host = document.createElement('div');
    host.className = 'okt-pre-host';
    var bar = document.createElement('div');
    bar.className = 'okt-code-bar';
    parent.insertBefore(host, pre);
    host.appendChild(bar);
    host.appendChild(pre);
    // A label stamped before the host existed moves into the row.
    var pill = pre.querySelector(':scope > .okt-code-lang');
    if (pill) bar.insertBefore(pill, bar.firstChild);
    return host;
  }

  /* Copy-to-clipboard on every <pre> block — re-runs safely; already
     guarded by `if (pre.querySelector('.copy-btn')) return`. Icon-only
     (clipboard → checkmark on success → cross on failure). */
  (function () {
    document.querySelectorAll('pre').forEach(function (pre) {
      // Skip pres inside Custom Elements that render their own
      // toolbar (charts, diagrams, snippets, tooltip popovers). The
      // closest() check inside _hdtEnsurePreHost already bails by
      // returning the original parent without wrapping; detect that
      // case here and skip attaching the copy button.
      if (pre.closest('oku-chart, oku-diagram, oku-snippet, .oku-tooltip')) return;
      var host = _hdtEnsurePreHost(pre);
      if (!host) return;
      var bar = host.querySelector(':scope > .okt-code-bar');
      if (!bar || bar.querySelector(':scope > .copy-btn')) return;
      var btn = document.createElement('button');
      btn.className = 'copy-btn';
      btn.type = 'button';
      btn.innerHTML = ICON_CLIPBOARD;
      btn.title = 'Copy code to clipboard';
      btn.setAttribute('aria-label', 'Copy code to clipboard');
      bar.appendChild(btn);
      btn.addEventListener('click', function () {
        var code = pre.querySelector('code');
        // What the reader wants is the PROGRAM, and by click time the
        // code element may hold more than that. <oku-annotated-code>
        // puts its marker chips and its hover tooltips — the full
        // annotation prose — inside <code>, so textContent handed over
        // the commentary interleaved with the source and what got
        // pasted did not parse. An element that knows its own source
        // publishes it; everything else reads the DOM as before.
        var owner = pre.closest('[data-oku-copy-source]');
        var text = (owner && typeof owner._okuCopyText === 'string')
          ? owner._okuCopyText
          : (code ? code.textContent : pre.textContent);
        __okuClipboardWrite(text).then(function () {
          btn.innerHTML = ICON_CHECK;
          btn.classList.add('copied'); btn.classList.remove('error');
          setTimeout(function () {
            btn.innerHTML = ICON_CLIPBOARD;
            btn.classList.remove('copied');
          }, 1500);
        }).catch(function () {
          btn.innerHTML = ICON_CROSS;
          btn.classList.add('error'); btn.classList.remove('copied');
          setTimeout(function () {
            btn.innerHTML = ICON_CLIPBOARD;
            btn.classList.remove('error');
          }, 1500);
        });
      });
    });
  })();

  /* Expand affordance on content images. Hover reveals a small chip at
     the image's top-right; click opens the image in the shared lightbox
     overlay. Skip images inside hosts that own their own expand path
     (charts, diagrams, tooltips, custom snippets). */
  (function () {
    if (!window.__okuLightbox) return;
    var main = document.querySelector('#main-content') || document.body;
    main.querySelectorAll('img').forEach(function (img) {
      if (img.dataset.hdtExpandBound === '1') return;
      if (img.closest('oku-chart, oku-diagram, oku-snippet, .oku-tooltip, .okt-lightbox, page-chrome, page-nav, page-toc')) return;
      if (img.width && img.width < 80) return;   // skip tiny inline glyphs
      img.dataset.hdtExpandBound = '1';
      // Wrap the image in a host so the chip can absolute-position over it.
      var host = document.createElement('span');
      host.className = 'okt-img-host';
      img.parentNode.insertBefore(host, img);
      host.appendChild(img);
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'okt-img-expand';
      btn.innerHTML = ICON_EXPAND;
      btn.title = 'Expand image';
      btn.setAttribute('aria-label', 'Expand image');
      host.appendChild(btn);
      btn.addEventListener('click', function () {
        var big = document.createElement('img');
        big.src = img.currentSrc || img.src;
        big.alt = img.alt || '';
        big.className = 'okt-lightbox-img';
        __okuLightbox.open(big, { title: img.alt || 'Expanded image' });
      });
    });
  })();

  /* Wrap toggle on every <pre> — same shape as copy button, sits to its
     left in the block's row. Toggles a per-block .okt-wrap class on the <pre>; CSS flips
     white-space: pre → pre-wrap and the horizontal scrollbar away.
     State is per-block on purpose: wrapping a 200-character SQL query
     to read it shouldn't also wrap a tight CSS sample on the same page. */
  (function () {
    document.querySelectorAll('pre').forEach(function (pre) {
      // Skip blocks inside hosts that own their own toolbar (charts,
      // diagrams, live snippets, tooltips).
      if (pre.closest('oku-chart, oku-diagram, oku-snippet, .oku-tooltip')) return;
      var host = _hdtEnsurePreHost(pre);
      if (!host) return;
      var bar = host.querySelector(':scope > .okt-code-bar');
      if (!bar || bar.querySelector(':scope > .okt-wrap-btn')) return;
      var btn = document.createElement('button');
      btn.className = 'okt-wrap-btn';
      btn.type = 'button';
      btn.innerHTML = ICON_WRAP;
      btn.title = 'Toggle line wrapping';
      btn.setAttribute('aria-label', 'Toggle line wrapping');
      btn.setAttribute('aria-pressed', 'false');
      // Left of copy, which is injected first.
      bar.insertBefore(btn, bar.querySelector(':scope > .copy-btn'));
      btn.addEventListener('click', function () {
        var wrapped = pre.classList.toggle('okt-wrap');
        btn.classList.toggle('active', wrapped);
        btn.setAttribute('aria-pressed', wrapped ? 'true' : 'false');
      });
    });
  })();

  /* Prism syntax highlight — lazy CDN load; only triggers if at least
     one `<code class="language-...">` block exists on the page. The
     per-block line-wrap + fold pass is registered as a Prism
     `complete` hook (see __prismLoader.load) so it fires AFTER each
     block's final highlight, not before — the autoloader replaces
     innerHTML asynchronously and races a then() chain. */
  if (typeof __prismLoader !== 'undefined') {
    // Line numbers and brace folds are LOCAL features — nothing about
    // numbering a line needs a grammar fetched from a CDN. They were
    // reachable only through Prism's `complete` hook, so a page opened
    // without that CDN lost the gutter on every block declaring a
    // language. Measured on dist/standalone/docs/charts.html with the
    // network blocked: 51 code blocks, 0 gutters — and a standalone
    // file is the artifact that exists FOR offline reading.
    //
    // Sweep however the load settles, and again on a timer for the case
    // where it never settles at all. Prism arriving afterwards is safe:
    // it rewrites innerHTML from textContent and _hdtAfterPrismHighlight
    // re-wraps, which is the same self-healing path a second Prism pass
    // already takes.
    __prismLoader.highlightAll().then(_okuWrapPendingCodeBlocks, _okuWrapPendingCodeBlocks);
    setTimeout(_okuWrapPendingCodeBlocks, PRISM_FALLBACK_MS);
  }

  /* Line-number gutter on every <pre><code>. The gutter is an absolute-
     positioned sibling that lives inside the <pre> but BEFORE the
     <code>, so Prism's token rewriting (which touches <code>.innerHTML
     only) doesn't disturb it. user-select:none + pointer-events:none
     keep numbers out of copy-paste and out of click flow. Idempotent
     via data-okt-numbered. */
  document.querySelectorAll('pre:not([data-okt-numbered])').forEach(function (pre) {
    if (pre.closest('.oku-tooltip, oku-chart, oku-diagram, oku-snippet')) return;
    var code = pre.querySelector(':scope > code');
    if (!code) return;
    var text = code.textContent || '';
    // Trim trailing newline so the very last empty line doesn't get a number.
    if (text.endsWith('\n')) text = text.slice(0, -1);
    var lineCount = text.length ? text.split('\n').length : 1;
    if (lineCount < 1) return;
    pre.setAttribute('data-okt-numbered', '1');
    pre.classList.add('okt-line-numbered');
    // No standalone gutter element — number + fold cells are injected
    // into each per-line span by _hdtWrapCodeLines. This makes line
    // numbers ride along with their code line when word-wrap is on
    // (which absolute-positioned gutters cannot do).
  });
  // Code blocks that have no language-* class (and so never trigger
  // the Prism `complete` hook) still get line-wrapping so folds can
  // match anything brace-shaped that lands in them. Defer to the next
  // tick so the gutter pass above has finished attaching.
  setTimeout(function () {
    document.querySelectorAll('pre.okt-line-numbered:not([data-okt-lines-wrapped])').forEach(function (pre) {
      var code = pre.querySelector(':scope > code');
      if (!code) return;
      // Skip blocks Prism is responsible for — the hook will handle them.
      if (/language-[\w-]+/.test(code.className)) return;
      pre.setAttribute('data-okt-lines-wrapped', '1');
      _hdtWrapCodeLines(code);
    });
  }, 0);

  /* A long table keeps its column labels in view. Every thead th is
     `position: sticky`, and a sticky element sticks to its nearest
     SCROLL CONTAINER — which `.okt-table-scroll` is, since
     `overflow-x: auto` makes y a scroll axis too. So the header was
     pinned to a box that grows with the table and never scrolls, and
     the labels left with the first row. Two answers, by width:

     - A table that fits its column does not need the scroll container.
       `data-fit="1"` lifts it (CSS) and the header sticks to the
       viewport natively. Nothing else runs.
     - A wider table keeps the container, because the rows still have to
       scroll sideways, and gets a GHOST: a clone of the thead placed
       before the box, sticky on its own, sized cell by cell from the
       real one and scrolled in step with the box, both ways. It is hidden
       and untouchable until it is measured stuck above the real header,
       so at rest the author's header takes the pointer. A click on the
       stuck ghost is forwarded to the real cell, which is what sorts.

     Widths are copied from computed style rather than from rects: the
     reading column is `zoom`ed by the text-scale control, and a rect is
     in viewport px while a style width is in the zoomed box's own px.
     Held by browser/test_sticky_table_header.py. */
  function wireStickyHead(wrap, scroll, table) {
    if (!table.tHead || typeof ResizeObserver !== 'function') return;
    var ghost = document.createElement('div');
    ghost.className = 'okt-table-ghost';
    ghost.setAttribute('aria-hidden', 'true');
    ghost.hidden = true;
    // A `display: table` div, not a <table>: a second table in the wrap
    // is the one every `querySelector('table')` finds first.
    var ghostTable = document.createElement('div');
    ghost.appendChild(ghostTable);
    wrap.insertBefore(ghost, scroll);

    function syncGhost() {
      if (ghost.hidden) return;
      var head = table.tHead;
      if (!head) return;
      // Every real cell is measured before anything is written: measuring
      // each after writing the previous copy laid the document out three
      // times per header cell.
      var real = head.querySelectorAll('th, td');
      var sizes = Array.prototype.map.call(real, function (cell) {
        var cs = getComputedStyle(cell);
        // Auto layout sized the real column from this very label, so
        // the copied width is the label's width to the last fraction,
        // and a fraction lost in the copy wraps the label onto a second
        // line. A cell that rendered on one line is told not to wrap;
        // one that already wraps keeps the same width and wraps alike.
        var lines = (cell.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom)) / parseFloat(cs.lineHeight);
        return { width: cs.width, height: cs.height, nowrap: lines < 1.5 };
      });
      var tableWidth = getComputedStyle(table).width;
      var h = getComputedStyle(head).height;
      var clone = head.cloneNode(true);
      Array.prototype.forEach.call(clone.querySelectorAll('[id]'), function (el) { el.removeAttribute('id'); });
      Array.prototype.forEach.call(clone.querySelectorAll('[tabindex], button'), function (el) { el.setAttribute('tabindex', '-1'); });
      var copy = clone.querySelectorAll('th, td');
      for (var i = 0; i < sizes.length && i < copy.length; i++) {
        copy[i].style.width = sizes[i].width;
        copy[i].style.height = sizes[i].height;
        if (sizes[i].nowrap) copy[i].style.whiteSpace = 'nowrap';
      }
      ghostTable.innerHTML = '';
      ghostTable.appendChild(clone);
      ghostTable.style.width = tableWidth;
      ghost.style.height = h;
      ghost.style.marginBottom = '-' + h;
      ghost.scrollLeft = scroll.scrollLeft;
      syncStuck();
    }
    function syncStuck() {
      // A table in a viewed markdown file goes away with the file, and a
      // listener on the document would not. Released on the first scroll
      // after — the same rule the column grabber follows for its pair.
      if (!wrap.isConnected) { release(); return; }
      var head = table.tHead;
      if (!head) return;
      var stuck;
      if (ghost.hidden) {
        // The fitting table's own header is stuck to the viewport. At
        // rest it sits at the top of its table; pinned, it is below it.
        // Measured on a CELL, never on the <thead>: `position: sticky`
        // is on the `th`, and when a cell is pinned Chrome leaves the
        // section box where the flow put it — the thead's rect read
        // -1256 in the same frame its cells read 12, so a comparison
        // against the section says "not stuck" at every scroll offset.
        var cell = head.querySelector('th');
        stuck = !!cell && cell.getBoundingClientRect().top > table.getBoundingClientRect().top + 0.5;
      } else {
        // In flow the ghost sits exactly over the real thead; stuck, it
        // is below it. No offset or zoom to know — any scrollport.
        stuck = ghost.getBoundingClientRect().top > head.getBoundingClientRect().top + 0.5;
        if (stuck) ghost.dataset.stuck = '1'; else delete ghost.dataset.stuck;
      }
      // Both mechanisms raise the same shadow, off one flag on the wrap:
      // a header floating over rows that look like it needs to say so,
      // and which of the two is doing the floating is not the reader's
      // business. Held by browser/test_sticky_table_header.py.
      if (stuck) wrap.dataset.stuck = '1'; else delete wrap.dataset.stuck;
    }
    var queued = false;
    function queueSync() {
      if (queued) return;
      queued = true;
      requestAnimationFrame(function () { queued = false; syncGhost(); });
    }
    /* Where a stuck header has to park so nothing of it is covered.
       The 44px chrome buttons are fixed to the viewport and float over
       the top of the reading column; a line of prose passing under one
       is gone in a moment, but a sticky header parked under one is a
       column label the reader never sees. Measured on this repo's own
       table page: at 1100px the search button covers the last column,
       and at 760px and below the Contents button covers the first and
       the search and menu buttons cover the last.

       Measured rather than answered with a breakpoint, because which
       buttons overlap depends on the column's width, which the reader
       sets. The loop runs a few times because dropping below one box
       can land under another; four passes is more than the one row of
       chrome this kit draws will ever need. */
    function chromeFloor() {
      var box = scroll.getBoundingClientRect();
      var rail = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--okt-rail-h')) || 0;
      var floor = rail;
      var chrome = document.querySelectorAll('.ctrl-btn, .okt-chrome-cluster, .okt-rail');
      for (var pass = 0; pass < 4; pass++) {
        var moved = false;
        for (var i = 0; i < chrome.length; i++) {
          var cs = getComputedStyle(chrome[i]);
          if (cs.position !== 'fixed' || cs.display === 'none' || cs.visibility === 'hidden') continue;
          var r = chrome[i].getBoundingClientRect();
          // Zero-sized, off to one side, or below where the header
          // parks — none of those can cover a label.
          if (r.width <= 0 || r.right <= box.left || r.left >= box.right) continue;
          if (r.bottom <= floor || r.top > floor + headHeight()) continue;
          floor = r.bottom + 4;
          moved = true;
        }
        if (!moved) break;
      }
      return floor;
    }
    function headHeight() {
      var head = table.tHead;
      return head ? head.getBoundingClientRect().height : 0;
    }
    /* Measure in the callback, write in the next frame, and only what
       changed.

       Both writes below invalidate layout: the custom property is the
       ghost's `top`, and `data-fit` switches the scroller's overflow.
       Making them from inside a ResizeObserver callback is how a page
       comes to tell its reader `ResizeObserver loop completed with
       undelivered notifications` — a callback resizing something the
       same delivery pass has already visited leaves the browser to
       defer the rest to the next frame, and it says so on the window.
       Deferring the write puts it outside the pass; skipping an
       unchanged one means most deliveries write nothing at all.
       Measured on a delivered 31-table page, a load plus four
       resizes: 155 `--okt-sticky-top` writes of which 62 set the value
       already there, and 93 `data-fit` writes of which 91 did. */
    var lastTop = '';
    function measureFit() {
      var top = chromeFloor() + 'px';
      if (top !== lastTop) {
        lastTop = top;
        wrap.style.setProperty('--okt-sticky-top', top);
      }
      var fits = table.getBoundingClientRect().width <= scroll.getBoundingClientRect().width + 1;
      var want = fits ? '1' : '0';
      if (scroll.dataset.fit !== want) scroll.dataset.fit = want;
      if (ghost.hidden !== fits) {
        ghost.hidden = fits;
        if (!fits) syncGhost();
      } else if (!fits) {
        queueSync();
      }
    }
    var measureQueued = false;
    function queueMeasure() {
      if (measureQueued) return;
      measureQueued = true;
      requestAnimationFrame(function () {
        measureQueued = false;
        // Same rule as syncStuck: a table in a viewed markdown file
        // goes away with the file, and the observer would not.
        if (!wrap.isConnected) { release(); return; }
        measureFit();
      });
    }
    var ro = new ResizeObserver(queueMeasure);
    ro.observe(scroll);
    ro.observe(table);
    // The chrome cluster is assembled while the page renders — search
    // arrives when its subsystem initialises — so the boxes the floor
    // is measured against are not all there at wiring time, and adding
    // one resizes nothing this observer watches.
    document.addEventListener('oku:rendered', measureFit);
    window.addEventListener('load', measureFit);
    var mo = null;
    if (typeof MutationObserver === 'function') {
      // Sort arrows, rank badges, dragged column widths, re-rendered rows
      // — anything that changes what the header says or how wide it is.
      mo = new MutationObserver(queueSync);
      mo.observe(table, { attributes: true, childList: true, characterData: true, subtree: true });
    }
    function release() {
      ro.disconnect();
      if (mo) mo.disconnect();
      document.removeEventListener('scroll', syncStuck, { capture: true });
      document.removeEventListener('oku:rendered', measureFit);
      window.removeEventListener('load', measureFit);
    }
    // Each follows the other; assigning a scrollLeft it already has fires
    // no event, so the pair settles rather than ping-pongs.
    scroll.addEventListener('scroll', function () {
      if (!ghost.hidden) ghost.scrollLeft = scroll.scrollLeft;
    }, { passive: true });
    ghost.addEventListener('scroll', function () {
      scroll.scrollLeft = ghost.scrollLeft;
    }, { passive: true });
    // Capture: the page scrolls on the document, the markdown viewer
    // on its own box, and a scroll event does not bubble.
    document.addEventListener('scroll', syncStuck, { capture: true, passive: true });
    ghost.addEventListener('click', function (e) {
      var cell = e.target.closest('th');
      if (!cell) return;
      var idx = Array.prototype.indexOf.call(ghost.querySelectorAll('th'), cell);
      var real = table.tHead.querySelectorAll('th')[idx];
      if (real) real.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, shiftKey: e.shiftKey }));
    });
  }

  /* Wide-table support: every plain <table> gets a scrollable wrapper,
     a "Table | Cards | List" view toggle, and a full-width expand button.
     Wrapper is idempotent — re-running initReadingAids leaves bound tables
     alone. Tables inside tooltips, callouts or chart/diagram elements
     are skipped. Cards and List views are only generated when the table
     has a <thead> to source keys from. */
  var unbound = document.querySelectorAll('table:not([data-okt-bound])');
  // Header cells an author made `static` (CSS makes every thead th
  // sticky), read for EVERY table before the loop writes to any: a style
  // read after a write restyles the whole document, and reading per cell
  // did that 220 times, 346 ms of a 211 KB page's load.
  var staticHeads = new Set();
  unbound.forEach(function (table) {
    table.querySelectorAll('thead th').forEach(function (th) {
      if (getComputedStyle(th).position === 'static') staticHeads.add(th);
    });
  });
  unbound.forEach(function (table) {
    if (table.closest('.okt-table-scroll, .oku-tooltip, oku-chart, oku-diagram')) return;
    table.setAttribute('data-okt-bound', '1');

    // Column-resize handles. Each <th> in the thead gets a thin
    // right-edge grabber; on drag we apply explicit widths via a
    // <colgroup> + switch the table to table-layout: fixed so the
    // browser honours them. Auto-layout stays until the FIRST drag
    // — pages where the natural sizing is fine never pay the cost.
    (function wireColResize() {
      var ths = Array.prototype.slice.call(table.querySelectorAll('thead th'));
      if (!ths.length) return;
      // Build colgroup so dragged widths have a stable place to live.
      var existingColgroup = table.querySelector('colgroup');
      if (!existingColgroup) {
        var cg = document.createElement('colgroup');
        ths.forEach(function () { cg.appendChild(document.createElement('col')); });
        table.insertBefore(cg, table.firstChild);
      }
      ths.forEach(function (th, idx) {
        if (th.querySelector(':scope > .okt-col-resize')) return;
        // A positioning context for the absolute handle. Both `relative`
        // and `sticky` qualify, so only a `static` cell is touched:
        // overriding sticky→relative would silently kill the sticky
        // header the CSS wires.
        if (staticHeads.has(th)) th.style.position = 'relative';
        var handle = document.createElement('span');
        handle.className = 'okt-col-resize';
        handle.setAttribute('aria-hidden', 'true');
        th.appendChild(handle);
        // One pair per COLUMN, bound permanently, was 14 mousemove and
        // 14 mouseup handlers on this repo's own tables page before a
        // reader had touched anything — and this pass runs again for
        // every table in a file opened in the markdown viewer, whose
        // tables then go away and leave their handlers behind. Bound on
        // press, released on release.
        // The pointer moves in client px and the column's width is read
        // in the zoomed column's own, so both are divided by its zoom.
        var dragging = false, startX = 0, startW = 0, zoom = 1, col;
        function onResizeMove(ev) {
          if (!dragging) return;
          var dx = (ev.clientX - startX) / zoom;
          var w = Math.max(48, startW + dx);
          if (col) col.style.width = w + 'px';
        }
        function onResizeUp() {
          dragging = false;
          table.classList.remove('okt-table-resizing');
          window.removeEventListener('mousemove', onResizeMove);
          window.removeEventListener('mouseup', onResizeUp);
        }
        handle.addEventListener('mousedown', function (ev) {
          ev.preventDefault();
          dragging = true;
          startX = ev.clientX;
          zoom = __okuZoomOf(th);
          startW = th.getBoundingClientRect().width / zoom;
          col = table.querySelectorAll('colgroup col')[idx];
          table.classList.add('okt-table-resizing');
          table.style.tableLayout = 'fixed';
          if (col && !col.style.width) col.style.width = startW + 'px';
          window.addEventListener('mousemove', onResizeMove);
          window.addEventListener('mouseup', onResizeUp);
        });
      });
    })();

    /* The header markup, minus the chrome the pass above put into it.
     *
     * These strings are cloned into the Cards, List and Board views as
     * key labels. Read raw, every one of them carried a trailing
     * `<span class="okt-col-resize">` — which is `position: absolute`
     * with a `static` parent there, so it resolved against
     * .okt-table-wrap and painted a full-height ew-resize bar at the
     * right edge of a view that has no columns. Dead as well as wrong:
     * a string clone carries none of the drag listeners.
     *
     * Cloned rather than read before wireColResize runs, because any
     * future header decoration has the same problem and the same fix
     * should already cover it. */
    /* A code span in a cell is one token or it is a phrase, and only
       the second one may be broken. The CSS keeps cell code on one
       line — an identifier folded mid-word to save pixels the table
       had to spare — but it said that unconditionally, so a cell
       holding an exception message drew as one 780px line, the table
       came out 1379px wide inside a 1086px scroller at a 1500px
       viewport, and the last two columns were pushed out of sight.
       Whitespace is the decidable difference, and it is a CONTENT test
       rather than a layout one: reading a rendered width here and
       feeding it back into a rule that changes widths is an
       oscillation, and this cannot start one. */
    Array.prototype.forEach.call(table.querySelectorAll('td code'), function (code) {
      if (/\s/.test((code.textContent || '').trim())) code.dataset.okuPhrase = '1';
    });
    /* A token that is a URL or a path is the exception to "one token,
       one line": it has places a reader expects it to break, and
       nowhere else to go. See __okuBreakPaths. */
    Array.prototype.forEach.call(table.querySelectorAll('td'), function (td) {
      if (!__okuBreakPaths(td)) return;
      Array.prototype.forEach.call(td.querySelectorAll('code:not([data-oku-phrase])'), function (code) {
        if (code.querySelector('wbr')) code.dataset.okuPath = '1';
      });
    });
    var headers = Array.prototype.map.call(table.querySelectorAll('thead th'), function (th) {
      var copy = th.cloneNode(true);
      Array.prototype.forEach.call(copy.querySelectorAll('.okt-col-resize'), function (n) { n.remove(); });
      // A table wired before keeps its label inside the sort button; the
      // label is what the list and card views repeat, not the control.
      Array.prototype.forEach.call(copy.querySelectorAll('.okt-sort-btn'), function (b) {
        while (b.firstChild) b.parentNode.insertBefore(b.firstChild, b);
        b.remove();
      });
      return copy.innerHTML;
    });
    var colCount = headers.length || (function () {
      var fr = table.querySelector('tr');
      return fr ? fr.children.length : 0;
    })();
    var rowEls  = Array.prototype.slice.call(table.querySelectorAll('tbody tr'));
    if (!rowEls.length) {
      rowEls = Array.prototype.slice.call(table.querySelectorAll('tr'));
    }

    /* Chip-filter columns are declared by the JSON renderer or by hand-
       authored HTML as `<th data-filter="chips" data-values="a|b|c">`.
       Cells in those columns may declare their own value set via
       `<td data-values="security|perf">` (multi-valued) — chrome.js
       reads both at init time so the chip rack and predicate use the
       same source of truth as the rendered DOM. */
    var chipCols = {};
    var chipColLabels = {};
    Array.prototype.forEach.call(table.querySelectorAll('thead th'), function (th, idx) {
      if (th.getAttribute('data-filter') !== 'chips') return;
      var raw = (th.getAttribute('data-values') || '').split('|').filter(Boolean);
      if (!raw.length) return;
      chipCols[idx] = { values: raw };
      chipColLabels[idx] = (th.textContent || '').trim();
    });
    var hasChipCols = Object.keys(chipCols).length > 0;

    /* Classify every <tr> as either a "group" header or a data "row".
       Group detection:
         - tr.classList contains 'group' / 'group-header' / 'subhead'
         - tr contains a single <th colspan="N"> spanning the table width
         - tr contains a single <td colspan="N"> spanning the table width
       Data row inherits clickability from the <tr> level so Cards / List
       views can re-create the same click/keyboard affordance:
         - tr.onclick / tr.dataset.href / tr.role / tr.tabIndex
         - or, if absent, the first <a href> inside the row */
    function classify(tr) {
      var classes = tr.className || '';
      var isGroupCls = /(^|\s)(group|group-header|subhead|table-group)(\s|$)/.test(classes);
      var cells = tr.children;
      var lone = (cells.length === 1) ? cells[0] : null;
      var spans = lone && lone.colSpan && lone.colSpan >= Math.max(1, colCount);
      var isGroup = isGroupCls || (lone && lone.tagName === 'TH' && cells.length === 1)
                                || (spans && (lone.tagName === 'TH' || lone.tagName === 'TD'));
      if (isGroup) {
        var title = lone ? lone.innerHTML : tr.innerHTML;
        return { type: 'group', title: title, classes: classes, el: tr };
      }
      var tdList = tr.querySelectorAll(':scope > td');
      if (!tdList.length) return null;
      var firstAnchor = tr.querySelector(':scope > td a[href]');
      var iv = {
        onclick: tr.getAttribute('onclick'),
        href: tr.getAttribute('data-href') || (firstAnchor ? firstAnchor.getAttribute('href') : null),
        role: tr.getAttribute('role'),
        tabindex: tr.getAttribute('tabindex'),
        target: tr.getAttribute('data-target') || (firstAnchor ? firstAnchor.getAttribute('target') : null),
        classes: classes,
      };
      var cellHtml = Array.prototype.map.call(tdList, function (td) { return td.innerHTML; });
      // Per-cell chip values from `<td data-values="a|b">`. Null entries
      // mean the cell did not declare a value set; the chip predicate
      // falls back to the stripped cell text in that case.
      var cellValues = Array.prototype.map.call(tdList, function (td) {
        var dv = td.getAttribute('data-values');
        return dv != null ? dv.split('|').filter(Boolean) : null;
      });
      // Keep a reference to the live <tr> so renderTable can preserve
      // author-attached event listeners and nested interactive content
      // by re-attaching the element (instead of cloning innerHTML).
      return { type: 'row', cells: cellHtml, cellValues: cellValues, iv: iv, el: tr };
    }

    var allClassified = rowEls.map(classify).filter(Boolean);
    var flatRows = allClassified.filter(function (e) { return e.type === 'row'; });
    var authorGroupTitles = allClassified.filter(function (e) { return e.type === 'group'; })
                                         .map(function (e) { return e.title; });
    var hasAuthorGroups = authorGroupTitles.length > 0;
    var rowCount = flatRows.length;
    var canPivot = headers.length > 0 && rowCount > 0;

    var wrap = document.createElement('div');
    // CSS-driven view switching: setting wrap.dataset.view to table/list/cards
    // (re)flows the three view containers via attribute selectors in the CSS.
    // Avoids the [hidden]-vs-display:grid conflict where the cards grid
    // remained visible behind the table.
    // Start narrow — auto-fit logic below toggles `expanded` only when the
    // table's natural width overflows the column. The first manual click
    // on the expand button pins state and stops auto-toggling.
    wrap.className = 'okt-table-wrap';
    wrap.dataset.view = 'table';
    // Every table gets every control, whatever its size. A row-count
    // threshold used to strip the filter box, the counter, the view
    // switcher, the gear and sortable columns below seven rows, on the
    // reasoning that a reader who can see every row has nothing to
    // filter. Two things were wrong with it. Sorting and column
    // configuration are useful at any size — a reader sorts three rows
    // as readily as thirty. And the toolbar is revealed by hover, so
    // on a small table there was nothing to reveal: the reader got one
    // table that answered the pointer with nothing beside others that
    // answered with six controls, and read it as the kit having lost
    // them. One shape for every table is also one fewer state to hold
    // in mind when reading this function.

    var ctrl = document.createElement('div');
    ctrl.className = 'okt-table-controls';
    // Filter input on the left, stats counter immediately after it
    // (the two are read together: "I filtered, here is what remains").
    // View order: Table → List → Cards. Stats text is purely numeric
    // ("5" or "3/5") so the visual language stays neutral across doc
    // languages.
    var filterInputHTML = canPivot ? (
      '<label class="okt-filter">' +
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.6" y2="16.6"/></svg>' +
        '<input type="search" placeholder="Filter…" aria-label="Filter table rows">' +
      '</label>'
    ) : '';
    var statsHTML = canPivot ? '<span class="okt-stats" aria-live="polite"></span>' : '';
    // Before either control is built: the group-by options read it too.
    var TW = okuTableWords();
    var groupByHTML = '';
    if (canPivot && headers.length > 1) {
      // Strip HTML tags from header text for the picker option label
      // so author-emitted <code> / inline formatting doesn't leak into
      // the dropdown choices.
      var stripHtml0 = function (s) { return String(s).replace(/<[^>]+>/g, '').trim(); };
      var opts = ['<option value="none">' + escapeXml(TW.none) + '</option>'];
      if (hasAuthorGroups) opts.push('<option value="author" selected>' + escapeXml(TW.author) + '</option>');
      // A column's name is the AUTHOR's, and the list sits inside kit
      // chrome that the page's localize pass walks — so a column named
      // `View` came back as `Görünüm` in this list on a Turkish page,
      // though the header above the column read `View`. Marked
      // verbatim; only the fallback for an unnamed column is a kit word.
      headers.forEach(function (h, i) {
        var named = stripHtml0(h);
        opts.push('<option value="' + i + '"' + (named ? ' data-oku-verbatim=""' : '') + '>' +
          escapeXml(named || menuWord('Column {0}').split('{0}').join(String(i + 1))) + '</option>');
      });
      // No visible 'Group:' label — the dropdown's first option says
      // "— no grouping —" and the aria-label gives screen readers
      // the context. Saves toolbar width on narrow viewports.
      groupByHTML =
        '<label class="okt-groupby">' +
          '<select class="okt-groupby-select" aria-label="Group by column">' + opts.join('') + '</select>' +
        '</label>';
    }
    // Compact icon-only view toggle. Each button keeps its accessible
    // label (aria-label + title) so screen readers and tooltips
    // describe what each pivot does — only the visual chrome is
    // tighter, freeing horizontal space the older Table / List /
    // Cards / Board word-buttons consumed on narrow viewports.
    var VIEW_ICONS = {
      // Table: classic grid rows + cols.
      table: '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="2" width="12" height="12" rx="1.5"/><line x1="2" y1="6" x2="14" y2="6"/><line x1="2" y1="10" x2="14" y2="10"/><line x1="8" y1="2" x2="8" y2="14"/></svg>',
      // List: stacked horizontal lines (with bullet dots).
      list:  '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="3" cy="4" r="1" fill="currentColor"/><line x1="6" y1="4" x2="14" y2="4"/><circle cx="3" cy="8" r="1" fill="currentColor"/><line x1="6" y1="8" x2="14" y2="8"/><circle cx="3" cy="12" r="1" fill="currentColor"/><line x1="6" y1="12" x2="14" y2="12"/></svg>',
      // Cards: 2×2 grid of soft-rounded tiles.
      cards: '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="2" width="5.5" height="5.5" rx="1"/><rect x="8.5" y="2" width="5.5" height="5.5" rx="1"/><rect x="2" y="8.5" width="5.5" height="5.5" rx="1"/><rect x="8.5" y="8.5" width="5.5" height="5.5" rx="1"/></svg>',
      // Board: three vertical lanes (kanban).
      board: '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="2" width="3.5" height="12" rx="1"/><rect x="6.25" y="2" width="3.5" height="9" rx="1"/><rect x="10.5" y="2" width="3.5" height="6" rx="1"/></svg>',
    };
    // The label is the WHOLE phrase. It used to be `label + ' view'`,
    // which no string table can hold and no coverage test can see.
    function viewBtnHTML(key, label, isActive) {
      return '<button data-view="' + key + '" type="button" class="okt-view-btn' +
        (isActive ? ' active' : '') + '" aria-pressed="' + (isActive ? 'true' : 'false') +
        '" aria-label="' + escapeXml(label) + '" title="' + escapeXml(label) + '">' +
        VIEW_ICONS[key] + '</button>';
    }
    var viewBtns = canPivot ? (
      '<span class="okt-view-group" role="group" aria-label="' + escapeXml(TW.view) + '">' +
        viewBtnHTML('table', TW.table, true) +
        viewBtnHTML('list',  TW.list,  false) +
        viewBtnHTML('cards', TW.cards, false) +
        viewBtnHTML('board', TW.board, false) +
      '</span>' +
      '<span class="okt-ctrl-sep" aria-hidden="true"></span>'
    ) : '';
    /* How cells wrap, as a reader's choice. The default is the rule the
       CSS already applies — a phrase wraps, a token keeps its line — and
       it is right for nearly every table. What it cannot do is fit a
       single token too long for any column (a URL, a path), and what it
       does not want is to stop a reader who would rather scan one line
       per row and scroll. So three stops, the same shape as the View row
       above it, and per table rather than per column: a control for
       every column is a table of controls.

       The author's `okt-nowrap` sets where it starts, the way
       `data-default-view` sets the view; the reader's choice lasts the
       visit, as the view's does. */
    var CELL_ICONS = {
      // Lines with a return arrow: text continues on the next line.
      wrap: '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 4h12"/><path d="M2 8h9a2.5 2.5 0 0 1 0 5H8"/><path d="M9.5 11.5 8 13l1.5 1.5"/><path d="M2 12h3"/></svg>',
      // Arrows meeting two walls: everything held between the edges.
      fit: '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 3v10"/><path d="M14 3v10"/><path d="M5 8h6"/><path d="M6.5 6.5 5 8l1.5 1.5"/><path d="M9.5 6.5 11 8l-1.5 1.5"/></svg>',
      // One line running past a dashed edge: it continues off screen.
      nowrap: '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 8h11"/><path d="M10.5 5.5 13 8l-2.5 2.5"/><path d="M11 3v1.5M11 11.5V13" stroke-width="1.2"/></svg>',
    };
    var startNowrap = table.classList.contains('okt-nowrap');
    function cellBtnHTML(key, label, isActive) {
      return '<button data-cells="' + key + '" type="button" class="okt-view-btn' +
        (isActive ? ' active' : '') + '" aria-pressed="' + (isActive ? 'true' : 'false') +
        '" aria-label="' + escapeXml(label) + '" title="' + escapeXml(label) + '">' +
        CELL_ICONS[key] + '</button>';
    }
    var cellsBtns = canPivot ? (
      '<span class="okt-cells-group" role="group" aria-label="' + escapeXml(TW.cells) + '">' +
        cellBtnHTML('wrap',   TW.wrap,   !startNowrap) +
        cellBtnHTML('fit',    TW.fit,    false) +
        cellBtnHTML('nowrap', TW.nowrap, startNowrap) +
      '</span>'
    ) : '';
    // Order: filter → stats → copy → gear → expand. The gear opens the
    // configuration popover (group-by, view mode, multi-column sort,
    // per-column filters). Filter + stats stay inline for instant
    // interaction; configuration knobs move into the popover so the
    // resting toolbar is two affordances, not seven.
    var gearBtnHTML = canPivot
      ? '<button data-cfg type="button" title="Configure table — group, view, sort, filter" aria-label="Configure table">' +
          '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>' +
        '</button>'
      : '';
    // View-buttons and group-by select stay in ctrl so the existing
    // wiring binds to live DOM nodes. They're visually hidden in
    // resting state (CSS .okt-config-stashed) and physically moved
    // into the popover on gear click, then moved back on close —
    // same nodes, same listeners.
    // Visual order after CSS reflow: filter · stats · copy · gear · expand.
    // Charts have a "Copy data (TSV)" button; tables deserve the same.
    // Reads the visible <tr>'s cells (skipping group headers), tabs
    // between cells, newlines between rows, prepends the <thead>
    // labels — paste-ready into a spreadsheet or scratch doc.
    // Two destinations, two buttons. TSV goes to a spreadsheet; GFM goes
    // to a pull request, an issue or another markdown document. One
    // button that guessed which would be wrong half the time, and a
    // menu would hide the affordance the reader came for.
    //
    // Both are the COPY glyph, because both copy. The markdown one adds
    // the format's own M inside the same sheet; it was the Markdown
    // logo mark, whose descending arrow reads as a download — the one
    // thing neither button does.
    var copyBtnHTML =
      '<button data-copy="tsv" type="button" title="Copy data (TSV)" aria-label="Copy data as TSV">' +
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M4 15V5a2 2 0 0 1 2-2h9"/></svg>' +
      '</button>' +
      '<button data-copy="md" type="button" title="Copy as Markdown" aria-label="Copy table as Markdown">' +
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M4 15V5a2 2 0 0 1 2-2h9"/><path d="M11 18v-6l3.5 3.5L18 12v6" stroke-width="1.6"/></svg>' +
      '</button>';

    ctrl.innerHTML =
      filterInputHTML +
      statsHTML +
      copyBtnHTML +
      gearBtnHTML +
      '<button data-expand type="button" aria-pressed="false" title="Toggle full-width / fit to column">' +
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="4 14 4 20 10 20"/><polyline points="20 10 20 4 14 4"/><line x1="14" y1="10" x2="20" y2="4"/><line x1="10" y1="14" x2="4" y2="20"/></svg>' +
      '</button>' +
      // Stashed area — group-by + view-toggle live here at rest but
      // visually hidden; the popover moves them into itself when open.
      '<span class="okt-config-stashed" hidden>' + viewBtns + groupByHTML + cellsBtns + '</span>';

    var scroll = document.createElement('div');
    scroll.className = 'okt-table-scroll';

    table.parentNode.insertBefore(wrap, table);
    scroll.appendChild(table);
    wrap.appendChild(ctrl);
    wrap.appendChild(scroll);
    wireStickyHead(wrap, scroll, table);

    if (canPivot) {
      function applyRowInteractivity(el, iv) {
        if (iv.classes) {
          var keep = iv.classes
            .split(/\s+/)
            .filter(function (c) { return c && !/^(group|group-header|subhead|table-group)$/.test(c); });
          if (keep.length) el.className += ' ' + keep.join(' ');
        }
        if (iv.role)               el.setAttribute('role', iv.role);
        if (iv.tabindex != null)   el.setAttribute('tabindex', iv.tabindex);
        if (iv.onclick)            el.setAttribute('onclick', iv.onclick);
        if (iv.href) {
          el.setAttribute('href', iv.href);
          if (iv.target) el.setAttribute('target', iv.target);
        }
      }

      function stripHtml(s) { return String(s).replace(/<[^>]+>/g, '').trim(); }

      // Cards + List + Board containers (rebuilt by render()).
      var cards = document.createElement('div');
      cards.className = 'okt-table-cards';
      wrap.appendChild(cards);
      var list = document.createElement('div');
      list.className = 'okt-table-list';
      wrap.appendChild(list);
      var board = document.createElement('div');
      board.className = 'okt-table-board';
      wrap.appendChild(board);

      // State
      // Multi-column sort stack: [{ col, dir }, ...]. Click toggles
      // the primary (replaces stack). Shift-click adds/toggles a
      // secondary so the reader can sort by, e.g. owner asc + days
      // desc. Empty = source order.
      var sortStack = [];
      var filterText = '';
      var tbody = table.querySelector('tbody') || table;
      // Group-by state: 'author' (use the JSON-declared groups), 'none'
      // (flat row list), or a stringified column index. Default to
      // 'author' when the JSON declared groups, else 'none'.
      var groupByCol = hasAuthorGroups ? 'author' : 'none';

      /* Collapsed-group state. Keyed by stripped group title so the
         same toggle state persists across all three views (table /
         list / cards). Collapse hides rows visually but does NOT
         affect the stats counter or the group's own count badge —
         the group is "folded", not "filtered". */
      var collapsedGroups = new Set();
      function groupKey(e) { return stripHtml(e.title); }
      function isGroupCollapsed(e) { return collapsedGroups.has(groupKey(e)); }
      function toggleGroup(e) {
        var k = groupKey(e);
        if (collapsedGroups.has(k)) collapsedGroups.delete(k);
        else collapsedGroups.add(k);
        // `renderTable` detaches every <tr> and re-appends in visible
        // order, and removing the ancestor of the focused element blurs
        // it to <body>. A reader who collapsed a group with Enter then
        // pressed Space to reopen it scrolled the page instead —
        // measured, 860px — because the key reached the document.
        var active = document.activeElement;
        var keep = active && active.classList && active.classList.contains('okt-group-chevron')
          ? active : null;
        render();
        // The row element is re-appended, not rebuilt, so the chevron
        // node survives the detach and can simply take focus back.
        if (keep && keep.isConnected) keep.focus();
      }

      /* Chip state: per-column Set<value> of currently-active chips.
         A row passes a column iff the cell's value set intersects
         the active chip set (OR within column). Columns combine with
         AND. Standard faceted-filter semantics. */
      var chipsState = {};
      Object.keys(chipCols).forEach(function (c) { chipsState[c] = new Set(); });

      function hasActiveChips() {
        for (var c in chipsState) {
          if (chipsState[c] && chipsState[c].size > 0) return true;
        }
        return false;
      }

      function cellValuesFor(e, col) {
        var declared = e.cellValues && e.cellValues[col];
        if (declared) return declared;
        // Fallback: treat the rendered cell text as a single value.
        var txt = stripHtml(e.cells[col] || '').trim();
        return txt ? [txt] : [];
      }

      function rowMatchesChips(e) {
        for (var colS in chipsState) {
          var st = chipsState[colS];
          if (!st || st.size === 0) continue;
          var vals = cellValuesFor(e, +colS);
          var ok = false;
          for (var i = 0; i < vals.length; i++) {
            if (st.has(vals[i])) { ok = true; break; }
          }
          if (!ok) return false;
        }
        return true;
      }

      function rowMatchesText(e, needle) {
        if (!needle) return true;
        return e.cells.some(function (c) { return __okuFuzzy.fold(stripHtml(c)).indexOf(needle) !== -1; });
      }

      /* Per-column filter — separate from the global text filter and
         from the chip-rack filter. Map of col-index → substring; row
         passes if every active per-column filter matches its cell. */
      var columnFilters = {};
      function rowMatchesColumnFilters(e) {
        for (var col in columnFilters) {
          if (!Object.prototype.hasOwnProperty.call(columnFilters, col)) continue;
          var needle = __okuFuzzy.fold((columnFilters[col] || '').trim());
          if (!needle) continue;
          var cellText = __okuFuzzy.fold(stripHtml(e.cells[+col] || ''));
          if (cellText.indexOf(needle) === -1) return false;
        }
        return true;
      }

      /* Build the current entry list based on groupByCol:
           - 'author' → reuse the JSON-declared groups verbatim
           - 'none'   → flat row list, no group entries
           - <colIdx> → bucket rows by their value(s) in that column
         Group entries always carry a fresh <tr class="group"> for the
         table-view path; collapse state survives across rebuilds via
         the title-based collapsedGroups Set. */
      function buildEntries() {
        if (groupByCol === 'author') return allClassified.slice();
        if (groupByCol === 'none') return flatRows.slice();
        var col = +groupByCol;
        if (!Number.isFinite(col)) return flatRows.slice();
        var buckets = new Map();
        flatRows.forEach(function (row) {
          var vals = cellValuesFor(row, col);
          var key = vals.length ? vals.join(', ') : '—';
          if (!buckets.has(key)) buckets.set(key, []);
          buckets.get(key).push(row);
        });
        // Sort group keys: numeric-aware locale compare for stable order.
        var keys = Array.from(buckets.keys()).sort(function (a, b) {
          return __okuPageCollator().compare(a, b);
        });
        var out = [];
        keys.forEach(function (k) {
          var tr = document.createElement('tr');
          tr.className = 'group';
          var th = document.createElement('th');
          th.colSpan = Math.max(1, colCount);
          th.textContent = k;
          tr.appendChild(th);
          // `title` is HTML (an author's group row is its innerHTML); a
          // group-by key is text from a cell's data-values, so it goes in
          // escaped or the card view's header parses it.
          out.push({ type: 'group', title: escapeXml(k), el: tr, classes: 'group' });
          buckets.get(k).forEach(function (r) { out.push(r); });
        });
        return out;
      }

      function hasActiveColumnFilters() {
        for (var col in columnFilters) {
          if (!Object.prototype.hasOwnProperty.call(columnFilters, col)) continue;
          if ((columnFilters[col] || '').trim()) return true;
        }
        return false;
      }
      function entriesMatchingFilter() {
        var entries = buildEntries();
        if (!filterText && !hasActiveChips() && !hasActiveColumnFilters()) return entries;
        // Folded, not lowercased: `'İzmir'.toLowerCase()` is i + a combining
        // dot, which `izmir` is not a substring of.
        var needle = filterText ? __okuFuzzy.fold(filterText) : '';
        // Keep groups whose subsequent rows have at least one match.
        var visible = entries.map(function (e) {
          if (e.type === 'row') {
            return rowMatchesText(e, needle) && rowMatchesChips(e) && rowMatchesColumnFilters(e);
          }
          return null; // groups decided below
        });
        for (var i = 0; i < entries.length; i++) {
          if (entries[i].type !== 'group') continue;
          var has = false;
          for (var j = i + 1; j < entries.length; j++) {
            if (entries[j].type === 'group') break;
            if (visible[j]) { has = true; break; }
          }
          visible[i] = has;
        }
        return entries.filter(function (_, i) { return visible[i]; });
      }

      function entriesSorted(visible) {
        if (!sortStack.length) return visible;
        // Sort rows within each group block; preserve group order.
        var out = [];
        var bucket = [];
        function compareCells(a, b) {
          for (var s = 0; s < sortStack.length; s++) {
            var entry = sortStack[s];
            var av = stripHtml(a.cells[entry.col] || '');
            var bv = stripHtml(b.cells[entry.col] || '');
            var nA = __okuPageNumber(av), nB = __okuPageNumber(bv);
            var numeric = !isNaN(nA) && !isNaN(nB);
            var cmp = numeric ? (nA - nB) : __okuPageCollator().compare(av, bv);
            if (cmp !== 0) return entry.dir * cmp;
          }
          return 0;
        }
        function flush() {
          bucket.sort(compareCells);
          bucket.forEach(function (r) { out.push(r); });
          bucket = [];
        }
        visible.forEach(function (e) {
          if (e.type === 'group') { flush(); out.push(e); }
          else bucket.push(e);
        });
        flush();
        return out;
      }

      /* Count rows that follow each group header within the visible
         window. Returns { perGroup: Map<entry, number>, visibleRows }.
         Computed once per render() so all three views agree. */
      function entryCounts(visible) {
        var perGroup = new Map();
        var visibleRows = 0;
        var cursor = null;
        visible.forEach(function (e) {
          if (e.type === 'group') {
            cursor = e;
            perGroup.set(e, 0);
          } else {
            visibleRows++;
            if (cursor) perGroup.set(cursor, perGroup.get(cursor) + 1);
          }
        });
        return { perGroup: perGroup, visibleRows: visibleRows };
      }

      function fmtGroupCount(n) {
        // Bare numeral — the badge shape (pill) carries the meaning,
        // no language token needed.
        return String(n);
      }

      /* Build (or refresh) the chrome on a source-table group <tr>:
         leading chevron toggle, trailing count badge. Idempotent so
         re-runs from render() don't pile up extra spans. The chevron
         carries the click target; the row itself is also clickable for
         a generous hit target. */
      function dressGroupRow(tr, e, n) {
        if (!tr) return;
        var cell = tr.querySelector(':scope > th, :scope > td');
        if (!cell) return;
        var chev = cell.querySelector(':scope > .okt-group-chevron');
        if (!chev) {
          chev = document.createElement('span');
          chev.className = 'okt-group-chevron';
          chev.setAttribute('role', 'button');
          chev.setAttribute('aria-label', 'Toggle group');
          chev.setAttribute('tabindex', '0');
          chev.innerHTML = '<svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 6 8 10 12 6"/></svg>';
          cell.insertBefore(chev, cell.firstChild);
          chev.addEventListener('click', function (ev) { ev.stopPropagation(); toggleGroup(e); });
          chev.addEventListener('keydown', function (ev) {
            if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); toggleGroup(e); }
          });
          tr.classList.add('okt-collapsible');
          tr.addEventListener('click', function (ev) {
            // Avoid double-fire when the chevron itself was the target.
            if (ev.target.closest('.okt-group-chevron')) return;
            toggleGroup(e);
          });
        }
        // Count badge sits between chevron and the author title so the
        // numbers line up at the same x across all group rows.
        var badge = cell.querySelector(':scope > .okt-group-count');
        if (!badge) {
          badge = document.createElement('span');
          badge.className = 'okt-group-count';
          cell.insertBefore(badge, chev.nextSibling);
        }
        badge.textContent = fmtGroupCount(n);
        var collapsed = isGroupCollapsed(e);
        tr.classList.toggle('okt-collapsed', collapsed);
        chev.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
      }

      function renderTable(visible, counts) {
        // Detach all existing rows from tbody; re-append in visible order.
        Array.prototype.slice.call(tbody.querySelectorAll(':scope > tr')).forEach(function (tr) {
          tr.parentNode.removeChild(tr);
        });
        var skip = false;
        visible.forEach(function (e) {
          if (e.type === 'group') {
            dressGroupRow(e.el, e, counts.perGroup.get(e) || 0);
            skip = isGroupCollapsed(e);
            tbody.appendChild(e.el);
          } else if (!skip && e.el) {
            tbody.appendChild(e.el);
          }
        });
      }

      function makeGroupHeader(tag, cls, e, count) {
        var h = document.createElement(tag);
        h.className = cls + ' okt-collapsible';
        var chev = document.createElement('span');
        chev.className = 'okt-group-chevron';
        chev.setAttribute('role', 'button');
        chev.setAttribute('aria-label', 'Toggle group');
        chev.setAttribute('tabindex', '0');
        chev.innerHTML = '<svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 6 8 10 12 6"/></svg>';
        var title = document.createElement('span');
        title.className = 'okt-group-title';
        title.innerHTML = e.title;
        var badge = document.createElement('span');
        badge.className = 'okt-group-count';
        badge.textContent = fmtGroupCount(count);
        // Count badge sits second (chevron, count, title) so the
        // numbers line up at the same x across rows in cards/list view.
        h.appendChild(chev);
        h.appendChild(badge);
        h.appendChild(title);
        var collapsed = isGroupCollapsed(e);
        h.classList.toggle('okt-collapsed', collapsed);
        chev.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
        chev.addEventListener('click', function (ev) { ev.stopPropagation(); toggleGroup(e); });
        chev.addEventListener('keydown', function (ev) {
          if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); toggleGroup(e); }
        });
        h.addEventListener('click', function (ev) {
          if (ev.target.closest('.okt-group-chevron')) return;
          toggleGroup(e);
        });
        return h;
      }

      function renderCards(visible, counts) {
        cards.innerHTML = '';
        var skip = false;
        visible.forEach(function (e) {
          if (e.type === 'group') {
            cards.appendChild(makeGroupHeader('div', 'okt-cards-group', e, counts.perGroup.get(e) || 0));
            skip = isGroupCollapsed(e);
            return;
          }
          if (skip) return;
          var card = document.createElement(e.iv.href ? 'a' : 'div');
          card.className = 'okt-card';
          applyRowInteractivity(card, e.iv);
          e.cells.forEach(function (cell, i) {
            if (!headers[i]) return;
            var r = document.createElement('div');
            r.className = 'okt-card-row';
            r.innerHTML =
              '<span class="okt-card-key">' + headers[i] + '</span>' +
              '<span class="okt-card-val">' + cell + '</span>';
            card.appendChild(r);
          });
          cards.appendChild(card);
        });
      }

      function renderList(visible, counts) {
        list.innerHTML = '';
        var skip = false;
        visible.forEach(function (e) {
          if (e.type === 'group') {
            list.appendChild(makeGroupHeader('h4', 'okt-list-group', e, counts.perGroup.get(e) || 0));
            skip = isGroupCollapsed(e);
            return;
          }
          if (skip) return;
          /* Each row becomes its own 2-col <table class="okt-list-card">.
             First column = header (<th scope="row">), second column = cell
             value (<td>). Makes the list view literally tabular per item
             rather than a styled definition list. */
          var inner = document.createElement('table');
          inner.className = 'okt-list-card';
          // Kit-built, so never a table for the wiring pass: unmarked,
          // the next initReadingAids run gave every card a toolbar.
          inner.setAttribute('data-okt-bound', '1');
          var tb = document.createElement('tbody');
          e.cells.forEach(function (cell, i) {
            if (!headers[i]) return;
            var rowEl = document.createElement('tr');
            var th = document.createElement('th');
            th.setAttribute('scope', 'row');
            th.innerHTML = headers[i];
            var td = document.createElement('td');
            td.innerHTML = cell;
            rowEl.appendChild(th);
            rowEl.appendChild(td);
            tb.appendChild(rowEl);
          });
          inner.appendChild(tb);
          if (e.iv.href) {
            var a = document.createElement('a');
            a.className = 'okt-list-row';
            applyRowInteractivity(a, e.iv);
            a.appendChild(inner);
            list.appendChild(a);
          } else if (e.iv.onclick || e.iv.role === 'button') {
            var btn = document.createElement('div');
            btn.className = 'okt-list-row';
            applyRowInteractivity(btn, e.iv);
            btn.appendChild(inner);
            list.appendChild(btn);
          } else {
            var wrapEl = document.createElement('div');
            wrapEl.className = 'okt-list-row okt-list-row-static';
            wrapEl.appendChild(inner);
            list.appendChild(wrapEl);
          }
        });
      }

      /* Board view — kanban-style lanes, one per unique value in the
         active group column. Lane order: (a) honor the active column's
         data-board-order attribute when column-grouping (so the author
         can declare "next, doing, done" instead of getting whichever
         value first-occurs in the rows); (b) fall back to group
         iteration order otherwise (group_by_author preserves declared
         order; bare column-grouping keeps first-occurrence). Each row
         becomes a card in its lane. When no grouping is active, the
         board collapses to a single "All" lane (still useful as a card
         flow without group rules). */
      function renderBoard(visible, counts) {
        board.innerHTML = '';
        // Bucket rows by their active group key. `visible` is the same
        // alternating [group?, row, row, group, row, ...] sequence the
        // other views consume; we just need to re-bucket it.
        var lanes = new Map();
        var currentGroup = null;
        visible.forEach(function (e) {
          if (e.type === 'group') {
            currentGroup = e;
            if (!lanes.has(e)) lanes.set(e, []);
            return;
          }
          var key = currentGroup || '__all__';
          if (!lanes.has(key)) lanes.set(key, []);
          lanes.get(key).push(e);
        });
        // Apply boardOrder when column-grouping. Unknown values keep
        // first-occurrence order at the end so the author sees them.
        var laneOrder = null;
        if (groupByCol !== 'author' && groupByCol !== 'none') {
          var colIdx = +groupByCol;
          if (Number.isFinite(colIdx)) {
            var thsB = table.querySelectorAll('thead th');
            var orderAttr = thsB[colIdx] && thsB[colIdx].getAttribute('data-board-order');
            if (orderAttr) laneOrder = orderAttr.split('|');
          }
        }
        var laneEntries = Array.from(lanes.entries());
        if (laneOrder) {
          var laneKeyTitle = function (k) {
            if (k === '__all__') return '';
            return stripHtml((k.label || k.title || k.key || '').toString()).trim();
          };
          var laneRank = function (k) {
            var i = laneOrder.indexOf(laneKeyTitle(k));
            return i === -1 ? laneOrder.length : i;
          };
          laneEntries.sort(function (a, b) { return laneRank(a[0]) - laneRank(b[0]); });
        }
        // Render each lane as a column with a header + stacked cards.
        laneEntries.forEach(function (entry) {
          var key = entry[0];
          var rows = entry[1];
          var lane = document.createElement('div');
          lane.className = 'okt-board-lane';
          var head = document.createElement('div');
          head.className = 'okt-board-lane-head';
          if (key === '__all__') {
            head.innerHTML = '<span class="okt-board-lane-title">' + escapeXml(okuT('All')) + '</span>' +
                             '<span class="okt-board-lane-count">' + rows.length + '</span>';
          } else {
            var title = (key.label || key.title || key.key || '').toString();
            head.innerHTML =
              '<span class="okt-board-lane-title">' + escapeXml(title) + '</span>' +
              '<span class="okt-board-lane-count">' + rows.length + '</span>';
          }
          lane.appendChild(head);
          var laneBody = document.createElement('div');
          laneBody.className = 'okt-board-lane-body';
          rows.forEach(function (e) {
            var card = document.createElement(e.iv.href ? 'a' : 'div');
            card.className = 'okt-board-card';
            applyRowInteractivity(card, e.iv);
            e.cells.forEach(function (cell, i) {
              if (!headers[i]) return;
              var r = document.createElement('div');
              r.className = 'okt-board-card-row';
              r.innerHTML =
                '<span class="okt-board-card-key">' + headers[i] + '</span>' +
                '<span class="okt-board-card-val">' + cell + '</span>';
              card.appendChild(r);
            });
            laneBody.appendChild(card);
          });
          lane.appendChild(laneBody);
          board.appendChild(lane);
        });
      }

      /* Stats element lives in the controls bar (right side). Updated on
         every render(); content depends on whether a filter (text or
         chips) is currently narrowing the result set. */
      var statsEl = ctrl.querySelector('.okt-stats');
      function updateStats(counts) {
        if (!statsEl) return;
        var n = counts.visibleRows;
        var filtering = !!filterText || hasActiveChips();
        // Bare numerals: "N" at rest, "N/M" while filtering, "0/M" when
        // nothing matches. Language-neutral so the doc can be TR or EN
        // without touching the kit.
        if (!filtering) {
          statsEl.textContent = String(n);
          statsEl.classList.remove('okt-stats-filtered', 'okt-stats-empty');
        } else {
          statsEl.textContent = n + '/' + rowCount;
          statsEl.classList.add('okt-stats-filtered');
          statsEl.classList.toggle('okt-stats-empty', n === 0);
        }
      }

      function updateSortIndicators() {
        var ths = table.querySelectorAll('thead th');
        for (var i = 0; i < ths.length; i++) {
          var th = ths[i];
          th.removeAttribute('aria-sort');
          th.classList.remove('okt-sort-asc', 'okt-sort-desc');
          th.removeAttribute('data-sort-rank');
          var stackIdx = -1;
          for (var s = 0; s < sortStack.length; s++) {
            if (sortStack[s].col === i) { stackIdx = s; break; }
          }
          if (stackIdx < 0) continue;
          var entry = sortStack[stackIdx];
          if (entry.dir === 1) {
            th.classList.add('okt-sort-asc');
            th.setAttribute('aria-sort', 'ascending');
          } else if (entry.dir === -1) {
            th.classList.add('okt-sort-desc');
            th.setAttribute('aria-sort', 'descending');
          }
          // Rank badge only meaningful when more than one column is
          // active — keeps the indicator quiet for the common case.
          if (sortStack.length > 1) th.setAttribute('data-sort-rank', String(stackIdx + 1));
        }
      }

      function render() {
        var v = entriesSorted(entriesMatchingFilter());
        var counts = entryCounts(v);
        renderTable(v, counts);
        renderCards(v, counts);
        renderList(v, counts);
        renderBoard(v, counts);
        updateSortIndicators();
        updateStats(counts);
        updateChipCounts();
      }

      /* Chip rack — one chip-group per filterable column. Sits between
         the controls bar and the scroll viewport so it stays visible
         while the user explores. Each chip is a toggle; clicking it
         re-renders. Count badges show "if I add this chip alone (within
         my current other-column filters), how many rows survive?" so
         the user can see whether a chip will narrow or empty results. */
      var chipsRack = null;
      if (hasChipCols) {
        chipsRack = document.createElement('div');
        chipsRack.className = 'okt-chips';
        Object.keys(chipCols)
          .sort(function (a, b) { return (+a) - (+b); })
          .forEach(function (colS) {
            var col = +colS;
            /* Two-cell layout: column 1 is the label cell, column 2 is
               the chips cell. Wrapping the chips in their own row makes
               the parent grid lay them out as a clean two-column table
               regardless of how many chips a column declares. */
            var grp = document.createElement('div');
            grp.className = 'okt-chip-group';
            grp.dataset.col = colS;
            var lbl = document.createElement('span');
            lbl.className = 'okt-chip-label';
            lbl.textContent = chipColLabels[col] + ':';
            grp.appendChild(lbl);
            var row = document.createElement('div');
            row.className = 'okt-chip-row';
            grp.appendChild(row);
            chipCols[col].values.forEach(function (v) {
              var btn = document.createElement('button');
              btn.type = 'button';
              btn.className = 'okt-chip';
              btn.dataset.value = v;
              btn.setAttribute('aria-pressed', 'false');
              var valSpan = document.createElement('span');
              valSpan.className = 'okt-chip-val';
              valSpan.textContent = v;
              var cntSpan = document.createElement('span');
              cntSpan.className = 'okt-chip-count';
              btn.appendChild(valSpan);
              btn.appendChild(cntSpan);
              btn.addEventListener('click', function () {
                var st = chipsState[col];
                if (st.has(v)) {
                  st.delete(v);
                  btn.classList.remove('active');
                  btn.setAttribute('aria-pressed', 'false');
                } else {
                  st.add(v);
                  btn.classList.add('active');
                  btn.setAttribute('aria-pressed', 'true');
                }
                grp.classList.toggle('has-active', st.size > 0);
                render();
              });
              row.appendChild(btn);
            });
            // Per-column clear button — sits with the chips; visible
            // only while any chip in the column is active.
            var clr = document.createElement('button');
            clr.type = 'button';
            clr.className = 'okt-chip-clear';
            clr.textContent = '×';
            clr.setAttribute('aria-label', 'Clear');
            clr.addEventListener('click', function () {
              chipsState[col].clear();
              grp.querySelectorAll('.okt-chip').forEach(function (b) {
                b.classList.remove('active');
                b.setAttribute('aria-pressed', 'false');
              });
              grp.classList.remove('has-active');
              render();
            });
            row.appendChild(clr);
            chipsRack.appendChild(grp);
          });
        wrap.insertBefore(chipsRack, scroll);
      }

      function updateChipCounts() {
        if (!chipsRack) return;
        // Folded, not lowercased: `'İzmir'.toLowerCase()` is i + a combining
        // dot, which `izmir` is not a substring of.
        var needle = filterText ? __okuFuzzy.fold(filterText) : '';
        // Chip counts always reflect the underlying flat row population,
        // independent of the current grouping choice — switching how
        // rows are bucketed shouldn't change what each chip represents.
        chipsRack.querySelectorAll('.okt-chip-group').forEach(function (grp) {
          var col = +grp.dataset.col;
          grp.querySelectorAll('.okt-chip').forEach(function (btn) {
            var v = btn.dataset.value;
            var count = 0;
            for (var i = 0; i < flatRows.length; i++) {
              var e = flatRows[i];
              if (!rowMatchesText(e, needle)) continue;
              // Apply chip filters for OTHER columns only — so the count
              // reflects "what happens if I toggle this chip" rather than
              // "current rows that have this value".
              var pass = true;
              for (var otherCol in chipsState) {
                if (+otherCol === col) continue;
                var st = chipsState[otherCol];
                if (!st || st.size === 0) continue;
                var ov = cellValuesFor(e, +otherCol);
                var ok = false;
                for (var k = 0; k < ov.length; k++) {
                  if (st.has(ov[k])) { ok = true; break; }
                }
                if (!ok) { pass = false; break; }
              }
              if (!pass) continue;
              var vals = cellValuesFor(e, col);
              if (vals.indexOf(v) !== -1) count++;
            }
            var cnt = btn.querySelector('.okt-chip-count');
            if (cnt) cnt.textContent = String(count);
            btn.classList.toggle('okt-chip-empty', count === 0);
          });
        });
      }

      // Bind sort on every <th> in <thead>.
      var ths = table.querySelectorAll('thead th');
      Array.prototype.forEach.call(ths, function (th, idx) {
        th.classList.add('okt-sortable');
        /* The cell stays a column header and the control is a button
           inside it, as the APG sortable table has it. `role="button"`
           on the <th> replaced the columnheader role, so a screen reader
           in table mode named no column for any cell, and `aria-sort`,
           which belongs on the header, is not allowed on a button. The
           click stays on the cell, so the whole cell is the target; the
           button carries focus, and the keydown below still owns Enter
           and Space so Shift keeps adding a secondary sort. */
        if (!th.querySelector(':scope > .okt-sort-btn')) {
          var sortBtn = document.createElement('button');
          sortBtn.type = 'button';
          sortBtn.className = 'okt-sort-btn';
          Array.prototype.slice.call(th.childNodes).forEach(function (n) {
            if (n.nodeType === 1 && n.classList.contains('okt-col-resize')) return;
            sortBtn.appendChild(n);
          });
          th.insertBefore(sortBtn, th.firstChild);
        }
        function findStackIdx() {
          for (var s = 0; s < sortStack.length; s++) {
            if (sortStack[s].col === idx) return s;
          }
          return -1;
        }
        function toggleSort(shift) {
          var existing = findStackIdx();
          if (shift) {
            // Shift-click: add or cycle a secondary sort. Each
            // subsequent column appends to the stack; clicking an
            // already-stacked column toggles asc → desc → remove.
            if (existing < 0) {
              sortStack.push({ col: idx, dir: 1 });
            } else if (sortStack[existing].dir === 1) {
              sortStack[existing].dir = -1;
            } else {
              sortStack.splice(existing, 1);
            }
          } else {
            // Plain click: collapse the stack to just this column,
            // cycling its direction independently of any prior state.
            if (existing < 0 || sortStack.length > 1) {
              sortStack = [{ col: idx, dir: 1 }];
            } else if (sortStack[0].dir === 1) {
              sortStack = [{ col: idx, dir: -1 }];
            } else {
              sortStack = [];
            }
          }
          render();
        }
        th.addEventListener('click', function (e) { toggleSort(e.shiftKey); });
        th.addEventListener('keydown', function (e) {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggleSort(e.shiftKey); }
        });
      });

      // Bind filter input.
      var filterInput = ctrl.querySelector('.okt-filter input');
      if (filterInput) {
        filterInput.addEventListener('input', function () {
          filterText = filterInput.value;
          render();
        });
      }

      // Group-by select.
      var groupBySelect = ctrl.querySelector('.okt-groupby-select');
      if (groupBySelect) {
        groupBySelect.addEventListener('change', function () {
          groupByCol = groupBySelect.value;
          // Different grouping → previously-collapsed groups don't carry
          // over by name. Start each fresh slice expanded.
          collapsedGroups.clear();
          render();
        });
      }

      // Expose state hooks the table-config popover can call into:
      // column-filter mutations and a render trigger. Lives on the
      // wrap so the body-level popover finds them via the wrap it
      // anchors to.
      wrap.__oktState = {
        columnFilters: columnFilters,
        headers: headers.map(function (h) { return stripHtml(h); }),
        render: render,
      };
      // Gear button → open the table-config popover. The popover
       // moves the stashed view-toggle + group-by selects into
       // itself, leaves a marker, and on close moves them back —
       // same DOM nodes so the wiring keeps working.
      var gearBtn = ctrl.querySelector('button[data-cfg]');
      if (gearBtn) {
        gearBtn.addEventListener('click', function () {
          __okuTableConfig.toggle(wrap, gearBtn);
        });
      }
      // The buttons themselves, held once. The popover MOVES them out of
      // `ctrl` while it is open, so a `ctrl.querySelectorAll` at click
      // time finds nothing: measured on the shipped kit, clicking List
      // in the panel switched the table to list view and left Table
      // highlighted and `aria-pressed` — the panel reporting a view that
      // was no longer on screen. The nodes are the same wherever they
      // are, which is what "same DOM nodes so the wiring keeps working"
      // above always assumed.
      var viewBtnEls = Array.prototype.slice.call(ctrl.querySelectorAll('[data-view]'));
      var cellBtnEls = Array.prototype.slice.call(ctrl.querySelectorAll('[data-cells]'));
      // View-toggle handler — CSS-driven via wrap.dataset.view.
      function setView(view) {
        wrap.dataset.view = view;
        viewBtnEls.forEach(function (b) {
          var active = b.getAttribute('data-view') === view;
          b.classList.toggle('active', active);
          b.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
      }
      viewBtnEls.forEach(function (btn) {
        btn.addEventListener('click', function () {
          setView(btn.getAttribute('data-view'));
        });
      });
      // Cells: one class on the table per stop, so the author's own
      // `okt-nowrap` and the reader's choice are the same mechanism —
      // there is no second rule to drift from the first.
      function setCells(mode) {
        table.classList.toggle('okt-fit', mode === 'fit');
        table.classList.toggle('okt-nowrap', mode === 'nowrap');
        cellBtnEls.forEach(function (b) {
          var on = b.getAttribute('data-cells') === mode;
          b.classList.toggle('active', on);
          b.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
      }
      cellBtnEls.forEach(function (btn) {
        btn.addEventListener('click', function () {
          setCells(btn.getAttribute('data-cells'));
        });
      });
      // Author-pinned initial view via `block.view` → table[data-default-view].
      // Only honoured when the requested view is one of the valid options.
      var pinned = table.getAttribute('data-default-view');
      if (pinned && ctrl.querySelector('[data-view="' + pinned + '"]')) {
        setView(pinned);
        // Board view needs a group column to be meaningful; when the
        // table didn't author groups but has a column with
        // data-board-order, pivot on that column automatically.
        // Without this, the board collapses to a single "All" lane
        // and the boardOrder declaration is dead weight.
        if (pinned === 'board' && groupByCol === 'none') {
          var ths = table.querySelectorAll('thead th');
          for (var ti = 0; ti < ths.length; ti++) {
            if (ths[ti].getAttribute('data-board-order')) {
              groupByCol = String(ti);
              if (groupBySelect) groupBySelect.value = groupByCol;
              break;
            }
          }
        }
      }

      render(); // initial: identity sort, no filter — preserves source order
    }

    /* Expand-to-fullscreen. Same affordance as image / chart / diagram:
       click moves the live wrap into the shared lightbox overlay; close
       moves it back. The wrap keeps its event listeners, filter state,
       and selected view, so the lightbox is a roomy mirror of the
       in-page table, not a static snapshot.
       Default in-page shape is contained + horizontally scrollable —
       no auto-bleed (that visual was heavy and clashed with the sidebar
       grid). The user opts in to fullscreen explicitly via this button. */
    // Copy data (TSV) — mirrors charts' "Copy data (TSV)" affordance.
    // Reads the current <thead> labels + every visible (non-hidden,
    // non-group-header) <tbody> row's textContent, tabs between cells,
    // newlines between rows. Hidden / filtered-out rows are skipped,
    // so the clipboard reflects what the user is actually looking at.
    var copyBtn = ctrl.querySelector('[data-copy="tsv"]');
    if (copyBtn) {
      copyBtn.addEventListener('click', function () {
        __okuTableCopy(copyBtn, __okuTableTsv(table));
      });
    }
    var copyMdBtn = ctrl.querySelector('[data-copy="md"]');
    if (copyMdBtn) {
      copyMdBtn.addEventListener('click', function () {
        __okuTableCopy(copyMdBtn, __okuTableMarkdown(table));
      });
    }
    var expBtn = ctrl.querySelector('[data-expand]');
    if (expBtn) {
      expBtn.title = 'Expand to fullscreen';
      expBtn.setAttribute('aria-label', 'Expand to fullscreen');
      expBtn.addEventListener('click', function () {
        if (!window.__okuLightbox) return;
        if (wrap.dataset.fullscreen === '1') {
          // Second click while in lightbox: close it (mirrors the Esc /
          // backdrop / close-button paths).
          __okuLightbox.close();
          return;
        }
        var placeholder = document.createComment('okt-table-home');
        wrap.parentNode.insertBefore(placeholder, wrap);
        wrap.dataset.fullscreen = '1';
        __okuLightbox.open(wrap, {
          title: 'Expanded table',
          // Tables manage their own scroll containers; the pan/zoom
          // wrapper would conflict with cell selection and sort
          // headers. Keep the lightbox passive here.
          panZoom: false,
          onClose: function () {
            delete wrap.dataset.fullscreen;
            if (placeholder.parentNode) {
              placeholder.parentNode.replaceChild(wrap, placeholder);
            }
          }
        });
      });
    }
  });

  /* Glossary tooltip — legacy v1 .g-wrap mobile tap support. The new
     tooltip controller attaches its own listeners; this remains for
     hand-authored HTML using the legacy class. Per-element handler
     reattachment is harmless on re-run. */
  document.querySelectorAll('.g-wrap').forEach(function (el) {
    if (el.dataset.gwrapBound) return;
    el.dataset.gwrapBound = '1';
    el.addEventListener('click', function (e) {
      if (window.matchMedia('(hover: none)').matches) {
        e.preventDefault();
        document.querySelectorAll('.g-wrap.open').forEach(function (o) { if (o !== el) o.classList.remove('open'); });
        el.classList.toggle('open');
      }
    });
  });
}

/* ============ Docs-root discovery ============ *
 * Finds the project root by locating any kit reference in the document
 * and stripping the trailing path back to (and including) the directory
 * containing _oku/. Lets pages at any directory depth fetch kit.json
 * and site-manifest.json from the same place rather than guessing
 * based on the page's own path.
 * ---------------------------------------------------------------- */
/* Build stamp for debugging. Bump KIT_BUILD any time chrome.js gains a
   compatibility-affecting change so users can verify in DevTools that
   their browser/IDE isn't serving a stale cached copy:
       console look for: [oku] kit boot · build=...
   The console.info emits once per page load; cheap insurance. */
var __okuKitBuild = '2026-10-26-r134';

var __okuDocsRoot = (function () {
  // Explicit override wins. Use this for pages that live outside the
  // canonical docs/ tree (internal triage, examples, sandbox) but want
  // to share the same site-manifest / kit.json / glossary as the docs.
  // Value is resolved against the page URL so relative paths work.
  var metaOverride = document.querySelector('meta[name="oku-docs-root"]');
  if (metaOverride && metaOverride.getAttribute('content')) {
    try {
      var resolved = new URL(metaOverride.getAttribute('content'), window.location.href).href;
      if (resolved.charAt(resolved.length - 1) !== '/') resolved += '/';
      return resolved;
    } catch (e) { /* fall through */ }
  }
  var refs = document.querySelectorAll('link[href*="_oku/"], script[src*="_oku/"]');
  for (var i = 0; i < refs.length; i++) {
    var url = refs[i].href || refs[i].src || '';
    var idx = url.indexOf('/_oku/');
    if (idx >= 0) return url.slice(0, idx + 1); // includes trailing slash
  }
  // No kit reference found (probably standalone with everything inlined,
  // or an unusual layout). Fall back to page directory.
  return new URL('.', window.location.href).href;
})();

/* Where the kit's own files live (i18n, registries, vendor): `_oku/` under
 * the docs root, unless the stub names a shared copy, as `oku pack
 * --kit-url /k/<id>/` does — that package has no `_oku/` to fall back to. */
var __okuKitBase = (function () {
  var meta = document.querySelector('meta[name="oku-kit-base"]');
  if (meta && meta.getAttribute('content')) {
    try {
      var resolved = new URL(meta.getAttribute('content'), window.location.href).href;
      if (resolved.charAt(resolved.length - 1) !== '/') resolved += '/';
      return resolved;
    } catch (e) { /* fall through */ }
  }
  return __okuDocsRoot + '_oku/';
})();

/* Legacy hash-router URLs ("…/charts.html#diagrams.html:anchor") used
   to render whatever the HASH named under whatever PATH happened to be
   in the bar — the two could diverge, and a stale hash made a direct
   visit to charts.html silently show another page. Routing is
   path-based now; normalise any legacy hash to the real page URL
   BEFORE renderer.js autoBoot resolves the page (chrome.js loads
   first, so this runs first). */
(function () {
  var m = /^#([^:#]+\.html)(?::(.*))?$/.exec(window.location.hash || '');
  if (!m) return;
  var target = __okuDocsRoot + m[1] + (m[2] ? '#' + m[2] : '');
  try { history.replaceState(null, '', target); } catch (e) { window.location.href = target; }
})();

/* Boot stamp — emit once per page so a stale-cached chrome.js is obvious
   in DevTools. Tells the user which build, which docs-root, and whether
   _ijt token propagation is active. */
try {
  console.info(
    '[oku] kit boot · build=' + __okuKitBuild +
    ' · docsRoot=' + __okuDocsRoot +
    ' · authToken=' + (window.__okuWithAuth && window.__okuWithAuth('x') !== 'x' ? 'yes' : 'no')
  );
} catch (e) { /* ignore */ }

/* Prism `complete` hook target — fires after each block's FINAL
   highlight. The autoloader can trigger MORE than one complete pass
   per element (one before the language module arrives, one after) so
   we re-wrap whenever the lineWrap is missing, rather than guarding
   with a one-shot data attribute that the second pass would silently
   leave behind. Re-detecting folds is cheap and keeps markers in sync. */
function _hdtAfterPrismHighlight(env) {
  if (!env || !env.element || env.element.tagName !== 'CODE') return;
  var code = env.element;
  var pre = code.parentElement;
  if (!pre || pre.tagName !== 'PRE') return;
  // Prism makes every <pre> it highlights keyboard-scrollable by
  // stamping tabindex="0" — right for a code block, wrong for one that
  // is aria-hidden (the live-snippet underlay behind its textarea).
  // Focusable + aria-hidden is a tab stop a keyboard user lands on and
  // a screen reader cannot describe. The autoloader re-highlights when
  // a language module arrives, so this has to run on every pass.
  if (pre.getAttribute('aria-hidden') === 'true') pre.removeAttribute('tabindex');
  if (!pre.classList.contains('okt-line-numbered')) return;
  if (code.querySelector(':scope > .okt-code-line')) return; // already wrapped, intact
  _hdtWrapCodeLines(code);
  // After line wrap, tokenise the embedded languages Prism left plain:
  // a `.token.script` / `.token.style` shard, which carries no
  // `language-*` class for the lazy autoloader to see, and any
  // `language-*` span holding no tokens — what a nested grammar that
  // had not loaded when the outer block was highlighted leaves behind.
  // It is not rebuilding what the wrap destroyed any more: the wrap
  // recurses now, so Prism's own nested tokens arrive intact and every
  // branch below skips what already has them.
  _hdtHighlightNestedLanguages(code);
  pre.setAttribute('data-okt-lines-wrapped', '1');
  // Clear any stale fold-marker state inside per-line cells so a fresh
  // detection pass attaches handlers to the current line's marker.
  Array.prototype.forEach.call(code.querySelectorAll(':scope > .okt-code-line > .okt-fold-marker'), function (marker) {
    marker.classList.remove('okt-foldable', 'okt-folded');
    marker.removeAttribute('role');
    marker.removeAttribute('tabindex');
    marker.removeAttribute('aria-expanded');
    marker.removeAttribute('aria-label');
    marker.removeAttribute('data-fold-start');
    marker.removeAttribute('data-fold-end');
    // Back to decoration until a fold pass claims it again.
    marker.setAttribute('aria-hidden', 'true');
  });
  var lang = (code.className.match(/language-([\w-]+)/) || [0, ''])[1].toLowerCase();
  // Stamp the language label (idempotent): first in the block's row, or
  // in the corner of a pre with no host (a chart's, a snippet's). Its word
  // is `data-language`, drawn by ::before, so it is in no textContent and
  // no selection.
  if (lang && lang !== 'plaintext' && lang !== 'text' && lang !== 'none') {
    var pillHost = pre.parentElement && pre.parentElement.classList.contains('okt-pre-host')
      ? pre.parentElement.querySelector(':scope > .okt-code-bar') || pre
      : pre;
    var pill = pillHost.querySelector(':scope > .okt-code-lang') || pre.querySelector(':scope > .okt-code-lang');
    if (!pill) {
      pill = document.createElement('span');
      pill.className = 'okt-code-lang';
      pill.setAttribute('aria-hidden', 'true');
    }
    if (pill.parentNode !== pillHost) pillHost.insertBefore(pill, pillHost.firstChild);
    pill.textContent = '';
    pill.setAttribute('data-language', lang);
    __okuQueueLanguagePillSweep();
  }
  if (/^(js|javascript|ts|typescript|jsx|tsx|json|json5|css|scss|less)$/.test(lang)) {
    // Skip fold detection on short blocks. A 3-line shell command
    // doesn't benefit from fold markers in the gutter — the chrome
    // costs more attention than the affordance pays back. Threshold
    // matches the user's design-review proposal ("fold markers only
    // for ≥ 8-line blocks").
    var lineCount = code.querySelectorAll(':scope > .okt-code-line').length;
    if (lineCount >= 8) {
      var folds = _hdtDetectBraceFolds(code);
      if (folds.length) _hdtApplyFolds(pre, code, folds);
    }
  }
}

function _hdtHighlightNestedLanguages(code) {
  if (!window.Prism) return;
  /* This walks the block and rewrites `target.innerHTML` from
   * `target.textContent`, which is the same read-then-rewrite that made
   * Prism bake an annotated block's commentary into its program. The
   * guard written for that lives in Prism's `before-sanity-check` hook,
   * and `Prism.highlight()` — the static function used below — does not
   * run hooks at all, so the guard cannot see this path.
   *
   * Its callback is also deferred through `autoloader.loadLanguages`
   * when the grammar is not loaded yet, which puts it after the
   * annotation chips and tooltips have had time to land inside the
   * block. Check the same flag here rather than leaving one door
   * unguarded. */
  var annoHost = code.closest && code.closest('oku-annotated-code');
  if (annoHost && annoHost._okuMarkersBuilt) return;
  // Two shapes to handle:
  //   (a) explicit `class="language-foo"` spans created by markdown
  //       fences inside markdown, or by author-supplied HTML;
  //   (b) Prism's `markup` grammar emitting `.token.script` (JS) and
  //       `.token.style` (CSS) for <script> / <style> contents inside
  //       a language-markup block. These do NOT carry a language-*
  //       class; the lazy autoloader can't see them.
  var targets = [];
  Array.prototype.forEach.call(code.querySelectorAll('[class*="language-"]'), function (el) {
    if (el.tagName === 'CODE') return;
    // Already tokenised? — has at least one .token child element.
    for (var j = 0; j < el.children.length; j++) {
      if (el.children[j].classList && el.children[j].classList.contains('token')) return;
    }
    var m = el.className.match(/language-([\w-]+)/);
    if (!m) return;
    var nestedLang = m[1].toLowerCase();
    if (/^(markup|html|plaintext|text|none)$/.test(nestedLang)) return;
    targets.push({ el: el, lang: nestedLang });
  });
  Array.prototype.forEach.call(code.querySelectorAll('.token.script'), function (el) {
    if (el.querySelector('.token')) return; // already tokenised
    targets.push({ el: el, lang: 'javascript' });
  });
  Array.prototype.forEach.call(code.querySelectorAll('.token.style'), function (el) {
    if (el.querySelector('.token')) return;
    targets.push({ el: el, lang: 'css' });
  });
  targets.forEach(function (t) {
    var target = t.el, langName = t.lang;
    function rehl() {
      try {
        var grammar = window.Prism.languages[langName];
        if (!grammar) return;
        // Use Prism.highlight on the raw text so we don't re-trigger
        // the outer block's `complete` hook (recursion risk).
        var raw = target.textContent;
        target.innerHTML = window.Prism.highlight(raw, grammar, langName);
      } catch (e) {}
    }
    if (window.Prism.languages && window.Prism.languages[langName]) {
      rehl();
      return;
    }
    if (window.Prism.plugins && window.Prism.plugins.autoloader) {
      try {
        window.Prism.plugins.autoloader.loadLanguages([langName], rehl);
      } catch (e) {}
    }
  });
}

/* ============ Code-block line wrap + brace fold (module scope) ============ *
 * After Prism highlights, we walk the <code>'s child tree and group
 * everything by newlines into one <span class="okt-code-line"> per
 * source line. Each line includes its own trailing '\n' so collapsing
 * a line via display:none also removes the blank gap it would leave
 * behind. Prism's token spans survive: tokens entirely within a line
 * are moved as-is; tokens that straddle newlines (multi-line strings,
 * block comments) are split into per-line clones — same className
 * preserves coloring across the split.
 * ------------------------------------------------------------------- */
/* How long to wait for Prism before numbering the lines ourselves.
   Only reached when the load never settles — a resolve or a reject both
   sweep immediately. Long enough that a slow-but-working CDN wins the
   race and the sweep finds nothing to do. */
var PRISM_FALLBACK_MS = 3000;

/* Wrap any numbered block Prism was going to handle and did not.
   Idempotent by the same test `_hdtAfterPrismHighlight` uses, so calling
   it twice, or before Prism arrives, costs nothing. */
function _okuWrapPendingCodeBlocks() {
  document.querySelectorAll('pre.okt-line-numbered > code').forEach(function (code) {
    if (code.querySelector(':scope > .okt-code-line')) return;
    // <oku-annotated-code> drives its own pipeline and puts marker chips
    // inside the code element; it must be the only thing wrapping there.
    if (code.closest && code.closest('oku-annotated-code')) return;
    code.parentElement.setAttribute('data-okt-lines-wrapped', '1');
    _hdtWrapCodeLines(code);
  });
}

function _hdtWrapCodeLines(code) {
  // Each .okt-code-line is a grid row with three cells:
  //   [.okt-code-ln (number)]  [.okt-fold-marker]  [.okt-code-content]
  //
  // Numbers + fold markers ride with their code line — when word-wrap
  // is enabled and a logical line spans multiple visual rows, the
  // number stays at the row's top (align-self: start) while the
  // content cell grows to its wrapped height. The absolute-positioned
  // gutter the previous design used couldn't do this (numbers froze
  // at the same y while wrapped content pushed code below).
  function makeLine(lineIdx) {
    var line = document.createElement('span');
    line.className = 'okt-code-line';
    line.setAttribute('data-line', String(lineIdx));
    var num = document.createElement('span');
    num.className = 'okt-code-ln';
    // Number rendered via ::before { content: attr(data-ln) } so it
    // does NOT contribute to code.textContent. Prism's autoloader can
    // fire `complete` twice (once before the language module arrives,
    // once after); the second pass re-reads textContent and would
    // otherwise see "1uv …" / "2# …" / "3htm …" baked in.
    num.setAttribute('data-ln', String(lineIdx));
    num.setAttribute('aria-hidden', 'true');
    var fold = document.createElement('span');
    fold.className = 'okt-fold-marker';
    fold.setAttribute('aria-hidden', 'true');
    var content = document.createElement('span');
    content.className = 'okt-code-content';
    line.appendChild(num);
    line.appendChild(fold);
    line.appendChild(content);
    return line;
  }

  var lines = [makeLine(1)];
  // Cache the content cell of the current line. Refreshed on newline().
  // Avoids a querySelector per text-segment / token append — which on
  // a 200-line Prism-tokenised block runs into the thousands of calls.
  var activeContent = lines[0].lastChild; // the .okt-code-content node
  // The token clones currently open across a line break, outermost
  // first. `host()` is where the next thing emitted belongs: the
  // innermost open clone, or the line itself when nothing is open.
  var open = [];
  function host() { return open.length ? open[open.length - 1].node : activeContent; }
  // A clone carries no id. Prism's markdown grammar stamps
  // `md-<time>-<rand>` on a `code-block` span whose language the
  // autoloader has not loaded, so its callback can find the element
  // again — and a shard is not that element: copied per line, one id
  // lands on every line and getElementById answers with the first.
  // Nothing is lost — `_hdtHighlightNestedLanguages` loads the same
  // grammar and re-highlights EVERY shard — and a viewed document stops
  // carrying an id its reader's page never authored, which is what the
  // viewer's `okv-` prefix exists for. Wholesale is safe: the wrap runs
  // on Prism's output, before `injectMarkers` adds anything of ours.
  function shard(node, deep) {
    var c = node.cloneNode(!!deep);
    c.removeAttribute('id');
    if (deep) {
      var kids = c.querySelectorAll('[id]');
      for (var k = 0; k < kids.length; k++) kids[k].removeAttribute('id');
    }
    return c;
  }
  function pushChar(s) { host().appendChild(document.createTextNode(s)); }
  function newline() {
    // Trailing newline lives in the CURRENT line so display:none also
    // hides the blank that would otherwise remain.
    // An element that straddles the break is closed here and reopened
    // on the next line, innermost last, so each line holds a complete
    // little tree of its own. A clone that ended up with nothing in it
    // — the break fell on the element's own edge — is dropped rather
    // than left as an empty span the fold pass would have to skip.
    for (var c = open.length - 1; c >= 0; c--) {
      var spent = open[c].node;
      if (spent && !spent.childNodes.length && spent.parentNode) spent.parentNode.removeChild(spent);
    }
    activeContent.appendChild(document.createTextNode('\n'));
    var nextLine = makeLine(lines.length + 1);
    lines.push(nextLine);
    activeContent = nextLine.lastChild;
    var parent = activeContent;
    for (var r = 0; r < open.length; r++) {
      var fresh = shard(open[r].src);
      parent.appendChild(fresh);
      open[r].node = fresh;
      parent = fresh;
    }
  }

  function emit(node) {
    if (node.nodeType === 3) { // Text
      var t = node.textContent;
      var i = 0;
      while (i < t.length) {
        var nl = t.indexOf('\n', i);
        if (nl === -1) { pushChar(t.slice(i)); break; }
        if (nl > i) pushChar(t.slice(i, nl));
        newline();
        i = nl + 1;
      }
    } else if (node.nodeType === 1) {
      var full = node.textContent;
      if (full.indexOf('\n') === -1) {
        // Whole element fits one line — move it intact, preserving any
        // descendant tokens Prism created.
        host().appendChild(shard(node, true));
        return;
      }
      // Multi-line element. Open a shallow clone, walk the children
      // through here, and let `newline` close and reopen the whole open
      // stack on each line — so nesting survives to any depth.
      //
      // This used to be `clone.textContent = segs[s]` per line, under a
      // comment calling nested tokens across newlines "very rare". They
      // are the common case here: Prism's markdown grammar wraps a
      // fenced block in one `token code` spanning every line and puts
      // `token code-block language-bash` inside, so flattening the
      // outer token deleted the inner language and every token in it —
      // nested highlighting read as a missing feature and was this
      // deletion. CLAUDE.md carries the measurement.
      var clone = shard(node);
      host().appendChild(clone);
      var rec = { src: node, node: clone };
      open.push(rec);
      Array.prototype.slice.call(node.childNodes).forEach(emit);
      open.pop();
      // Content that ENDED on a break left `newline` reopening a clone
      // nothing was emitted into, and its pruning only reaches a clone a
      // LATER break arrives at. Prism makes the shape constantly: a
      // `<script>` body's span starts and ends with a newline.
      if (!rec.node.childNodes.length && rec.node.parentNode) rec.node.parentNode.removeChild(rec.node);
    }
  }
  Array.prototype.slice.call(code.childNodes).forEach(emit);
  code.innerHTML = '';
  lines.forEach(function (line) { code.appendChild(line); });
}

/* Find brace-delimited foldable regions: each line ending with '{',
   '[', or '(' opens a fold; the matching closer at the same indent
   ends it. Single-line bodies (`function f() {}` on one source line
   already, or `{ foo: 1 }`) are skipped — folding them yields nothing.
   Indent matching is enough for well-formatted code in the languages
   we target (JS / TS / JSON / CSS) and avoids the cost of a full
   tokeniser. */
function _hdtDetectBraceFolds(code) {
  var lines = code.querySelectorAll('.okt-code-line');
  if (lines.length < 3) return [];
  var folds = [];
  var stack = [];
  for (var i = 0; i < lines.length; i++) {
    var raw = lines[i].textContent.replace(/\n$/, '');
    var trimmedRight = raw.replace(/\s+$/, '');
    var lead = (raw.match(/^[ \t]*/) || [''])[0];
    var indent = lead.length;
    if (/[{(\[]\s*$/.test(trimmedRight)) {
      stack.push({ openIdx: i, indent: indent });
    } else if (/^\s*[)}\]]/.test(raw) && stack.length) {
      var m = stack.length - 1;
      while (m >= 0 && stack[m].indent !== indent) m--;
      if (m >= 0) {
        var open = stack.splice(m, 1)[0];
        if (i - open.openIdx > 1) folds.push({ start: open.openIdx, end: i });
        // Drop any orphan openers that never matched (mostly inside the
        // current closer's outer block) — keeps the matcher honest.
        stack.splice(m, stack.length - m);
      }
    }
  }
  return folds;
}

/* Wire fold toggles into the per-line fold markers. Foldable markers
   carry the fold range as data attrs (foldStart, foldEnd); a single
   delegated listener on the <code> handles clicks so Prism's
   re-highlight (which can replace <code>.innerHTML mid-flight) doesn't
   leave dangling handlers attached to detached line spans. */
function _hdtApplyFolds(pre, code, folds) {
  var lines = code.querySelectorAll(':scope > .okt-code-line');
  folds.forEach(function (f) {
    var line = lines[f.start];
    if (!line) return;
    var marker = line.querySelector(':scope > .okt-fold-marker');
    if (!marker) return;
    marker.classList.add('okt-foldable');
    marker.setAttribute('role', 'button');
    marker.setAttribute('tabindex', '0');
    marker.setAttribute('aria-expanded', 'true');
    // A marker is decoration until it becomes foldable. Once it is a
    // focusable button it must be exposed AND named: focusable +
    // aria-hidden is a control a keyboard user can reach and a screen
    // reader cannot see.
    marker.removeAttribute('aria-hidden');
    marker.setAttribute('aria-label', okuT('Fold block starting at line {0}', f.start + 1));
    marker.dataset.foldStart = String(f.start);
    marker.dataset.foldEnd = String(f.end);
  });
  if (pre.dataset.hdtFoldDelegated === '1') return;
  pre.dataset.hdtFoldDelegated = '1';
  function handle(target) {
    if (!target.classList.contains('okt-foldable')) return;
    var start = +target.dataset.foldStart;
    var end = +target.dataset.foldEnd;
    if (!(end > start)) return;
    var willCollapse = !target.classList.contains('okt-folded');
    target.classList.toggle('okt-folded', willCollapse);
    target.setAttribute('aria-expanded', willCollapse ? 'false' : 'true');
    var liveCode = pre.querySelector(':scope > code');
    var liveLines = liveCode ? liveCode.querySelectorAll(':scope > .okt-code-line') : [];
    // Which lines are hidden is derived from EVERY folded marker, never
    // toggled over this one's range: a fold inside a fold kept its
    // `okt-folded` and `aria-expanded="false"` while opening the outer
    // block showed its lines, and the next press "unfolded" lines that
    // were already showing.
    var hidden = [];
    if (liveCode) {
      liveCode.querySelectorAll('.okt-fold-marker.okt-folded').forEach(function (m) {
        var s = +m.dataset.foldStart, e = +m.dataset.foldEnd;
        for (var j = s + 1; j < e; j++) hidden[j] = true;
      });
    }
    for (var i = 0; i < liveLines.length; i++) {
      liveLines[i].classList.toggle('okt-line-hidden', !!hidden[i]);
    }
    pre.classList.toggle('okt-has-folds', !!pre.querySelector('.okt-fold-marker.okt-folded'));
  }
  code.addEventListener('click', function (e) {
    var t = e.target.closest('.okt-fold-marker.okt-foldable');
    if (t) handle(t);
  });
  code.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    var t = e.target.closest('.okt-fold-marker.okt-foldable');
    if (t) { e.preventDefault(); handle(t); }
  });
}

/* ============ HTML-escape helper (module scope) ============ */
function escapeHTML(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/* ============ Visual Viewport API — pinch-zoom stability ============ *
 * Position: fixed anchors to the layout viewport. On Safari (and Chrome
 * with touch trackpad), pinch-zoom moves the visual viewport
 * independently — fixed elements appear to drift out of the corner the
 * user sees. We translate the chrome buttons by the visual viewport's
 * offset so they stay anchored to where the user looks.
 * --------------------------------------------------------------------- */
(function () {
  var vv = window.visualViewport;
  if (!vv) return;
  function sync() {
    document.documentElement.style.setProperty('--vv-left', vv.offsetLeft + 'px');
    document.documentElement.style.setProperty('--vv-top',  vv.offsetTop  + 'px');
  }
  vv.addEventListener('scroll', sync);
  vv.addEventListener('resize', sync);
  // Browser zoom (Ctrl+/-) fires window.resize but not always
  // visualViewport.resize. Subscribe to both so fixed chrome stays put.
  window.addEventListener('resize', sync);
  sync();
})();

/* ============ Edge-tab proximity sync ============ *
 * Keeps each pane's edge tab glued to that pane's inner boundary as the
 * layout shifts (responsive resize, .nav-collapsed toggle, .toc-collapsed
 * toggle, max-width centering, browser zoom). Writes
 * --nav-tab-left / --toc-tab-right CSS variables that chrome.css reads
 * for the tab's `left` / `right`. Falls back to viewport edges at narrow
 * widths (where panes become drawers — see the @media block in CSS).
 *
 * Proximity rule (~/.claude/rules/design-principles.md): a control that
 * operates on a panel should live on or near that panel's edge — not at
 * the absolute viewport edge with a wide gap of unrelated content between.
 * ----------------------------------------------------------------------- */
(function () {
  // Tab is 22px wide; we want it to overlap the panel's inner edge by 11
  // (half its width) so the tab visually attaches to the panel.
  var OVERHANG = 11;
  var NARROW = 1024;
  var _ro = null;
  function update() {
    var nav = document.querySelector('page-nav');
    var toc = document.querySelector('.layout:has(page-nav) page-toc');
    var narrow = window.innerWidth <= NARROW;
    var rootStyle = document.documentElement.style;
    if (nav && !narrow) {
      var r = nav.getBoundingClientRect();
      rootStyle.setProperty('--nav-tab-left', Math.round(r.right - OVERHANG) + 'px');
    } else {
      rootStyle.setProperty('--nav-tab-left', '0px');
    }
    if (toc && !narrow) {
      var r2 = toc.getBoundingClientRect();
      rootStyle.setProperty('--toc-tab-right', Math.round(window.innerWidth - r2.left - OVERHANG) + 'px');
    } else {
      rootStyle.setProperty('--toc-tab-right', '0px');
    }
  }

  function attach() {
    update();
    var nav = document.querySelector('page-nav');
    var toc = document.querySelector('page-toc');
    // ResizeObserver tracks the panes' size across CSS transitions
    // (the 0.25s grid-template-columns animation when collapsing).
    if (window.ResizeObserver && !_ro) {
      _ro = new ResizeObserver(update);
      if (nav) _ro.observe(nav);
      if (toc) _ro.observe(toc);
    }
    // MutationObserver on the layout/body picks up state-class flips
    // (.nav-collapsed on .layout, .toc-collapsed on body, .open on each pane).
    var mo = new MutationObserver(update);
    var layout = document.querySelector('.layout');
    if (layout) mo.observe(layout, { attributes: true, attributeFilter: ['class'] });
    mo.observe(document.body, { attributes: true, attributeFilter: ['class'] });
    if (nav) mo.observe(nav, { attributes: true, attributeFilter: ['class'] });
    if (toc) mo.observe(toc, { attributes: true, attributeFilter: ['class'] });
  }

  // Resize / zoom / pinch
  window.addEventListener('resize', update);
  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', update);
    window.visualViewport.addEventListener('scroll', update);
  }
  // Renderer can swap layout mid-flight (JSON pages); rerun then.
  window.addEventListener('oku:rendered', update);

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', attach);
  } else {
    attach();
  }
})();

/* ============ Synced highlight: [data-bind] hover/focus pairs ============ *
 * Stripe-class micro-interaction: any element carrying data-bind="X"
 * pairs with all other elements sharing the same key. Hover or focus
 * any partner → all partners flash an accent highlight. Click any
 * partner → the others scroll into view (only when offscreen).
 *
 * Lifted from the design audit: synced prose↔code is the most-praised
 * dev-docs micro-interaction and the cheapest way to signal "this kit
 * was designed, not generated." Reuses the .hovered pattern from
 * UX2 (chart label↔dot) and UX6 / round-9 (annotation chip↔item).
 *
 * Global delegation: handlers attach to document so dynamically-
 * rendered content (renderer.js, custom elements) gets picked up
 * without re-binding.
 * --------------------------------------------------------------------- */
(function () {
  if (typeof document === 'undefined') return;
  if (document.__okuBindAttached) return;
  document.__okuBindAttached = true;

  function flash(key, on) {
    if (!key) return;
    document.querySelectorAll('[data-bind="' + key + '"]').forEach(function (el) {
      el.classList.toggle('bind-active', on);
    });
  }
  document.addEventListener('mouseover', function (e) {
    var t = e.target && e.target.closest && e.target.closest('[data-bind]');
    if (!t) return;
    flash(t.getAttribute('data-bind'), true);
  });
  document.addEventListener('mouseout', function (e) {
    var t = e.target && e.target.closest && e.target.closest('[data-bind]');
    if (!t) return;
    flash(t.getAttribute('data-bind'), false);
  });
  document.addEventListener('focusin', function (e) {
    var t = e.target && e.target.closest && e.target.closest('[data-bind]');
    if (!t) return;
    flash(t.getAttribute('data-bind'), true);
  });
  document.addEventListener('focusout', function (e) {
    var t = e.target && e.target.closest && e.target.closest('[data-bind]');
    if (!t) return;
    flash(t.getAttribute('data-bind'), false);
  });
  document.addEventListener('click', function (e) {
    var t = e.target && e.target.closest && e.target.closest('[data-bind]');
    if (!t) return;
    var key = t.getAttribute('data-bind');
    if (!key) return;
    // Find a partner that is currently offscreen; scroll the first one in.
    var partners = document.querySelectorAll('[data-bind="' + key + '"]');
    for (var i = 0; i < partners.length; i++) {
      if (partners[i] === t) continue;
      var r = partners[i].getBoundingClientRect();
      if (r.top < 0 || r.bottom > window.innerHeight) {
        partners[i].scrollIntoView({ behavior: __okuScrollBehavior(), block: 'center' });
        break;
      }
    }
  });
})();

/* ============ Live-reload (only when served via `oku serve`) ============ *
 * Opens an EventSource against /__reload — a Server-Sent Events stream
 * that the dev server pushes a message into whenever a watched file
 * changes. On message, the tab reloads. Only attempted when the page is
 * loaded from localhost/127.0.0.1 so production sites never try.
 * --------------------------------------------------------------------------- */
(function () {
  if (typeof window === 'undefined') return;
  var h = window.location && window.location.hostname;
  if (h !== 'localhost' && h !== '127.0.0.1' && h !== '::1') return;
  function attach() {
    // A standalone build carries its page inline and is never the thing
    // `oku serve` is watching — previewing one from a plain local server
    // would otherwise poll an endpoint that isn't there. The check has to
    // wait for the parsed body: the kit runs from <head>, the page-data
    // script sits at the end of <body>.
    if (document.getElementById('__oku_page__')) return;
    // Same for a site build previewed from a plain local server: the
    // build stamps window.__okuBuilt, because a built stub and a
    // dev-server stub are otherwise indistinguishable from in here.
    if (window.__okuBuilt) return;
    if (window.__okuReloadAttached) return;
    window.__okuReloadAttached = true;
    try {
      var es = new EventSource('/__reload');
      es.addEventListener('message', function () {
        try { es.close(); } catch (e) {}
        window.location.reload();
      });
      // Silently let the browser auto-reconnect on transient errors.
      es.addEventListener('error', function () { /* swallow */ });
    } catch (e) { /* SSE unsupported or blocked — no live reload */ }
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', attach);
  } else {
    attach();
  }
})();

/* ============ Tooltip controller (used by <glossary-term> + <ext-ref>) ============ */
var __okuTooltip = (function () {
  var HIDE_DELAY = 300;
  var SHOW_DELAY = 120;
  // Re-evaluate on every attach so input-mode changes (e.g., user
  // attaches a mouse to a tablet) take effect on subsequently-rendered
  // elements. Existing attachments keep the wiring they had — acceptable
  // tradeoff vs. listening for matchMedia changes and re-binding.
  function isTouch() { return window.matchMedia('(hover: none)').matches; }
  /* When the pointer last actually moved. A `mouseenter` with no move
     behind it is the cursor standing still while the element under it
     changed — a layer above it closed, or the page scrolled by
     keyboard. The reader did not reach for the thing now under their
     cursor, and showing its card there is how a popup they just
     dismissed comes back as a tooltip. */
  var lastMove = 0;
  document.addEventListener('mousemove', function () { lastMove = Date.now(); },
    { passive: true, capture: true });
  var active = null; // { trigger, tooltip, pinned }
  var hideTimer = null;
  var showTimer = null;

  function clearTimers() {
    if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
    if (showTimer) { clearTimeout(showTimer); showTimer = null; }
  }

  function hideImmediate() {
    clearTimers();
    if (active) { active.tooltip.remove(); active = null; }
  }

  function scheduleHide() {
    if (hideTimer) clearTimeout(hideTimer);
    hideTimer = setTimeout(hideImmediate, HIDE_DELAY);
  }

  function position(tooltip, trigger) {
    var r = trigger.getBoundingClientRect();
    tooltip.style.position = 'absolute';
    tooltip.style.top = '0px';
    tooltip.style.left = '0px';
    var tipH = tooltip.offsetHeight || 100;
    var tipW = tooltip.offsetWidth || 320;
    var top = r.top + window.scrollY - tipH - 10;
    if (top < window.scrollY + 8) top = r.bottom + window.scrollY + 10;
    var left = r.left + window.scrollX;
    if (left + tipW > window.innerWidth + window.scrollX - 12) {
      left = window.innerWidth + window.scrollX - tipW - 12;
    }
    if (left < 8) left = 8;
    tooltip.style.top  = top + 'px';
    tooltip.style.left = left + 'px';
  }

  // SECURITY: data-def is injected via innerHTML to render rich markup
  // (<strong>, <em>, <br>, inline <a>) inside tooltips. The trust
  // boundary is: data-def must only ever be set by code that reads from
  // kit-controlled sources — _oku/glossary/<domain>.json and
  // _oku/extrefs/<domain>.json. The GlossaryTerm and ExtRef
  // connectedCallback handlers are the only setters; both pull from the
  // kit resolver. Do NOT use this controller to render tooltips with
  // arbitrary author input.
  function build(trigger) {
    /* A caller whose body is not kit-controlled hands over a NODE and
       never a string — see the security note above. `<oku-filepath>`
       is the one such caller: its card shows the contents of a file,
       and a file that happens to contain `<script>` is an ordinary
       file. Same positioning, same pinning, same hide rules; only the
       body is built elsewhere. */
    if (trigger._okuTipRender) {
      var custom = document.createElement('div');
      custom.className = 'oku-tooltip';
      custom.appendChild(trigger._okuTipRender());
      return custom;
    }
    var body = trigger.getAttribute('data-def') || trigger.getAttribute('data-summary') || trigger.textContent;
    var link = trigger.getAttribute('data-link');
    var lang = trigger.getAttribute('data-lang-shown');
    var t = document.createElement('div');
    t.className = 'oku-tooltip';
    var html = '<div class="okt-body">' + body + '</div>';
    if (lang) html += '<span class="okt-lang">' + lang + '</span>';
    // The value comes from a registry file (kit/glossary/*.json or a
    // project's kit.json override) and lands inside an attribute, so a
    // quote in it closed the attribute and the rest became markup. The
    // ext-ref path escaped the same field and this one did not.
    var safeLink = link ? __okuSafeUrl(link) : '';
    if (safeLink) html += '<div class="okt-link"><a href="' + safeLink + '" target="_blank" rel="noopener">' + escapeXml(okuT('Learn more')) + ' →</a></div>';
    // Built on hover, after the localize pass has run — so the words are
    // looked up here or they stay English on a translated page.
    html += '<span class="okt-pin-hint">' + escapeXml(okuT('click to pin')) + '</span>';
    t.innerHTML = html;
    return t;
  }

  function show(trigger, pinned) {
    clearTimers();
    if (active && active.trigger === trigger) {
      if (pinned) { active.pinned = true; active.tooltip.classList.add('pinned'); }
      return;
    }
    hideImmediate();
    var tip = build(trigger);
    document.body.appendChild(tip);
    /* On <body>, the card stacks against its trigger's whole layer, and
       inside an overlay that layer is the overlay's: the file viewer and
       an expanded table sit at 1000 and the card's own 300 opened it
       underneath, the term highlighted and no card. It goes one above
       the highest layer its trigger is in; a card on the page keeps its
       own. */
    var layer = 0;
    for (var a = trigger.parentElement; a; a = a.parentElement) {
      var acs = getComputedStyle(a);
      var az = parseInt(acs.zIndex, 10);
      if (acs.position !== 'static' && az > layer) layer = az;
    }
    if (layer >= (parseInt(getComputedStyle(tip).zIndex, 10) || 0)) tip.style.zIndex = String(layer + 1);
    position(tip, trigger);
    if (pinned) tip.classList.add('pinned');

    tip.addEventListener('mouseenter', clearTimers);
    tip.addEventListener('mouseleave', function () {
      if (!active || !active.pinned) scheduleHide();
    });

    active = { trigger: trigger, tooltip: tip, pinned: !!pinned };
  }

  function attach(trigger, opts) {
    opts = opts || {};
    if (opts.render) trigger._okuTipRender = opts.render;
    // A trigger that already contains its own focusable control says so
    // and keeps its tab stop: one chip should not cost a keyboard
    // reader three presses to walk past.
    if (opts.focusable !== false && !trigger.hasAttribute('tabindex')) {
      trigger.setAttribute('tabindex', '0');
    }
    if (!isTouch()) {
      trigger.addEventListener('mouseenter', function () {
        var enteredAt = Date.now();
        clearTimers();
        showTimer = setTimeout(function () {
          // Checked here rather than on entry, because a browser is
          // free to dispatch the enter before the move that caused it —
          // by the time the delay is up, both have landed. No move at
          // all means the pointer stood still and a layer above this
          // element went away. See lastMove.
          if (lastMove < enteredAt - 50) return;
          show(trigger, false);
        }, SHOW_DELAY);
      });
      trigger.addEventListener('mouseleave', function () {
        if (showTimer) { clearTimeout(showTimer); showTimer = null; }
        if (active && active.trigger === trigger && active.pinned) return;
        scheduleHide();
      });
      /* Keyboard focus only. A mouse click focuses too, so a plain
         `focus` handler made the card reappear the moment the reader
         dismissed whatever the click had opened — the lightbox returns
         focus to the element that opened it, and the card came back
         with it, unasked, over the page they had just returned to.
         `:focus-visible` is the browser's own answer to "did this focus
         come from the keyboard", which is exactly the question. */
      /* focusin / focusout rather than focus / blur, because they
         bubble: a trigger built out of several elements puts the tab
         stop on the one that does something, and a non-bubbling `focus`
         on the wrapper never fires. */
      trigger.addEventListener('focusin', function (e) {
        var el = e.target;
        if (el.matches && !el.matches(':focus-visible')) return;
        show(trigger, false);
      });
      trigger.addEventListener('focusout', function (e) {
        // Moving between the trigger's own parts is not leaving it.
        if (e.relatedTarget && trigger.contains(e.relatedTarget)) return;
        if (!active || !active.pinned) scheduleHide();
      });
    }
    // A trigger whose click does something else (opening the file, for
    // the path chip) must not also pin the card: the reader would get
    // the popup with a tooltip pinned over the page behind it.
    if (opts.pinOnClick === false) return;
    trigger.addEventListener('click', function (e) {
      e.stopPropagation();
      if (active && active.trigger === trigger && active.pinned) {
        hideImmediate();
      } else {
        show(trigger, true);
      }
    });
  }

  document.addEventListener('click', function (e) {
    if (!e.target.closest('.oku-tooltip, [data-oku-tooltip-trigger]')) hideImmediate();
  });
  /* Escape dismisses a card whether or not it was pinned. An unpinned
     one used to have no keyboard exit at all: it hides on mouseleave
     and on blur, and neither happens to a card the reader reached by
     keyboard and is still focused on — including the one that appears
     when the lightbox hands focus back to the element that opened it.
     This listener is registered after the lightbox's, so one press
     closes the frame and the card it restores focus into. */
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    if (active) { hideImmediate(); return; }
    /* Another handler for this same press can OPEN a card as a side
       effect of what it closes: the lightbox hands focus back to the
       element that opened it, and a focused trigger shows its card. So
       Escape leaves a card on screen that Escape was meant to dismiss.
       Listener order cannot fix it — the lightbox registers its handler
       on first open, which is after this one — so the second look
       happens a turn later, when every handler for this press has run. */
    setTimeout(function () { if (active) hideImmediate(); }, 0);
  });

  return { attach: attach, hide: hideImmediate };
})();

/* ============ kit.json loader (multi-domain glossary + ext-refs) ============ */
var __okuKit = (function () {
  var kit = { glossary: {}, extrefs: {}, lang: 'en', lang_fallback: ['en'], domains: [], personalization: [] };
  var loaded = false;
  var waiters = [];

  // Every branch of `load()` ends here, and that is the point. The
  // standalone one used to end differently — marking the kit loaded and
  // notifying waiters without handing off to personalization — so
  // `{{key}}` substitution never ran on the delivery mode a reader is
  // most often handed a file of. One exit means a fourth branch cannot
  // forget it.
  function settle(fetched) {
    loaded = true;
    if (typeof __okuPersonalization !== 'undefined') {
      try {
        __okuPersonalization.init((fetched && fetched.personalization) || kit.personalization || []);
      } catch (e) {
        // Loud. A silent `catch` here is what hid a ReferenceError
        // inside `init` for as long as the feature has existed: the
        // served modes DID call it, it threw on its first statement,
        // and nothing anywhere said so.
        if (window.console && console.error) console.error('[oku] personalization failed to start:', e);
      }
    }
    waiters.forEach(function (w) { w(kit); });
    waiters = [];
    return kit;
  }

  // The central registry files the kit ships, by kind — held against
  // kit/glossary and kit/extrefs by test_registry_requests.py.
  var OKU_CENTRAL_REGISTRIES = {
    glossary: ['adhd', 'ai-llm', 'data-platforms', 'doc-tooling', 'hadith', 'voice', 'web'],
    extrefs: ['ai-llm', 'data-platforms', 'doc-tooling', 'web'],
  };

  function load() {
    if (loaded) return Promise.resolve(kit);
    // Standalone build — if the build inlined a kit bundle, hydrate from it.
    var bundleTag = document.getElementById('__oku_kit_bundle__');
    if (bundleTag) {
      try {
        var bundle = JSON.parse(bundleTag.textContent || '{}');
        var bk = bundle.kit || {};
        if (bk.lang) kit.lang = bk.lang;
        if (bk.lang_fallback) kit.lang_fallback = bk.lang_fallback;
        if (bk.domains) kit.domains = bk.domains;
        if (bk.personalization) kit.personalization = bk.personalization;
        if (bundle.glossary) kit.glossary = bundle.glossary;
        if (bundle.extrefs) kit.extrefs = bundle.extrefs;
        // Project-local overrides from kit.json still apply on top.
        if (bk.glossary) {
          Object.keys(bk.glossary).forEach(function (d) {
            kit.glossary[d] = Object.assign({}, kit.glossary[d] || {}, bk.glossary[d]);
          });
        }
        if (bk.extrefs) {
          Object.keys(bk.extrefs).forEach(function (d) {
            kit.extrefs[d] = Object.assign({}, kit.extrefs[d] || {}, bk.extrefs[d]);
          });
        }
      } catch (e) {
        // Malformed bundle — fall through to empty kit.
      }
      return Promise.resolve(settle());
    }
    // Standalone without a kit bundle, or ANY page opened over file://
    // (an opaque origin, so every fetch below is blocked before it can
    // return a 404 we'd handle): degrade silently. Glossary tooltips
    // need the registries; without them the term still renders as text,
    // which beats a console full of scheme errors on the path readers
    // actually use — opening the file off disk.
    if (document.getElementById('__oku_page__') || window.location.protocol === 'file:') {
      return Promise.resolve(settle());
    }
    // Project config lives at the docs root; domain files live in the kit.
    var wa = (window.__okuWithAuth || function (u) { return u; });
    return fetch(wa(__okuDocsRoot + 'kit.json'), { cache: 'no-cache' })
      .then(function (r) {
        if (!r.ok) return null;  // no kit.json is a valid project
        // One that does not parse is not: it turns off the glossary,
        // ext-refs and placeholders, so it is said rather than swallowed.
        return r.json().catch(function (e) {
          var msg = 'kit.json did not parse — glossary, ext-refs and reader placeholders are off: ' + (e && e.message || e);
          console.warn('[oku] ' + msg);
          window.dispatchEvent(new CustomEvent('oku:warnings', {
            detail: [{ code: 'kit-json-unparseable', msg: msg, level: 'error' }]
          }));
          return null;
        });
      })
      .catch(function () { return null; })
      .then(function (data) {
        if (data) {
          if (data.lang) kit.lang = data.lang;
          if (data.lang_fallback) kit.lang_fallback = data.lang_fallback;
          if (data.domains) kit.domains = data.domains;
          if (data.personalization) kit.personalization = data.personalization;
        }
        // Load each domain's central files in parallel — only the ones
        // the kit ships. A domain a project defines in its own kit.json
        // has none, and asking anyway is a 404 on every page load.
        var promises = kit.domains.flatMap(function (d) {
          return ['glossary', 'extrefs'].filter(function (kind) {
            return OKU_CENTRAL_REGISTRIES[kind].indexOf(d) !== -1;
          }).map(function (kind) {
            return fetch(wa(__okuKitBase + kind + '/' + d + '.json'), { cache: 'no-cache' })
              .then(function (r) { return r.ok ? r.json() : null; })
              .catch(function () { return null; })
              .then(function (j) {
                if (j && j.entries) kit[kind][d] = j.entries;
              });
          });
        });
        return Promise.all(promises).then(function () {
          // Apply project-level overrides AFTER central domain files
          // have loaded — otherwise the per-domain fetch .then runs
          // last and wholesale-replaces kit.glossary[d], wiping the
          // override entries.
          if (data && data.glossary) {
            Object.keys(data.glossary).forEach(function (d) {
              kit.glossary[d] = Object.assign({}, kit.glossary[d] || {}, data.glossary[d]);
            });
          }
          if (data && data.extrefs) {
            Object.keys(data.extrefs).forEach(function (d) {
              kit.extrefs[d] = Object.assign({}, kit.extrefs[d] || {}, data.extrefs[d]);
            });
          }
          // Personalization is a kit-level concept: kit.json declares
          // the keys, chrome.js renders the row and swaps `{{key}}` at
          // runtime. `settle` does the hand-off for every branch.
          return settle(data);
        });
      });
  }

  function resolveGlossary(term, opts) {
    opts = opts || {};
    var inDomain = opts.in;
    var lang = opts.lang || kit.lang;
    var domains = inDomain ? [inDomain] : kit.domains;
    for (var i = 0; i < domains.length; i++) {
      var d = domains[i];
      var entry = (kit.glossary[d] || {})[term];
      if (entry) {
        var hit = entry[lang];
        var shownLang = lang;
        if (!hit) {
          for (var j = 0; j < kit.lang_fallback.length; j++) {
            hit = entry[kit.lang_fallback[j]];
            if (hit) { shownLang = kit.lang_fallback[j]; break; }
          }
        }
        if (!hit) {
          var any = Object.keys(entry)[0];
          if (any) { hit = entry[any]; shownLang = any; }
        }
        // An entry is an object per language. Without the language level
        // the fallback picks a STRING, and `.link` on a string is
        // String.prototype.link, which then rendered as an href.
        if (hit && typeof hit === 'object') return { hit: hit, domain: d, lang: shownLang };
      }
    }
    return null;
  }

  function resolveExtRef(name, opts) {
    opts = opts || {};
    var inDomain = opts.in;
    var lang = opts.lang || kit.lang;
    var domains = inDomain ? [inDomain] : kit.domains;
    for (var i = 0; i < domains.length; i++) {
      var d = domains[i];
      var entry = (kit.extrefs[d] || {})[name];
      if (entry) {
        var hit = entry[lang];
        var shownLang = lang;
        if (!hit) {
          for (var j = 0; j < kit.lang_fallback.length; j++) {
            hit = entry[kit.lang_fallback[j]];
            if (hit) { shownLang = kit.lang_fallback[j]; break; }
          }
        }
        if (!hit) {
          var any = Object.keys(entry)[0];
          if (any) { hit = entry[any]; shownLang = any; }
        }
        // An entry is an object per language. Without the language level
        // the fallback picks a STRING, and `.link` on a string is
        // String.prototype.link, which then rendered as an href.
        if (hit && typeof hit === 'object') return { hit: hit, domain: d, lang: shownLang };
      }
    }
    return null;
  }

  function whenReady() {
    if (loaded) return Promise.resolve(kit);
    return new Promise(function (resolve) { waiters.push(resolve); });
  }

  // Defer the initial load until the document is parsed so the standalone
  // detection (looking for the inline page-data script) can see the tag
  // that gets parsed later in body.
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', load);
  } else {
    load();
  }

  return {
    load: load,
    whenReady: whenReady,
    resolveGlossary: resolveGlossary,
    resolveExtRef: resolveExtRef,
    state: function () { return kit; }
  };
})();

/* ============ Inline placeholder personalization (Mintlify lift) ============ *
 * kit.json may declare:
 *   "personalization": [
 *     { "key": "apiKey",    "label": "API Key",    "default": "sk_test_..." },
 *     { "key": "projectId", "label": "Project ID", "default": "proj_demo"   }
 *   ]
 *
 * When present, chrome.js renders a gear icon in the top-right chrome
 * cluster. Clicking opens a small panel with text inputs for each key.
 * Values persist in localStorage under oku-personalization. Code
 * blocks (and anywhere else the reader expects swap-in) get {{key}}
 * substrings replaced at runtime with <span class="okc-personalized">
 * wrappers. Hovering a personalized span shows which key it came from.
 *
 * Why this matters: Mintlify pioneered "set apiKey once, every snippet
 * on every page swaps to your values" — massively reduces tutorial
 * copy-paste friction. oku's no-build constraint means we do this
 * at runtime, not at build time; the localStorage-backed state is the
 * full extent of personalization (no accounts, no server, no SaaS).
 * --------------------------------------------------------------------- */
var __okuPersonalization = (function () {
  var STORAGE_KEY = 'oku-personalization';
  var keys = [];       // [{ key, label, default, type? }]
  var values = {};     // { key: currentValue }
  var panel = null;
  var registered = false;  // the menu row is registered once per page

  function load() {
    try { values = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}'); }
    catch (e) { values = {}; }
    // Only a plain object can hold the values: a stored `null` made every
    // get() throw, and an array dropped whatever was written onto it.
    if (!values || typeof values !== 'object' || Array.isArray(values)) values = {};
  }
  function save() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(values)); }
    catch (e) { /* ignore */ }
  }
  function get(k) {
    if (values[k] !== undefined && values[k] !== '') return values[k];
    var spec = keys.filter(function (x) { return x.key === k; })[0];
    return spec && spec.default !== undefined ? spec.default : '';
  }
  function set(k, v) {
    values[k] = v;
    save();
    applyAll();
  }

  function applyAll() {
    // Update spans already wrapped, then look for new {{key}} occurrences.
    document.querySelectorAll('.okc-personalized').forEach(function (span) {
      var k = span.getAttribute('data-key');
      span.textContent = get(k);
    });
    // Walk likely containers — code blocks, snippets, kbd, and a generic
    // .okc-personalize-target opt-in for prose passages.
    var roots = document.querySelectorAll('pre, code, kbd, .okc-personalize-target');
    var pattern = /\{\{(\w+)\}\}/g;
    roots.forEach(function (root) {
      var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
      var textNodes = [];
      var n;
      while ((n = w.nextNode())) textNodes.push(n);
      textNodes.forEach(function (textNode) {
        var text = textNode.nodeValue;
        if (text.indexOf('{{') === -1) return;
        pattern.lastIndex = 0;
        var hasMatch = false;
        var test;
        while ((test = pattern.exec(text)) !== null) {
          if (keys.some(function (x) { return x.key === test[1]; })) { hasMatch = true; break; }
        }
        if (!hasMatch) return;
        pattern.lastIndex = 0;
        var frag = document.createDocumentFragment();
        var last = 0;
        var m;
        while ((m = pattern.exec(text)) !== null) {
          if (!keys.some(function (x) { return x.key === m[1]; })) continue;
          if (m.index > last) frag.appendChild(document.createTextNode(text.slice(last, m.index)));
          var span = document.createElement('span');
          span.className = 'okc-personalized';
          span.setAttribute('data-key', m[1]);
          span.title = 'Personalized: ' + m[1];
          span.textContent = get(m[1]);
          frag.appendChild(span);
          last = m.index + m[0].length;
        }
        if (last < text.length) frag.appendChild(document.createTextNode(text.slice(last)));
        textNode.parentNode.replaceChild(frag, textNode);
      });
    });
  }

  /* A row rather than a corner button, and it registers rather than
     being listed by the menu: placeholders are declared by a snippet, so
     nothing knows whether this page has any until one is rendered. */
  function buildButton() {
    __okuChromeMenu.register({
      id: 'personalize', order: 50,
      html: function () {
        return '<div class="okt-menu-row" data-row="personalize">' +
          '<span class="okt-menu-label">' + menuWord('Placeholders') + '</span>' +
          '<button type="button" class="okt-menu-open personalize-toggle"' +
            ' aria-label="' + escapeHTML(okuT('Personalize snippet placeholders')) + '"' +
            ' title="' + escapeHTML(okuT('Personalize snippet placeholders')) + '">' +
            ICON_GEAR + '</button>' +
        '</div>';
      },
      wire: function (root) {
        var open = root.querySelector('.personalize-toggle');
        if (open) open.addEventListener('click', function () {
          // The panel is its own overlay with its own text inputs, so the
          // menu steps out of the way rather than stacking on top of it.
          __okuChromeMenu.close(false);
          togglePanel();
        });
      }
    });
  }

  function togglePanel() {
    if (panel && panel.parentNode) {
      panel.parentNode.removeChild(panel);
      panel = null;
      return;
    }
    panel = document.createElement('div');
    panel.className = 'personalize-panel';
    var html = '<header><strong>Personalize</strong>' +
               '<button type="button" class="personalize-close" aria-label="Close">×</button>' +
               '</header><p>' + okuT('Values you enter here swap into every {0} placeholder on the page. Stored only in your browser.', '<code>{{key}}</code>') + '</p>';
    html += '<div class="personalize-fields">';
    keys.forEach(function (k) {
      var current = get(k.key);
      html += '<label class="personalize-field">' +
                '<span class="personalize-label">' + escapeXml(k.label || k.key) + '</span>' +
                '<input type="' + (k.type === 'password' ? 'password' : 'text') +
                  '" data-key="' + k.key + '"' +
                  ' value="' + escapeXml(current) + '"' +
                  ' placeholder="' + escapeXml(k.default || '') + '">' +
              '</label>';
    });
    html += '</div>';
    html += '<footer><button type="button" class="personalize-reset">Reset all</button></footer>';
    panel.innerHTML = html;
    document.body.appendChild(panel);
    panel.querySelector('.personalize-close').addEventListener('click', togglePanel);
    panel.querySelector('.personalize-reset').addEventListener('click', function () {
      values = {};
      save();
      applyAll();
      togglePanel();
    });
    panel.querySelectorAll('input[data-key]').forEach(function (input) {
      input.addEventListener('input', function () { set(input.getAttribute('data-key'), input.value); });
    });
  }

  function init(decl) {
    keys = Array.isArray(decl) ? decl.filter(function (x) { return x && x.key; }) : [];
    if (!keys.length) return;
    load();
    // Seed defaults
    keys.forEach(function (k) {
      if (values[k.key] === undefined && k.default !== undefined) values[k.key] = k.default;
    });
    // `registered`, not `btn`. This read `if (!btn) buildButton();` and
    // no `btn` was ever declared — a leftover from when the control was
    // a corner button rather than a row this module registers with the
    // presentation menu. So `init` threw a ReferenceError on its first
    // call, before `applyAll()`, and the whole feature was dead: no
    // menu row, no substitution, `{{key}}` left on the page as written.
    if (!registered) { buildButton(); registered = true; }
    applyAll();
    window.addEventListener('oku:rendered', applyAll);
  }

  return { init: init, get: get, set: set, applyAll: applyAll };
})();
// Standalone builds inline the page but not the glossary; in that mode
// we render the term inline without a tooltip rather than mark every
// term as "unknown". Detected via the inline page-data script.
var __okuStandalone = function () {
  return !!document.getElementById('__oku_page__');
};

class GlossaryTerm extends HTMLElement {
  connectedCallback() {
    var self = this;
    this.setAttribute('data-oku-tooltip-trigger', '');
    this.classList.add('oku-gloss');
    __okuKit.whenReady().then(function () {
      var term = self.getAttribute('term') || self.textContent;
      var opts = { in: self.getAttribute('in') || undefined, lang: self.getAttribute('lang') || undefined };
      var r = __okuKit.resolveGlossary(term, opts);
      if (r) {
        self.setAttribute('data-def', r.hit.def || '');
        if (r.hit.link) self.setAttribute('data-link', r.hit.link);
        if (r.lang !== (opts.lang || __okuKit.state().lang)) {
          self.setAttribute('data-lang-shown', 'lang: ' + r.lang);
        }
        __okuTooltip.attach(self);
      } else if (__okuStandalone()) {
        // Standalone mode without inline glossary data — render text only.
        self.classList.remove('oku-gloss');
      } else {
        self.setAttribute('data-def', '<em>Unknown term:</em> ' + escapeXml(term));
        self.classList.add('unknown');
        window.dispatchEvent(new CustomEvent('oku:warnings', {
          detail: [{ code: 'unknown-glossary-term', msg: 'No entry for "' + term + '"', level: 'warn' }]
        }));
        __okuTooltip.attach(self);
      }
    });
  }
}
__okuDefine('glossary-term', GlossaryTerm);

/* ============ <ext-ref> Custom Element — Citation card ============ *
 * Per the design audit ("bold move"): treat every external reference as a
 * first-class citation card rather than a footnote-grade link. The element
 * inherits the tooltip-controller hover/click affordance but renders a
 * richer body: type-themed icon (paper / rfc / release / blog / other),
 * source-domain pill, optional author+date row, summary, "View canonical"
 * footer. The 4 source-type themes give visual context at a glance.
 *
 * Data shape (extrefs/<domain>.json entries):
 *   { name, summary, link, type?, author?, published? }
 * Inline overrides on the element take precedence:
 *   <ext-ref name="..." type="paper" author="..." published="2024">
 * --------------------------------------------------------------------- */

var __okuCiteIcons = {
  paper:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>',
  rfc:     '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/></svg>',
  release: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.59 13.41 13.42 20.58a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><line x1="7" y1="7" x2="7.01" y2="7"/></svg>',
  blog:    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19l7-7 3 3-7 7-3-3z"/><path d="M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"/><path d="M2 2l7.586 7.586"/><circle cx="11" cy="11" r="2"/></svg>',
  other:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>',
};

function __okuCiteDomain(link) {
  if (!link) return '';
  try {
    var u = new URL(link, window.location.href);
    return u.hostname.replace(/^www\./, '');
  } catch (e) { return ''; }
}

function __okuCiteType(hit, element) {
  var type = (element.getAttribute('type') || hit.type || '').toLowerCase();
  if (__okuCiteIcons[type]) return type;
  // Infer from the link domain if not declared.
  var dom = __okuCiteDomain(hit.link || '');
  if (/arxiv|doi\.org|acm\.org|springer|sciencedirect|nature\.com|ieee/.test(dom)) return 'paper';
  if (/datatracker\.ietf|w3\.org|rfc-editor|tc39|whatwg/.test(dom))               return 'rfc';
  if (/github\.com\/.+\/releases|releases\.|changelog/.test((hit.link || '')))    return 'release';
  if (/blog|medium\.com|substack|dev\.to/.test(dom))                              return 'blog';
  return 'other';
}

function __okuBuildCitationBody(hit, name, element) {
  var type = __okuCiteType(hit, element);
  var icon = __okuCiteIcons[type] || __okuCiteIcons.other;
  var domain = __okuCiteDomain(hit.link || '');
  var author = element.getAttribute('author') || hit.author || hit.authors || '';
  var published = element.getAttribute('published') || hit.published || hit.date || '';

  var html = '<div class="okt-cite" data-cite-type="' + type + '">';
  html +=   '<div class="okt-cite-head">';
  html +=     '<span class="okt-cite-icon">' + icon + '</span>';
  html +=     '<span class="okt-cite-title">' + escapeXml(hit.name || name) + '</span>';
  html +=   '</div>';
  if (domain) {
    // Render the domain as a clickable link when a destination URL is
    // present. Previous behavior surfaced the URL as a code-chip pill
    // plus a redundant "Learn more →" row; the chip read as code and
    // doubled the click affordances. One link, clearly styled, is
    // enough.
    var citeHref = __okuSafeUrl(hit.link);
    if (citeHref) {
      html += '<a class="okt-cite-domain" href="' + citeHref +
              '" target="_blank" rel="noopener">' + escapeXml(domain) + ' ↗</a>';
    } else {
      html += '<div class="okt-cite-domain">' + escapeXml(domain) + '</div>';
    }
  }
  if (author || published) {
    html += '<div class="okt-cite-meta">';
    if (author)    html += '<span class="okt-cite-author">' + escapeXml(author) + '</span>';
    if (published) html += '<span class="okt-cite-date">' + escapeXml(published) + '</span>';
    html += '</div>';
  }
  // `name`, `link`, `domain`, `author` and `published` on this card all
  // go through escapeXml; `summary` was the one that did not, so a `<`
  // in an ordinary sentence rendered as broken markup.
  if (hit.summary) html += '<div class="okt-cite-summary">' + escapeXml(hit.summary) + '</div>';
  html += '</div>';
  return html;
}

class ExtRef extends HTMLElement {
  connectedCallback() {
    var self = this;
    this.setAttribute('data-oku-tooltip-trigger', '');
    this.classList.add('oku-extref');
    __okuKit.whenReady().then(function () {
      var name = self.getAttribute('name') || self.textContent;
      var opts = { in: self.getAttribute('in') || undefined, lang: self.getAttribute('lang') || undefined };
      var r = __okuKit.resolveExtRef(name, opts);
      if (r) {
        self.setAttribute('data-def', __okuBuildCitationBody(r.hit, name, self));
        // Tag the element itself with the resolved type so authors can
        // theme the inline cite-text (different underline per type).
        var type = __okuCiteType(r.hit, self);
        self.setAttribute('data-cite-type', type);
        // The destination URL is surfaced as a clickable link inside the
        // tooltip's citation card (see __okuBuildCitationBody). The
        // host <ext-ref> element itself is NOT a link — clicking it pins
        // the tooltip; the link inside the tooltip opens the source. A
        // single click action per element keeps the affordance honest.
        if (r.hit.link) {
          self.setAttribute('data-link', r.hit.link);
        }
        __okuTooltip.attach(self);
      } else if (__okuStandalone()) {
        self.classList.remove('oku-extref');
      } else {
        self.setAttribute('data-def', '<em>Unknown reference:</em> ' + escapeXml(name));
        self.classList.add('unknown');
        window.dispatchEvent(new CustomEvent('oku:warnings', {
          detail: [{ code: 'unknown-ext-ref', msg: 'No entry for "' + name + '"', level: 'warn' }]
        }));
        __okuTooltip.attach(self);
      }
    });
  }
}

__okuDefine('ext-ref', ExtRef);
// "<cite>" alias — same behavior as <ext-ref> so authors can use the
// semantically-correct HTML element when citing.
__okuDefine('oku-cite', class extends ExtRef {});

/* ============ <oku-filepath> — a path you can look inside ============ *
 * A document that mentions a file writes its path, and a path in a code
 * span is a dead end: the reader leaves the page, finds the file, comes
 * back. The chip keeps the mention and adds the file — hover for a
 * preview, click for the whole thing, and the path stays copyable
 * either way.
 *
 * WHERE THE BYTES COME FROM. Not from a fetch. The interesting
 * references point outside the served tree (`../src/oku/cli.py`), and a
 * standalone page has an opaque origin where fetch is refused before a
 * request is made. The build resolves every reference and puts the
 * result in the page's own metadata; the renderer hands it to
 * `window.__okuFiles`, keyed by the path AS AUTHORED, which is the
 * attribute this element carries. One supply line, three delivery
 * modes, and no mode where the preview quietly does nothing.
 *
 * A chip whose file did not resolve still renders and still copies. The
 * failure mode of this primitive has to be "the preview does not open",
 * never "the page lost the reference the author wrote".
 * ------------------------------------------------------------------ */

function __okuFileRef(path) {
  var map = window.__okuFiles;
  if (!map) return null;
  return Object.prototype.hasOwnProperty.call(map, path) ? map[path] : null;
}

/* A reference may name a line or a range — `cli.py:120`, `cli.py:120-140`
   — the form compilers print and every editor takes. The same rule as
   the build's `split_line_suffix`: the suffix is read only when the
   whole string found nothing, so a file named `notes:2` stays reachable,
   and the build carries the file once under the path without it. */
function __okuSplitLine(path) {
  var m = /^(.*[^\s:]):(\d+)(?:-(\d+))?$/.exec(String(path || ''));
  if (!m) return null;
  var a = +m[2], b = m[3] ? +m[3] : a;
  if (a < 1) return null;
  // Drawn ordered; `oku check` reports a range written backwards.
  return { path: m[1], line: Math.min(a, b), end: Math.max(a, b) };
}

/* A window of a text around a line, numbered, for the hover card. */
function __okuFileWindow(text, line, end, rows, width) {
  // One trailing newline is how a text file ends, not one more row.
  var all = String(text).replace(/\n$/, '').split('\n');
  var first = Math.max(1, Math.min(line - 2, all.length - rows + 1));
  var out = [];
  for (var n = first; n < first + rows && n <= all.length; n++) {
    var t = all[n - 1];
    if (t.length > width) t = t.slice(0, width) + '…';
    out.push({ n: n, text: t, hit: n >= line && n <= end });
  }
  return out;
}

/* Bytes as a reader reads them. Sizes appear beside a filename, where
   three significant figures is noise: 41 KB, not 41,231 bytes. */
function __okuFileSize(n) {
  if (typeof n !== 'number' || !isFinite(n)) return '';
  if (n < 1024) return n + ' B';
  if (n < 1024 * 1024) return Math.round(n / 1024) + ' KB';
  return (n / (1024 * 1024)).toFixed(1) + ' MB';
}

/* The first few lines, and no more of any one of them than fits. A
   minified file is one line of 200 000 characters, and a tooltip that
   tries to show it lays out the whole string before deciding it does
   not fit. */
function __okuFileHead(text, lines, width) {
  var out = String(text).split('\n').slice(0, lines);
  for (var i = 0; i < out.length; i++) {
    if (out[i].length > width) out[i] = out[i].slice(0, width) + '…';
  }
  return out.join('\n');
}

var __OKU_FILE_LABEL = {
  markdown: 'Markdown',
  text: 'Text',
  image: 'Image',
  video: 'Video',
  audio: 'Audio',
  pdf: 'PDF',
  binary: 'Binary',
};

/* Namespaced for the same reason the rail's landmark words are: these
   are common nouns, the localize walk matches a table key against the
   leaf text of anything under an `.okt-*` host, and author content
   lives there. `Text` as a bare key would rewrite every leaf reading
   `Text` on a translated page. */
function __okuFileKindWord(kind) {
  var word = __OKU_FILE_LABEL[kind] || kind;
  var key = 'file:' + word;
  var out = okuT(key);
  return out === key ? word : out;
}

/* Why a preview is not on offer, in the reader's terms. The status is
   the build's word for it; this turns each into a sentence that names
   what to do next. */
function __okuFileWhy(ref) {
  if (ref.status === 'missing') return okuT('No file at this path when the page was built.');
  if (ref.status === 'outside') {
    return okuT('Outside the project, so its contents do not travel with this page.');
  }
  if (ref.url && !__okuFileMediaKind(ref.kind)) {
    return okuT('Carried as a file beside the page — it opens in a new tab.');
  }
  if (ref.status === 'over-cap') {
    return okuT('Too large to carry inside the page ({0}).', __okuFileSize(ref.bytes));
  }
  return okuT('Nothing to preview — the path is here to copy.');
}

/* The three kinds the viewer draws from a URL itself. Anything else with
   a URL and no text is a file the browser opens on its own. */
function __okuFileMediaKind(kind) {
  return kind === 'image' || kind === 'video' || kind === 'audio';
}

/* An image / video / audio element for a carried file, or null when
   there is nothing to build one from. `scale` sizes the tooltip's copy
   down without a second code path. */
function __okuFileMedia(ref, small) {
  if (!ref.url) return null;
  var el = null;
  if (ref.kind === 'image') {
    el = document.createElement('img');
    el.src = ref.url;
    el.alt = ref.name || ref.path;
  } else if (ref.kind === 'video') {
    el = document.createElement('video');
    el.src = ref.url;
    el.controls = !small;
    el.muted = true;
    el.playsInline = true;
    if (small) el.preload = 'metadata';
  } else if (ref.kind === 'audio') {
    el = document.createElement('audio');
    el.src = ref.url;
    el.controls = true;
  }
  if (el) el.className = 'okt-fp-media' + (small ? ' okt-fp-media-small' : '');
  return el;
}

/* The one line under the filename: what kind of thing this is, how big,
   and how long. Kind first because it is what decides whether the rest
   of the card is a picture or a program. */
function __okuFileMeta(ref) {
  var bits = [];
  if (ref.kind) bits.push(__okuFileKindWord(ref.kind));
  if (ref.bytes != null) bits.push(__okuFileSize(ref.bytes));
  if (ref.lines != null) bits.push(okuT('{0} lines', ref.lines));
  return bits.join(' · ');
}

/* Colour what a hover card previews, the way the viewer colours the same
   file. Highlighted in a detached block and moved in, never in place:
   Prism stamps its language class on the parent <pre>, and the kit's
   `pre[class*="language-"]` rule would then take the card's background
   away. A line window is highlighted as ONE block, from the file's
   first line, and split back into its rows by the viewer's own
   splitter: a row highlighted on its own, or a window without the lines
   above it, has lost the context a token spans — the middle of a
   docstring that opened above the window would come back as code.
   `before` is those lines, kept only as context. A target whose text
   does not match what came back is left plain: colour is added, never a
   character changed. */
function __okuColourCardCode(targets, lang, before) {
  if (!lang || !targets.length || typeof __prismLoader === 'undefined') return;
  var rows = targets.length > 1 || targets[0].classList.contains('okt-fp-card-row');
  var lead = rows && before ? before : [];
  var pre = document.createElement('pre');
  var block = document.createElement('code');
  block.className = 'language-' + lang;
  block.textContent = lead.concat(targets.map(function (t) { return t.textContent; })).join('\n');
  pre.appendChild(block);
  __prismLoader.highlightOnce(pre, lang).then(function (done) {
    if (!done) return;
    var cells = [block];
    if (rows) {
      _hdtWrapCodeLines(block);
      cells = Array.prototype.slice.call(block.querySelectorAll(':scope > .okt-code-line > .okt-code-content'), lead.length);
      // The splitter ends every line but the last with its newline.
      cells.forEach(function (cell) {
        var last = cell.lastChild;
        if (last && last.nodeType === 3 && last.textContent === '\n') cell.removeChild(last);
      });
    }
    if (cells.length !== targets.length) return;
    if (cells.some(function (cell, i) { return cell.textContent !== targets[i].textContent; })) return;
    targets.forEach(function (t, i) {
      while (t.firstChild) t.removeChild(t.firstChild);
      while (cells[i].firstChild) t.appendChild(cells[i].firstChild);
    });
  });
}

/* The hover card. Built as DOM, never as an HTML string: the body is
   the CONTENTS OF A FILE, and a file that happens to contain `<script>`
   is an ordinary file. The glossary tooltip's own body is
   kit-controlled and goes through innerHTML; this one cannot. */
function __okuFileCard(ref) {
  var card = document.createElement('div');
  card.className = 'okt-fp-card';
  card.setAttribute('data-kind', ref.kind || 'unknown');

  var head = document.createElement('div');
  head.className = 'okt-fp-card-head';
  var name = document.createElement('span');
  name.className = 'okt-fp-card-name';
  name.textContent = ref.name || ref.path;
  head.appendChild(name);
  var meta = __okuFileMeta(ref);
  if (meta) {
    var m = document.createElement('span');
    m.className = 'okt-fp-card-meta';
    m.textContent = meta;
    head.appendChild(m);
  }
  card.appendChild(head);

  var media = __okuFileMedia(ref, true);
  if (media) {
    card.appendChild(media);
  } else if (ref.text != null && ref.line) {
    // A reference to a line previews that line: the twelve rows around
    // it, numbered, the named ones marked — the top of a 2,000-line file
    // says nothing about line 1,200.
    var wpre = document.createElement('pre');
    wpre.className = 'okt-fp-card-pre okt-fp-card-window';
    var wcode = document.createElement('code');
    var rowEls = __okuFileWindow(ref.text, ref.line, ref.lineEnd || ref.line, 12, 120).map(function (row) {
      var r = document.createElement('span');
      r.className = 'okt-fp-card-row' + (row.hit ? ' okt-fp-card-hit' : '');
      r.setAttribute('data-n', String(row.n));
      r.textContent = row.text;
      wcode.appendChild(r);
      return r;
    });
    wpre.appendChild(wcode);
    card.appendChild(wpre);
    __okuColourCardCode(rowEls, ref.lang,
      String(ref.text).split('\n').slice(0, Number(rowEls[0].getAttribute('data-n')) - 1));
  } else if (ref.text != null) {
    var pre = document.createElement('pre');
    pre.className = 'okt-fp-card-pre';
    var code = document.createElement('code');
    code.textContent = __okuFileHead(ref.text, 12, 120);
    pre.appendChild(code);
    card.appendChild(pre);
    __okuColourCardCode([code], ref.lang);
    if (ref.lines > 12) {
      var more = document.createElement('div');
      more.className = 'okt-fp-card-more';
      more.textContent = okuT('+{0} more lines', ref.lines - 12);
      card.appendChild(more);
    }
  } else {
    var why = document.createElement('div');
    why.className = 'okt-fp-card-why';
    why.textContent = __okuFileWhy(ref);
    card.appendChild(why);
  }

  var hint = document.createElement('div');
  hint.className = 'okt-fp-card-hint';
  hint.textContent = __okuFileOpenable(ref) ? okuT('click to open') : okuT('click to pin');
  card.appendChild(hint);
  return card;
}

function __okuFileOpenable(ref) {
  return !!(ref && (ref.text != null || ref.url));
}

/* The popup, for a reference that resolved. Every kind opens in the
   file viewer — markdown rendered, text as code, media as itself — so a
   .md reached through a chip and one reached through a link are the
   same experience, and a file opened from a viewed file opens on top
   of it with a way back.

   One exception: a still image opened from the PAGE gets the pan/zoom
   stage, where the reader wants to look closer. Inside the viewer it
   is one more file in the trail.

   A reference with nothing to show never reaches this: its chip is not
   openable, and the reason lives on the hover card, where the reader
   already is. A popup that explains an absence is a control that
   answers a question nobody asked it. */
function __okuFileOpen(ref) {
  if (ref.rel && __okuHostOpen(__okuFileStore.absPath(ref.rel), ref.line)) return;
  // A file that travelled BESIDE the page rather than inside it: a PDF,
  // a binary, a text file past the inline cap. `oku pack` lays each one
  // out as a real file and gives the chip its URL, and the browser opens
  // it the way it opens any file — a PDF in its own viewer — in a tab of
  // its own, because a frame for it is what a host's CSP refuses first.
  if (ref.text == null && ref.url && !__okuFileMediaKind(ref.kind)) {
    window.open(ref.url, '_blank', 'noopener');
    return;
  }
  if (ref.kind === 'image' && !__okuMdViewer.isOpen()) {
    var media = __okuFileMedia(ref, false);
    if (media) {
      __okuLightbox.open(media, { panZoom: true, title: ref.path });
      return;
    }
  }
  __okuMdViewer.openRef(ref);
}

class OkuFilePath extends HTMLElement {
  connectedCallback() {
    // The lightbox moves live nodes in and out on expand, and this
    // element consumes its own text to build its chip. Without the
    // guard the second pass reads an empty label.
    if (this._initialized) return;
    this._initialized = true;

    var path = this.getAttribute('path') || this.textContent.trim();
    var label = this.textContent.trim() || path;
    // Inside a viewed file the path is relative to THAT file, and only
    // a lookup by place can answer it — the page's own keys are paths
    // relative to the page, and the same string can name another file.
    var base = this.closest('[data-oku-file-base]');
    var find = function (p) {
      return base ? __okuFileStore.lookup(base.getAttribute('data-oku-file-base'), p) : __okuFileRef(p);
    };
    var found = find(path);
    var at = found ? null : __okuSplitLine(path);
    if (at) found = find(at.path);
    if (!found) at = null;
    // A copy: the entry is shared by every chip naming that file, and
    // each chip keeps the path its own author wrote.
    var ref = found ? Object.assign({}, found, { path: path })
      : { path: path, name: path.split('/').pop(), status: 'unknown' };
    if (at) {
      ref.line = at.line;
      ref.lineEnd = at.end;
      ref.name = (found.name || at.path.split('/').pop()) + ':' + at.line + (at.end > at.line ? '-' + at.end : '');
    }
    this._ref = ref;

    this.className = 'okt-fp';
    this.setAttribute('data-kind', ref.kind || 'unknown');
    this.setAttribute('data-status', ref.status || 'unknown');
    this.innerHTML = '';

    var icon = document.createElement('span');
    icon.className = 'okt-fp-icon';
    icon.innerHTML = ref.status === 'ok' ? ICON_FILE : ICON_FILE_OFF;
    this.appendChild(icon);

    var text = document.createElement('code');
    text.className = 'okt-fp-label';
    text.textContent = label;
    this.appendChild(text);

    var copy = document.createElement('button');
    copy.type = 'button';
    copy.className = 'okt-fp-copy';
    copy.innerHTML = ICON_CLIPBOARD;
    copy.title = okuT('Copy the path');
    copy.setAttribute('aria-label', okuT('Copy the path'));
    this.appendChild(copy);

    var self = this;
    copy.addEventListener('click', function (e) {
      // The chip is a tooltip trigger and the button sits inside it;
      // without this the copy also pins the card over the thing the
      // reader just clicked.
      e.stopPropagation();
      e.preventDefault();
      __okuClipboardWrite(path).then(function () {
        copy.classList.add('okt-flash-ok');
        setTimeout(function () { copy.classList.remove('okt-flash-ok'); }, 1200);
      }, function () {
        copy.classList.add('okt-flash-fail');
        setTimeout(function () { copy.classList.remove('okt-flash-fail'); }, 1200);
      });
    });

    var openable = __okuFileOpenable(ref);
    this.setAttribute('data-oku-tooltip-trigger', '');
    __okuTooltip.attach(this, {
      render: function () { return __okuFileCard(self._ref); },
      pinOnClick: !openable,
      // When the file opens, the label is the control and carries the
      // tab stop; when it does not, the card is all there is and the
      // chip itself has to be reachable.
      focusable: !openable,
    });

    if (openable) {
      text.setAttribute('role', 'button');
      text.setAttribute('tabindex', '0');
      var openFile = function (e) {
        if (e.target.closest('.okt-fp-copy')) return;
        e.preventDefault();
        e.stopPropagation();
        __okuTooltip.hide();
        __okuFileOpen(self._ref);
      };
      this.addEventListener('click', openFile);
      // `role="button"` on anything that is not a <button> promises
      // keyboard activation the browser does not provide: Enter and
      // Space fire click on a real button and on nothing else. Without
      // this the chip was reachable by Tab and could not be opened.
      this.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ' || e.key === 'Spacebar') openFile(e);
      });
    }
  }
}
__okuDefine('oku-filepath', OkuFilePath);


/* ============ Shared chart palette helper ============
 * Resolves a series colour from either:
 *   * a named token (accent / warn / danger / success / muted) that
 *     maps to a top-level CSS variable, or
 *   * the rotating --series-N ramp (1..10) when the author didn't
 *     pin one. Renderers that have many series fall back via
 *     pickColor(series.color, seriesIdx).
 * --------------------------------------------------------------- */
/* The ONE tone table. Every renderer reads this object rather than a
 * copy of it: thirty renderers once carried their own literal, and two
 * of them had lost `muted` — the same drift that left the bar family's
 * CSS with a muted swatch and no muted fill. */
var __okuChartPalette = {
  accent: 'var(--accent)',
  warn: 'var(--warning)',
  danger: 'var(--danger)',
  success: 'var(--success)',
  muted: 'var(--text-soft)'
};
function __okuPickColor(name, idx) {
  if (name && __okuChartPalette[name]) return __okuChartPalette[name];
  // Rotate through the 10-series ramp; CSS variables resolve to
  // the current theme's values at paint time.
  var i = ((idx || 0) % 10) + 1;
  return 'var(--series-' + i + ')';
}

/* ============ <oku-chart> Custom Element ============ *
 * Generic data-driven SVG chart. Scatter and line types.
 * Series data lives in a child <script type="application/json">.
 * For row-per-item horizontal bars, use the bar-chart block instead
 * (handled directly by the renderer for layout-stability reasons).
 * --------------------------------------------------------------- */
class OkuChart extends HTMLElement {
  connectedCallback() {
    // Guard against re-init when the host is moved (e.g., relocated
    // into the lightbox stage). connectedCallback fires on every
    // reparent; without this guard we'd wipe innerHTML and lose all
    // wired interactivity. The render only runs once per host.
    if (this._initialized) return;
    this._initialized = true;
    var dataNode = this.querySelector('script[type="application/json"]:not([data-extras])');
    var extrasNodes = this.querySelectorAll('script[data-extras]');
    var series = [];
    if (dataNode) {
      try {
        series = JSON.parse(dataNode.textContent || '[]');
      } catch (e) {
        // An empty box is indistinguishable from a chart of zero rows,
        // so malformed data used to look like authored emptiness.
        series = [];
        window.dispatchEvent(new CustomEvent('oku:warnings', {
          detail: [{
            code: 'chart-data-unparseable',
            msg: 'A chart rendered empty — its data is not valid JSON: ' + (e.message || e),
            level: 'error'
          }]
        }));
      }
    }
    // Extras hold type-specific payloads that don't fit the `series`
    // shape — quadrant reference lines, donut slices, etc.
    var extras = {};
    Array.prototype.forEach.call(extrasNodes, function (n) {
      var key = n.getAttribute('data-extras');
      if (!key) return;
      try { extras[key] = JSON.parse(n.textContent || 'null'); } catch (e) { /* keep as undefined */ }
    });
    this._series   = series;
    this._extras   = extras;
    this._type     = this.getAttribute('type') || 'scatter';
    // Canonical-type → legacy-alias normalisation. The renderer.js
    // chart-block dispatcher does this same step before creating the
    // oku-chart element, but direct DOM creation (or any code that
    // sets type="plot"/"arc"/"bar" without going through the renderer)
    // would otherwise leave OkuChart's dispatcher without a matching
    // branch. Mirror the renderer.js logic so both entry points
    // converge on the same internal type.
    var _modeAttr = (this.getAttribute('mode') || '').toLowerCase();
    var _marksAttr = (this.getAttribute('marks') || '').toLowerCase();
    if (this._type === 'plot') {
      var marksList = _marksAttr ? _marksAttr.split(',').map(function (s) { return s.trim(); }) : ['dots'];
      if (marksList.indexOf('area') !== -1)      this._type = 'area';
      else if (marksList.indexOf('line') !== -1) this._type = 'line';
      else                                        this._type = 'scatter';
    } else if (this._type === 'arc') {
      this._type = _modeAttr === 'pie' ? 'pie' : 'donut';
    } else if (this._type === 'bar' && (_modeAttr === 'stacked' || _modeAttr === 'grouped')) {
      // Not actually rendered here (bar goes through renderer.js), but
      // keep the mapping consistent if someone reaches this branch.
      this._type = _modeAttr === 'stacked' ? 'stacked-bar' : 'grouped-bar';
    }
    this._title    = this.getAttribute('title') || '';
    this._xLabel   = this.getAttribute('x-label') || '';
    this._yLabel   = this.getAttribute('y-label') || '';
    this._xScale   = (this.getAttribute('x-scale') || 'linear').toLowerCase();
    this._yScale   = (this.getAttribute('y-scale') || 'linear').toLowerCase();
    // Chart-type unification overrides — read directly from the host
    // attributes the renderer sets when an author opts into canonical
    // shapes (type=plot/arc/bar) or overrides an alias preset (e.g.
    // type=pie + arc.end=270 → a 3/4 pie). All optional; undefined
    // falls back to the legacy renderer behaviour for the type.
    var marksAttr = this.getAttribute('marks');
    this._marks = marksAttr ? marksAttr.split(',').map(function (s) { return s.trim(); }) : null;
    this._mode = this.getAttribute('mode') || null;
    var arcStartAttr = this.getAttribute('arc-start');
    var arcEndAttr   = this.getAttribute('arc-end');
    this._arcStart = arcStartAttr !== null ? parseFloat(arcStartAttr) : null;
    this._arcEnd   = arcEndAttr   !== null ? parseFloat(arcEndAttr)   : null;
    var innerRadiusAttr = this.getAttribute('inner-radius');
    this._innerRadius = innerRadiusAttr !== null ? parseFloat(innerRadiusAttr) : null;
    // Curve shape for line/area connectors. "smooth" => Catmull-Rom
    // spline through the points; anything else falls back to linear.
    this._curve = (this.getAttribute('curve') || 'linear').toLowerCase();

    this.innerHTML = '';
    if (dataNode) this.appendChild(dataNode);
    Array.prototype.forEach.call(extrasNodes, function (n) { this.appendChild(n); }, this);

    // Non-Cartesian types branch off here — no axis derivation, no
    // pan/zoom. Each owns its own SVG layout; the shared toolbar
    // (copy / screenshot / lightbox) attaches the same way.
    var nonCartesian = {
      donut: '_renderDonut',
      pie:   '_renderDonut',
      heatmap: '_renderHeatmap',
      sparkline: '_renderSparkline',
      waffle: '_renderWaffle',
      gauge: '_renderGauge',
      radar: '_renderRadar',
      'box-plot': '_renderBoxPlot',
      bullet: '_renderBullet',
      slope: '_renderSlope',
      histogram: '_renderHistogram',
      'calendar-heatmap': '_renderCalendarHeatmap',
      treemap: '_renderTreemap',
      ridgeline: '_renderRidgeline',
      funnel: '_renderFunnel',
      sankey: '_renderSankey',
      network: '_renderNetwork',
      'scatter-matrix': '_renderScatterMatrix',
      'parallel-coordinates': '_renderParallelCoordinates',
      chord: '_renderChord',
      geo: '_renderGeo',
      // `tile-map` is the honest name for what this renderer actually
      // builds: a tile cartogram (one cell per region in a coarse 11×7
      // grid). `geo` stays an alias because every existing doc page
      // emits that type — no breakage. New pages should use tile-map.
      'tile-map': '_renderGeo',
      'dot-plot':   '_renderDotPlot',
      density:      '_renderDensity',
      candlestick:  '_renderCandlestick',
      sunburst:     '_renderSunburst',
      marimekko:    '_renderMarimekko',
      stream:       '_renderStream',
      violin:       '_renderViolin',
      beeswarm:     '_renderBeeswarm',
      waterfall:    '_renderWaterfall',
      lollipop:     '_renderLollipop',
      dumbbell:     '_renderDumbbell',
      'polar-area': '_renderPolarArea',
      gantt:        '_renderGantt',
      bump:         '_renderBump',
      'population-pyramid': '_renderPopulationPyramid',
      'connected-scatter':  '_renderConnectedScatter',
      horizon:              '_renderHorizon',
      hexbin:               '_renderHexbin',
      'arc-diagram':        '_renderArcDiagram',
      'range-bar':          '_renderRangeBar',
      pareto:               '_renderPareto'
    };
    if (nonCartesian[this._type]) {
      this[nonCartesian[this._type]]();
      // Wire the shared rich-tooltip controller so non-Cartesian
      // charts (donut, pie, heatmap, treemap, funnel, waffle,
      // gauge, radar, box-plot, bullet, slope, histogram,
      // calendar-heatmap, ridgeline, sankey, network, scatter-
      // matrix, parallel-coordinates, chord, geo, sparkline) get
      // hover / pin / click-outside / Escape just like the
      // Cartesian charts. Each renderer above tags its anchors
      // with `data-hover-payload` (or the legacy `.okc-slice`,
      // `.okc-treemap-cell rect`, `.okc-funnel-band` shapes); the
      // generic `rich('[data-hover-payload]', …)` wrapper picks
      // them up. Without this call, ONLY scatter / line / area /
      // bubble / quadrant ever fired tooltips — the rest were
      // statically decorated and silent.
      this._wireInteractivity();
      this._attachToolbar();
      var selfNC = this;
      __okuScheduleFit(function () { selfNC._fitTextToViewBox(); });
      return;
    }

    var allPoints = [];
    series.forEach(function (s) { (s.data || []).forEach(function (p) { allPoints.push(p); }); });
    if (allPoints.length === 0) {
      this.appendChild(document.createTextNode(''));
      return;
    }
    var xs = allPoints.map(function (p) { return p.x; });
    var ys = allPoints.map(function (p) { return p.y; });
    var xMin = Math.min.apply(null, xs), xMax = Math.max.apply(null, xs);
    var yMin = Math.min.apply(null, ys), yMax = Math.max.apply(null, ys);
    if (xMin === xMax) { xMin -= 1; xMax += 1; }
    if (yMin === yMax) { yMin -= 1; yMax += 1; }
    var xPad = (xMax - xMin) * 0.05;
    var yPad = (yMax - yMin) * 0.05;
    // A log axis needs a positive domain of some width: the bounds come
    // from the SMALLEST positive value (the first one put x=1 at
    // -Infinity behind a 100), and an axis with nothing positive on it
    // is drawn linear rather than as log(negative), which is NaN.
    if (this._xScale === 'log' && !__okuLogDomainFits(xs)) this._xScale = 'linear';
    if (this._yScale === 'log' && !__okuLogDomainFits(ys)) this._yScale = 'linear';
    if (this._xScale !== 'log') { xMin -= xPad; xMax += xPad; }
    if (this._yScale !== 'log') { yMin -= yPad; yMax += yPad; }
    if (this._xScale === 'log') { var lx = __okuLogDomain(xs); xMin = lx[0]; xMax = lx[1]; }
    if (this._yScale === 'log') { var ly = __okuLogDomain(ys); yMin = ly[0]; yMax = ly[1]; }

    // Quadrant charts need extra top/bottom padding so the corner
    // region labels (TL/TR/BL/BR) can sit OUTSIDE the plot bounds.
    // Earlier rounds placed them inside at the corners + faded them
    // on hover — a workaround. The right answer is to never put them
    // where data can land.
    var isQuadrant = this._type === 'quadrant';
    this._W = 640; this._H = 360;
    this._pad = {
      top: (this._title ? 32 : 16) + (isQuadrant ? 22 : 0),
      right: 24,
      bottom: (this._xLabel ? 50 : 32) + (isQuadrant ? 22 : 0),
      left: this._yLabel ? 56 : 40,
    };
    this._plotW = this._W - this._pad.left - this._pad.right;
    this._plotH = this._H - this._pad.top  - this._pad.bottom;

    // A fresh layout takes the legend's row afresh (see _render).
    this._legend = null;
    this._origView = { xMin: xMin, xMax: xMax, yMin: yMin, yMax: yMax };
    this._view = Object.assign({}, this._origView);

    this._render();
    this._attachToolbar();
    this._attachPanZoom();
  }

  _render() {
    var self = this;
    var v = this._view;
    var xLog = this._xScale === 'log', yLog = this._yScale === 'log';
    // The gutter holds the widest y label at THIS view, so a zoom that
    // makes the labels finer widens it rather than cutting each one. It
    // only grows: a gutter that shrank back would move the plot under a
    // reader panning across it.
    var yTicks = yLog ? logTicks(v.yMin, v.yMax) : niceTicks(v.yMin, v.yMax, 5);
    var yText = fmtTicks(yTicks);
    var gutter = okuTickGutter(yText, this._pad.left);
    if (gutter > this._pad.left) {
      this._plotW -= gutter - this._pad.left;
      this._pad.left = gutter;
    }
    // The series legend follows the quadrant labels' rule: a row under
    // the title, with its room taken above the plot. Inside the plot's
    // top-right corner it sat on an opaque backing over whatever data was
    // there — each of the five shipped Cartesian examples had a point
    // under it — and no corner stays clear once a pan or a zoom moves the
    // data. Decided on the first render, after the gutter, so the row
    // starts where the plot does; the chart grows by the row rather than
    // the plot shrinking, and later renders leave it where it is.
    if (!this._legend) {
      var lgX = this._pad.left, lgW = this._W - this._pad.left - this._pad.right;
      var lgRows = this._seriesLegendLayout(this._series, lgX, lgW).rows;
      var lgH = lgRows ? lgRows * 18 + 4 : 0;
      this._legend = { x: lgX, y: this._title ? 28 : 8, width: lgW };
      this._pad.top += lgH;
      this._H += lgH;
    }
    var pad = this._pad, plotW = this._plotW, plotH = this._plotH;
    var W = this._W, H = this._H;

    function sx(x) {
      if (xLog) {
        if (x <= 0) x = v.xMin;
        return pad.left + (Math.log(x / v.xMin) / Math.log(v.xMax / v.xMin)) * plotW;
      }
      return pad.left + ((x - v.xMin) / (v.xMax - v.xMin)) * plotW;
    }
    function sy(y) {
      if (yLog) {
        if (y <= 0) y = v.yMin;
        return pad.top + plotH - (Math.log(y / v.yMin) / Math.log(v.yMax / v.yMin)) * plotH;
      }
      return pad.top + plotH - ((y - v.yMin) / (v.yMax - v.yMin)) * plotH;
    }
    // Cache the inverse mappings for the pan/zoom logic.
    this._sx = sx; this._sy = sy;

    // Cartesian series colours come from __okuPickColor — see
    // the shared palette helper near the top of the chart section.

    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + (this._title || (this._type + ' chart')) + '" class="okc-svg">');
    // Clip rect so the plot doesn't bleed into the chrome when zoomed.
    // The id must be unique per chart: url(#…) resolves to the FIRST
    // element with that id in the DOCUMENT, so a shared id made every
    // chart on a page clip to the first chart's plot rect — points cut
    // off or spilling over, depending on which chart came first.
    var clipId = 'okc-clip-' + (++__okuClipSeq);
    parts.push('<defs><clipPath id="' + clipId + '"><rect x="' + pad.left + '" y="' + pad.top + '" width="' + plotW + '" height="' + plotH + '"/></clipPath></defs>');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Axes
    parts.push('<line x1="' + pad.left + '" y1="' + (pad.top + plotH) + '" x2="' + (W - pad.right) + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    parts.push('<line x1="' + pad.left + '" y1="' + pad.top + '" x2="' + pad.left + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    // An axis label is centred on its axis and grows both ways, so
    // its room is the axis and nothing else told it that. Rotated, it
    // grows UPWARD into the title row — measured on the bubble
    // example, a long y-label reached 20 units into the title and the
    // two were drawn over each other. The x-label has the same shape
    // one axis over, where it runs past the plot instead.
    var axisFit = okuFitAxisTicks([this._xLabel || '', this._yLabel || ''],
                                  { slot: Math.max(plotW, plotH), gap: 24, minChars: 1 });
    if (this._xLabel) parts.push(axisFit.text(pad.left + plotW / 2, H - 14,
      this._xLabel + (xLog ? ' (log)' : ''), 'okc-axis-label', 'middle', plotW));
    if (this._yLabel) {
      var yMid = pad.top + plotH / 2;
      parts.push(axisFit.text(14, yMid, this._yLabel + (yLog ? ' (log)' : ''), 'okc-axis-label', 'middle', plotH)
        .replace('<text ', '<text transform="rotate(-90 14,' + yMid + ')" '));
    }
    // Ticks — log uses powers; linear uses 5 evenly-spaced.
    function logTicks(min, max) {
      var ticks = [];
      var lo = Math.floor(Math.log10(min));
      var hi = Math.ceil(Math.log10(max));
      for (var p = lo; p <= hi; p++) {
        var v = Math.pow(10, p);
        if (v >= min && v <= max) ticks.push(v);
      }
      // Add interior 2 / 5 / 10 multiples if the range is short.
      if (ticks.length < 4) {
        ticks = [];
        for (var p2 = lo; p2 <= hi; p2++) {
          [1, 2, 5].forEach(function (m) {
            var v = m * Math.pow(10, p2);
            if (v >= min && v <= max) ticks.push(v);
          });
        }
      }
      return ticks;
    }
    // Linear ticks land on human-friendly values (1 / 2 / 2.5 / 5 × 10ᵏ)
    // INSIDE the domain, so a "Day" axis reads 1,2,3… instead of the raw
    // even-split 0.78,2.3,3.9,5.6,7.3. The domain itself is left alone
    // (it tracks data / pan-zoom view), so the outermost ticks sit just
    // inside the axis ends — which is the conventional look. A degenerate
    // (zero-width) range falls back to the bare endpoint.
    function niceTicks(min, max, count) {
      if (!(max > min)) return [min];
      var raw = (max - min) / Math.max(1, count);
      var mag = Math.pow(10, Math.floor(Math.log10(raw)));
      var f = raw / mag;
      var step = (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * mag;
      var start = Math.ceil(min / step) * step;
      var n = Math.floor((max - start) / step + 1e-9);
      var ticks = [];
      for (var i = 0; i <= n; i++) {
        // toPrecision then back to Number strips float drift (0.30000000004).
        ticks.push(Number((start + i * step).toPrecision(12)));
      }
      return ticks.length ? ticks : [min, max];
    }
    var xTicks = xLog ? logTicks(v.xMin, v.xMax) : niceTicks(v.xMin, v.xMax, 5);
    var xText = fmtTicks(xTicks);
    xTicks.forEach(function (val, ti) {
      var pos = sx(val);
      parts.push('<line x1="' + pos + '" y1="' + (pad.top + plotH) + '" x2="' + pos + '" y2="' + (pad.top + plotH + 4) + '" class="okc-axis"/>');
      parts.push('<text x="' + pos + '" y="' + (pad.top + plotH + 16) + '" text-anchor="middle" class="okc-tick">' + xText[ti] + '</text>');
    });
    yTicks.forEach(function (val, ti) {
      var pos = sy(val);
      parts.push('<line x1="' + (pad.left - 4) + '" y1="' + pos + '" x2="' + pad.left + '" y2="' + pos + '" class="okc-axis"/>');
      parts.push('<text x="' + (pad.left - 6) + '" y="' + (pos + 4) + '" text-anchor="end" class="okc-tick">' + yText[ti] + '</text>');
    });

    // Quadrant overlay: two reference lines underlay the data; corner
    // labels are deferred (rendered after the dots in `quadrantLabelParts`
    // below) so a dot that happens to sit at the corner can't garble the
    // label text. The reference lines are intentionally drawn BEFORE the
    // dots so the dots sit on top of them.
    var quadrantLabelParts = [];
    if (self._type === 'quadrant' && self._extras && self._extras.quadrants) {
      var q = self._extras.quadrants;
      if (typeof q.x === 'number') {
        var qx = sx(q.x);
        parts.push('<line x1="' + qx + '" y1="' + pad.top + '" x2="' + qx + '" y2="' + (pad.top + plotH) + '" class="okc-quadrant"/>');
      }
      if (typeof q.y === 'number') {
        var qy = sy(q.y);
        parts.push('<line x1="' + pad.left + '" y1="' + qy + '" x2="' + (W - pad.right) + '" y2="' + qy + '" class="okc-quadrant"/>');
      }
      if (Array.isArray(q.labels)) {
        var ql = q.labels;
        // Order: [TL, TR, BL, BR]. Labels sit OUTSIDE the plot
        // bounds: TL/TR above the top axis, BL/BR below the bottom
        // x-tick row. That guarantees no data point can ever land
        // on top of them — earlier rounds put them inside the
        // corners and tried to fade-on-hover, which still left
        // them occluding data at rest. Out-of-plot is the only
        // honest fix.
        // Two labels per row, one anchored to each end of the plot,
        // so each one's room is half the plot and neither knew it: a
        // pair of region names ran 450 units into each other, drawn
        // one over the other in the middle of the top edge. minChars
        // is 1 because these four are not an axis — thinning them
        // would drop a region name, and a region with no name is a
        // quadrant chart doing nothing.
        var qRoom = Math.max(40, plotW / 2 - 8);
        var qFit = okuFitAxisTicks(ql, { slot: qRoom, gap: 8, minChars: 1 });
        function regionLabel(text, x, y, anchor) {
          quadrantLabelParts.push(qFit.text(x, y, text, 'okc-quadrant-label', anchor, qRoom));
        }
        var topLabelY    = pad.top - 8;
        var bottomLabelY = pad.top + plotH + (self._xLabel ? 42 : 28);
        if (ql[0]) regionLabel(ql[0], pad.left,                topLabelY,    'start');
        if (ql[1]) regionLabel(ql[1], W - pad.right,           topLabelY,    'end');
        if (ql[2]) regionLabel(ql[2], pad.left,                bottomLabelY, 'start');
        if (ql[3]) regionLabel(ql[3], W - pad.right,           bottomLabelY, 'end');
      }
    }

    // Plot region (clipped). All series + their dots / labels live here so
    // points that scroll past the axes don't leak.
    parts.push('<g clip-path="url(#' + clipId + ')">');
    var plotMidX = pad.left + plotW / 2;
    var drawsConnector = (self._type === 'line' || self._type === 'area');
    var drawsFill = (self._type === 'area');
    var drawsBubble = (self._type === 'bubble');
    this._series.forEach(function (s, i) {
      // Author-named colour wins; otherwise rotate through the
      // extended --series-N palette so multi-series Cartesian
      // charts get distinct colours past the 5-name vocabulary.
      var color = __okuPickColor(s.color, i);
      parts.push('<g class="okc-series" data-series-idx="' + i + '">');
      if (drawsConnector) {
        var data = s.data || [];
        if (data.length) {
          // Curve style — author opts into "smooth" for Catmull-Rom
          // splines through the points; default is linear. The two
          // builders return a valid SVG `d` string starting with M.
          // Smooth path is computed only when there are ≥2 points
          // (a single-point connector has no shape to smooth).
          var d;
          if (self._curve === 'smooth' && data.length >= 2) {
            // Catmull-Rom → Cubic Bezier conversion. Tension=0.5
            // is the canonical default (matches d3.curveCatmullRom).
            // Endpoints reflect (P0 = P1; P_n = P_n-1) so the curve
            // starts/ends without a leading derivative kink.
            var pts = data.map(function (p) { return { x: sx(p.x), y: sy(p.y) }; });
            var n = pts.length;
            var dParts = ['M ' + pts[0].x + ' ' + pts[0].y];
            for (var k = 0; k < n - 1; k++) {
              var p0 = pts[k - 1 < 0 ? 0 : k - 1];
              var p1 = pts[k];
              var p2 = pts[k + 1];
              var p3 = pts[k + 2 >= n ? n - 1 : k + 2];
              var cp1x = p1.x + (p2.x - p0.x) / 6;
              var cp1y = p1.y + (p2.y - p0.y) / 6;
              var cp2x = p2.x - (p3.x - p1.x) / 6;
              var cp2y = p2.y - (p3.y - p1.y) / 6;
              dParts.push('C ' + cp1x.toFixed(2) + ' ' + cp1y.toFixed(2) +
                          ' ' + cp2x.toFixed(2) + ' ' + cp2y.toFixed(2) +
                          ' ' + p2.x.toFixed(2) + ' ' + p2.y.toFixed(2));
            }
            d = dParts.join(' ');
          } else {
            d = data.map(function (p, idx) {
              return (idx === 0 ? 'M ' : 'L ') + sx(p.x) + ' ' + sy(p.y);
            }).join(' ');
          }
          if (drawsFill) {
            // Close down to a baseline so the polygon is filled. Use
            // y=0 when the range straddles zero, otherwise the y-axis
            // minimum (which keeps the fill within the plot rect).
            var baseY = (v.yMin <= 0 && v.yMax >= 0) ? sy(0) : sy(v.yMin);
            var firstX = sx(data[0].x), lastX = sx(data[data.length - 1].x);
            var areaD = d + ' L ' + lastX + ' ' + baseY + ' L ' + firstX + ' ' + baseY + ' Z';
            parts.push('<path d="' + areaD + '" fill="' + color + '" fill-opacity="0.18" stroke="none" class="okc-area"/>');
          }
          parts.push('<path d="' + d + '" fill="none" stroke="' + color + '" stroke-width="2" class="okc-line"/>');
        }
      }
      (s.data || []).forEach(function (p, j) {
        var key = i + '-' + j;
        var dotLabel = escapeXml(String(p.label != null ? p.label : ''));
        var seriesLbl = escapeXml(String(s.label != null ? s.label : ''));
        var px = sx(p.x), py = sy(p.y);
        // Bubble: radius from p.size (sqrt so dot area is proportional
        // to size). Clamp to a reasonable range so a single large
        // outlier doesn't fill the plot.
        var r = 4;
        if (drawsBubble && p.size != null) {
          var s2 = Math.abs(+p.size) || 0;
          r = Math.max(4, Math.min(28, Math.sqrt(s2) * 1.2));
        }
        parts.push(
          '<circle cx="' + px + '" cy="' + py + '" r="' + r + '" fill="' + color +
          (drawsBubble ? '" fill-opacity="0.55' : '') +
          '" class="okc-dot"' +
          ' data-point-key="' + key + '" data-x="' + p.x + '" data-y="' + p.y +
          '" data-point-label="' + dotLabel + '" data-series-label="' + seriesLbl + '"' +
          ' tabindex="0" role="img" aria-label="' +
            (seriesLbl ? seriesLbl + ': ' : '') + (dotLabel ? dotLabel + ' ' : '') +
            '(' + fmtReading(p.x) + ', ' + fmtReading(p.y) + ')' +
          '"/>'
        );
        if (p.label) {
          var goRight = px < plotMidX;
          // Bubbles can be 4-28 px in radius; a fixed 8 px offset
          // landed labels INSIDE the bubble for the larger ones
          // (user's "Auth"/"Logging" overlap). Scale the offset to
          // r + 8 so the label clears the bubble edge regardless of
          // size; scatter (r=4) still ends up at a tight 12 px.
          var labelOffset = r + 8;
          var lx = goRight ? (px + labelOffset) : (px - labelOffset);
          var anchor = goRight ? 'start' : 'end';
          // The dot and the offset ride along so the side can be
          // re-decided once the label has been measured: which side
          // fits depends on the label's width, and a string has no
          // width until it is in the document.
          parts.push(
            '<text x="' + lx + '" y="' + (py + 4) +
            '" text-anchor="' + anchor + '"' +
            ' class="okc-point-label" data-point-key="' + key + '"' +
            ' data-dot-x="' + px + '" data-dot-off="' + labelOffset + '" tabindex="0">' +
            escapeXml(p.label) + '</text>'
          );
        }
      });
      parts.push('</g>');
    });
    parts.push('</g>'); // /clip
    // Quadrant labels render LAST so they sit above any dot that
    // happens to share their corner — the opaque pill backing keeps
    // text legible. Their fixed-corner positioning is intentional
    // (the reader's eye scans corners for region labels).
    if (quadrantLabelParts.length) {
      parts.push(quadrantLabelParts.join(''));
    }
    // The series legend, in the row the first render took for it.
    var legendPalette = this._series.map(function (s, i) { return __okuPickColor(s.color, i); });
    parts.push(this._renderSeriesLegend(this._series, legendPalette, this._legend));
    // Synced cursor (vertical dashed line) — sits at the top of the
    // plot region and is shown/positioned by _wireCartesianCursor on
    // pointer-move. Gives the reader a single "where am I" indicator
    // across every series, with the tooltip listing each series's
    // value at the cursor's x. Skipped for quadrant because quadrant
    // axes carry semantic labels (e.g. "effort × value") that don't
    // benefit from a sweep.
    if (self._type !== 'quadrant') {
      parts.push('<line class="okc-cartesian-cursor" x1="0" y1="' + pad.top + '" x2="0" y2="' + (pad.top + plotH) + '" visibility="hidden" pointer-events="none"/>');
    }
    parts.push('</svg>');

    var oldSvg = this.querySelector(':scope > .okc-svg');
    if (oldSvg) oldSvg.remove();
    this.insertAdjacentHTML('beforeend', parts.join(''));
    this._wireInteractivity();
    if (self._type !== 'quadrant') {
      this._wireCartesianCursor({
        padLeft: pad.left, padRight: pad.right,
        padTop: pad.top, plotW: plotW, plotH: plotH,
        W: W, sx: sx, sy: sy
      });
    }
    // SVG must be in the DOM before getBBox() reports anything sane.
    // Defer to next frame so layout has a chance to settle.
    // Order, not coincidence: the side a label sits on decides how
    // much room it has, and the fit shortens to the room it finds. A
    // fit that ran first would trim against the side the label is
    // about to leave, and only a resize would put that right.
    requestAnimationFrame(function () {
      self._deconflictLabels();
      self._fitTextToViewBox();
    });
  }

  /* Synced cursor for Cartesian charts. Tracks the pointer's x
     (mapped back through the chart's x-scale), drops a vertical
     dashed line that spans the plot region, and updates the rich
     tooltip with one row per series — "at x = ?, series A is ?,
     series B is ?" — so the reader compares all series at the same
     x in a single glance. */
  /* Generic vertical cursor for any SVG chart with a numeric or
     categorical x-axis. Renders a dashed accent line that follows
     the pointer between the supplied plotBounds. Cheap to opt into
     from a renderer — pass the plot rectangle and the rest is
     wiring. Used by box-plot / histogram / candlestick / density /
     beeswarm / dot-plot. The richer Cartesian cursor (with nearest-
     point lookup + multi-series tooltip) is a separate method. */
  /* Emit a horizontal series-legend swatch row inside an SVG.
     Used by chart types whose multi-series colour-coding would
     otherwise be a guessing game (marimekko, stream, anything else
     that paints per-series fills without a built-in legend).

     opts:
       x, y       — top-left of the legend row (viewBox coords)
       width      — total horizontal room available
       idxAttr    — data-* suffix written on each chip, for legend-hover
                    wiring downstream (defaults to "series-idx")

     The row is auto-clipped: if `width` won't fit every label, the
     chips overflow to a second row on a 18-px stride. Each chip
     carries data-legend-hover so the existing legend-hover CSS
     reactions still apply. */
  _renderSeriesLegend(series, palette, opts) {
    var lay = this._seriesLegendLayout(series, opts.x, opts.width);
    if (!lay.chips.length) return '';
    var idxAttr = opts.idxAttr || 'series-idx';
    var html = '<g class="okc-series-legend" pointer-events="all">';
    lay.chips.forEach(function (c) {
      var cx = c.x, cy = opts.y + c.row * lay.rowH;
      var color = palette[c.i % palette.length];
      html += '<g class="okc-legend-chip" tabindex="0" role="button" aria-label="' +
                 escapeXml(okuT('Toggle {0} series', c.label)) + '" data-legend-hover="' + c.i +
                 '" data-' + idxAttr + '="' + c.i + '">';
      html +=   '<rect x="' + cx + '" y="' + (cy + 1) + '" width="' + lay.swatch + '" height="' + lay.swatch + '" rx="2" fill="' + color + '"/>';
      html +=   '<text x="' + (cx + lay.swatch + 4) + '" y="' + (cy + 9) + '" class="okc-legend" font-size="' + lay.fontPx + '">' + escapeXml(c.label) + '<title>' + escapeXml(c.full) + '</title></text>';
      html += '</g>';
    });
    html += '</g>';
    return html;
  }

  /* Where each chip of a series-legend row goes, and how many rows that
     takes. Painting and reserving room both ask this, so a chart reserves
     exactly what is painted: three renderers kept their own copy of the
     wrap rule — sunburst with an older character width, marimekko and
     stream with one row whatever the labels — and a second row was
     drawn over the plot. `i` is the chip's index in `series`, unlabelled
     entries included, so it addresses the series it toggles. */
  _seriesLegendLayout(series, x0, width) {
    var swatch = 11, gap = 6, rowH = 18, fontPx = 11;
    var chW = fontPx * OKU_EM_PER_CHAR;
    // Wrapping to the next row only helps a chip that is narrower than
    // the row. One wider than the whole legend has nowhere to wrap to
    // and ran off the viewBox, so cap it here.
    var maxChars = Math.max(4, Math.floor((width - swatch - 4 - gap) / chW));
    var chips = [], cx = x0, row = 0;
    (series || []).forEach(function (s, i) {
      if (!s || !s.label) return;
      var full = String(s.label);
      var label = full.length > maxChars ? full.slice(0, maxChars - 1).replace(/\s+$/, '') + '…' : full;
      // The same estimate that decided maxChars decides the packing:
      // measuring the chip with a narrower character than the one the
      // cap used is how two chips end up on top of each other.
      var labW = Math.max(20, Math.ceil(label.length * chW) + 2);
      var chipW = swatch + 4 + labW + gap;
      if (cx + chipW > x0 + width && cx > x0) { cx = x0; row++; }
      chips.push({ i: i, full: full, label: label, x: cx, row: row });
      cx += chipW;
    });
    return { chips: chips, rows: chips.length ? row + 1 : 0, rowH: rowH, swatch: swatch, fontPx: fontPx };
  }

  _wireGenericVerticalCursor(plotBounds, opts) {
    var self = this;
    var svg = self.querySelector('svg.okc-svg');
    if (!svg) return;
    var existing = svg.querySelector('.okc-generic-cursor');
    if (existing) existing.remove();
    var cursor = document.createElementNS('http://www.w3.org/2000/svg', 'line');
    cursor.setAttribute('class', 'okc-generic-cursor');
    cursor.setAttribute('y1', plotBounds.top);
    cursor.setAttribute('y2', plotBounds.bottom);
    cursor.setAttribute('visibility', 'hidden');
    cursor.setAttribute('pointer-events', 'none');
    svg.appendChild(cursor);
    function svgX(ev) {
      var pt = svg.createSVGPoint();
      pt.x = ev.clientX; pt.y = ev.clientY;
      var ctm = svg.getScreenCTM();
      return ctm ? pt.matrixTransform(ctm.inverse()).x : null;
    }
    var seriesLookup = opts && opts.seriesLookup;
    function svgY(ev) {
      var pt = svg.createSVGPoint();
      pt.x = ev.clientX; pt.y = ev.clientY;
      var ctm = svg.getScreenCTM();
      return ctm ? pt.matrixTransform(ctm.inverse()).y : null;
    }
    svg.addEventListener('mousemove', function (ev) {
      if (self._tipPinned) return;
      var x = svgX(ev), y = svgY(ev);
      // Constrain to the plot area on BOTH axes — earlier rounds
      // checked x only, so hovering the title row or the margin
      // above the plot still flashed the cursor. The user reported
      // that as "vertical cursor shows over the title".
      if (x === null || x < plotBounds.left || x > plotBounds.right ||
          y === null || y < plotBounds.top  || y > plotBounds.bottom) {
        cursor.setAttribute('visibility', 'hidden');
        if (self._hideCursorTip) self._hideCursorTip();
        return;
      }
      cursor.setAttribute('x1', x);
      cursor.setAttribute('x2', x);
      cursor.setAttribute('visibility', 'visible');
      // If the renderer registered a series-lookup callback, build a
      // per-series intersection tooltip — same shape as the Cartesian
      // cursor uses. Lets the reader read off values at the cursor's x
      // without hovering each individual point.
      if (seriesLookup && self._showCursorTip) {
        var payload = seriesLookup(x);
        if (payload && payload.kv && payload.kv.length) {
          self._showCursorTip(payload, ev.clientX, svg.getBoundingClientRect().top);
        }
      }
    });
    svg.addEventListener('mouseleave', function () {
      cursor.setAttribute('visibility', 'hidden');
      if (self._hideCursorTip && !self._tipPinned) self._hideCursorTip();
    });
  }

  _wireCartesianCursor(opts) {
    var self = this;
    var svg = self.querySelector('svg.okc-svg');
    if (!svg) return;
    var cursor = svg.querySelector('.okc-cartesian-cursor');
    if (!cursor) return;
    // Invert the x scale so a screen-space x maps back to the data
    // domain. For linear: just lerp the plot region. For log: same,
    // because sx() above already used the log basis — we use sx()
    // as the forward map and binary-invert.
    function pointerToViewBoxX(ev) {
      var pt = svg.createSVGPoint();
      pt.x = ev.clientX; pt.y = ev.clientY;
      var ctm = svg.getScreenCTM();
      if (!ctm) return null;
      return pt.matrixTransform(ctm.inverse()).x;
    }
    function move(ev) {
      if (self._tipPinned) return;
      var vx = pointerToViewBoxX(ev);
      if (vx === null || vx < opts.padLeft || vx > opts.padLeft + opts.plotW) {
        cursor.setAttribute('visibility', 'hidden');
        if (self._hideCursorTip) self._hideCursorTip();
        return;
      }
      // For each series, find the data point with the closest x to
      // the cursor. Some series sample irregularly — nearest-point
      // works for all without assuming sorted-by-x data.
      var bestX = null;
      var rows = [];
      (self._series || []).forEach(function (s, sIdx) {
        var pts = s.data || [];
        if (!pts.length) return;
        var nearest = pts[0];
        var bestDelta = Math.abs(opts.sx(nearest.x) - vx);
        for (var i = 1; i < pts.length; i++) {
          var d = Math.abs(opts.sx(pts[i].x) - vx);
          if (d < bestDelta) { bestDelta = d; nearest = pts[i]; }
        }
        if (bestX === null) bestX = nearest.x;
        rows.push({
          k: s.label || ('series ' + (sIdx + 1)),
          v: fmtReading(nearest.y) + (nearest.label ? ' (' + nearest.label + ')' : '')
        });
      });
      if (!rows.length) return;
      cursor.setAttribute('x1', vx);
      cursor.setAttribute('x2', vx);
      cursor.setAttribute('visibility', 'visible');
      if (self._showCursorTip) {
        self._showCursorTip({
          label: (self._xLabel ? self._xLabel + ' ≈ ' : 'x ≈ ') + fmtReading(bestX),
          kv: rows
        }, ev.clientX, svg.getBoundingClientRect().top);
      }
    }
    function leave() {
      cursor.setAttribute('visibility', 'hidden');
      if (self._hideCursorTip && !self._tipPinned) self._hideCursorTip();
    }
    svg.addEventListener('mousemove', move);
    svg.addEventListener('mouseleave', leave);
  }

  /* Push overlapping point labels onto staggered y-offsets so they don't
     read as a single garbled run. If a label still has nowhere to go
     (too many neighbors or it's sitting inside a no-fly zone like a
     quadrant corner pill OR the legend cluster), hide it — the
     existing dot-hover sync brings it back via the `.hovered` reveal
     rule in CSS. */
  _deconflictLabels() {
    var svg = this.querySelector(':scope > .okc-svg');
    if (!svg) return;
    var labels = Array.prototype.slice.call(svg.querySelectorAll('.okc-point-label'));
    if (labels.length < 1) return;
    // Reset any prior adjustments (re-render path: zoom/pan).
    labels.forEach(function (l) {
      l.classList.remove('okc-label-hidden', 'okc-label-shifted');
      if (l.dataset.origY) l.setAttribute('y', l.dataset.origY);
      else l.dataset.origY = l.getAttribute('y');
    });
    // Side before stacking. The emit picks the side from the dot's
    // position alone (`px < plotMidX`), which is right for a short
    // label and wrong for a long one: a dot just left of the middle
    // sends a 40-character label off the right edge, where the plot
    // clip cuts it. Now that the labels are in the document they can
    // be measured, so each one goes to the side that actually holds
    // it — and only where that side is genuinely roomier, so a short
    // label keeps the placement the reader expects.
    var band = this._plotBandOf(svg);
    if (band) {
      labels.forEach(function (el) {
        var dx = parseFloat(el.dataset.dotX), off = parseFloat(el.dataset.dotOff);
        if (!isFinite(dx) || !isFinite(off)) return;
        var w;
        try { w = el.getBBox().width; } catch (e) { return; }
        if (!w) return;
        var roomRight = band.x2 - (dx + off);
        var roomLeft = (dx - off) - band.x1;
        var right = el.getAttribute('text-anchor') !== 'end';
        var mine = right ? roomRight : roomLeft;
        var other = right ? roomLeft : roomRight;
        if (w <= mine || other <= mine) return;
        el.setAttribute('text-anchor', right ? 'end' : 'start');
        el.setAttribute('x', right ? (dx - off) : (dx + off));
      });
      // And the same question on the other axis, which had no answer
      // at all. A label's baseline is its dot's centre plus 4, so a
      // dot sitting ON the top of the plot puts the label's ascender
      // above the clip and the first letter loses its top: measured
      // on the SHIPPED quadrant example, `B` was 11.5 units over. A
      // few units of slide off the dot is not noticeable; half a
      // letter is.
      labels.forEach(function (el) {
        var bb;
        try { bb = el.getBBox(); } catch (e) { return; }
        if (!bb || !bb.height || bb.height > band.y2 - band.y1) return;
        var y = parseFloat(el.getAttribute('y')) || 0;
        var over = Math.max(0, band.y1 - bb.y) - Math.max(0, bb.y + bb.height - band.y2);
        if (Math.abs(over) < 0.5) return;
        el.setAttribute('y', y + over);
        el.dataset.origY = String(y + over);
      });
    }
    var boxes = [];
    for (var i = 0; i < labels.length; i++) {
      var bb;
      try { bb = labels[i].getBBox(); } catch (e) { continue; }
      if (!bb || !bb.width) continue;
      boxes.push({
        el: labels[i],
        x1: bb.x, x2: bb.x + bb.width,
        y1: bb.y, y2: bb.y + bb.height,
        h: bb.height,
      });
    }
    if (!boxes.length) return;
    boxes.sort(function (a, b) { return a.x1 - b.x1; });
    var lineH = (boxes[0] && boxes[0].h ? boxes[0].h : 14) + 3;
    // Treat labels within GAP_PX of each other as crowded — pure bbox
    // overlap underestimates how cramped the chart reads, because two
    // labels separated by a few pixels still look like one run.
    // 16px ≈ one em at our 11px label font, which is the smallest
    // separation a reader reliably parses as two labels rather than one.
    var GAP_PX = 16;
    function clash(a, b) {
      return !(a.x2 + GAP_PX < b.x1 || b.x2 + GAP_PX < a.x1
            || a.y2 + 1 < b.y1 || b.y2 + 1 < a.y1);
    }
    var offsets = [0, -lineH, lineH, -2 * lineH, 2 * lineH, -3 * lineH, 3 * lineH];
    var placed = [];
    function hitsNoFly(cand) {
      // The plot clip is a no-fly zone from the outside in: an offset
      // that solves a collision by moving the label past the clip has
      // not solved anything, it has cut the label instead.
      return !!band && (cand.y1 < band.y1 - 0.5 || cand.y2 > band.y2 + 0.5);
    }
    boxes.forEach(function (box) {
      var found = null;
      for (var k = 0; k < offsets.length; k++) {
        var oy = offsets[k];
        var cand = { x1: box.x1, x2: box.x2, y1: box.y1 + oy, y2: box.y2 + oy };
        if (hitsNoFly(cand)) continue;
        var hit = false;
        for (var p = 0; p < placed.length; p++) {
          if (clash(placed[p], cand)) { hit = true; break; }
        }
        if (!hit) { found = oy; break; }
      }
      if (found !== null) {
        if (found !== 0) {
          var oy0 = parseFloat(box.el.dataset.origY) || parseFloat(box.el.getAttribute('y')) || 0;
          box.el.setAttribute('y', oy0 + found);
          box.el.classList.add('okc-label-shifted');
        }
        placed.push({ x1: box.x1, x2: box.x2, y1: box.y1 + found, y2: box.y2 + found });
      } else {
        // Too crowded OR every offset lands on a no-fly zone — hide.
        // The existing dot-hover sync (.hovered) reveals it on demand
        // via the CSS reveal rule.
        box.el.classList.add('okc-label-hidden');
      }
    });
  }

  /* The rect the plot clip cuts at, in the svg's own user units —
     the same space getBBox reports in, which is why this is read off
     the clipPath rather than off a bounding rect. */
  _plotBandOf(svg) {
    var g = svg.querySelector('g[clip-path]');
    var raw = g && g.getAttribute('clip-path');
    var id = raw && (raw.match(/url\(["']?#([^"')]+)/) || [])[1];
    var cp = id && svg.ownerDocument.getElementById(id);
    var rect = cp && cp.querySelector('rect');
    if (!rect) return null;
    var x = parseFloat(rect.getAttribute('x')) || 0;
    var w = parseFloat(rect.getAttribute('width')) || 0;
    var y = parseFloat(rect.getAttribute('height')) ? parseFloat(rect.getAttribute('y')) || 0 : 0;
    var h = parseFloat(rect.getAttribute('height')) || 0;
    return (w > 1 && h > 1) ? { x1: x, x2: x + w, y1: y, y2: y + h } : null;
  }

  /* Run the viewBox text fit over whatever this chart just drew.
     Called by every render path, Cartesian and not, because the
     clipping it catches is not specific to one family — see
     __okuFitSvgTextToViewBox. */
  _fitTextToViewBox() {
    var svgs = Array.prototype.slice.call(this.querySelectorAll('svg.okc-svg'));
    if (!svgs.length) return;
    svgs.forEach(function (svg) { __okuFitSvgTextToViewBox(svg); });
    if (typeof ResizeObserver !== 'function') return;
    // Re-decide at every size the chart is actually shown at: a chart
    // in a closed fold has no box to measure yet, the reading column
    // has three widths, and the lightbox is a different chart-width
    // altogether. The fit itself changes no box, so this cannot loop.
    if (this._fitObserver) this._fitObserver.disconnect();
    this._fitObserver = new ResizeObserver(function (entries) {
      var targets = entries.map(function (e) { return e.target; });
      __okuScheduleFit(function () { targets.forEach(__okuFitSvgTextToViewBox); });
    });
    var ro = this._fitObserver;
    svgs.forEach(function (svg) { ro.observe(svg); });
  }

  /* Donut render — distribution over `slices: [{label, value, color?}]`.
     Skips the Cartesian render path entirely (no axes, no pan/zoom).
     Slice geometry: cumulative angles starting at -π/2 (top), each
     slice as an SVG arc path. A centre label shows the total. Legend
     chips on the right map colour to slice label.

     The arc-flag is set when the slice covers > 180° so the arc takes
     the long way around; otherwise SVG would short-circuit through
     the donut centre. */
  _renderDonut() {
    var slices = (this._extras && this._extras.slices) || [];
    var total = 0;
    for (var i = 0; i < slices.length; i++) total += Math.max(0, +slices[i].value || 0);
    if (total <= 0 || slices.length < 1) {
      this.appendChild(document.createTextNode(''));
      return;
    }
    var palette = __okuChartPalette;
    var W = 420, H = 320;
    var cx = 140, cy = H / 2;
    var rOuter = 110;
    // type=pie renders with no inner hole; donut keeps the empty centre
    // for the total-readout. Author can override with the inner_radius
    // property (0-0.95 fraction of rOuter) — e.g. pie+inner_radius=0.3
    // for a thick ring without leaving the pie sugar form.
    var isPie = this._type === 'pie';
    var defaultInner = isPie ? 0 : 64;
    var rInner = this._innerRadius !== null && this._innerRadius !== undefined
      ? Math.round(rOuter * Math.max(0, Math.min(0.95, this._innerRadius)))
      : defaultInner;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || (isPie ? 'Pie chart' : 'Donut chart')) + '" class="okc-svg okc-donut' + (isPie ? ' okc-pie' : '') + '">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');

    // Sweep angles: defaults to a full circle starting at 12 o'clock,
    // overridable by the arc.start / arc.end author fields (in degrees
    // clockwise from 12). end < start is treated as a counter-clockwise
    // arc by absolute value of the delta — the slices still progress
    // in declaration order.
    var DEG = Math.PI / 180;
    var sweepStartDeg = this._arcStart !== null && this._arcStart !== undefined ? this._arcStart : 0;
    var sweepEndDeg   = this._arcEnd   !== null && this._arcEnd   !== undefined ? this._arcEnd   : 360;
    var sweepRadians  = (sweepEndDeg - sweepStartDeg) * DEG;
    if (sweepRadians === 0) sweepRadians = Math.PI * 2;
    var angleStart = -Math.PI / 2 + sweepStartDeg * DEG;
    slices.forEach(function (slice, idx) {
      var value = Math.max(0, +slice.value || 0);
      if (value <= 0) return;
      var fraction = value / total;
      var angleEnd = angleStart + fraction * sweepRadians;
      // largeArc is on the slice's actual angular extent — not on
      // the fraction-of-total. For partial sweeps (e.g. a 3/4 pie)
      // a 50% slice covers 135° and should NOT use the long arc.
      var largeArc = Math.abs(fraction * sweepRadians) > Math.PI ? 1 : 0;
      var x1 = cx + rOuter * Math.cos(angleStart);
      var y1 = cy + rOuter * Math.sin(angleStart);
      var x2 = cx + rOuter * Math.cos(angleEnd);
      var y2 = cy + rOuter * Math.sin(angleEnd);
      var d;
      if (rInner <= 0) {
        // Pie geometry — close through the centre. A 0-radius inner
        // arc renders degenerate in browsers (the slice disappears),
        // so route the path back to the centre with an explicit L
        // segment and skip the inner arc entirely.
        d = 'M ' + x1 + ' ' + y1 +
            ' A ' + rOuter + ' ' + rOuter + ' 0 ' + largeArc + ' 1 ' + x2 + ' ' + y2 +
            ' L ' + cx + ' ' + cy +
            ' Z';
      } else {
        var ix1 = cx + rInner * Math.cos(angleEnd);
        var iy1 = cy + rInner * Math.sin(angleEnd);
        var ix2 = cx + rInner * Math.cos(angleStart);
        var iy2 = cy + rInner * Math.sin(angleStart);
        d = 'M ' + x1 + ' ' + y1 +
            ' A ' + rOuter + ' ' + rOuter + ' 0 ' + largeArc + ' 1 ' + x2 + ' ' + y2 +
            ' L ' + ix1 + ' ' + iy1 +
            ' A ' + rInner + ' ' + rInner + ' 0 ' + largeArc + ' 0 ' + ix2 + ' ' + iy2 +
            ' Z';
      }
      var color = palette[slice.color] || palette.accent;
      parts.push('<path d="' + d + '" fill="' + color + '" class="okc-slice"' +
                 ' data-slice-idx="' + idx + '"' +
                 ' data-slice-label="' + escapeXml(slice.label || '') + '"' +
                 ' data-slice-value="' + value + '"' +
                 ' data-slice-share="' + fraction.toFixed(4) + '"' +
                 ' data-slice-total="' + total + '"' +
                 ' tabindex="0" role="img" aria-label="' + escapeXml(slice.label || '') + ': ' + fmtReading(value) + ' (' + Math.round(fraction * 100) + '%)"/>');
      angleStart = angleEnd;
    });

    // Centre readout — total + caption. Donut has the empty centre
    // to fit the readout; pie covers the centre with slice geometry,
    // so the readout would overlay a slice. Skip it for pie.
    if (!isPie) {
      parts.push('<text x="' + cx + '" y="' + (cy - 4) + '" text-anchor="middle" class="okc-donut-total">' + escapeXml(fmtNum(total)) + '</text>');
      // Drawn when the chart renders, which on a served page can be
      // before the string table has arrived — so the word is looked up
      // now AND named for the localize pass that runs once it lands.
      parts.push('<text x="' + cx + '" y="' + (cy + 16) + '" text-anchor="middle" class="okc-donut-caption" data-oku-t="menu:Total">' + escapeXml(menuWord('Total')) + '</text>');
    }

    // Legend on the right side, one row per slice.
    var lx = 280;
    slices.forEach(function (slice, idx) {
      var color = palette[slice.color] || palette.accent;
      var ly = 64 + idx * 22;
      var pct = Math.round((Math.max(0, +slice.value || 0) / total) * 100);
      parts.push('<g class="okc-donut-legend" data-slice-idx="' + idx + '" tabindex="0" role="button" aria-pressed="false" aria-label="' + escapeXml(okuT('Toggle {0} series', slice.label || 'slice')) + '">' +
                 '<rect x="' + lx + '" y="' + (ly - 10) + '" width="12" height="12" rx="2" fill="' + color + '"/>' +
                 '<text x="' + (lx + 18) + '" y="' + ly + '" class="okc-donut-legend-label">' +
                   escapeXml(slice.label || '') + ' · ' + pct + '%' +
                 '</text></g>');
    });
    parts.push('</svg>');
    var svg = document.createRange().createContextualFragment(parts.join(''));
    this.appendChild(svg);
  }

  /* ---- Tier-1 / Tier-3 extension renderers --------------------- *
   * Each is a self-contained SVG emitter that reads its payload from
   * this._extras[<type>], computes a viewBox-sized layout, and appends
   * the produced SVG fragment to the host. No pan/zoom; the shared
   * toolbar (copy / screenshot / lightbox) wires up after each.       */

  _renderHeatmap() {
    var x = (this._extras && this._extras.heatmap) || {};
    var cells = x.cells || [];
    if (!cells.length || !cells[0] || !cells[0].length) return;
    var rows = cells.length, cols = cells[0].length;
    var vmin = Infinity, vmax = -Infinity;
    for (var ri = 0; ri < rows; ri++) {
      for (var ci = 0; ci < cols; ci++) {
        var v = +cells[ri][ci];
        if (v < vmin) vmin = v;
        if (v > vmax) vmax = v;
      }
    }
    if (Array.isArray(x.domain) && x.domain.length === 2) {
      vmin = +x.domain[0]; vmax = +x.domain[1];
    }
    var diverging = x.scale === 'diverging';
    var cell = 34;
    // Reserve more vertical headroom when column labels are long — the
    // -45° rotation extends the label up and to the left of its column
    // anchor; without enough headroom the leftmost label clips the title
    // and the rest visually crowd into the cell rim. Same idea for row
    // labels: scale the left gutter with the longest label.
    /* Both gutters used to be a function of the longest label with no
       ceiling — `maxRowLabelLen * 7 + 16` and `maxColLabelLen * 5 + 28`
       — and W and H are built from them, so a long label did not
       squeeze the plot, it GREW the whole figure: the container then
       scaled the svg down and every cell and every label shrank with
       it. The column labels still collided, because a -45deg label's
       room is its own diagonal (cell / cos45) and nothing was fitting
       them to it. Measured on the shipped example with real labels: 30
       collisions between column labels and between a column label and
       the row labels it swept through.

       A gutter is a share of the figure, and the label is fitted to
       the gutter it gets. */
    var rowFit = okuFitLabelGutter(x.row_labels || [],
      { width: cols * cell, fontPx: 11, maxFrac: 0.45, minW: 96, pad: 16 });
    var colFit = okuFitAxisTicks(x.col_labels || [],
      { slot: cell * 1.41, fontPx: 11, gap: 4, minChars: 3 });
    var labelLeft = (x.row_labels && x.row_labels.length) ? rowFit.gutter : 4;
    // sin(45) of the fitted label, plus the 28 the anchor already sat above.
    /* The rotated run's own vertical reach, plus the clearance its
       LOWER-LEFT corner needs: a -45deg label anchored just above the
       grid dips below its own baseline by half a line, and the first
       column's tail reaches left into the row-label gutter, where the
       first row's label is. Measured before the clearance: a 22px
       collision between `00 Ku…` and `svc-a Kul…`. */
    var colDrop = 22;
    var labelTop  = (x.col_labels && x.col_labels.length)
      ? Math.max(72, Math.round(colFit.maxChars * 11 * OKU_EM_PER_CHAR * 0.71) + 28 + colDrop) : 4;
    var titleTop  = this._title ? 28 : 0;
    var W = labelLeft + cols * cell + 12;
    var H = titleTop + labelTop + rows * cell + 12;
    function tone(v) {
      if (diverging) return v >= 0 ? 'var(--accent)' : 'var(--danger)';
      return 'var(--accent)';
    }
    function alpha(v) {
      if (diverging) {
        var span = Math.max(Math.abs(vmin), Math.abs(vmax)) || 1;
        return Math.max(0.08, Math.min(1, Math.abs(v) / span));
      }
      var span2 = (vmax - vmin) || 1;
      var t = (v - vmin) / span2;
      return Math.max(0.08, Math.min(1, t));
    }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Heatmap') + '" class="okc-svg okc-heatmap">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    if (x.col_labels && x.col_labels.length) {
      for (var c = 0; c < cols; c++) {
        var cxp = labelLeft + c * cell + cell / 2;
        // Push the anchor 12px above the cell row so the rotated
        // label doesn't visually touch the cell's top edge.
        var cyp = titleTop + labelTop - colDrop;
        var colFull = String(x.col_labels[c] || '');
        var colShort = colFit.fit(colFull);
        parts.push('<text x="' + cxp + '" y="' + cyp + '" text-anchor="end" class="okc-heatmap-label" transform="rotate(-45 ' + cxp + ',' + cyp + ')">' +
                   escapeXml(colShort) + (colShort === colFull ? '' : '<title>' + escapeXml(colFull) + '</title>') + '</text>');
      }
    }
    if (x.row_labels && x.row_labels.length) {
      for (var r = 0; r < rows; r++) {
        var ry = titleTop + labelTop + r * cell + cell / 2 + 4;
        var rowFull = String(x.row_labels[r] || '');
        var rowShort = rowFit.fit(rowFull);
        parts.push('<text x="' + (labelLeft - 6) + '" y="' + ry + '" text-anchor="end" class="okc-heatmap-label">' +
                   escapeXml(rowShort) + (rowShort === rowFull ? '' : '<title>' + escapeXml(rowFull) + '</title>') + '</text>');
      }
    }
    for (var i = 0; i < rows; i++) {
      for (var j = 0; j < cols; j++) {
        var val = +cells[i][j];
        var px = labelLeft + j * cell;
        var py = titleTop + labelTop + i * cell;
        var rowLabel = (x.row_labels && x.row_labels[i]) || ('row ' + (i + 1));
        var colLabel = (x.col_labels && x.col_labels[j]) || ('col ' + (j + 1));
        var payload = JSON.stringify({
          label: rowLabel + ' × ' + colLabel,
          kv: [{ k: 'value', v: fmtReading(val) }]
        });
        parts.push('<rect x="' + px + '" y="' + py + '" width="' + markSize(cell - 2) + '" height="' + markSize(cell - 2) + '" rx="3" fill="' + tone(val) + '" fill-opacity="' + alpha(val).toFixed(3) + '" class="okc-heatmap-cell" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml(rowLabel + ' × ' + colLabel + ': ' + fmtReading(val)) + '</title></rect>');
      }
    }
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  _renderSparkline() {
    var x = (this._extras && this._extras.sparkline) || {};
    var values = (x.values || []).map(Number);
    if (!values.length) return;
    var variant = x.variant || 'line';
    var W = 120, H = 28, pad = 2;
    var minV = Math.min.apply(null, values);
    var maxV = Math.max.apply(null, values);
    if (minV === maxV) { minV -= 1; maxV += 1; }
    var plotW = W - pad * 2, plotH = H - pad * 2;
    function px(i) { return pad + (values.length === 1 ? plotW / 2 : (i / (values.length - 1)) * plotW); }
    function py(v) { return pad + plotH - ((v - minV) / (maxV - minV)) * plotH; }
    // Summary stats for the rich-hover tooltip — min / max / first /
    // last / mean. The cursor handles per-point readout via
    // _wireSparklineCursor; the tooltip on the SVG host covers the
    // overall-shape summary that the cursor can't.
    var sumV = 0;
    for (var sIdx = 0; sIdx < values.length; sIdx++) sumV += values[sIdx];
    var sparkPayload = JSON.stringify({
      label: this._title || 'sparkline',
      kv: [
        { k: 'min',   v: fmtReading(minV) },
        { k: 'max',   v: fmtReading(maxV) },
        { k: 'first', v: fmtReading(values[0]) },
        { k: 'last',  v: fmtReading(values[values.length - 1]) },
        { k: 'mean',  v: fmtReading(sumV / values.length) },
        { k: 'n',     v: String(values.length) }
      ]
    });
    var parts = [];
    parts.push('<span class="okc-sparkline-row"><svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'sparkline') + '" class="okc-svg okc-sparkline" tabindex="0" data-hover-payload="' + escapeXml(sparkPayload) + '">');
    if (variant === 'bar') {
      var barW = plotW / values.length - 1;
      for (var bi = 0; bi < values.length; bi++) {
        var bx = pad + bi * (plotW / values.length);
        var by = py(values[bi]);
        parts.push('<rect x="' + bx + '" y="' + by + '" width="' + Math.max(1, barW) + '" height="' + (pad + plotH - by) + '" class="okc-sparkline-bar"/>');
      }
    } else {
      var d = values.map(function (v, i) { return (i === 0 ? 'M ' : 'L ') + px(i).toFixed(2) + ' ' + py(v).toFixed(2); }).join(' ');
      if (variant === 'area') {
        var area = d + ' L ' + px(values.length - 1).toFixed(2) + ' ' + (pad + plotH) + ' L ' + px(0).toFixed(2) + ' ' + (pad + plotH) + ' Z';
        parts.push('<path d="' + area + '" class="okc-sparkline-area"/>');
      }
      parts.push('<path d="' + d + '" class="okc-sparkline-line"/>');
      // Endpoint dot — always on for line/area; bar variant has its own visual.
      parts.push('<circle cx="' + px(values.length - 1).toFixed(2) + '" cy="' + py(values[values.length - 1]).toFixed(2) + '" r="2.4" class="okc-sparkline-endpoint"/>');
    }
    // Parallel cursor + per-point readout — same pattern as
    // ridgeline. Pointer moves over the svg; the closest point gets
    // a highlight ring + tooltip.
    parts.push('<line class="okc-sparkline-cursor" x1="0" y1="' + pad + '" x2="0" y2="' + (pad + plotH) + '" visibility="hidden" pointer-events="none"/>');
    parts.push('<circle class="okc-sparkline-cursor-dot" cx="0" cy="0" r="3" visibility="hidden" pointer-events="none"/>');
    parts.push('</svg>');
    if (x.end_label) parts.push('<span class="okc-sparkline-end-label">' + escapeXml(String(x.end_label)) + '</span>');
    parts.push('</span>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireSparklineCursor(values, pad, plotW, plotH, px, py);
  }
  _wireSparklineCursor(values, pad, plotW, plotH, px, py) {
    var self = this;
    var svg = self.querySelector('svg.okc-sparkline');
    if (!svg) return;
    var cursor = svg.querySelector('.okc-sparkline-cursor');
    var dot = svg.querySelector('.okc-sparkline-cursor-dot');
    if (!cursor || !dot) return;
    function pointerToViewBoxX(ev) {
      var pt = svg.createSVGPoint();
      pt.x = ev.clientX; pt.y = ev.clientY;
      var ctm = svg.getScreenCTM();
      if (!ctm) return null;
      return pt.matrixTransform(ctm.inverse()).x;
    }
    function move(ev) {
      // Pinned tooltips do not follow the cursor.
      if (self._tipPinned) return;
      var vx = pointerToViewBoxX(ev);
      if (vx === null || vx < pad || vx > pad + plotW) {
        cursor.setAttribute('visibility', 'hidden');
        dot.setAttribute('visibility', 'hidden');
        if (self._hideCursorTip) self._hideCursorTip();
        return;
      }
      var t = Math.max(0, Math.min(values.length - 1, Math.round(((vx - pad) / plotW) * (values.length - 1))));
      var x = px(t), y = py(values[t]);
      cursor.setAttribute('x1', x); cursor.setAttribute('x2', x);
      cursor.setAttribute('visibility', 'visible');
      dot.setAttribute('cx', x); dot.setAttribute('cy', y);
      dot.setAttribute('visibility', 'visible');
      svg.setAttribute('aria-valuenow', String(values[t]));
      svg.setAttribute('aria-valuetext', 'sample ' + (t + 1) + ': ' + values[t]);
      // Surface the cursor value in the rich tooltip card. Sparkline
      // is tiny so the tooltip sits anchored at the cursor X, just
      // above the SVG's top edge — looks like it's labelled the
      // current sample.
      if (self._showCursorTip) {
        var svgRect = svg.getBoundingClientRect();
        self._showCursorTip({
          label: (self._title || 'sparkline') + ' · #' + (t + 1),
          kv: [
            { k: 'value', v: fmtReading(values[t]) },
            { k: 'index', v: (t + 1) + ' / ' + values.length }
          ]
        }, ev.clientX, svgRect.top);
      }
    }
    function leave() {
      cursor.setAttribute('visibility', 'hidden');
      dot.setAttribute('visibility', 'hidden');
      if (self._hideCursorTip && !self._tipPinned) self._hideCursorTip();
    }
    svg.addEventListener('mousemove', move);
    svg.addEventListener('mouseleave', leave);
  }

  _renderWaffle() {
    var x = (this._extras && this._extras.waffle) || {};
    var segments = x.segments || [];
    var gRows = x.grid_rows || 10;
    var gCols = x.grid_cols || 10;
    var total = x.total || (gRows * gCols);
    var totalCells = gRows * gCols;
    // Build a flat array of [tone] per cell, by walking segments in order.
    var palette = __okuChartPalette;
    var fills = [];
    segments.forEach(function (seg, sIdx) {
      var cells = Math.round((Math.max(0, +seg.count || 0) / total) * totalCells);
      var color = palette[seg.color] || palette.accent;
      for (var k = 0; k < cells && fills.length < totalCells; k++) fills.push({ color: color, label: seg.label, segIdx: sIdx });
    });
    // Pad with empty (muted-tone, very faint) cells. -1 means "no
    // segment" — the legend ignores them when toggling.
    while (fills.length < totalCells) fills.push({ color: palette.muted, label: 'empty', empty: true, segIdx: -1 });
    var cell = 22, gap = 3;
    // The legend column was a fixed 160 units, so any segment label
    // longer than that ran off the SVG's right edge. Size it to the
    // labels (+18 for the swatch, +6 for the "· NN%" suffix).
    var wafFit = okuFitLabelGutter(segments.map(function (s) { return (s.label || '') + ' · 100%'; }),
                                   { width: 900, fontPx: 11, minW: 140, maxFrac: 0.55, pad: 24 });
    var W = gCols * (cell + gap) + 12 + wafFit.gutter; // grid + legend
    var H = (this._title ? 28 : 4) + gRows * (cell + gap) + 12;
    var titleTop = this._title ? 28 : 0;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Waffle') + '" class="okc-svg okc-waffle">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    for (var r = 0; r < gRows; r++) {
      for (var c = 0; c < gCols; c++) {
        var idx = r * gCols + c;
        var item = fills[idx];
        var rx = 6 + c * (cell + gap);
        var ry = titleTop + 4 + r * (cell + gap);
        var op = item.empty ? '0.15' : '1';
        var wpay = JSON.stringify({
          label: item.label || (item.empty ? 'empty' : 'segment'),
          kv: [
            { k: 'cell',    v: (idx + 1) + ' / ' + totalCells },
            { k: 'percent', v: (Math.round(((idx + 1) / totalCells) * 100)) + '%' }
          ]
        });
        parts.push('<rect x="' + rx + '" y="' + ry + '" width="' + cell + '" height="' + cell + '" rx="3" fill="' + item.color + '" fill-opacity="' + op + '" class="okc-waffle-cell" data-segment-idx="' + item.segIdx + '" tabindex="0" data-hover-payload="' + escapeXml(wpay) + '"><title>' + escapeXml((item.label || 'cell') + ' · cell ' + (idx + 1) + '/' + totalCells) + '</title></rect>');
      }
    }
    // Legend on the right.
    var lx = gCols * (cell + gap) + 24;
    segments.forEach(function (seg, idx) {
      var ly = titleTop + 16 + idx * 22;
      var color = palette[seg.color] || palette.accent;
      parts.push('<g class="okc-waffle-legend" data-segment-idx="' + idx + '" tabindex="0" role="button" aria-pressed="false" aria-label="' + escapeXml(okuT('Toggle {0} series', seg.label || 'segment')) + '"><rect x="' + lx + '" y="' + (ly - 10) + '" width="12" height="12" rx="2" fill="' + color + '"/><text x="' + (lx + 18) + '" y="' + ly + '" class="okc-waffle-legend-label">' + escapeXml(wafFit.fit((seg.label || '') + ' · ' + (Math.round((Math.max(0, +seg.count || 0) / total) * 100)) + '%')) + '<title>' + escapeXml(seg.label || '') + '</title></text></g>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  _renderGauge() {
    var x = (this._extras && this._extras.gauge) || {};
    var val = +x.value || 0;
    var mn = +x.min || 0;
    var mx = +x.max;
    if (typeof mx !== 'number' || mx <= mn) return;
    // Earlier rounds rendered zone labels (BREACHING / CAUTION /
    // HEALTHY) AROUND the arc rim at zone-midangle. The labels
    // routinely overlapped the arc band itself because text-anchor
    // middle on a left-half label always extends rightward into the
    // arc. Replaced with a stable horizontal legend ROW under the
    // arc — same row as the value readout, well-defined location,
    // no arc collision. H bumped to fit the row.
    var zones = (x.zones || []);
    var W = 320;
    // The legend is laid out BEFORE the viewBox is sized, because how
    // many rows it needs decides the height. Laid out chip after chip
    // on one row, a zone named with a phrase instead of a word walked
    // the row off the right edge — 318px past it for the example on
    // the reference page, which is most of a second chart's width.
    var LG = { swatch: 11, gap: 14, fontPx: 11, charW: 11 * OKU_EM_PER_CHAR, rowH: 18 };
    var lgRows = [];
    zones.filter(function (z) { return !!z.label; }).forEach(function (z) {
      var full = String(z.label);
      var maxChars = Math.max(3, Math.floor((W - 16 - LG.swatch - 4) / LG.charW));
      var label = full.length > maxChars ? full.slice(0, maxChars - 1).replace(/\s+$/, '') + '…' : full;
      var w = LG.swatch + 4 + Math.ceil(label.length * LG.charW);
      var row = lgRows[lgRows.length - 1];
      var rowW = row ? row.reduce(function (s, c) { return s + c.w + LG.gap; }, -LG.gap) : 0;
      if (!row || rowW + LG.gap + w > W - 16) { row = []; lgRows.push(row); }
      row.push({ label: label, full: full, tone: z.tone, w: w });
    });
    var hasZoneLegend = lgRows.length > 0;
    var H = hasZoneLegend ? 212 + lgRows.length * LG.rowH : 200;
    // The arc keeps its place whatever the legend costs: extra rows
    // grow H downward, they do not push the dial down the card.
    var cx = W / 2, cy = (hasZoneLegend ? H - 66 - (lgRows.length - 1) * LG.rowH : H - 36), r = 110, sr = 88;
    function angleOf(v) {
      var t = Math.max(0, Math.min(1, (v - mn) / (mx - mn)));
      return Math.PI + t * Math.PI; // 180° = mn, 360° = mx (semicircular)
    }
    function arcPath(start, end) {
      var x1 = cx + r * Math.cos(start), y1 = cy + r * Math.sin(start);
      var x2 = cx + r * Math.cos(end),   y2 = cy + r * Math.sin(end);
      var ix1 = cx + sr * Math.cos(end), iy1 = cy + sr * Math.sin(end);
      var ix2 = cx + sr * Math.cos(start), iy2 = cy + sr * Math.sin(start);
      var sweep = end > start ? 1 : 0;
      return 'M ' + x1 + ' ' + y1 +
             ' A ' + r + ' ' + r + ' 0 0 ' + sweep + ' ' + x2 + ' ' + y2 +
             ' L ' + ix1 + ' ' + iy1 +
             ' A ' + sr + ' ' + sr + ' 0 0 ' + (1 - sweep) + ' ' + ix2 + ' ' + iy2 + ' Z';
    }
    var palette = __okuChartPalette;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Gauge') + ': ' + val + '" class="okc-svg okc-gauge">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Background arc — full semicircle.
    parts.push('<path d="' + arcPath(angleOf(mn), angleOf(mx)) + '" fill="var(--surface-soft, rgba(127,127,127,0.18))" class="okc-gauge-bg"/>');
    // Zone bands only — labels go in the row below the value
    // readout, never on / around the arc.
    zones.forEach(function (z) {
      parts.push('<path d="' + arcPath(angleOf(z.from), angleOf(z.to)) + '" fill="' + (palette[z.tone] || palette.muted) + '" fill-opacity="0.32" class="okc-gauge-zone"><title>' + escapeXml((z.label || z.tone || 'zone') + ': ' + fmtReading(z.from) + ' – ' + fmtReading(z.to)) + '</title></path>');
    });
    // Value arc — rich hover surfaces value / target / range.
    var zoneSummary = (x.zones || []).map(function (z) { return (z.label || z.tone) + ': ' + fmtReading(z.from) + '–' + fmtReading(z.to); }).join(', ');
    var gaugeKv = [
      { k: 'value', v: fmtReading(val) },
      { k: 'range', v: fmtReading(mn) + ' – ' + fmtReading(mx) }
    ];
    if (typeof x.target === 'number') gaugeKv.push({ k: 'target', v: fmtReading(x.target) });
    if (zoneSummary) gaugeKv.push({ k: 'zones', v: zoneSummary });
    var gaugePayload = JSON.stringify({
      label: x.label || (this._title || 'Gauge'),
      kv: gaugeKv
    });
    parts.push('<path d="' + arcPath(angleOf(mn), angleOf(val)) + '" fill="var(--accent)" class="okc-gauge-value" tabindex="0" data-hover-payload="' + escapeXml(gaugePayload) + '"><title>' + escapeXml((x.label ? x.label + ': ' : '') + fmtReading(val) + ' (range ' + fmtReading(mn) + '–' + fmtReading(mx) + ')') + '</title></path>');
    // Target tick.
    if (typeof x.target === 'number') {
      var ta = angleOf(x.target);
      var tx1 = cx + (r - 4) * Math.cos(ta), ty1 = cy + (r - 4) * Math.sin(ta);
      var tx2 = cx + (sr + 4) * Math.cos(ta), ty2 = cy + (sr + 4) * Math.sin(ta);
      parts.push('<line x1="' + tx1 + '" y1="' + ty1 + '" x2="' + tx2 + '" y2="' + ty2 + '" class="okc-gauge-target"/>');
    }
    // Centre readout.
    parts.push('<text x="' + cx + '" y="' + (cy - 12) + '" text-anchor="middle" class="okc-gauge-value-text">' + escapeXml(fmtNum(val)) + '</text>');
    if (x.label) parts.push('<text x="' + cx + '" y="' + (cy + 10) + '" text-anchor="middle" class="okc-gauge-label">' + escapeXml(x.label) + '</text>');
    // Zone legend rows (when at least one zone has a label). Fixed
    // location at the bottom of the SVG — same shape as marimekko /
    // stream legends. No arc-rim collision because it lives in its
    // own rows, each centred on the dial.
    lgRows.forEach(function (row, ri) {
      var lgY = H - 24 - (lgRows.length - 1 - ri) * LG.rowH;
      var rowW = row.reduce(function (s, c) { return s + c.w + LG.gap; }, -LG.gap);
      var rowX = Math.max(8, cx - rowW / 2);
      row.forEach(function (c) {
        var color = palette[c.tone] || palette.muted;
        parts.push('<g class="okc-gauge-zone-chip">');
        parts.push('<rect x="' + rowX + '" y="' + lgY + '" width="' + LG.swatch + '" height="' + LG.swatch + '" rx="2" fill="' + color + '"/>');
        parts.push('<text x="' + (rowX + LG.swatch + 4) + '" y="' + (lgY + LG.swatch - 1) + '" font-size="' + LG.fontPx + '" class="okc-legend">' + escapeXml(c.label) + '<title>' + escapeXml(c.full) + '</title></text>');
        parts.push('</g>');
        rowX += c.w + LG.gap;
      });
    });
    // Cursor-driven inspector: hover anywhere on the arc and the
    // tooltip surfaces the value at the cursor's angle, plus which
    // zone that value falls in. Lets the reader read "if we hit 65
    // we're in caution" without squinting at the ticks.
    parts.push('<circle class="okc-gauge-cursor" cx="' + cx + '" cy="' + cy + '" r="0" pointer-events="none" visibility="hidden"/>');
    parts.push('<line class="okc-gauge-cursor-line" x1="' + cx + '" y1="' + cy + '" x2="' + cx + '" y2="' + cy + '" pointer-events="none" visibility="hidden"/>');
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGaugeCursor(cx, cy, r, sr, mn, mx, angleOf, x.zones || []);
  }
  _wireGaugeCursor(cx, cy, rOuter, rInner, mn, mx, angleOf, zones) {
    var self = this;
    var svg = self.querySelector('svg.okc-gauge');
    if (!svg) return;
    var cursor = svg.querySelector('.okc-gauge-cursor');
    var cursorLine = svg.querySelector('.okc-gauge-cursor-line');
    if (!cursor || !cursorLine) return;
    function pointerToViewBoxPoint(ev) {
      var pt = svg.createSVGPoint();
      pt.x = ev.clientX; pt.y = ev.clientY;
      var ctm = svg.getScreenCTM();
      if (!ctm) return null;
      return pt.matrixTransform(ctm.inverse());
    }
    function move(ev) {
      if (self._tipPinned) return;
      var p = pointerToViewBoxPoint(ev);
      if (!p) return;
      var dx = p.x - cx, dy = p.y - cy;
      var dist = Math.sqrt(dx * dx + dy * dy);
      // Only react when the pointer is roughly over the arc.
      if (dy > 6 || dist < rInner - 12 || dist > rOuter + 18) {
        cursor.setAttribute('visibility', 'hidden');
        cursorLine.setAttribute('visibility', 'hidden');
        if (self._hideCursorTip) self._hideCursorTip();
        return;
      }
      var ang = Math.atan2(dy, dx);
      if (ang < Math.PI && ang > 0) ang = Math.PI; // clamp to top half
      if (ang < 0) ang += 2 * Math.PI; // 180..360 range
      var t = (ang - Math.PI) / Math.PI;
      t = Math.max(0, Math.min(1, t));
      var v = mn + t * (mx - mn);
      var px = cx + rOuter * Math.cos(ang);
      var py = cy + rOuter * Math.sin(ang);
      cursorLine.setAttribute('x1', cx + (rInner - 4) * Math.cos(ang));
      cursorLine.setAttribute('y1', cy + (rInner - 4) * Math.sin(ang));
      cursorLine.setAttribute('x2', cx + (rOuter + 4) * Math.cos(ang));
      cursorLine.setAttribute('y2', cy + (rOuter + 4) * Math.sin(ang));
      cursorLine.setAttribute('visibility', 'visible');
      cursor.setAttribute('cx', px);
      cursor.setAttribute('cy', py);
      cursor.setAttribute('r', 4);
      cursor.setAttribute('visibility', 'visible');
      var zoneHit = null;
      for (var i = 0; i < zones.length; i++) {
        var z = zones[i];
        if (v >= z.from && v <= z.to) { zoneHit = z; break; }
      }
      if (self._showCursorTip) {
        self._showCursorTip({
          label: 'value ≈ ' + fmtReading(v),
          kv: [
            { k: 'zone',  v: zoneHit ? (zoneHit.label || zoneHit.tone || 'zone') : '—' },
            { k: 'range', v: fmtReading(mn) + ' – ' + fmtReading(mx) }
          ]
        }, ev.clientX, svg.getBoundingClientRect().top);
      }
    }
    function leave() {
      cursor.setAttribute('visibility', 'hidden');
      cursorLine.setAttribute('visibility', 'hidden');
      if (self._hideCursorTip && !self._tipPinned) self._hideCursorTip();
    }
    svg.addEventListener('mousemove', move);
    svg.addEventListener('mouseleave', leave);
  }

  _renderRadar() {
    var x = (this._extras && this._extras.radar) || {};
    var axes = x.axes || [];
    var series = this._series || [];
    if (axes.length < 3 || !series.length) return;
    var W = 420, H = 360;
    var cx = W / 2, cy = (this._title ? 196 : 180), R = 130;
    // A big slot: the per-label room is what decides here, and it is
    // different on every spoke.
    var radarFit = okuFitAxisTicks(axes.map(function (a) { return a.label || ''; }),
                                   { slot: 1e4, fontPx: 11, gap: 4, minChars: 3 });
    /* A spoke label may not reach its neighbour. The distance between
       two adjacent label anchors is the chord at the label radius, so
       that is the cap — 0.85 of it, since the chord is diagonal and
       the text is horizontal. It falls out of the axis COUNT, which is
       the thing that actually decides how much room there is: three
       axes leave room for a sentence, ten for a word. */
    var spokeRoom = 2 * (R + 18) * Math.sin(Math.PI / Math.max(3, axes.length)) * 0.85;
    // Shared scale: largest value across series + per-axis max (if any).
    var axMax = axes.map(function (a, i) {
      var m = +a.max || 0;
      series.forEach(function (s) { var v = +(s.values || [])[i] || 0; if (v > m) m = v; });
      return m || 1;
    });
    function point(axisIdx, val) {
      var t = Math.min(1, Math.max(0, val / axMax[axisIdx]));
      var ang = -Math.PI / 2 + axisIdx * (2 * Math.PI / axes.length);
      return [cx + Math.cos(ang) * R * t, cy + Math.sin(ang) * R * t];
    }
    function axisEnd(i) {
      var ang = -Math.PI / 2 + i * (2 * Math.PI / axes.length);
      return [cx + Math.cos(ang) * R, cy + Math.sin(ang) * R];
    }
    /* The legend row goes under the lowest spoke label, not at a fixed
       height. With seven axes the two lower labels sit at y=329 and the
       row at H - 24 = 336 was drawn across them; an even count points a
       label straight down, lower still. The figure grows by what that
       costs rather than the row moving into the ring. */
    var lowestLabel = Math.max.apply(null, axes.map(function (_, i) {
      return cy + Math.sin(-Math.PI / 2 + i * (2 * Math.PI / axes.length)) * (R + 18);
    }));
    var lgY = Math.max(H - 24, Math.ceil(lowestLabel) + 20);
    H = lgY + 24;
    var palette = __okuChartPalette;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Radar') + '" class="okc-svg okc-radar">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Concentric rings (25/50/75/100%).
    for (var k = 1; k <= 4; k++) {
      var pts = axes.map(function (_, ai) {
        var ang = -Math.PI / 2 + ai * (2 * Math.PI / axes.length);
        return (cx + Math.cos(ang) * R * (k / 4)).toFixed(1) + ',' + (cy + Math.sin(ang) * R * (k / 4)).toFixed(1);
      }).join(' ');
      parts.push('<polygon points="' + pts + '" class="okc-radar-ring"/>');
    }
    // Axis lines + labels.
    axes.forEach(function (a, i) {
      var e = axisEnd(i);
      parts.push('<line x1="' + cx + '" y1="' + cy + '" x2="' + e[0].toFixed(1) + '" y2="' + e[1].toFixed(1) + '" class="okc-radar-axis"/>');
      var lx = cx + Math.cos(-Math.PI / 2 + i * (2 * Math.PI / axes.length)) * (R + 18);
      var ly = cy + Math.sin(-Math.PI / 2 + i * (2 * Math.PI / axes.length)) * (R + 18);
      /* Anchored by where it sits, and fitted to the room on that
         side. Centred anchors put half of every label on the wrong
         side of its own axis, so with real labels the ring collided
         with itself 16 times and the left and right ones ran out of
         the viewBox. A label to the right of centre starts at its
         point and runs outward; one to the left ends at it. */
      var lAnchor = okuTickAnchor(lx, 0, W);
      /* Capped at a share of the figure as well as by the side it is
         on. A label at the top is centred, so the room to its own edge
         is nearly the whole width — and a label that wide sweeps
         across the ring and lands on the ones left and right of it.
         Measured: five axes, 5 collisions of 240-570px. No spoke label
         may take more than 30% of the figure. */
      var room = Math.min(
        spokeRoom,
        lAnchor === 'start' ? (W - lx - 6)
          : lAnchor === 'end' ? (lx - 6)
          : (Math.min(lx, W - lx) * 2 - 12)
      );
      parts.push(radarFit.text(lx.toFixed(1), ly.toFixed(1), a.label || '', 'okc-radar-label', lAnchor, room));
    });
    // Series polygons — each carries a rich-hover payload listing
    // its per-axis values so the reader can compare a series'
    // shape against the axis labels in the tooltip.
    series.forEach(function (s, si) {
      var color = palette[s.color] || palette.accent;
      var pts = (s.values || []).map(function (v, ai) {
        var p = point(ai, +v || 0);
        return p[0].toFixed(1) + ',' + p[1].toFixed(1);
      }).join(' ');
      var kv = axes.map(function (a, ai) {
        return { k: (a.label || ('axis ' + (ai + 1))), v: fmtReading(+(s.values || [])[ai] || 0) };
      });
      var radarPayload = JSON.stringify({
        series: s.label || ('Series ' + (si + 1)),
        kv: kv
      });
      parts.push('<polygon points="' + pts + '" fill="' + color + '" fill-opacity="0.22" stroke="' + color + '" stroke-width="1.6" class="okc-radar-series" data-series-idx="' + si + '" tabindex="0" data-hover-payload="' + escapeXml(radarPayload) + '"><title>' + escapeXml((s.label || 'series') + ' — ' + kv.map(function (e) { return e.k + ': ' + e.v; }).join(', ')) + '</title></polygon>');
    });
    /* Legend. The stride was a constant 130 and the label was never
       fitted to it, so three series named with a phrase rather than a
       word drew their chips over each other and off the right edge.
       The stride is what the row can actually give each chip, and the
       label is cut to the stride with the whole of it in a <title>. */
    var lgStride = Math.max(48, Math.min(130, (W - 32) / Math.max(1, series.length)));
    var lgFit = okuFitAxisTicks(series.map(function (s) { return s.label || ''; }),
                                { slot: lgStride, fontPx: 11, gap: 20, minChars: 3 });
    series.forEach(function (s, si) {
      var color = palette[s.color] || palette.accent;
      var lx = 16 + si * lgStride;
      var full = String(s.label || '');
      var short = lgFit.fit(full);
      parts.push('<g class="okc-radar-legend" data-series-idx="' + si + '" tabindex="0" role="button" aria-pressed="false" aria-label="' + escapeXml(okuT('Toggle {0} series', full || 'series')) + '"><rect x="' + lx + '" y="' + (lgY - 8) + '" width="10" height="10" rx="2" fill="' + color + '"/><text x="' + (lx + 16) + '" y="' + lgY + '" class="okc-radar-legend-label">' + escapeXml(short) + (short === full ? '' : '<title>' + escapeXml(full) + '</title>') + '</text></g>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  _renderBoxPlot() {
    var x = (this._extras && this._extras['box-plot']) || {};
    var boxes = x.boxes || [];
    if (!boxes.length) return;
    if (this.getAttribute('orientation') === 'vertical' || x.orientation === 'vertical') {
      return this._renderBoxPlotVertical(boxes);
    }
    var W = 640, H = 80 + boxes.length * 56;
    var labelFit = okuFitLabelGutter(boxes.map(function (b) { return b.label || ''; }),
                                     { width: W, fontPx: 12, maxLines: 2 });
    var pad = { top: this._title ? 36 : 16, bottom: 28, left: labelFit.gutter, right: 24 };
    var plotW = W - pad.left - pad.right;
    var rowH = (H - pad.top - pad.bottom) / boxes.length;
    var allVals = [];
    boxes.forEach(function (b) {
      allVals.push(+b.min, +b.q1, +b.median, +b.q3, +b.max);
      (b.outliers || []).forEach(function (o) { allVals.push(+o); });
    });
    var vmin = Math.min.apply(null, allVals);
    var vmax = Math.max.apply(null, allVals);
    if (vmin === vmax) { vmin -= 1; vmax += 1; }
    var span = vmax - vmin;
    function sx(v) { return pad.left + ((v - vmin) / span) * plotW; }
    var palette = __okuChartPalette;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Box plot') + '" class="okc-svg okc-boxplot">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    boxes.forEach(function (b, i) {
      var y = pad.top + i * rowH + rowH / 2;
      var color = palette[b.color] || palette.accent;
      parts.push(labelFit.text(pad.left - 10, y, 'okc-boxplot-label', b.label || ''));
      // Whisker.
      parts.push('<line x1="' + sx(+b.min) + '" y1="' + y + '" x2="' + sx(+b.max) + '" y2="' + y + '" class="okc-boxplot-whisker"/>');
      parts.push('<line x1="' + sx(+b.min) + '" y1="' + (y - 7) + '" x2="' + sx(+b.min) + '" y2="' + (y + 7) + '" class="okc-boxplot-whisker"/>');
      parts.push('<line x1="' + sx(+b.max) + '" y1="' + (y - 7) + '" x2="' + sx(+b.max) + '" y2="' + (y + 7) + '" class="okc-boxplot-whisker"/>');
      // IQR box — rich hover surfaces all 5 quartile stats.
      var iqr = markSpan(sx(+b.q1), sx(+b.q3), 0);
      var bpPayload = JSON.stringify({
        label: b.label || ('Box ' + (i + 1)),
        kv: [
          { k: 'min',    v: fmtReading(+b.min) },
          { k: 'q1',     v: fmtReading(+b.q1) },
          { k: 'median', v: fmtReading(+b.median) },
          { k: 'q3',     v: fmtReading(+b.q3) },
          { k: 'max',    v: fmtReading(+b.max) }
        ].concat((b.outliers || []).length ? [{ k: 'outliers', v: (b.outliers || []).map(fmtReading).join(', ') }] : [])
      });
      parts.push('<rect x="' + iqr.start + '" y="' + (y - 12) + '" width="' + iqr.size + '" height="24" fill="' + color + '" fill-opacity="0.28" stroke="' + color + '" class="okc-boxplot-iqr" tabindex="0" data-hover-payload="' + escapeXml(bpPayload) + '"><title>' + escapeXml((b.label || 'box') + ': min ' + fmtReading(+b.min) + ', q1 ' + fmtReading(+b.q1) + ', med ' + fmtReading(+b.median) + ', q3 ' + fmtReading(+b.q3) + ', max ' + fmtReading(+b.max)) + '</title></rect>');
      // Median line.
      parts.push('<line x1="' + sx(+b.median) + '" y1="' + (y - 12) + '" x2="' + sx(+b.median) + '" y2="' + (y + 12) + '" stroke="' + color + '" stroke-width="2" class="okc-boxplot-median"/>');
      (b.outliers || []).forEach(function (o) {
        parts.push('<circle cx="' + sx(+o) + '" cy="' + y + '" r="3" fill="' + color + '" class="okc-boxplot-outlier"><title>' + escapeXml(String(o)) + '</title></circle>');
      });
    });
    // Axis ticks (5).
    var tickText = fmtTicks(evenTicks(vmin, vmin + span, 4));
    for (var t = 0; t <= 4; t++) {
      var vv = vmin + (t / 4) * span;
      var xx = sx(vv);
      parts.push('<line x1="' + xx + '" y1="' + (H - pad.bottom + 2) + '" x2="' + xx + '" y2="' + (H - pad.bottom + 8) + '" class="okc-axis"/>');
      parts.push('<text x="' + xx + '" y="' + (H - pad.bottom + 20) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[t]) + '</text>');
    }
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor({ top: pad.top, bottom: H - pad.bottom, left: pad.left, right: W - pad.right });
  }

  /* Vertical box-plot — one column per distribution, value range
     runs up the Y axis. Same payload + colour palette as the
     horizontal default; orientation: "vertical" opt-in. Useful
     when comparing many distributions side-by-side (the typical
     box-plot shape in academic / statistical contexts). */
  _renderBoxPlotVertical(boxes) {
    var allVals = [];
    boxes.forEach(function (b) {
      allVals.push(+b.min, +b.q1, +b.median, +b.q3, +b.max);
      (b.outliers || []).forEach(function (o) { allVals.push(+o); });
    });
    var vmin = Math.min.apply(null, allVals);
    var vmax = Math.max.apply(null, allVals);
    if (vmin === vmax) { vmin -= 1; vmax += 1; }
    var span = vmax - vmin;
    var tickText = fmtTicks(evenTicks(vmin, vmin + span, 4));
    var W = Math.max(360, 80 + boxes.length * 64);
    var H = 320;
    var pad = { top: this._title ? 36 : 16, bottom: 44, left: okuTickGutter(tickText, 56), right: 24 };
    var colW = (W - pad.left - pad.right) / boxes.length;
    function sy(v) { return pad.top + (H - pad.top - pad.bottom) - ((v - vmin) / span) * (H - pad.top - pad.bottom); }
    var palette = __okuChartPalette;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Box plot') + '" class="okc-svg okc-boxplot">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Y axis + ticks (5).
    for (var t = 0; t <= 4; t++) {
      var vv = vmin + (t / 4) * span;
      var yy = sy(vv);
      parts.push('<line x1="' + (pad.left - 4) + '" y1="' + yy + '" x2="' + pad.left + '" y2="' + yy + '" class="okc-axis"/>');
      parts.push('<text x="' + (pad.left - 6) + '" y="' + (yy + 4) + '" text-anchor="end" class="okc-tick">' + escapeXml(tickText[t]) + '</text>');
    }
    parts.push('<line x1="' + pad.left + '" y1="' + pad.top + '" x2="' + pad.left + '" y2="' + (H - pad.bottom) + '" class="okc-axis"/>');
    boxes.forEach(function (b, i) {
      var cx = pad.left + colW * (i + 0.5);
      var bw = Math.min(colW * 0.55, 36);
      var color = palette[b.color] || palette.accent;
      // Whisker (vertical).
      parts.push('<line x1="' + cx + '" y1="' + sy(+b.min) + '" x2="' + cx + '" y2="' + sy(+b.max) + '" class="okc-boxplot-whisker"/>');
      parts.push('<line x1="' + (cx - 7) + '" y1="' + sy(+b.min) + '" x2="' + (cx + 7) + '" y2="' + sy(+b.min) + '" class="okc-boxplot-whisker"/>');
      parts.push('<line x1="' + (cx - 7) + '" y1="' + sy(+b.max) + '" x2="' + (cx + 7) + '" y2="' + sy(+b.max) + '" class="okc-boxplot-whisker"/>');
      // IQR box — rich hover surfaces all 5 quartile stats.
      var bpPayload = JSON.stringify({
        label: b.label || ('Box ' + (i + 1)),
        kv: [
          { k: 'min',    v: fmtReading(+b.min) },
          { k: 'q1',     v: fmtReading(+b.q1) },
          { k: 'median', v: fmtReading(+b.median) },
          { k: 'q3',     v: fmtReading(+b.q3) },
          { k: 'max',    v: fmtReading(+b.max) }
        ].concat((b.outliers || []).length ? [{ k: 'outliers', v: (b.outliers || []).map(fmtReading).join(', ') }] : [])
      });
      var iqr = markSpan(sy(+b.q3), sy(+b.q1), 0);
      parts.push('<rect x="' + (cx - bw / 2) + '" y="' + iqr.start + '" width="' + bw + '" height="' + iqr.size + '" fill="' + color + '" fill-opacity="0.28" stroke="' + color + '" class="okc-boxplot-iqr" tabindex="0" data-hover-payload="' + escapeXml(bpPayload) + '"><title>' + escapeXml((b.label || 'box') + ': min ' + fmtReading(+b.min) + ', q1 ' + fmtReading(+b.q1) + ', med ' + fmtReading(+b.median) + ', q3 ' + fmtReading(+b.q3) + ', max ' + fmtReading(+b.max)) + '</title></rect>');
      // Median line (horizontal).
      parts.push('<line x1="' + (cx - bw / 2) + '" y1="' + sy(+b.median) + '" x2="' + (cx + bw / 2) + '" y2="' + sy(+b.median) + '" stroke="' + color + '" stroke-width="2" class="okc-boxplot-median"/>');
      (b.outliers || []).forEach(function (o) {
        parts.push('<circle cx="' + cx + '" cy="' + sy(+o) + '" r="3" fill="' + color + '" class="okc-boxplot-outlier"><title>' + escapeXml(String(o)) + '</title></circle>');
      });
      // Category label at the bottom.
      parts.push('<text x="' + cx + '" y="' + (H - pad.bottom + 18) + '" text-anchor="middle" class="okc-boxplot-label">' + escapeXml(b.label || '') + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    // Horizontal cursor would make sense here but is not part of
    // the generic helper; skip for now.
  }

  _renderBullet() {
    var x = (this._extras && this._extras.bullet) || {};
    var tracks = x.tracks || [];
    if (!tracks.length) return;
    var W = 640;
    var rowH = 42;
    // The gutter is measured from the track names. A bullet chart's
    // rows are sentences far more often than words ("8 forks resident,
    // spark-extensions"), and against the fixed 140 they ran off the
    // left edge of the viewBox and were cut mid-glyph. Two lines fit
    // inside a 42px row, so the cap costs a tail far less often.
    var labelFit = okuFitLabelGutter(tracks.map(function (t) { return t.label || ''; }),
                                     { width: W, fontPx: 12, maxLines: 2 });
    // Right gutter from the widest readout, not a constant: a wide value
    // ran off the viewBox and the generic fit pass rescued it by
    // SHORTENING a number, which reads as a different quantity.
    var readoutFit = okuFitLabelGutter(tracks.map(function (t) {
      return fmtNum(+t.value || 0);
    }), { width: W, fontPx: 11, maxFrac: 0.28, minW: 80, pad: 20 });
    var pad = { top: this._title ? 36 : 16, left: labelFit.gutter, right: readoutFit.gutter };
    var H = pad.top + tracks.length * rowH + 12;
    var plotW = W - pad.left - pad.right;
    var palette = __okuChartPalette;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Bullet chart') + '" class="okc-svg okc-bullet">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    tracks.forEach(function (t, i) {
      var y = pad.top + i * rowH + 8;
      var trackMax = +t.max || 100;
      function sx(v) { return pad.left + (Math.max(0, Math.min(trackMax, +v || 0)) / trackMax) * plotW; }
      parts.push(labelFit.text(pad.left - 10, y + 11, 'okc-bullet-label', t.label || ''));
      // Background track.
      parts.push('<rect x="' + pad.left + '" y="' + y + '" width="' + plotW + '" height="22" rx="3" class="okc-bullet-bg"/>');
      // Zone bands.
      (t.zones || []).forEach(function (z) {
        var zs = markSpan(sx(z.from), sx(z.to), 0);
        var zx = zs.start, zw = zs.size;
        parts.push('<rect x="' + zx + '" y="' + y + '" width="' + zw + '" height="22" fill="' + (palette[z.tone] || palette.muted) + '" fill-opacity="0.22" class="okc-bullet-zone"/>');
      });
      // Value bar — rich hover surfaces actual / target / max + zones.
      var color = palette[t.color] || palette.accent;
      var bulletKv = [
        { k: 'value', v: fmtReading(+t.value || 0) },
        { k: 'max',   v: fmtReading(trackMax) }
      ];
      if (typeof t.target === 'number') bulletKv.push({ k: 'target', v: fmtReading(t.target) });
      var bulletPayload = JSON.stringify({
        label: t.label || 'metric',
        kv: bulletKv
      });
      parts.push('<rect x="' + pad.left + '" y="' + (y + 6) + '" width="' + markSize(sx(t.value) - pad.left) + '" height="10" rx="2" fill="' + color + '" class="okc-bullet-value" tabindex="0" data-hover-payload="' + escapeXml(bulletPayload) + '"><title>' + escapeXml((t.label || 'metric') + ': ' + fmtReading(+t.value || 0) + ' / ' + fmtReading(trackMax) + (typeof t.target === 'number' ? ' (target ' + fmtReading(t.target) + ')' : '')) + '</title></rect>');
      // Target tick.
      if (typeof t.target === 'number') {
        var tx = sx(t.target);
        parts.push('<line x1="' + tx + '" y1="' + (y - 2) + '" x2="' + tx + '" y2="' + (y + 24) + '" class="okc-bullet-target"/>');
      }
      // Value readout right of the track.
      parts.push('<text x="' + (W - pad.right + 10) + '" y="' + (y + 14) + '" class="okc-bullet-readout">' + escapeXml(fmtNum(+t.value || 0)) + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    // Vertical cursor sweeping the plot region. seriesLookup converts
    // cursor.x into a "% of track max" reading per row, so a hover
    // at the cursor's x position surfaces "what fraction of the track
    // would this be?" for every metric simultaneously. The tracks can
    // have different `max` values, so we report each as a percentage
    // of its own scale.
    var pBottom = H - 12;
    this._wireGenericVerticalCursor(
      { top: pad.top, bottom: pBottom, left: pad.left, right: W - pad.right },
      {
        seriesLookup: function (svgX) {
          var pct = Math.max(0, Math.min(1, (svgX - pad.left) / plotW));
          return {
            label: Math.round(pct * 100) + '% of track',
            kv: tracks.map(function (t) {
              var trackMax = +t.max || 100;
              return { k: t.label || 'metric', v: fmtAt(pct * trackMax, trackMax / plotW) + ' / ' + fmtReading(trackMax) };
            })
          };
        }
      }
    );
  }

  _renderSlope() {
    var W_SLOPE = 480;
    var x = (this._extras && this._extras.slope) || {};
    var items = x.items || [];
    if (!items.length) return;
    /* The right gutter holds one "value · label" readout per row, and
       it used to be sized from the longest of them with no ceiling:
       `Math.max(80, 24 + len * 6)`. A 60-character label then asked
       for 384 units of a 480-unit surface, the plot width came out
       NEGATIVE, and the right column landed to the LEFT of the left
       one — every slope drawn backwards. A gutter is a share of the
       surface before it is a function of the text, which is what
       okuFitLabelGutter exists to say: it clamps to maxFrac of the
       width and hands back a `fit()` that shortens what is left over,
       with the whole string kept in a <title>. */
    var rightFit = okuFitLabelGutter(
      items.map(function (it) { return fmtNum(+it.to || 0) + ' · ' + (it.label || ''); }),
      { width: W_SLOPE, fontPx: 11, pad: 24, minW: 80, maxFrac: 0.38 }
    );
    var rightPad = rightFit.gutter;
    // Title + "Before/After" column-head row need vertical breathing room so
    // the title (y=22) doesn't collide with the column heads (y=pad.top-12).
    // With pad.top=44 the column heads sit at y=32 — 10px below the title.
    // Bump pad.top so column heads land at y≥40.
    var topPad = this._title ? 56 : 30;
    var W = W_SLOPE, H = 60 + items.length * 12 + 40;
    if (H < 240) H = 240;
    var pad = { top: topPad, bottom: 30, left: 80, right: rightPad };
    var plotH = H - pad.top - pad.bottom;
    var allVals = items.reduce(function (acc, it) { acc.push(+it.from || 0, +it.to || 0); return acc; }, []);
    var vmin = Math.min.apply(null, allVals), vmax = Math.max.apply(null, allVals);
    if (vmin === vmax) { vmin -= 1; vmax += 1; }
    function sy(v) { return pad.top + plotH - ((v - vmin) / (vmax - vmin)) * plotH; }
    var leftX = pad.left, rightX = W - pad.right;
    var palette = __okuChartPalette;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Slope chart') + '" class="okc-svg okc-slope">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    /* Column labels, each fitted to the half of the gap it owns.
       They are centred on the two guides, so an author's own words for
       the two columns grow towards each other: measured with real
       labels, "Before …" and "After …" ran 73px into one another and
       both became unreadable at the point where they crossed. Half the
       gap each, less a margin, and the rest goes to the <title>. */
    var headRoom = Math.max(40, (rightX - leftX) / 2 - 10);
    var headFit = okuFitLabelGutter([x.from_label || 'Before', x.to_label || 'After'],
      { width: headRoom * 2, maxFrac: 0.5, pad: 0, minW: 40, fontPx: 11 });
    [[leftX, x.from_label || 'Before'], [rightX, x.to_label || 'After']].forEach(function (pair) {
      parts.push('<text x="' + pair[0] + '" y="' + (pad.top - 12) + '" text-anchor="middle" class="okc-slope-col">' +
                 escapeXml(headFit.fit(pair[1])) + '<title>' + escapeXml(pair[1]) + '</title></text>');
    });
    // Vertical guides.
    parts.push('<line x1="' + leftX + '" y1="' + pad.top + '" x2="' + leftX + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    parts.push('<line x1="' + rightX + '" y1="' + pad.top + '" x2="' + rightX + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    items.forEach(function (it) {
      var fy = sy(+it.from || 0), ty = sy(+it.to || 0);
      var color = palette[it.color] || (((+it.to || 0) >= (+it.from || 0)) ? palette.success : palette.danger);
      var delta = (+it.to || 0) - (+it.from || 0);
      var pct = (+it.from || 0) === 0 ? null : Math.round((delta / Math.abs(+it.from || 1)) * 100);
      var slopePayload = JSON.stringify({
        label: it.label || 'item',
        kv: [
          { k: x.from_label || 'before', v: fmtReading(+it.from || 0) },
          { k: x.to_label   || 'after',  v: fmtReading(+it.to   || 0) },
          { k: 'delta',                  v: (delta >= 0 ? '+' : '') + fmtReading(delta) + (pct !== null ? ' (' + (pct >= 0 ? '+' : '') + pct + '%)' : '') }
        ]
      });
      parts.push('<line x1="' + leftX + '" y1="' + fy.toFixed(1) + '" x2="' + rightX + '" y2="' + ty.toFixed(1) + '" stroke="' + color + '" stroke-width="2" class="okc-slope-line" tabindex="0" data-hover-payload="' + escapeXml(slopePayload) + '"><title>' + escapeXml((it.label || 'item') + ': ' + fmtReading(+it.from || 0) + ' → ' + fmtReading(+it.to || 0)) + '</title></line>');
      parts.push('<circle cx="' + leftX + '" cy="' + fy.toFixed(1) + '" r="4" fill="' + color + '"/>');
      parts.push('<circle cx="' + rightX + '" cy="' + ty.toFixed(1) + '" r="4" fill="' + color + '"/>');
      parts.push('<text x="' + (leftX - 8) + '" y="' + (fy + 4).toFixed(1) + '" text-anchor="end" class="okc-slope-readout">' + escapeXml(fmtNum(+it.from || 0)) + '</text>');
      var readout = fmtNum(+it.to || 0) + ' · ' + (it.label || '');
      parts.push('<text x="' + (rightX + 8) + '" y="' + (ty + 4).toFixed(1) + '" class="okc-slope-readout">' +
                 escapeXml(rightFit.fit(readout)) + '<title>' + escapeXml(fmtReading(+it.to || 0) + ' · ' + (it.label || '')) + '</title></text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  _renderHistogram() {
    var x = (this._extras && this._extras.histogram) || {};
    var bins = x.bins || [];
    if (!bins.length) return;
    var horizontal = this.getAttribute('orientation') === 'horizontal' ||
                     (x.orientation === 'horizontal');
    if (horizontal) return this._renderHistogramHorizontal(bins);
    var W = 640, H = 280;
    var pad = { top: this._title ? 36 : 16, bottom: 36, left: 48, right: 16 };
    var plotW = W - pad.left - pad.right;
    var plotH = H - pad.top - pad.bottom;
    var lo = +bins[0].lo, hi = +bins[bins.length - 1].hi;
    var counts = bins.map(function (b) { return +b.count || 0; });
    var maxCount = Math.max.apply(null, counts);
    if (maxCount <= 0) maxCount = 1;
    function sx(v) { return pad.left + ((v - lo) / (hi - lo || 1)) * plotW; }
    function sy(v) { return pad.top + plotH - (v / maxCount) * plotH; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Histogram') + '" class="okc-svg okc-histogram">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Y axis + ticks (5).
    parts.push('<line x1="' + pad.left + '" y1="' + pad.top + '" x2="' + pad.left + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    var tickText = fmtTicks(evenTicks(0, maxCount, 4));
    for (var t = 0; t <= 4; t++) {
      var v = maxCount * (t / 4);
      var y = sy(v);
      parts.push('<line x1="' + (pad.left - 4) + '" y1="' + y + '" x2="' + pad.left + '" y2="' + y + '" class="okc-axis"/>');
      parts.push('<text x="' + (pad.left - 6) + '" y="' + (y + 4) + '" text-anchor="end" class="okc-tick">' + escapeXml(tickText[t]) + '</text>');
    }
    // X axis baseline.
    parts.push('<line x1="' + pad.left + '" y1="' + (pad.top + plotH) + '" x2="' + (W - pad.right) + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    // Bars + x-axis edge ticks.
    // The edges that carry a label are one axis, so fmtTicks judges them
    // together; the rest of the bins' edges are drawn unlabelled.
    var labelEvery = Math.max(1, Math.floor(bins.length / 6));
    var edgeVals = [], edgeAt = {};
    bins.forEach(function (b, i) {
      if (i === 0 || i === bins.length - 1 || i % labelEvery === 0) { edgeAt[i] = edgeVals.length; edgeVals.push(+b.lo); }
    });
    edgeVals.push(hi);
    var edgeText = fmtTicks(edgeVals);
    bins.forEach(function (b, i) {
      var x0 = sx(+b.lo);
      var span = markSpan(x0, sx(+b.hi), 1);
      var top = sy(+b.count || 0);
      var payload = JSON.stringify({
        label: '[' + fmtReading(+b.lo) + ', ' + fmtReading(+b.hi) + ')',
        kv: [{ k: 'count', v: fmtReading(+b.count || 0) }]
      });
      parts.push('<rect x="' + span.start + '" y="' + top + '" width="' + span.size + '" height="' + markSize(pad.top + plotH - top) + '" rx="1" fill="var(--accent)" fill-opacity="0.78" class="okc-histogram-bar" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>[' + escapeXml(fmtReading(+b.lo)) + ', ' + escapeXml(fmtReading(+b.hi)) + '): ' + escapeXml(fmtReading(+b.count || 0)) + '</title></rect>');
      if (i in edgeAt) {
        parts.push('<line x1="' + x0 + '" y1="' + (pad.top + plotH) + '" x2="' + x0 + '" y2="' + (pad.top + plotH + 4) + '" class="okc-axis"/>');
        parts.push('<text x="' + x0 + '" y="' + (pad.top + plotH + 16) + '" text-anchor="middle" class="okc-tick">' + escapeXml(edgeText[edgeAt[i]]) + '</text>');
      }
    });
    // Right edge tick (the upper bound of the last bin).
    var xMax = sx(hi);
    parts.push('<line x1="' + xMax + '" y1="' + (pad.top + plotH) + '" x2="' + xMax + '" y2="' + (pad.top + plotH + 4) + '" class="okc-axis"/>');
    parts.push('<text x="' + xMax + '" y="' + (pad.top + plotH + 16) + '" text-anchor="middle" class="okc-tick">' + escapeXml(edgeText[edgeVals.length - 1]) + '</text>');
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor({ top: pad.top, bottom: pad.top + plotH, left: pad.left, right: W - pad.right });
  }

  /* Horizontal histogram — bins stack along the Y axis, bars
     extend rightward. Useful on narrow viewports or when the
     reader wants to compare side-by-side with other vertical
     readouts (e.g. a slope chart's row labels). Same payload
     shape as the vertical default; orientation:"horizontal"
     opt-in. */
  _renderHistogramHorizontal(bins) {
    var W = 480, H = Math.max(240, 32 + bins.length * 22);
    var pad = { top: this._title ? 36 : 16, bottom: 30, left: 80, right: 16 };
    var plotW = W - pad.left - pad.right;
    var plotH = H - pad.top - pad.bottom;
    var lo = +bins[0].lo, hi = +bins[bins.length - 1].hi;
    var counts = bins.map(function (b) { return +b.count || 0; });
    var maxCount = Math.max.apply(null, counts);
    if (maxCount <= 0) maxCount = 1;
    function sy(v) { return pad.top + ((v - lo) / (hi - lo || 1)) * plotH; }
    function sx(v) { return pad.left + (v / maxCount) * plotW; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Histogram') + '" class="okc-svg okc-histogram">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // X axis baseline (count axis at the BOTTOM, but we run it
    // through the left edge of the plot for consistency).
    parts.push('<line x1="' + pad.left + '" y1="' + pad.top + '" x2="' + pad.left + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    parts.push('<line x1="' + pad.left + '" y1="' + (pad.top + plotH) + '" x2="' + (W - pad.right) + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    // Count ticks along the bottom (X axis = count).
    var tickText = fmtTicks(evenTicks(0, maxCount, 4));
    for (var t = 0; t <= 4; t++) {
      var v = maxCount * (t / 4);
      var xc = sx(v);
      parts.push('<line x1="' + xc + '" y1="' + (pad.top + plotH) + '" x2="' + xc + '" y2="' + (pad.top + plotH + 4) + '" class="okc-axis"/>');
      parts.push('<text x="' + xc + '" y="' + (pad.top + plotH + 16) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[t]) + '</text>');
    }
    // Bins as horizontal bars.
    // The edges that carry a label are one axis, so fmtTicks judges them
    // together; the rest of the bins' edges are drawn unlabelled.
    var labelEvery = Math.max(1, Math.floor(bins.length / 6));
    var edgeVals = [], edgeAt = {};
    bins.forEach(function (b, i) {
      if (i === 0 || i === bins.length - 1 || i % labelEvery === 0) { edgeAt[i] = edgeVals.length; edgeVals.push(+b.lo); }
    });
    edgeVals.push(hi);
    var edgeText = fmtTicks(edgeVals);
    bins.forEach(function (b, i) {
      var y0 = sy(+b.lo);
      var span = markSpan(y0, sy(+b.hi), 1);
      var w = markSize(sx(+b.count || 0) - pad.left);
      var payload = JSON.stringify({
        label: '[' + fmtReading(+b.lo) + ', ' + fmtReading(+b.hi) + ')',
        kv: [{ k: 'count', v: fmtReading(+b.count || 0) }]
      });
      parts.push('<rect x="' + pad.left + '" y="' + span.start + '" width="' + w + '" height="' + span.size + '" rx="1" fill="var(--accent)" fill-opacity="0.78" class="okc-histogram-bar" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>[' + escapeXml(fmtReading(+b.lo)) + ', ' + escapeXml(fmtReading(+b.hi)) + '): ' + escapeXml(fmtReading(+b.count || 0)) + '</title></rect>');
      // Y tick label (bin lower bound) at every other bin to avoid clutter.
      if (i in edgeAt) {
        parts.push('<line x1="' + (pad.left - 4) + '" y1="' + y0 + '" x2="' + pad.left + '" y2="' + y0 + '" class="okc-axis"/>');
        parts.push('<text x="' + (pad.left - 6) + '" y="' + (y0 + 4) + '" text-anchor="end" class="okc-tick">' + escapeXml(edgeText[edgeAt[i]]) + '</text>');
      }
    });
    var yMax = sy(hi);
    parts.push('<line x1="' + (pad.left - 4) + '" y1="' + yMax + '" x2="' + pad.left + '" y2="' + yMax + '" class="okc-axis"/>');
    parts.push('<text x="' + (pad.left - 6) + '" y="' + (yMax + 4) + '" text-anchor="end" class="okc-tick">' + escapeXml(edgeText[edgeVals.length - 1]) + '</text>');
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    // Cursor is meaningless on a horizontal histogram (bins are
    // discrete, no continuous sweep along x). Skip wiring.
  }

  _renderCalendarHeatmap() {
    var x = (this._extras && this._extras['calendar-heatmap']) || {};
    var dv = x.date_values || {};
    var keys = Object.keys(dv);
    if (!keys.length) return;
    // Year derivation: explicit overrides; otherwise pick the modal year.
    var year = +x.year || (function () {
      var counts = {};
      keys.forEach(function (k) { var y = parseInt(k.slice(0, 4), 10); if (!isNaN(y)) counts[y] = (counts[y] || 0) + 1; });
      var pick = 0, max = 0;
      for (var y in counts) if (counts[y] > max) { max = counts[y]; pick = +y; }
      return pick || (new Date()).getFullYear();
    })();
    // Compute value domain.
    var vmin = Infinity, vmax = -Infinity;
    keys.forEach(function (k) {
      var v = +dv[k]; if (isNaN(v)) return;
      if (v < vmin) vmin = v; if (v > vmax) vmax = v;
    });
    if (Array.isArray(x.domain) && x.domain.length === 2) { vmin = +x.domain[0]; vmax = +x.domain[1]; }
    var diverging = x.scale === 'diverging';
    function tone(v) {
      if (diverging) return v >= 0 ? 'var(--accent)' : 'var(--danger)';
      return 'var(--accent)';
    }
    function alpha(v) {
      if (isNaN(v)) return 0;
      if (diverging) {
        var span = Math.max(Math.abs(vmin), Math.abs(vmax)) || 1;
        return Math.max(0.08, Math.min(1, Math.abs(v) / span));
      }
      var span2 = (vmax - vmin) || 1;
      return Math.max(0.08, Math.min(1, (v - vmin) / span2));
    }
    var cell = 14, gap = 2;
    // 22 was a couple of pixels short of the three-letter day names it
    // holds, so "Mon" arrived as "on" against the left edge of the
    // viewBox — visible on the reference page, with no long label
    // needed to trigger it.
    var dayLabelW = 34, monthLabelH = 18;
    var titleTop = this._title ? 28 : 4;
    // 53 columns covers any year (≤ 53 ISO weeks). Render starting Monday.
    var weekCols = 53;
    var W = dayLabelW + weekCols * (cell + gap) + 12;
    var H = titleTop + monthLabelH + 7 * (cell + gap) + 16;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || ('Activity calendar ' + year)) + '" class="okc-svg okc-calendar">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Day-of-week labels (Mon, Wed, Fri only — typical convention).
    var dayLabels = ['Mon', '', 'Wed', '', 'Fri', '', ''];
    for (var d = 0; d < 7; d++) {
      if (!dayLabels[d]) continue;
      var dy = titleTop + monthLabelH + d * (cell + gap) + cell / 2 + 4;
      parts.push('<text x="' + (dayLabelW - 6) + '" y="' + dy + '" text-anchor="end" class="okc-calendar-label">' + dayLabels[d] + '</text>');
    }
    // Walk the year.
    var start = new Date(year, 0, 1);
    var jsDay = start.getDay();   // 0=Sun..6=Sat
    var dow0 = (jsDay + 6) % 7;   // 0=Mon..6=Sun
    var msPerDay = 86400000;
    var cursor = new Date(year, 0, 1);
    var monthAt = {};
    var col = 0;
    var pad2 = function (n) { return n < 10 ? '0' + n : '' + n; };
    while (cursor.getFullYear() === year) {
      var dayIso = cursor.getFullYear() + '-' + pad2(cursor.getMonth() + 1) + '-' + pad2(cursor.getDate());
      var dowJs = cursor.getDay();
      var row = (dowJs + 6) % 7;
      var px = dayLabelW + col * (cell + gap);
      var py = titleTop + monthLabelH + row * (cell + gap);
      var val = dv[dayIso];
      var hasVal = (typeof val !== 'undefined') && !isNaN(+val);
      var rectAlpha = hasVal ? alpha(+val).toFixed(3) : '0.08';
      var rectFill = hasVal ? tone(+val) : 'var(--text-soft)';
      var calPayload = JSON.stringify({
        label: dayIso,
        kv: hasVal ? [{ k: 'value', v: fmtReading(+val) }] : [{ k: 'value', v: 'no data' }]
      });
      parts.push('<rect x="' + px + '" y="' + py + '" width="' + cell + '" height="' + cell + '" rx="2" fill="' + rectFill + '" fill-opacity="' + rectAlpha + '" class="okc-calendar-cell" tabindex="0" data-hover-payload="' + escapeXml(calPayload) + '"><title>' + escapeXml(dayIso + (hasVal ? ' · ' + fmtReading(+val) : '')) + '</title></rect>');
      // Record the column where a new month begins.
      var mKey = cursor.getMonth();
      if (monthAt[mKey] === undefined) monthAt[mKey] = col;
      // Advance: stepping forward; column increments after Sun (row 6).
      if (row === 6) col++;
      cursor = new Date(cursor.getTime() + msPerDay);
      // Also bump col if we filled the week before EOY — handle in row reset only.
    }
    // Month labels at their first columns.
    var monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    for (var m = 0; m < 12; m++) {
      if (monthAt[m] === undefined) continue;
      var mx = dayLabelW + monthAt[m] * (cell + gap);
      parts.push('<text x="' + mx + '" y="' + (titleTop + 12) + '" class="okc-calendar-month">' + monthNames[m] + '</text>');
    }
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    void dow0; // referenced for clarity above; not currently used after refactor
  }

  _renderTreemap() {
    var x = (this._extras && this._extras.treemap) || {};
    // A row of area zero has no rectangle to be; squarify divided by it.
    var tree = (x.tree || []).filter(function (it) { return (+it.value || 0) > 0; })
      .sort(function (a, b) { return (+b.value || 0) - (+a.value || 0); });
    if (!tree.length) return;
    var total = tree.reduce(function (s, it) { return s + Math.max(0, +it.value || 0); }, 0);
    if (total <= 0) return;
    var W = 640, H = this._title ? 360 : 320;
    var titleTop = this._title ? 28 : 0;
    var pad = 8;
    var area = { x: pad, y: titleTop + pad, w: W - pad * 2, h: H - titleTop - pad * 2 };
    var palette = __okuChartPalette;
    // Squarified treemap — pure JS port. Goal: keep each row's aspect
    // ratio near 1.
    function worstRatio(row, w) {
      var sum = row.reduce(function (s, n) { return s + n; }, 0);
      var rMin = Math.min.apply(null, row), rMax = Math.max.apply(null, row);
      var w2 = w * w, s2 = sum * sum;
      return Math.max((w2 * rMax) / s2, s2 / (w2 * rMin));
    }
    var rects = [];
    function squarify(values, items, rect) {
      var w = Math.min(rect.w, rect.h);
      var row = [], rowItems = [];
      while (values.length) {
        var v = values[0], it = items[0];
        var trial = row.concat([v]);
        if (!row.length || worstRatio(trial, w) <= worstRatio(row, w)) {
          row.push(v); rowItems.push(it);
          values.shift(); items.shift();
        } else {
          layoutRow(row, rowItems, rect, w);
          row = []; rowItems = [];
          w = Math.min(rect.w, rect.h);
        }
      }
      if (row.length) layoutRow(row, rowItems, rect, w);
    }
    function layoutRow(row, rowItems, rect, w) {
      var sum = row.reduce(function (s, n) { return s + n; }, 0);
      var span = sum / w;
      if (rect.w >= rect.h) {
        // Place horizontal column on the left of remaining rect (width=span).
        var y = rect.y;
        for (var i = 0; i < row.length; i++) {
          var h = row[i] / sum * rect.h;
          rects.push({ x: rect.x, y: y, w: span, h: h, item: rowItems[i] });
          y += h;
        }
        rect.x += span; rect.w -= span;
      } else {
        // Horizontal row on top.
        var x = rect.x;
        for (var j = 0; j < row.length; j++) {
          var ww = row[j] / sum * rect.w;
          rects.push({ x: x, y: rect.y, w: ww, h: span, item: rowItems[j] });
          x += ww;
        }
        rect.y += span; rect.h -= span;
      }
    }
    var areaSize = area.w * area.h;
    var scaled = tree.map(function (it) { return (Math.max(0, +it.value || 0) / total) * areaSize; });
    squarify(scaled.slice(), tree.slice(), { x: area.x, y: area.y, w: area.w, h: area.h });
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Treemap') + '" class="okc-svg okc-treemap">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    rects.forEach(function (r) {
      var color = palette[r.item.color] || palette.accent;
      var labelFits = (r.w > 50 && r.h > 22);
      var v = +r.item.value || 0;
      var share = v / total;
      parts.push('<g class="okc-treemap-cell"><rect x="' + r.x.toFixed(1) + '" y="' + r.y.toFixed(1) + '" width="' + r.w.toFixed(1) + '" height="' + r.h.toFixed(1) + '" fill="' + color + '" fill-opacity="0.82"' +
        ' tabindex="0"' +
        ' data-cell-label="' + escapeXml(r.item.label) + '"' +
        ' data-cell-value="' + v + '"' +
        ' data-cell-share="' + share.toFixed(4) + '">' +
        '<title>' + escapeXml(r.item.label + ': ' + fmtReading(v) + ' (' + Math.round(share * 100) + '%)') + '</title>' +
      '</rect>');
      if (labelFits) {
        // Fit the name to ITS OWN CELL, not to the chart: a name wider
        // than its rectangle used to run across the neighbour, and the
        // rightmost cell's ran off the viewBox. 13px bold ≈ 7px a
        // character; the measured pass afterwards catches what the
        // estimate misses.
        var cellChars = Math.max(2, Math.floor((r.w - 14) / 7));
        var cellLabel = r.item.label.length > cellChars
          ? r.item.label.slice(0, cellChars - 1).replace(/\s+$/, '') + '…'
          : r.item.label;
        parts.push('<text x="' + (r.x + 8).toFixed(1) + '" y="' + (r.y + 18).toFixed(1) + '" class="okc-treemap-label">' + escapeXml(cellLabel) + '<title>' + escapeXml(r.item.label) + '</title></text>');
        if (r.h > 38) parts.push('<text x="' + (r.x + 8).toFixed(1) + '" y="' + (r.y + 34).toFixed(1) + '" class="okc-treemap-value">' + escapeXml(fmtNum(v)) + '</text>');
      }
      parts.push('</g>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  _renderRidgeline() {
    var x = (this._extras && this._extras.ridgeline) || {};
    var distributions = x.distributions || [];
    if (distributions.length < 2) return;
    var W = 640;
    var rowH = 56;
    var titleTop = this._title ? 36 : 16;
    var H = titleTop + distributions.length * rowH + 18;
    // One line only: a ridgeline's rows overlap by design, so a second
    // line would sit under the curve of the row above it.
    var labelFit = okuFitLabelGutter(distributions.map(function (d) { return d.label || ''; }),
                                     { width: W, fontPx: 12 });
    var pad = { left: labelFit.gutter, right: 24 };
    var plotW = W - pad.left - pad.right;
    // Expose layout for the parallel-cursor wiring (see
    // _wireRidgelineCursor below). Bin width + plot bounds are
    // recovered there from these attributes so the cursor knows
    // which x value the pointer maps to.
    this.setAttribute('data-ridge-pad-left', pad.left);
    this.setAttribute('data-ridge-pad-right', pad.right);
    this.setAttribute('data-ridge-title-top', titleTop);
    this.setAttribute('data-ridge-row-h', rowH);
    this.setAttribute('data-ridge-w', W);
    this.setAttribute('data-ridge-h', H);
    // Global domain.
    var allVals = [];
    distributions.forEach(function (d) { (d.values || []).forEach(function (v) { allVals.push(+v); }); });
    var lo = Math.min.apply(null, allVals), hi = Math.max.apply(null, allVals);
    if (lo === hi) { lo -= 1; hi += 1; }
    // Each ridge: bin its values into ~30 bins over [lo,hi].
    var bins = 30, binW = (hi - lo) / bins;
    var palette = __okuChartPalette;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Ridgeline') + '" class="okc-svg okc-ridgeline">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    distributions.forEach(function (d, i) {
      var counts = new Array(bins).fill(0);
      (d.values || []).forEach(function (v) {
        var idx = Math.min(bins - 1, Math.max(0, Math.floor(((+v) - lo) / (binW || 1))));
        counts[idx]++;
      });
      var maxC = Math.max.apply(null, counts) || 1;
      var baseY = titleTop + i * rowH + rowH - 8;
      var ridgeH = rowH - 14;
      function sx(bi) { return pad.left + (bi / (bins - 1)) * plotW; }
      function sy(cnt) { return baseY - (cnt / maxC) * ridgeH; }
      var color = palette[d.color] || palette.accent;
      var pathPts = [];
      pathPts.push('M ' + pad.left + ' ' + baseY);
      counts.forEach(function (cnt, bi) { pathPts.push('L ' + sx(bi).toFixed(1) + ' ' + sy(cnt).toFixed(1)); });
      pathPts.push('L ' + (pad.left + plotW) + ' ' + baseY + ' Z');
      // Summary stats for the rich-hover tooltip — n / min / max /
      // mean / median per distribution. The parallel cursor handles
      // "value at pointer"; this tooltip covers the whole-row
      // summary the cursor can't.
      var vs = (d.values || []).map(Number).filter(function (n) { return !isNaN(n); }).sort(function (a, b) { return a - b; });
      var sum = vs.reduce(function (s, n) { return s + n; }, 0);
      var mean = vs.length ? sum / vs.length : 0;
      var median = vs.length ? (vs.length % 2 ? vs[(vs.length - 1) / 2] : (vs[vs.length / 2 - 1] + vs[vs.length / 2]) / 2) : 0;
      var ridgePayload = JSON.stringify({
        label: d.label || ('distribution ' + (i + 1)),
        kv: [
          { k: 'n',       v: String(vs.length) },
          { k: 'min',     v: fmtReading(vs.length ? vs[0] : 0) },
          { k: 'median',  v: fmtReading(median) },
          { k: 'mean',    v: fmtReading(mean) },
          { k: 'max',     v: fmtReading(vs.length ? vs[vs.length - 1] : 0) }
        ]
      });
      parts.push('<path d="' + pathPts.join(' ') + '" fill="' + color + '" fill-opacity="0.32" stroke="' + color + '" stroke-width="1.2" class="okc-ridgeline-curve" tabindex="0" data-hover-payload="' + escapeXml(ridgePayload) + '"><title>' + escapeXml((d.label || 'distribution') + ': n=' + vs.length + ', median=' + fmtReading(median)) + '</title></path>');
      parts.push('<text x="' + (pad.left - 10) + '" y="' + (baseY - 2) + '" text-anchor="end" class="okc-ridgeline-label">' + escapeXml(labelFit.fit(d.label || '')) + '<title>' + escapeXml(d.label || '') + '</title></text>');
    });
    // X axis ticks (5).
    var axisY = titleTop + distributions.length * rowH + 4;
    var tickText = fmtTicks(evenTicks(lo, hi, 4));
    for (var t = 0; t <= 4; t++) {
      var v = lo + (t / 4) * (hi - lo);
      var ax = pad.left + (t / 4) * plotW;
      parts.push('<text x="' + ax + '" y="' + axisY + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[t]) + '</text>');
    }
    // Parallel cursor — a single vertical line spanning every ridge
    // that follows the pointer's X position. Sits inside the SVG so
    // its coordinates use the same viewBox basis as the ridges.
    parts.push('<line class="okc-ridge-cursor" x1="0" y1="' + titleTop + '" x2="0" y2="' + (titleTop + distributions.length * rowH) + '" stroke-width="1" pointer-events="none" visibility="hidden"/>');
    parts.push('<text class="okc-ridge-cursor-label" x="0" y="' + (titleTop - 8) + '" text-anchor="middle" pointer-events="none" visibility="hidden"></text>');
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireRidgelineCursor(lo, hi);
  }
  /* Parallel cursor for ridgeline charts. Listens to pointer moves
     on the SVG, projects the pointer's X back into the data domain
     using the same scale the ridges use, and positions a vertical
     line that spans every ridge — readers can compare "where is this
     value across all distributions" in a single glance. */
  _wireRidgelineCursor(lo, hi) {
    var self = this;
    var svg = self.querySelector('svg.okc-svg');
    if (!svg) return;
    var cursor = svg.querySelector('.okc-ridge-cursor');
    var label = svg.querySelector('.okc-ridge-cursor-label');
    if (!cursor || !label) return;
    var padLeft = +self.getAttribute('data-ridge-pad-left');
    var padRight = +self.getAttribute('data-ridge-pad-right');
    var W = +self.getAttribute('data-ridge-w');
    var plotW = W - padLeft - padRight;
    // Stash distributions so the cursor handler can compute the
    // density at the cursor x and surface it in the rich tooltip.
    var distributions = ((self._extras || {}).ridgeline || {}).distributions || [];
    function pointerToViewBoxX(ev) {
      var pt = svg.createSVGPoint();
      pt.x = ev.clientX; pt.y = ev.clientY;
      var ctm = svg.getScreenCTM();
      if (!ctm) return null;
      return pt.matrixTransform(ctm.inverse()).x;
    }
    function move(ev) {
      // Pinned tooltips do not follow the cursor — let the reader
      // read the pinned values without the floor moving under them.
      if (self._tipPinned) return;
      var vx = pointerToViewBoxX(ev);
      if (vx === null) return;
      if (vx < padLeft || vx > padLeft + plotW) {
        cursor.setAttribute('visibility', 'hidden');
        label.setAttribute('visibility', 'hidden');
        self._hideCursorTip();
        return;
      }
      var v = lo + ((vx - padLeft) / plotW) * (hi - lo);
      cursor.setAttribute('x1', vx);
      cursor.setAttribute('x2', vx);
      cursor.setAttribute('visibility', 'visible');
      label.setAttribute('x', vx);
      label.setAttribute('visibility', 'visible');
      label.textContent = fmtAt(v, (hi - lo) / plotW);
      // Find each distribution's count near v (±bin tolerance) so the
      // tooltip surfaces per-distribution density at the cursor x.
      var span = (hi - lo) || 1;
      var binW = span / 30;
      var kv = distributions.map(function (d) {
        var vs = (d.values || []).map(Number).filter(function (n) { return !isNaN(n) && n >= v - binW && n <= v + binW; });
        return { k: d.label || 'series', v: vs.length ? String(vs.length) : '·' };
      });
      self._showCursorTip({
        label: 'value ≈ ' + fmtAt(v, (hi - lo) / plotW),
        kv: kv,
        footer: 'count within ±' + fmtAt(binW, (hi - lo) / plotW)
      }, ev.clientX, ev.clientY);
    }
    function leave() {
      cursor.setAttribute('visibility', 'hidden');
      label.setAttribute('visibility', 'hidden');
      if (!self._tipPinned) self._hideCursorTip();
    }
    svg.addEventListener('mousemove', move);
    svg.addEventListener('mouseleave', leave);
  }

  _renderFunnel() {
    var x = (this._extras && this._extras.funnel) || {};
    var stages = x.stages || [];
    if (stages.length < 2) return;
    // Layout columns (anchored to a fixed grid so every label,
    // value, and percentage line up — previously each row's label
    // sat at the band edge, so labels staggered as the funnel
    // narrowed).
    //
    //   [ label-col ]   [ band ]   [ value-col ][ pct-col ]
    //   right-anchored             right-aligned   right-aligned
    //
    // Numbers right-align so the digits stack visually.
    // The label column sizes itself to the labels; a fixed width
    // clipped anything longer at the SVG's left edge. Everything
    // downstream shifts by the same delta so the grid stays aligned.
    var funnelFit = okuFitLabelGutter(stages.map(function (s) { return s.label || ''; }),
                                      { width: 540, fontPx: 11, minW: 120, maxFrac: 0.42 });
    var shift          = funnelFit.gutter - 168;
    var labelColRight = funnelFit.gutter; // x where label text ends
    var bandLeft       = 184 + shift;  // x of band's leftmost extent
    var bandRight      = bandLeft + 200; // x of band's rightmost extent
    var bandMaxW       = bandRight - bandLeft;
    var valueColRight  = 470 + shift;  // value text right-aligned to here
    var pctColRight    = 528 + shift;  // percentage text right-aligned to here
    var W              = 540 + shift;
    var stageH         = 56;
    var titleTop       = this._title ? 36 : 12;
    var H              = titleTop + stages.length * stageH + 12;
    var maxVal = stages.reduce(function (m, s) { return Math.max(m, +s.value || 0); }, 0);
    if (maxVal <= 0) return;
    var palette = __okuChartPalette;
    var bandCenter = (bandLeft + bandRight) / 2;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Funnel') + '" class="okc-svg okc-funnel">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    stages.forEach(function (st, i) {
      var v = +st.value || 0;
      var next = stages[i + 1];
      var nv = next ? (+next.value || 0) : v;
      var topW = (v / maxVal) * bandMaxW;
      var botW = (nv / maxVal) * bandMaxW;
      var y = titleTop + i * stageH;
      var nextY = titleTop + (i + 1) * stageH;
      var color = palette[st.color] || palette.accent;
      var pts = [
        (bandCenter - topW / 2).toFixed(1) + ',' + y,
        (bandCenter + topW / 2).toFixed(1) + ',' + y,
        (bandCenter + botW / 2).toFixed(1) + ',' + nextY,
        (bandCenter - botW / 2).toFixed(1) + ',' + nextY
      ].join(' ');
      var firstVal = +stages[0].value || 1;
      var share = v / firstVal;
      var pct = Math.round(share * 100);
      // Drop-off vs the previous stage — null on the first stage,
      // negative shouldn't happen in a funnel (sanity-clamped).
      var prev = i > 0 ? (+stages[i - 1].value || 0) : null;
      var drop = (prev !== null && prev > 0) ? Math.max(0, Math.round((1 - v / prev) * 100)) : null;
      parts.push('<polygon points="' + pts + '" fill="' + color + '" fill-opacity="' + (0.82 - i * 0.08).toFixed(2) + '" class="okc-funnel-band"' +
        ' tabindex="0"' +
        ' data-stage-label="' + escapeXml(st.label || '') + '"' +
        ' data-stage-value="' + v + '"' +
        ' data-stage-share="' + share.toFixed(4) + '"' +
        (drop !== null ? (' data-stage-drop="' + drop + '"') : '') +
        '><title>' + escapeXml((st.label || '') + ': ' + fmtReading(v) + ' (' + pct + '%)') + '</title></polygon>');
      var textY = y + stageH / 2 + 4;
      // Three fixed columns — labels, values, percentages — all
      // right-anchored to their column edge so digits stack and
      // labels line up regardless of band width.
      parts.push('<text x="' + labelColRight + '" y="' + textY + '" text-anchor="end" class="okc-funnel-label">' + escapeXml(funnelFit.fit(st.label || '')) + '<title>' + escapeXml(st.label || '') + '</title></text>');
      parts.push('<text x="' + valueColRight + '" y="' + textY + '" text-anchor="end" class="okc-funnel-value">' + escapeXml(fmtNum(v)) + '</text>');
      parts.push('<text x="' + pctColRight + '" y="' + textY + '" text-anchor="end" class="okc-funnel-pct">' + pct + '%</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Tier 3 — sankey ----------------
     Layered left→right flow. Column = BFS depth from any source
     node; height in each column is proportional to the node's
     incoming-or-outgoing total flow. Links draw as cubic Bezier
     ribbons whose thickness matches link.value. */
  _renderSankey() {
    var x = (this._extras && this._extras.sankey) || {};
    var nodes = (x.nodes || []).slice();
    var links = (x.links || []).slice();
    if (nodes.length < 2 || !links.length) return;
    var palette = __okuChartPalette;
    // Index nodes by id; compute incoming/outgoing totals.
    var byId = {};
    nodes.forEach(function (n) { n._in = 0; n._out = 0; n._adj = []; byId[n.id] = n; });
    links.forEach(function (l) {
      var s = byId[l.source], t = byId[l.target];
      if (!s || !t) return;
      var v = +l.value || 1;
      s._out += v; t._in += v;
      s._adj.push(l);
    });
    // BFS columns from any node with no incoming edges (sources).
    nodes.forEach(function (n) { n._col = (n._in === 0 && n._out > 0) ? 0 : -1; });
    var queue = nodes.filter(function (n) { return n._col === 0; });
    while (queue.length) {
      var n = queue.shift();
      n._adj.forEach(function (l) {
        var t = byId[l.target];
        if (t && (t._col === -1 || t._col < n._col + 1)) {
          t._col = n._col + 1;
          queue.push(t);
        }
      });
    }
    // Sinks without any outgoing — put them at last column.
    var maxCol = 0;
    nodes.forEach(function (n) { if (n._col > maxCol) maxCol = n._col; });
    nodes.forEach(function (n) { if (n._col === -1) n._col = maxCol; });
    // Layout: equally-spaced columns; within a column, stack by total flow.
    var W = 640, H = this._title ? 360 : 320;
    var titleTop = this._title ? 28 : 12;
    var pad = { left: 12, right: 12, top: titleTop, bottom: 12 };
    var plotW = W - pad.left - pad.right;
    var plotH = H - pad.top - pad.bottom;
    var nodeW = 14;
    var gap = 6;
    var cols = [];
    for (var c = 0; c <= maxCol; c++) cols.push([]);
    nodes.forEach(function (n) { cols[n._col].push(n); });
    var colX = function (c) {
      if (cols.length <= 1) return pad.left + plotW / 2 - nodeW / 2;
      return pad.left + (c / (cols.length - 1)) * (plotW - nodeW);
    };
    cols.forEach(function (col) {
      var totalFlow = col.reduce(function (s, n) { return s + Math.max(n._in, n._out, 1); }, 0);
      var avail = plotH - (col.length - 1) * gap;
      var y = pad.top;
      col.forEach(function (n) {
        n._h = Math.max(8, (Math.max(n._in, n._out, 1) / totalFlow) * avail);
        n._y = y;
        y += n._h + gap;
      });
    });
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Sankey') + '" class="okc-svg okc-sankey">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Track running source/target heights so concurrent links stack.
    nodes.forEach(function (n) { n._srcUsed = 0; n._tgtUsed = 0; });
    // Ribbons — draw before nodes so the rectangles cap the band edges.
    links.forEach(function (l) {
      var s = byId[l.source], t = byId[l.target];
      if (!s || !t) return;
      var v = +l.value || 1;
      var sH = Math.max(1, (v / Math.max(s._out, 1)) * s._h);
      var tH = Math.max(1, (v / Math.max(t._in, 1)) * t._h);
      var sx = colX(s._col) + nodeW;
      var tx = colX(t._col);
      var sy = s._y + s._srcUsed;
      var ty = t._y + t._tgtUsed;
      s._srcUsed += sH;
      t._tgtUsed += tH;
      var mx = (sx + tx) / 2;
      var d = 'M ' + sx + ' ' + sy +
              ' C ' + mx + ' ' + sy + ', ' + mx + ' ' + ty + ', ' + tx + ' ' + ty +
              ' L ' + tx + ' ' + (ty + tH) +
              ' C ' + mx + ' ' + (ty + tH) + ', ' + mx + ' ' + (sy + sH) + ', ' + sx + ' ' + (sy + sH) +
              ' Z';
      var color = palette[s.color] || palette.accent;
      var payload = JSON.stringify({
        label: (l.label || (s.label || s.id) + ' → ' + (t.label || t.id)),
        kv: [{ k: 'flow', v: fmtReading(v) }]
      });
      parts.push('<path d="' + d + '" fill="' + color + '" fill-opacity="0.32" class="okc-sankey-link" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((l.label || (s.label || s.id) + ' → ' + (t.label || t.id)) + ': ' + fmtReading(v)) + '</title></path>');
    });
    // Node rectangles + labels.
    nodes.forEach(function (n) {
      var nx = colX(n._col);
      var color = palette[n.color] || palette.accent;
      parts.push('<rect x="' + nx + '" y="' + n._y + '" width="' + nodeW + '" height="' + n._h + '" fill="' + color + '" class="okc-sankey-node"><title>' + escapeXml((n.label || n.id) + ': ' + fmtReading(Math.max(n._in, n._out))) + '</title></rect>');
      var labelX = nx + (n._col === cols.length - 1 ? -6 : nodeW + 6);
      var anchor = n._col === cols.length - 1 ? 'end' : 'start';
      parts.push('<text x="' + labelX + '" y="' + (n._y + n._h / 2 + 4) + '" text-anchor="' + anchor + '" class="okc-sankey-label">' + escapeXml(n.label || n.id) + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Tier 3 — network ----------------
     Force-relaxed node-link diagram. Initial layout = ring; we then
     run a small number of spring-relaxation iterations (Fruchterman-
     Reingold-ish) so connected nodes attract and all nodes repel.
     Cheap enough for tens of nodes; not intended for production
     graph-viz of thousands. */
  _renderNetwork() {
    var x = (this._extras && this._extras.network) || {};
    var nodes = (x.nodes || []).slice();
    var links = (x.links || []).slice();
    if (nodes.length < 2 || !links.length) return;
    var palette = __okuChartPalette;
    var W = 640, H = this._title ? 460 : 420;
    var titleTop = this._title ? 28 : 12;
    var byId = {};
    var cx = W / 2, cy = (titleTop + H) / 2;
    var R = Math.min(W, H) / 2 - 60;
    nodes.forEach(function (n, i) {
      var a = (i / nodes.length) * Math.PI * 2;
      n._x = cx + R * Math.cos(a);
      n._y = cy + R * Math.sin(a);
      byId[n.id] = n;
    });
    // Build neighbour map for the attraction step.
    var adj = {};
    nodes.forEach(function (n) { adj[n.id] = []; });
    links.forEach(function (l) {
      if (!byId[l.source] || !byId[l.target]) return;
      adj[l.source].push(l.target);
      adj[l.target].push(l.source);
    });
    // Fruchterman-Reingold-ish — k = ideal distance.
    var area = (W - 80) * (H - 80);
    var k = Math.sqrt(area / nodes.length);
    var iterations = 60;
    var temp = R / 3;
    for (var step = 0; step < iterations; step++) {
      // Repulsion.
      nodes.forEach(function (a) { a._dx = 0; a._dy = 0; });
      for (var i = 0; i < nodes.length; i++) {
        for (var j = i + 1; j < nodes.length; j++) {
          var a = nodes[i], b = nodes[j];
          var dx = a._x - b._x, dy = a._y - b._y;
          var dist = Math.sqrt(dx * dx + dy * dy) || 0.01;
          var f = (k * k) / dist;
          var ux = dx / dist, uy = dy / dist;
          a._dx += ux * f; a._dy += uy * f;
          b._dx -= ux * f; b._dy -= uy * f;
        }
      }
      // Attraction (only along edges).
      links.forEach(function (l) {
        var a = byId[l.source], b = byId[l.target];
        if (!a || !b) return;
        var dx = a._x - b._x, dy = a._y - b._y;
        var dist = Math.sqrt(dx * dx + dy * dy) || 0.01;
        var f = (dist * dist) / k;
        var ux = dx / dist, uy = dy / dist;
        a._dx -= ux * f; a._dy -= uy * f;
        b._dx += ux * f; b._dy += uy * f;
      });
      // Apply, clamp to viewbox.
      nodes.forEach(function (n) {
        var disp = Math.sqrt(n._dx * n._dx + n._dy * n._dy) || 0.01;
        n._x += (n._dx / disp) * Math.min(disp, temp);
        n._y += (n._dy / disp) * Math.min(disp, temp);
        n._x = Math.max(40, Math.min(W - 40, n._x));
        n._y = Math.max(titleTop + 20, Math.min(H - 20, n._y));
      });
      temp *= 0.92;
    }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Network') + '" class="okc-svg okc-network">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Edges first (drawn under nodes). Tagged with source / target so
    // the drag handler can locate every edge touching a moved node.
    links.forEach(function (l) {
      var a = byId[l.source], b = byId[l.target];
      if (!a || !b) return;
      parts.push('<line data-source="' + escapeXml(String(l.source)) + '" data-target="' + escapeXml(String(l.target)) + '" x1="' + a._x.toFixed(1) + '" y1="' + a._y.toFixed(1) + '" x2="' + b._x.toFixed(1) + '" y2="' + b._y.toFixed(1) + '" class="okc-network-edge"/>');
    });
    // Nodes use a translated group so drag updates one transform
    // instead of three coordinate attributes. Layout positions are
    // stored on data-x / data-y for the drag handler.
    nodes.forEach(function (n) {
      var color = palette[n.color] || palette.accent;
      var deg = adj[n.id].length;
      var r = 6 + Math.min(8, deg);
      parts.push('<g class="okc-network-node" tabindex="0" data-node-id="' + escapeXml(String(n.id)) + '" data-x="' + n._x.toFixed(1) + '" data-y="' + n._y.toFixed(1) + '" transform="translate(' + n._x.toFixed(1) + ',' + n._y.toFixed(1) + ')" data-hover-payload="' + escapeXml(JSON.stringify({label: n.label || n.id, kv: [{k: 'degree', v: String(deg)}], pinnable: false})) + '">' +
        '<circle cx="0" cy="0" r="' + r + '" fill="' + color + '"/>' +
        '<text x="0" y="' + (-r - 4).toFixed(1) + '" text-anchor="middle" class="okc-network-label">' + escapeXml(n.label || n.id) + '</text>' +
        '<title>' + escapeXml((n.label || n.id) + ' · degree ' + deg) + '</title>' +
        '</g>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireNetworkDrag();
  }

  /* ---------------- Network drag — drag-to-untangle ----------------
     Force-directed layouts pack nicely but often produce overlapping
     bundles for small graphs. Let the reader drag individual nodes
     to clean up the view — pointer events on each node group update
     its transform AND every edge that touches it. Pinned positions
     persist for the lifetime of the chart instance (until the page
     re-renders).

     The arrow keys do the same thing, and that is not a nicety. Each
     node group carries `tabindex="0"`, so it takes focus — and a thing
     that takes focus has promised the reader something to do with it.
     Measured before this existed: Tab reached every node and every key
     did nothing, which is the `role="button"` defect the filepath chip
     had, wearing a different element. Untangling a graph was a
     pointer-only capability, so a reader on a keyboard could not do it
     at all.

     One mover, used by both. A drag and a nudge that each wrote the
     transform, the two data attributes and the edges would be two
     copies of one rule, and the second one to change is the one that
     stops matching. */
  _wireNetworkDrag() {
    var svg = this.querySelector('.okc-network');
    if (!svg) return;
    var vb = (svg.getAttribute('viewBox') || '0 0 640 420').split(/\s+/).map(Number);
    var minX = vb[0] + 12, maxX = vb[0] + vb[2] - 12;
    var minY = vb[1] + 12, maxY = vb[1] + vb[3] - 12;

    /* Clamped to the viewBox, for both paths. Neither had a bound
       before, and off-canvas is worse for a nudge than for a drag —
       a pointer is still holding the node it took away, where thirty
       presses of one arrow key leave nothing on screen to aim at. */
    function moveNodeTo(node, id, nx, ny) {
      nx = Math.max(minX, Math.min(maxX, nx));
      ny = Math.max(minY, Math.min(maxY, ny));
      node.setAttribute('transform', 'translate(' + nx.toFixed(1) + ',' + ny.toFixed(1) + ')');
      node.setAttribute('data-x', nx.toFixed(1));
      node.setAttribute('data-y', ny.toFixed(1));
      var edges = svg.querySelectorAll('line[data-source="' + CSS.escape(id) + '"], line[data-target="' + CSS.escape(id) + '"]');
      for (var i = 0; i < edges.length; i++) {
        var e = edges[i];
        if (e.getAttribute('data-source') === id) {
          e.setAttribute('x1', nx.toFixed(1));
          e.setAttribute('y1', ny.toFixed(1));
        } else {
          e.setAttribute('x2', nx.toFixed(1));
          e.setAttribute('y2', ny.toFixed(1));
        }
      }
    }

    var dragging = null;       // { node, id, startCx, startCy, ptX, ptY }
    function svgPoint(ev) {
      var pt = svg.createSVGPoint();
      pt.x = ev.clientX; pt.y = ev.clientY;
      var ctm = svg.getScreenCTM();
      if (!ctm) return { x: ev.clientX, y: ev.clientY };
      var inv = ctm.inverse();
      return pt.matrixTransform(inv);
    }
    svg.addEventListener('pointerdown', function (ev) {
      var node = ev.target.closest('.okc-network-node');
      if (!node || !svg.contains(node)) return;
      var id = node.getAttribute('data-node-id');
      if (!id) return;
      var startPt = svgPoint(ev);
      dragging = {
        node: node,
        id: id,
        startCx: +node.getAttribute('data-x'),
        startCy: +node.getAttribute('data-y'),
        ptX: startPt.x,
        ptY: startPt.y,
      };
      node.classList.add('okc-dragging');
      svg.setPointerCapture(ev.pointerId);
      ev.preventDefault();
    });
    svg.addEventListener('pointermove', function (ev) {
      if (!dragging) return;
      var pt = svgPoint(ev);
      moveNodeTo(
        dragging.node,
        dragging.id,
        dragging.startCx + (pt.x - dragging.ptX),
        dragging.startCy + (pt.y - dragging.ptY)
      );
    });
    function endDrag(ev) {
      if (!dragging) return;
      dragging.node.classList.remove('okc-dragging');
      try { svg.releasePointerCapture(ev.pointerId); } catch (e) {}
      dragging = null;
    }
    svg.addEventListener('pointerup', endDrag);
    svg.addEventListener('pointercancel', endDrag);

    /* The keyboard half. Delegated, because the nodes are rebuilt with
       the chart and a listener per group would have to be rebuilt with
       them. NUDGE is a tenth of the short side of the viewBox, so one
       press is visible on any chart and a reader is not holding a key
       down to cross the figure; Shift takes four of them at once, which
       is the convention every canvas editor uses and the reason not to
       invent a second modifier. */
    var NUDGE = Math.max(6, Math.round(Math.min(vb[2], vb[3]) / 40));
    var ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    svg.addEventListener('keydown', function (ev) {
      var d = ARROWS[ev.key];
      if (!d || ev.metaKey || ev.ctrlKey || ev.altKey) return;
      var node = ev.target.closest && ev.target.closest('.okc-network-node');
      if (!node || !svg.contains(node)) return;
      var id = node.getAttribute('data-node-id');
      if (!id) return;
      var stepPx = NUDGE * (ev.shiftKey ? 4 : 1);
      moveNodeTo(node, id, +node.getAttribute('data-x') + d[0] * stepPx, +node.getAttribute('data-y') + d[1] * stepPx);
      // Defensive, and deliberately not claimed as measured: on a
      // scrollable page in Chromium a focused `<g>` does not scroll the
      // document on an arrow key with this call or without it. It is
      // still the right thing to do — the key has been handled — and it
      // costs nothing where the default never fires.
      ev.preventDefault();
    });
  }

  /* ---------------- Tier 3 — scatter-matrix ----------------
     N×N grid of mini scatter plots for multivariate correlation
     reading. Diagonal cells show the variable name; off-diagonal
     cells plot var-col vs var-row. Domain auto-derived per variable
     unless the schema declares one. */
  _renderScatterMatrix() {
    var x = (this._extras && this._extras['scatter-matrix']) || {};
    var vars = (x.variables || []).slice();
    var records = (x.records || []).slice();
    if (vars.length < 2 || records.length < 2) return;
    var palette = __okuChartPalette;
    var n = vars.length;
    var W = 640, H = 640;
    var titleTop = this._title ? 28 : 12;
    var pad = 10;
    var grid = W - pad * 2;
    var cell = grid / n;
    // Compute per-variable domains.
    vars.forEach(function (v) {
      if (Array.isArray(v.domain) && v.domain.length === 2) { v._lo = v.domain[0]; v._hi = v.domain[1]; return; }
      var vs = records.map(function (r) { return +r[v.key]; }).filter(function (x) { return !isNaN(x); });
      v._lo = vs.length ? Math.min.apply(null, vs) : 0;
      v._hi = vs.length ? Math.max.apply(null, vs) : 1;
      if (v._lo === v._hi) { v._lo -= 1; v._hi += 1; }
    });
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + (titleTop + H + 12) + '" role="img" aria-label="' + escapeXml(this._title || 'Scatter matrix') + '" class="okc-svg okc-scatter-matrix">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Pearson correlation per off-diagonal pair, used both in the
    // hover payload and in the on-cell text annotation so the reader
    // sees the strength of the relationship without leaving the
    // scatter matrix.
    function correlation(xs, ys) {
      var n = xs.length;
      if (n < 2) return 0;
      var mx = 0, my = 0;
      for (var k = 0; k < n; k++) { mx += xs[k]; my += ys[k]; }
      mx /= n; my /= n;
      var num = 0, dx = 0, dy = 0;
      for (var k2 = 0; k2 < n; k2++) {
        var ex = xs[k2] - mx, ey = ys[k2] - my;
        num += ex * ey; dx += ex * ex; dy += ey * ey;
      }
      var denom = Math.sqrt(dx * dy);
      return denom > 0 ? num / denom : 0;
    }
    for (var i = 0; i < n; i++) {
      for (var j = 0; j < n; j++) {
        var cx = pad + j * cell;
        var cy = titleTop + i * cell;
        if (i === j) {
          // Diagonal: variable label on a quiet frame.
          parts.push('<rect x="' + cx + '" y="' + cy + '" width="' + cell + '" height="' + cell + '" class="okc-sm-cell okc-sm-cell-diag"/>');
          parts.push('<text x="' + (cx + cell / 2) + '" y="' + (cy + cell / 2 + 4) + '" text-anchor="middle" class="okc-sm-label">' + escapeXml(vars[i].label || vars[i].key) + '</text>');
          continue;
        }
        var vx = vars[j], vy = vars[i];
        var rangeX = (vx._hi - vx._lo) || 1;
        var rangeY = (vy._hi - vy._lo) || 1;
        // Collect aligned x/y values for correlation + plotting.
        var xs = [], ys = [];
        records.forEach(function (r) {
          var xv = +r[vx.key], yv = +r[vy.key];
          if (isNaN(xv) || isNaN(yv)) return;
          xs.push(xv); ys.push(yv);
        });
        var corr = correlation(xs, ys);
        // Off-diagonal frame becomes the hover anchor — the rich
        // tooltip lists the variable pair, the correlation, and the
        // point count.
        var smPayload = JSON.stringify({
          label: (vx.label || vx.key) + ' vs ' + (vy.label || vy.key),
          kv: [
            { k: 'x-axis',      v: vx.label || vx.key },
            { k: 'y-axis',      v: vy.label || vy.key },
            { k: 'n',           v: String(xs.length) },
            { k: 'correlation', v: corr.toFixed(2) }
          ]
        });
        parts.push('<rect x="' + cx + '" y="' + cy + '" width="' + cell + '" height="' + cell + '" class="okc-sm-cell" tabindex="0" data-hover-payload="' + escapeXml(smPayload) + '"><title>' + escapeXml((vx.label || vx.key) + ' vs ' + (vy.label || vy.key) + ' · r=' + corr.toFixed(2) + ' · n=' + xs.length) + '</title></rect>');
        // Plot the dots.
        for (var pi = 0; pi < xs.length; pi++) {
          var rec = records[pi] || {};
          var px = cx + ((xs[pi] - vx._lo) / rangeX) * (cell - 6) + 3;
          var py = cy + cell - ((ys[pi] - vy._lo) / rangeY) * (cell - 6) - 3;
          var color = palette[rec._color] || palette.accent;
          parts.push('<circle cx="' + px.toFixed(1) + '" cy="' + py.toFixed(1) + '" r="1.8" fill="' + color + '" fill-opacity="0.78" class="okc-sm-dot" pointer-events="none"/>');
        }
        // Correlation chip in the cell's top-left — accent-tinted
        // when |r| > 0.7 so strong relationships pop out.
        var strong = Math.abs(corr) >= 0.7;
        parts.push('<text x="' + (cx + 6) + '" y="' + (cy + 14) + '" class="okc-sm-corr' + (strong ? ' strong' : '') + '">r=' + corr.toFixed(2) + '</text>');
      }
    }
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Tier 3 — parallel-coordinates ----------------
     Multi-axis polyline per record. Each variable becomes a vertical
     axis; each record draws a polyline crossing all axes at its
     scaled position. Lines coloured by record._color when set.
     Hovering a polyline highlights it. */
  _renderParallelCoordinates() {
    var x = (this._extras && this._extras['parallel-coordinates']) || {};
    var vars = (x.variables || []).slice();
    var records = (x.records || []).slice();
    if (vars.length < 2 || records.length < 1) return;
    var palette = __okuChartPalette;
    var W = 720, H = 360;
    // Three rows share the space above the plot and only two were
    // budgeted for: the title at y=20, each axis's MAX tick at
    // pad.top - 22, and the axis name at pad.top - 8. At 28 the tick
    // row began 6 units inside the title's box and the two were drawn
    // over each other — title descent plus tick ascent is the number
    // that decides it, not the title's baseline.
    var titleTop = this._title ? 34 : 12;
    var pad = { left: 40, right: 40, top: titleTop + 20, bottom: 40 };
    var plotW = W - pad.left - pad.right;
    var plotH = H - pad.top - pad.bottom;
    vars.forEach(function (v) {
      if (Array.isArray(v.domain) && v.domain.length === 2) { v._lo = v.domain[0]; v._hi = v.domain[1]; return; }
      var vs = records.map(function (r) { return +r[v.key]; }).filter(function (x) { return !isNaN(x); });
      v._lo = vs.length ? Math.min.apply(null, vs) : 0;
      v._hi = vs.length ? Math.max.apply(null, vs) : 1;
      if (v._lo === v._hi) { v._lo -= 1; v._hi += 1; }
    });
    var axisX = function (i) {
      if (vars.length <= 1) return pad.left + plotW / 2;
      return pad.left + (i / (vars.length - 1)) * plotW;
    };
    var scaleY = function (v, val) {
      var range = (v._hi - v._lo) || 1;
      return pad.top + plotH - ((val - v._lo) / range) * plotH;
    };
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Parallel coordinates') + '" class="okc-svg okc-parcoord">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Axes. Each name gets the gap to its neighbour and no more —
    // they were drawn centred and unfitted, so four variable names of
    // ordinary length ran 279 units into each other along the top of
    // the plot and read as one string. minChars is 1: an axis whose
    // name is dropped is an axis the reader cannot identify, so these
    // shorten rather than thin, unlike a category axis where every
    // third label still says what the axis is.
    var axGap = vars.length > 1 ? plotW / (vars.length - 1) : plotW;
    var axFit = okuFitAxisTicks(vars.map(function (v) { return v.label || v.key; }),
                                { slot: axGap, gap: 10, minChars: 1 });
    vars.forEach(function (v, i) {
      var ax = axisX(i);
      parts.push('<line x1="' + ax + '" y1="' + pad.top + '" x2="' + ax + '" y2="' + (pad.top + plotH) + '" class="okc-parcoord-axis"/>');
      // The first and last axes sit ON the plot edges, so a centred
      // name there puts half of itself outside the viewBox.
      parts.push(axFit.text(ax, pad.top - 8, v.label || v.key, 'okc-parcoord-label',
                            okuTickAnchor(ax, pad.left, W - pad.right)));
      parts.push('<text x="' + ax + '" y="' + (pad.top - 22) + '" text-anchor="middle" class="okc-tick">' + fmtTicks([v._lo, v._hi])[1] + '</text>');
      parts.push('<text x="' + ax + '" y="' + (pad.top + plotH + 16) + '" text-anchor="middle" class="okc-tick">' + fmtTicks([v._lo, v._hi])[0] + '</text>');
    });
    // Polylines.
    records.forEach(function (r, ri) {
      var pts = [];
      for (var i = 0; i < vars.length; i++) {
        var v = vars[i];
        var val = +r[v.key];
        if (isNaN(val)) val = (v._lo + v._hi) / 2;
        pts.push(axisX(i).toFixed(1) + ',' + scaleY(v, val).toFixed(1));
      }
      var color = palette[r._color] || palette.accent;
      var payload = JSON.stringify({ label: r._label || ('record ' + (ri + 1)), kv: vars.map(function (v) { return { k: v.label || v.key, v: fmtReading(+r[v.key]) }; }) });
      parts.push('<polyline points="' + pts.join(' ') + '" stroke="' + color + '" fill="none" stroke-width="1.5" class="okc-parcoord-line" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml(r._label || ('record ' + (ri + 1))) + '</title></polyline>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Tier 3 — chord ----------------
     Circular relationship diagram. Each group occupies an arc on
     the perimeter sized by its total in+out flow; ribbons between
     groups draw as cubic Bezier curves through the centre.
     Input: groups[] (N entries — order = clockwise sequence from
     12 o'clock) + matrix (N×N, where matrix[i][j] is flow from
     groups[i] to groups[j]). */
  _renderChord() {
    var x = (this._extras && this._extras.chord) || {};
    var groups = (x.groups || []).slice();
    var matrix = x.matrix || [];
    if (groups.length < 2 || !matrix.length) return;
    var n = groups.length;
    var palette = __okuChartPalette;
    // Total flow per group (in + out).
    var totals = new Array(n).fill(0);
    for (var i = 0; i < n; i++) {
      for (var j = 0; j < n; j++) {
        var v = (matrix[i] && +matrix[i][j]) || 0;
        totals[i] += v;
        if (i !== j) totals[j] += v;
      }
    }
    var grand = totals.reduce(function (s, v) { return s + v; }, 0);
    if (grand <= 0) return;
    // Geometry — outer arc radius, inner ribbon radius, gap between arcs.
    var W = 560, H = 560;
    var titleTop = this._title ? 28 : 12;
    var cx = W / 2, cy = (titleTop + H) / 2 - 8;
    var rOuter = 220, rInner = 200;
    var gap = (Math.PI / 180) * 2; // 2 degrees gap between arcs
    var totalGap = n * gap;
    var avail = Math.PI * 2 - totalGap;
    var startAngle = -Math.PI / 2; // start at 12 o'clock, clockwise
    var arcs = [];
    groups.forEach(function (g, i) {
      var span = (totals[i] / grand) * avail;
      var a0 = startAngle;
      var a1 = startAngle + span;
      arcs.push({ start: a0, end: a1, group: g, idx: i });
      startAngle = a1 + gap;
    });
    // Compute per-(i,j) start/end angles within each arc — cells
    // stack by matrix-column order within the source arc, by row
    // order within the target arc. Symmetric so undirected flows
    // (matrix[i][j] == matrix[j][i]) read as one ribbon visually.
    function point(r, a) { return [cx + r * Math.cos(a), cy + r * Math.sin(a)]; }
    var srcCursor = new Array(n).fill(0);
    var tgtCursor = new Array(n).fill(0);
    var ribbons = [];
    for (var i = 0; i < n; i++) {
      for (var j = 0; j < n; j++) {
        var flow = (matrix[i] && +matrix[i][j]) || 0;
        if (flow <= 0 || i === j) continue;
        var sArc = arcs[i];
        var tArc = arcs[j];
        var sSpan = (flow / totals[i]) * (sArc.end - sArc.start);
        var tSpan = (flow / totals[j]) * (tArc.end - tArc.start);
        var sA0 = sArc.start + srcCursor[i];
        var sA1 = sA0 + sSpan;
        var tA0 = tArc.start + tgtCursor[j];
        var tA1 = tA0 + tSpan;
        srcCursor[i] += sSpan;
        tgtCursor[j] += tSpan;
        ribbons.push({ sA0: sA0, sA1: sA1, tA0: tA0, tA1: tA1, source: i, target: j, value: flow });
      }
    }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Chord') + '" class="okc-svg okc-chord">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Ribbons first (drawn under arcs).
    ribbons.forEach(function (r) {
      var s0 = point(rInner, r.sA0), s1 = point(rInner, r.sA1);
      var t0 = point(rInner, r.tA0), t1 = point(rInner, r.tA1);
      // Use the centre as the Bezier control to bend ribbons through
      // the middle of the chart.
      var d =
        'M ' + s0[0].toFixed(1) + ' ' + s0[1].toFixed(1) +
        ' A ' + rInner + ' ' + rInner + ' 0 0 1 ' + s1[0].toFixed(1) + ' ' + s1[1].toFixed(1) +
        ' Q ' + cx + ' ' + cy + ' ' + t0[0].toFixed(1) + ' ' + t0[1].toFixed(1) +
        ' A ' + rInner + ' ' + rInner + ' 0 0 1 ' + t1[0].toFixed(1) + ' ' + t1[1].toFixed(1) +
        ' Q ' + cx + ' ' + cy + ' ' + s0[0].toFixed(1) + ' ' + s0[1].toFixed(1) +
        ' Z';
      var sg = groups[r.source];
      var tg = groups[r.target];
      var color = palette[sg.color] || palette.accent;
      var payload = JSON.stringify({
        label: (sg.label || sg.id) + ' → ' + (tg.label || tg.id),
        kv: [{ k: 'flow', v: fmtReading(r.value) }]
      });
      parts.push('<path d="' + d + '" fill="' + color + '" fill-opacity="0.28" class="okc-chord-ribbon" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((sg.label || sg.id) + ' → ' + (tg.label || tg.id) + ': ' + fmtReading(r.value)) + '</title></path>');
    });
    // Outer arcs (group perimeter).
    arcs.forEach(function (a) {
      var p0 = point(rOuter, a.start), p1 = point(rOuter, a.end);
      var ip0 = point(rInner, a.start), ip1 = point(rInner, a.end);
      var largeArc = (a.end - a.start) > Math.PI ? 1 : 0;
      var d =
        'M ' + p0[0].toFixed(1) + ' ' + p0[1].toFixed(1) +
        ' A ' + rOuter + ' ' + rOuter + ' 0 ' + largeArc + ' 1 ' + p1[0].toFixed(1) + ' ' + p1[1].toFixed(1) +
        ' L ' + ip1[0].toFixed(1) + ' ' + ip1[1].toFixed(1) +
        ' A ' + rInner + ' ' + rInner + ' 0 ' + largeArc + ' 0 ' + ip0[0].toFixed(1) + ' ' + ip0[1].toFixed(1) +
        ' Z';
      var color = palette[a.group.color] || palette.accent;
      parts.push('<path d="' + d + '" fill="' + color + '" class="okc-chord-arc"><title>' + escapeXml((a.group.label || a.group.id) + ': ' + fmtReading(totals[a.idx])) + '</title></path>');
      // Label outside the arc.
      var mid = (a.start + a.end) / 2;
      var lp = point(rOuter + 14, mid);
      var anchor = Math.cos(mid) < -0.2 ? 'end' : (Math.cos(mid) > 0.2 ? 'start' : 'middle');
      parts.push('<text x="' + lp[0].toFixed(1) + '" y="' + lp[1].toFixed(1) + '" text-anchor="' + anchor + '" dominant-baseline="middle" class="okc-chord-label">' + escapeXml(a.group.label || a.group.id) + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Tier 3 — geo ----------------
     Tile cartogram. Each region gets a uniformly-sized cell in a
     grid that approximates world geography. Cell fill scales with
     value via a sequential colour ramp. Designed for "country / market
     comparison" charts without dragging in real map tile data — keeps
     the kit's no-build ethos intact.
     The tile grid is fixed and ships ~60 regions (US, EU, BR, IN, CN,
     ...) at hardcoded (col, row) positions. Authors pass {id, value}
     for the regions they care about; cells for absent regions render
     as faint outlines. */
  _renderGeo() {
    // `tile-map` is the name new pages are told to use and `geo` is the
    // alias kept for existing ones — but the renderer keys the payload
    // by the type the author wrote, so a page using the preferred name
    // handed this method an extras bag it never looked in and drew
    // nothing at all. Found by a sweep that rendered every type in the
    // example set: geo drew, tile-map drew an empty element.
    var x = (this._extras && (this._extras.geo || this._extras['tile-map'])) || {};
    var regions = (x.regions || []).slice();
    if (!regions.length) return;
    var values = regions.map(function (r) { return +r.value; }).filter(function (v) { return !isNaN(v); });
    if (!values.length) return;
    var vMin = Math.min.apply(null, values);
    var vMax = Math.max.apply(null, values);
    if (vMin === vMax) { vMin -= 1; vMax += 1; }
    /* The tile grid, written as the picture it is: one line per row,
       one token per column, `.` for an empty cell. Two regions cannot
       share a cell, because a cell holds one token.

       What this replaces was a hand-written `{code: [col, row]}` map,
       and it had 23 collisions in it — AR over CL, NO over SE over DK,
       CZ over SK over HU over RO, and so on. Each pair drew two
       country tiles at the same coordinates with the later one painted
       over the earlier, so the data was in the chart, the tooltip
       worked, and the reader had no way to know the hidden country was
       there. A map that silently drops a quarter of what it is given is
       worse than one that refuses to draw.

       Geography is approximate on purpose — readable beats exact, which
       is the whole idea of a tile map. What is NOT approximate is that
       every region gets its own cell, and a collision is now a typo
       visible in the source. Held by
       browser/test_tile_map_cells.py. */
    var TILE_ROWS = [
      //       0    1    2    3    4    5    6    7    8    9    10   11
      /* 0 */ 'OTH  .    .    IS   .    NO   SE   FI   .    RU   .    .',
      /* 1 */ '.    CA   .    IE   GB   DK   .    PL   UA   .    .    .',
      /* 2 */ '.    US   .    PT   BE   NL   DE   CZ   SK   .    .    KR',
      /* 3 */ '.    MX   .    ES   FR   CH   AT   HU   RO   TR   CN   JP',
      /* 4 */ '.    .    CO   MA   IT   GR   IL   SA   IR   PK   BD   TW',
      /* 5 */ '.    PE   BR   NG   ET   EG   AE   IN   TH   VN   PH   .',
      /* 6 */ '.    CL   AR   ZA   KE   .    .    MY   SG   ID   .    .',
      /* 7 */ '.    .    .    .    .    .    .    .    .    AU   NZ   .'
    ];
    var TILES = {};
    var maxCol = 0, maxRow = TILE_ROWS.length - 1;
    TILE_ROWS.forEach(function (line, row) {
      line.trim().split(/\s+/).forEach(function (code, col) {
        if (code === '.') return;
        TILES[code] = [col, row];
        if (col > maxCol) maxCol = col;
      });
    });
    var palette = __okuChartPalette;
    var cellW = 54, cellH = 36, cellGap = 4;
    var W = (maxCol + 1) * (cellW + cellGap) + 40;
    var H = (maxRow + 1) * (cellH + cellGap) + 80;
    var titleTop = this._title ? 28 : 12;
    var legendY = H - 36;
    var byId = {};
    regions.forEach(function (r) { byId[r.id] = r; });
    function fillFor(value) {
      // Linear interpolation in the accent ramp via fill-opacity 0.2 → 1.
      var t = Math.max(0, Math.min(1, (value - vMin) / (vMax - vMin)));
      return { color: palette.accent, opacity: 0.2 + t * 0.8 };
    }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Geo cartogram') + '" class="okc-svg okc-geo">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Render every tile in the grid — present regions get colour;
    // absent get a faint placeholder outline so the geography reads.
    Object.keys(TILES).forEach(function (id) {
      var pos = TILES[id];
      var col = pos[0], row = pos[1];
      var px = 20 + col * (cellW + cellGap);
      var py = titleTop + 12 + row * (cellH + cellGap);
      var r = byId[id];
      var attrs;
      if (r) {
        var f = fillFor(+r.value);
        var payload = JSON.stringify({
          label: r.label || id,
          kv: [{ k: 'value', v: fmtReading(+r.value) }, { k: 'region', v: id }]
        });
        attrs = ' fill="' + f.color + '" fill-opacity="' + f.opacity.toFixed(2) + '" data-hover-payload="' + escapeXml(payload) + '"';
        parts.push('<g class="okc-geo-cell okc-geo-cell-on" tabindex="0">');
        parts.push('<rect x="' + px + '" y="' + py + '" width="' + cellW + '" height="' + cellH + '" rx="3"' + attrs + '/>');
        parts.push('<text x="' + (px + cellW / 2) + '" y="' + (py + cellH / 2 - 2) + '" text-anchor="middle" class="okc-geo-code">' + escapeXml(id) + '</text>');
        parts.push('<text x="' + (px + cellW / 2) + '" y="' + (py + cellH / 2 + 12) + '" text-anchor="middle" class="okc-geo-value">' + escapeXml(fmtNum(+r.value)) + '</text>');
        parts.push('<title>' + escapeXml((r.label || id) + ': ' + fmtReading(+r.value)) + '</title>');
        parts.push('</g>');
      } else {
        parts.push('<rect x="' + px + '" y="' + py + '" width="' + cellW + '" height="' + cellH + '" rx="3" class="okc-geo-cell-off"/>');
        parts.push('<text x="' + (px + cellW / 2) + '" y="' + (py + cellH / 2 + 4) + '" text-anchor="middle" class="okc-geo-code-off">' + escapeXml(id) + '</text>');
      }
    });
    // Legend — value scale band at the bottom.
    var lgW = 240, lgX = (W - lgW) / 2, lgH = 12;
    var stops = 12;
    for (var s = 0; s < stops; s++) {
      var t = s / (stops - 1);
      parts.push('<rect x="' + (lgX + s * (lgW / stops)).toFixed(1) + '" y="' + legendY + '" width="' + (lgW / stops + 0.5).toFixed(2) + '" height="' + lgH + '" fill="' + palette.accent + '" fill-opacity="' + (0.2 + t * 0.8).toFixed(2) + '"/>');
    }
    parts.push('<text x="' + lgX + '" y="' + (legendY + lgH + 14) + '" class="okc-geo-legend-tick">' + escapeXml(fmtTicks([vMin, vMax])[0]) + '</text>');
    parts.push('<text x="' + (lgX + lgW) + '" y="' + (legendY + lgH + 14) + '" text-anchor="end" class="okc-geo-legend-tick">' + escapeXml(fmtTicks([vMin, vMax])[1]) + '</text>');
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Dot plot ----------------
     One row per category; a single dot positioned on a continuous
     x-axis. Compact comparison shape — like a horizontal bar
     stripped to just the endpoint. Useful when bar length itself
     adds visual noise (ratios near each other, ordered lists). */
  _renderDotPlot() {
    var x = (this._extras && this._extras['dot-plot']) || {};
    var rows = (x.rows || []).slice();
    if (!rows.length) return;
    var palette = __okuChartPalette;
    var vMin = x.min !== undefined ? +x.min : Math.min.apply(null, rows.map(function (r) { return +r.value || 0; }));
    var vMax = x.max !== undefined ? +x.max : Math.max.apply(null, rows.map(function (r) { return +r.value || 0; }));
    if (vMin === vMax) { vMin -= 1; vMax += 1; }
    var W = 640, rowH = 28;
    /* The gutter is measured from the labels, never guessed. A fixed
       `left: 140` bets that no row is named more than about twenty
       characters wide — and a row label is exactly the thing an author
       writes at whatever length the data has. "3627520 | 8036211 —
       same film" ran 245px into a 130px gutter and was clipped
       mid-string by the viewBox: no scrollbar, no ellipsis, nothing to
       hover, just a name that starts partway through. Same helper the
       gantt already uses, and `fit` keeps the full string in a
       <title>. */
    var labelFit = okuFitLabelGutter(rows.map(function (r) { return r.label || ''; }), { width: W, fontPx: 11 });
    var pad = { top: this._title ? 36 : 12, bottom: 28, left: labelFit.gutter, right: 24 };
    var H = pad.top + rows.length * rowH + pad.bottom;
    var plotW = W - pad.left - pad.right;
    function xOf(v) { return pad.left + (v - vMin) / (vMax - vMin) * plotW; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Dot plot') + '" class="okc-svg okc-dot-plot">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Faint baseline + ticks at min/max + midpoint.
    var tickVals = [vMin, (vMin + vMax) / 2, vMax], tickText = fmtTicks(tickVals);
    tickVals.forEach(function (v, ti) {
      var xx = xOf(v);
      parts.push('<line x1="' + xx.toFixed(1) + '" y1="' + pad.top + '" x2="' + xx.toFixed(1) + '" y2="' + (H - pad.bottom + 4) + '" class="okc-axis" stroke-dasharray="2 3"/>');
      parts.push('<text x="' + xx.toFixed(1) + '" y="' + (H - pad.bottom + 18) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[ti]) + '</text>');
    });
    rows.forEach(function (r, i) {
      var y = pad.top + i * rowH + rowH / 2;
      var color = palette[r.color] || palette.accent;
      parts.push('<text x="' + (pad.left - 10) + '" y="' + (y + 4) + '" text-anchor="end" class="okc-dot-plot-label">' + escapeXml(labelFit.fit(r.label || '')) + '<title>' + escapeXml(r.label || '') + '</title></text>');
      // Connector from axis-left to dot (light) so the row reads as a single beat.
      parts.push('<line x1="' + pad.left + '" y1="' + y + '" x2="' + xOf(+r.value || 0).toFixed(1) + '" y2="' + y + '" class="okc-dot-plot-track"/>');
      var payload = JSON.stringify({ label: r.label || '', kv: [{ k: 'value', v: fmtReading(+r.value || 0) }] });
      parts.push('<circle cx="' + xOf(+r.value || 0).toFixed(1) + '" cy="' + y + '" r="6" fill="' + color + '" class="okc-dot-plot-dot" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((r.label || '') + ' · ' + fmtReading(+r.value || 0)) + '</title></circle>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor({ top: pad.top, bottom: H - pad.bottom, left: pad.left, right: W - pad.right });
  }

  /* ---------------- Density plot ----------------
     Smoothed histogram via Gaussian KDE. Bandwidth defaults to
     Silverman's rule of thumb (1.06·σ·n^-1/5) — author can override
     with bandwidth. The curve is sampled at sample_count x-positions
     (default 100) across the data range. */
  _renderDensity() {
    var x = (this._extras && this._extras.density) || {};
    var values = (x.values || []).map(Number).filter(function (v) { return !isNaN(v); });
    if (values.length < 2) return;
    values.sort(function (a, b) { return a - b; });
    var vMin = x.min !== undefined ? +x.min : values[0];
    var vMax = x.max !== undefined ? +x.max : values[values.length - 1];
    if (vMin === vMax) { vMin -= 1; vMax += 1; }
    // Bandwidth — Silverman's rule on the input range.
    var mean = values.reduce(function (s, v) { return s + v; }, 0) / values.length;
    var variance = values.reduce(function (s, v) { return s + (v - mean) * (v - mean); }, 0) / values.length;
    var stdev = Math.sqrt(variance) || 1;
    var bw = +x.bandwidth || 1.06 * stdev * Math.pow(values.length, -1 / 5);
    // Two samples at least: one is a division by zero in `step`, and none
    // leaves the area path nothing to close on.
    var sampleCount = Math.max(2, Math.round(+x.sample_count) || 100);
    var palette = __okuChartPalette;
    var color = palette[x.color] || palette.accent;
    var W = 640, H = this._title ? 320 : 280;
    var pad = { top: this._title ? 36 : 16, bottom: 32, left: 36, right: 24 };
    var plotW = W - pad.left - pad.right, plotH = H - pad.top - pad.bottom;
    // Compute density samples.
    var step = (vMax - vMin) / (sampleCount - 1);
    var samples = [];
    var maxDensity = 0;
    for (var i = 0; i < sampleCount; i++) {
      var xi = vMin + i * step;
      var sum = 0;
      for (var k = 0; k < values.length; k++) {
        var u = (xi - values[k]) / bw;
        sum += Math.exp(-0.5 * u * u);
      }
      var d = sum / (values.length * bw * Math.sqrt(2 * Math.PI));
      samples.push({ x: xi, d: d });
      if (d > maxDensity) maxDensity = d;
    }
    if (maxDensity === 0) maxDensity = 1;
    function xOf(v) { return pad.left + (v - vMin) / (vMax - vMin) * plotW; }
    function yOf(d) { return pad.top + plotH - (d / maxDensity) * plotH; }
    var pathD = samples.map(function (s, idx) {
      return (idx === 0 ? 'M ' : 'L ') + xOf(s.x).toFixed(1) + ' ' + yOf(s.d).toFixed(1);
    }).join(' ');
    var areaD = pathD + ' L ' + xOf(samples[samples.length - 1].x).toFixed(1) + ' ' + (pad.top + plotH).toFixed(1) +
                ' L ' + xOf(samples[0].x).toFixed(1) + ' ' + (pad.top + plotH).toFixed(1) + ' Z';
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Density') + '" class="okc-svg okc-density">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // X-axis ticks at vMin / mid / vMax.
    var tickVals = [vMin, (vMin + vMax) / 2, vMax], tickText = fmtTicks(tickVals);
    tickVals.forEach(function (v, ti) {
      var xx = xOf(v);
      parts.push('<text x="' + xx.toFixed(1) + '" y="' + (H - 10) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[ti]) + '</text>');
    });
    parts.push('<line x1="' + pad.left + '" y1="' + (pad.top + plotH) + '" x2="' + (W - pad.right) + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    parts.push('<path d="' + areaD + '" fill="' + color + '" fill-opacity="0.22" stroke="none"/>');
    parts.push('<path d="' + pathD + '" stroke="' + color + '" stroke-width="2" fill="none" class="okc-density-line"/>');
    // Tiny rug at the bottom to show actual data positions.
    var rugY = pad.top + plotH + 3;
    values.forEach(function (v) {
      parts.push('<line x1="' + xOf(v).toFixed(1) + '" y1="' + rugY + '" x2="' + xOf(v).toFixed(1) + '" y2="' + (rugY + 6) + '" stroke="' + color + '" stroke-opacity="0.45"/>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    // A density plot draws one curve and no marks, so there is nothing
    // to hover — the cursor is the only reading it can have, and it had
    // none: a line swept the plot and reported nothing.
    //
    // Both numbers describe what the reader is looking at rather than
    // the KDE's own units. The height is a share of the peak because
    // that IS the drawn height (`yOf` divides by `maxDensity`), and a
    // raw density in units of 1/x formats badly and answers a question
    // nobody asked — `fmtNum` renders 0.0043 as "0.00". The share at or
    // below is the reading a distribution is usually consulted for, and
    // it comes off `values`, which is already sorted ascending.
    this._wireGenericVerticalCursor(
      { top: pad.top, bottom: pad.top + plotH, left: pad.left, right: W - pad.right },
      {
        seriesLookup: function (svgX) {
          var v = vMin + ((svgX - pad.left) / plotW) * (vMax - vMin);
          var nearest = samples[0], best = Math.abs(samples[0].x - v);
          for (var i = 1; i < samples.length; i++) {
            var delta = Math.abs(samples[i].x - v);
            if (delta < best) { best = delta; nearest = samples[i]; }
          }
          // Upper bound by bisection rather than a scan: this runs on
          // every mousemove and `values` is the author's whole dataset.
          var lo = 0, hi = values.length;
          while (lo < hi) {
            var mid = (lo + hi) >> 1;
            if (values[mid] <= v) lo = mid + 1; else hi = mid;
          }
          return {
            label: fmtAt(v, (vMax - vMin) / plotW),
            kv: [
              { k: 'density', v: Math.round((nearest.d / maxDensity) * 100) + '% of peak' },
              { k: 'at or below', v: Math.round((lo / values.length) * 100) + '%' }
            ]
          };
        }
      }
    );
  }

  /* ---------------- Candlestick ----------------
     Financial OHLC. Each entry: { date, open, high, low, close }.
     Up day (close > open) renders in success; down day in danger.
     Bar from open→close + wick from low→high. */
  _renderCandlestick() {
    var x = (this._extras && this._extras.candlestick) || {};
    var entries = (x.entries || []).slice();
    if (!entries.length) return;
    if (this.getAttribute('orientation') === 'horizontal' || x.orientation === 'horizontal') {
      return this._renderCandlestickHorizontal(entries);
    }
    var allValues = [];
    entries.forEach(function (e) {
      allValues.push(+e.low, +e.high);
    });
    var vMin = Math.min.apply(null, allValues);
    var vMax = Math.max.apply(null, allValues);
    if (vMin === vMax) { vMin -= 1; vMax += 1; }
    var ticks = 5;
    var tickText = fmtTicks(evenTicks(vMin, vMax, ticks));
    var pad = { top: this._title ? 36 : 16, bottom: 28, left: okuTickGutter(tickText, 48), right: 12 };
    var W = 640, H = this._title ? 360 : 320;
    var plotW = W - pad.left - pad.right, plotH = H - pad.top - pad.bottom;
    var step = plotW / entries.length;
    var bw = Math.min(step * 0.7, 22);
    function yOf(v) { return pad.top + plotH - (v - vMin) / (vMax - vMin) * plotH; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Candlestick') + '" class="okc-svg okc-candlestick">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Y-axis ticks (5).
    for (var t = 0; t <= ticks; t++) {
      var v = vMin + (t / ticks) * (vMax - vMin);
      var ty = yOf(v);
      parts.push('<line x1="' + pad.left + '" y1="' + ty.toFixed(1) + '" x2="' + (W - pad.right) + '" y2="' + ty.toFixed(1) + '" class="okc-axis" stroke-dasharray="2 3"/>');
      parts.push('<text x="' + (pad.left - 6) + '" y="' + (ty + 4).toFixed(1) + '" text-anchor="end" class="okc-tick">' + escapeXml(tickText[t]) + '</text>');
    }
    entries.forEach(function (e, i) {
      var cx = pad.left + step * (i + 0.5);
      var up = (+e.close) >= (+e.open);
      var color = up ? 'var(--success)' : 'var(--danger)';
      var yOpen = yOf(+e.open), yClose = yOf(+e.close);
      var yHigh = yOf(+e.high), yLow = yOf(+e.low);
      var bodyTop = Math.min(yOpen, yClose);
      var bodyH = Math.max(1, Math.abs(yClose - yOpen));
      var payload = JSON.stringify({
        label: e.date || '',
        kv: [
          { k: 'O', v: fmtReading(+e.open) },
          { k: 'H', v: fmtReading(+e.high) },
          { k: 'L', v: fmtReading(+e.low) },
          { k: 'C', v: fmtReading(+e.close) }
        ]
      });
      // Wick.
      parts.push('<line x1="' + cx.toFixed(1) + '" y1="' + yHigh.toFixed(1) + '" x2="' + cx.toFixed(1) + '" y2="' + yLow.toFixed(1) + '" stroke="' + color + '" stroke-width="1.2" class="okc-candle-wick"/>');
      // Body.
      parts.push('<rect x="' + (cx - bw / 2).toFixed(1) + '" y="' + bodyTop.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + bodyH.toFixed(1) + '" fill="' + color + '" fill-opacity="' + (up ? '0.85' : '0.95') + '" stroke="' + color + '" class="okc-candle-body" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((e.date || '') + ' O ' + e.open + ' H ' + e.high + ' L ' + e.low + ' C ' + e.close) + '</title></rect>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor({ top: pad.top, bottom: pad.top + plotH, left: pad.left, right: W - pad.right });
  }

  /* Horizontal candlestick — time runs down the Y axis, OHLC
     candles extend left-right. Less common than vertical but
     useful when stacking many tickers/periods in a column or
     comparing alongside other time-series displays that read
     top-to-bottom. */
  _renderCandlestickHorizontal(entries) {
    var allValues = [];
    entries.forEach(function (e) { allValues.push(+e.low, +e.high); });
    var vMin = Math.min.apply(null, allValues);
    var vMax = Math.max.apply(null, allValues);
    if (vMin === vMax) { vMin -= 1; vMax += 1; }
    var pad = { top: this._title ? 36 : 16, bottom: 28, left: 90, right: 24 };
    var W = 480, H = Math.max(320, 80 + entries.length * 22);
    var plotW = W - pad.left - pad.right, plotH = H - pad.top - pad.bottom;
    var step = plotH / entries.length;
    var bh = Math.min(step * 0.7, 18);
    function xOf(v) { return pad.left + (v - vMin) / (vMax - vMin) * plotW; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Candlestick') + '" class="okc-svg okc-candlestick">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // X-axis ticks (5) — value scale runs horizontally now.
    var ticks = 5;
    var tickText = fmtTicks(evenTicks(vMin, vMax, ticks));
    for (var t = 0; t <= ticks; t++) {
      var v = vMin + (t / ticks) * (vMax - vMin);
      var tx = xOf(v);
      parts.push('<line x1="' + tx.toFixed(1) + '" y1="' + pad.top + '" x2="' + tx.toFixed(1) + '" y2="' + (pad.top + plotH) + '" class="okc-axis" stroke-dasharray="2 3"/>');
      parts.push('<text x="' + tx.toFixed(1) + '" y="' + (pad.top + plotH + 16) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[t]) + '</text>');
    }
    entries.forEach(function (e, i) {
      var cy = pad.top + step * (i + 0.5);
      var up = (+e.close) >= (+e.open);
      var color = up ? 'var(--success)' : 'var(--danger)';
      var xOpen = xOf(+e.open), xClose = xOf(+e.close);
      var xHigh = xOf(+e.high), xLow = xOf(+e.low);
      var bodyLeft = Math.min(xOpen, xClose);
      var bodyW = Math.max(1, Math.abs(xClose - xOpen));
      var payload = JSON.stringify({
        label: e.date || '',
        kv: [
          { k: 'O', v: fmtReading(+e.open) },
          { k: 'H', v: fmtReading(+e.high) },
          { k: 'L', v: fmtReading(+e.low) },
          { k: 'C', v: fmtReading(+e.close) }
        ]
      });
      // Wick (horizontal).
      parts.push('<line x1="' + xLow.toFixed(1) + '" y1="' + cy.toFixed(1) + '" x2="' + xHigh.toFixed(1) + '" y2="' + cy.toFixed(1) + '" stroke="' + color + '" stroke-width="1.2" class="okc-candle-wick"/>');
      // Body (rectangle spanning open→close on the x-axis).
      parts.push('<rect x="' + bodyLeft.toFixed(1) + '" y="' + (cy - bh / 2).toFixed(1) + '" width="' + bodyW.toFixed(1) + '" height="' + bh.toFixed(1) + '" fill="' + color + '" fill-opacity="' + (up ? '0.85' : '0.95') + '" stroke="' + color + '" class="okc-candle-body" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((e.date || '') + ' O ' + e.open + ' H ' + e.high + ' L ' + e.low + ' C ' + e.close) + '</title></rect>');
      // Row label (date) on the left margin.
      if (e.date) {
        parts.push('<text x="' + (pad.left - 8) + '" y="' + (cy + 4).toFixed(1) + '" text-anchor="end" class="okc-tick">' + escapeXml(String(e.date)) + '</text>');
      }
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Sunburst ----------------
     Radial hierarchy chart. Each tree node renders as an arc at its
     depth ring; arc length is proportional to the node's value sum.
     Input tree: nested { label, value, children }. */
  _renderSunburst() {
    var x = (this._extras && this._extras.sunburst) || {};
    var root = x.tree || x.root || (Array.isArray(x.tree) ? { children: x.tree } : null);
    if (!root) return;
    // Compute per-node value rollup.
    function rollup(node) {
      if (!node.children || !node.children.length) {
        node._value = Math.max(0, +node.value || 0);
        return node._value;
      }
      node._value = 0;
      node.children.forEach(function (c) { node._value += rollup(c); });
      return node._value;
    }
    // Single-root or multi-root: unify to { children: [...] }.
    var rootNode = Array.isArray(root) ? { children: root } : root;
    if (Array.isArray(rootNode.children)) {
      rootNode._value = 0;
      rootNode.children.forEach(function (c) { rootNode._value += rollup(c); });
    } else {
      rollup(rootNode);
    }
    if (!rootNode._value) return;
    function maxDepth(node, d) {
      if (!node.children || !node.children.length) return d;
      var m = d;
      node.children.forEach(function (c) { m = Math.max(m, maxDepth(c, d + 1)); });
      return m;
    }
    var depth = maxDepth(rootNode, 0);
    if (depth < 1) return;
    var palette = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)', 'var(--series-4)', 'var(--series-5)', 'var(--series-6)', 'var(--series-7)', 'var(--series-8)', 'var(--series-9)', 'var(--series-10)'];
    // Reserve room for the title above the wheel so the outermost
    // ring doesn't run under the title text. Without the offset the
    // title (y=20) and the top of the outer arc (cy-rMax) collided
    // for any non-trivial wheel.
    var titleH = this._title ? 28 : 8;
    // Ring-1 colours cascade to every descendant, so a legend over the
    // top-level children explains the whole wheel's colour story —
    // without it the only identification is per-arc tooltips.
    var legendSeries = (Array.isArray(rootNode.children) ? rootNode.children : [])
      .map(function (c) { return { label: c.label || '' }; })
      .filter(function (s) { return !!s.label; });
    // A chip's index is a position in that FILTERED list, so it does not
    // address `children` — an unlabelled top-level node shifts every
    // index after it. This maps one to the other, and is -1 where a
    // child has no chip.
    var legendIdxOf = [];
    var labelled = 0;
    (Array.isArray(rootNode.children) ? rootNode.children : []).forEach(function (c) {
      legendIdxOf.push(c && c.label ? labelled++ : -1);
    });
    var legendH = 0;
    if (legendSeries.length) {
      // The rows the helper paints, asked of the layout that paints them.
      // A copy of its wrap rule measured characters at 5.6 units against
      // the helper's 7.26 and reserved fewer rows than were drawn.
      legendH = this._seriesLegendLayout(legendSeries, 16, 480 - 32).rows * 18 + 6;
    }
    var topPad = titleH + legendH;
    var W = 480, H = 480 + topPad;
    var cx = W / 2, cy = (H + topPad) / 2;
    var rMax = Math.min(W, H - topPad) / 2 - 12;
    var rMin = 36;
    var ringW = (rMax - rMin) / depth;
    var totalValue = rootNode._value;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Sunburst') + '" class="okc-svg okc-sunburst">');
    if (this._title) parts.push('<text x="' + cx + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    if (legendSeries.length) {
      parts.push(this._renderSeriesLegend(legendSeries, palette, { x: 16, y: titleH + 2, width: W - 32 }));
    }
    function arcPath(rIn, rOut, a0, a1) {
      var large = (a1 - a0) > Math.PI ? 1 : 0;
      var p0 = [cx + rOut * Math.cos(a0), cy + rOut * Math.sin(a0)];
      var p1 = [cx + rOut * Math.cos(a1), cy + rOut * Math.sin(a1)];
      var p2 = [cx + rIn  * Math.cos(a1), cy + rIn  * Math.sin(a1)];
      var p3 = [cx + rIn  * Math.cos(a0), cy + rIn  * Math.sin(a0)];
      return 'M ' + p0[0].toFixed(1) + ' ' + p0[1].toFixed(1) +
             ' A ' + rOut + ' ' + rOut + ' 0 ' + large + ' 1 ' + p1[0].toFixed(1) + ' ' + p1[1].toFixed(1) +
             ' L ' + p2[0].toFixed(1) + ' ' + p2[1].toFixed(1) +
             ' A ' + rIn  + ' ' + rIn  + ' 0 ' + large + ' 0 ' + p3[0].toFixed(1) + ' ' + p3[1].toFixed(1) + ' Z';
    }
    // Walk + paint per ring.
    var paletteIdx = 0;
    function walk(node, d, a0, a1, color) {
      if (d > 0) {
        var label = node.label || '';
        var sharePct = totalValue > 0 ? Math.round((node._value / totalValue) * 100) : 0;
        var payload = JSON.stringify({
          label: label,
          kv: [
            { k: 'value', v: fmtReading(node._value) },
            { k: 'share', v: sharePct + '%' },
            { k: 'depth', v: String(d) }
          ],
          footer: 'of ' + fmtReading(totalValue)
        });
        var rIn = rMin + (d - 1) * ringW;
        var rOut = rIn + ringW;
        parts.push('<path d="' + arcPath(rIn, rOut, a0, a1) + '" fill="' + color + '" fill-opacity="' + (0.55 + d * 0.07).toFixed(2) + '" stroke="var(--bg)" stroke-width="1" class="okc-sunburst-arc" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml(label + ' · ' + fmtReading(node._value) + ' (' + sharePct + '%)') + '</title></path>');
      }
      if (!node.children || !node.children.length) return;
      var span = a1 - a0;
      var offset = 0;
      node.children.forEach(function (c, ci) {
        var frac = node._value > 0 ? (c._value / node._value) : 0;
        var ca0 = a0 + offset * span;
        var ca1 = a0 + (offset + frac) * span;
        var childColor = d === 0 ? palette[paletteIdx++ % palette.length] : color;
        // A ring-1 branch and every arc under it are one legend entry —
        // the colour cascades down, so muting the chip has to mute the
        // whole wedge and not just its innermost ring. One group is
        // enough because the walk is depth-first, so a branch's arcs are
        // emitted contiguously.
        var li = d === 0 ? legendIdxOf[ci] : -1;
        if (li >= 0) parts.push('<g class="okc-series" data-series-idx="' + li + '">');
        walk(c, d + 1, ca0, ca1, childColor);
        if (li >= 0) parts.push('</g>');
        offset += frac;
      });
    }
    walk(rootNode, 0, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2, palette[0]);
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Marimekko (variable-width stacked bar) ----------------
     Like stacked-bar except each column's WIDTH is proportional to
     that column's total — so the chart shows both within-column
     proportions and across-column magnitudes in one read. */
  _renderMarimekko() {
    var x = (this._extras && this._extras.marimekko) || {};
    var categories = x.categories || [];
    var series = x.series || [];
    if (!categories.length || !series.length) return;
    var palette = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)', 'var(--series-4)', 'var(--series-5)', 'var(--series-6)', 'var(--series-7)', 'var(--series-8)'];
    // Column totals = sum across series for each category.
    var colTotals = categories.map(function (_, i) {
      return series.reduce(function (s, ser) { return s + Math.max(0, +(ser.values && ser.values[i]) || 0); }, 0);
    });
    var grandTotal = colTotals.reduce(function (s, v) { return s + v; }, 0) || 1;
    var legendY = (this._title ? 30 : 12);
    var W = 640;
    var pad = { bottom: 36, left: 16, right: 16 };
    var plotW = W - pad.left - pad.right;
    // As many rows as the legend paints: a fixed 18 drew every row
    // after the first over the columns. Extra rows grow the chart
    // rather than shrinking the plot.
    var legendH = this._seriesLegendLayout(series, pad.left, plotW).rows * 18;
    var H = (this._title ? 360 : 320) + Math.max(0, legendH - 18);
    pad.top = legendY + legendH + 8;
    var plotH = H - pad.top - pad.bottom;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Marimekko') + '" class="okc-svg okc-marimekko">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    parts.push(this._renderSeriesLegend(series, palette, { x: pad.left, y: legendY, width: plotW, idxAttr: 'series-idx' }));
    var xCursor = pad.left;
    // A cell belongs to a column AND to a series, and the paint order is
    // by column — so the cells of one series are scattered through the
    // DOM. They are collected per series and emitted as one
    // `.okc-series` group each, which is what the shared legend wiring
    // mutes. Without it the chip above takes focus, reads as a button
    // with a pressed state, and does nothing. Ticks are held back and
    // emitted after every group so a column label is never inside one:
    // muting a series must not take its category label with it.
    var bySeries = series.map(function () { return []; });
    var tickParts = [];
    // One fitter for the row; each tick passes its own column width.
    var mkTickFit = okuFitAxisTicks(categories, { slot: plotW / Math.max(1, categories.length), fontPx: 11 });
    categories.forEach(function (cat, ci) {
      var colW = (colTotals[ci] / grandTotal) * plotW;
      if (colW <= 0) return;
      var colTotal = colTotals[ci] || 1;
      var yCursor = pad.top;
      series.forEach(function (ser, si) {
        var v = Math.max(0, +(ser.values && ser.values[ci]) || 0);
        var segH = (v / colTotal) * plotH;
        var color = palette[si % palette.length];
        var payload = JSON.stringify({
          label: (ser.label || '') + ' · ' + cat,
          kv: [
            { k: 'value', v: fmtReading(v) },
            { k: '% of col', v: Math.round((v / colTotal) * 100) + '%' }
          ]
        });
        bySeries[si].push('<rect x="' + xCursor.toFixed(1) + '" y="' + yCursor.toFixed(1) + '" width="' + colW.toFixed(1) + '" height="' + segH.toFixed(1) + '" fill="' + color + '" stroke="var(--bg)" stroke-width="1" class="okc-marimekko-cell" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((ser.label || '') + ' · ' + cat + ' · ' + fmtReading(v)) + '</title></rect>');
        yCursor += segH;
      });
      // Category label at the bottom of the column.
      var mkTickX = xCursor + colW / 2;
      // A marimekko sizes each column by its own weight, so the tick's
      // room is that column, not an equal share of the axis.
      tickParts.push(mkTickFit.text(mkTickX.toFixed(1), pad.top + plotH + 16, cat,
                                    'okc-tick', okuTickAnchor(mkTickX, 0, W), colW));
      xCursor += colW;
    });
    bySeries.forEach(function (cells, si) {
      if (!cells.length) return;
      parts.push('<g class="okc-series" data-series-idx="' + si + '">' + cells.join('') + '</g>');
    });
    parts.push(tickParts.join(''));
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Stream graph (centered stacked area) ----------------
     Same data shape as stacked-bar (categories + series.values) but
     each layer is centered on the x-axis instead of stacked from the
     bottom. Useful for showing composition trends where the total
     varies. */
  _renderStream() {
    var x = (this._extras && this._extras.stream) || {};
    var categories = x.categories || [];
    var series = x.series || [];
    if (categories.length < 2 || !series.length) return;
    var palette = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)', 'var(--series-4)', 'var(--series-5)', 'var(--series-6)', 'var(--series-7)', 'var(--series-8)'];
    // Per-category total — used to centre each column's stack.
    var totals = categories.map(function (_, i) {
      return series.reduce(function (s, ser) { return s + Math.max(0, +(ser.values && ser.values[i]) || 0); }, 0);
    });
    var maxTotal = Math.max.apply(null, totals.concat([1]));
    var legendY = (this._title ? 30 : 12);
    var W = 640;
    var pad = { bottom: 30, left: 36, right: 12 };
    var plotW = W - pad.left - pad.right;
    // As many rows as the legend paints; see the marimekko above.
    var legendH = this._seriesLegendLayout(series, pad.left, plotW).rows * 18;
    var H = (this._title ? 320 : 280) + Math.max(0, legendH - 18);
    pad.top = legendY + legendH + 8;
    var plotH = H - pad.top - pad.bottom;
    function xOf(i) { return pad.left + (i / (categories.length - 1)) * plotW; }
    function scaleY(v) { return (v / maxTotal) * plotH; }
    // Per-series, compute the top and bottom edges across categories.
    var bands = series.map(function () { return { top: [], bottom: [] }; });
    for (var i = 0; i < categories.length; i++) {
      var total = totals[i];
      var halfTotal = scaleY(total) / 2;
      var midY = pad.top + plotH / 2;
      var cursor = midY - halfTotal;
      for (var s = 0; s < series.length; s++) {
        var v = Math.max(0, +(series[s].values && series[s].values[i]) || 0);
        var h = scaleY(v);
        bands[s].top.push({ x: xOf(i), y: cursor });
        bands[s].bottom.push({ x: xOf(i), y: cursor + h });
        cursor += h;
      }
    }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Stream graph') + '" class="okc-svg okc-stream">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    parts.push(this._renderSeriesLegend(series, palette, { x: pad.left, y: legendY, width: plotW, idxAttr: 'series-idx' }));
    bands.forEach(function (b, si) {
      var color = palette[si % palette.length];
      var d = b.top.map(function (p, j) {
        return (j === 0 ? 'M ' : 'L ') + p.x.toFixed(1) + ' ' + p.y.toFixed(1);
      }).join(' ');
      for (var j = b.bottom.length - 1; j >= 0; j--) {
        d += ' L ' + b.bottom[j].x.toFixed(1) + ' ' + b.bottom[j].y.toFixed(1);
      }
      d += ' Z';
      var payload = JSON.stringify({ label: series[si].label || '', kv: [{ k: 'series', v: series[si].label || '' }] });
      // Wrapped, so the legend chip above has something to mute. The
      // shared wiring toggles `.okc-series[data-series-idx]`; a band
      // that is not inside one leaves a chip that takes focus, reads
      // as a pressed-state button and does nothing.
      parts.push('<g class="okc-series" data-series-idx="' + si + '">');
      parts.push('<path d="' + d + '" fill="' + color + '" fill-opacity="0.78" stroke="var(--bg)" stroke-width="0.6" class="okc-stream-band" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml(series[si].label || '') + '</title></path>');
      parts.push('</g>');
    });
    // Category ticks at bottom, fitted to the slot each one has.
    var tickFit = okuFitAxisTicks(categories, { slot: plotW / Math.max(1, categories.length), fontPx: 11 });
    categories.forEach(function (c, i) {
      if (!tickFit.shows(i)) return;
      parts.push(tickFit.text(xOf(i).toFixed(1), H - 10, c, 'okc-tick', okuTickAnchor(xOf(i), 0, W)));
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor(
      { top: pad.top, bottom: pad.top + plotH, left: pad.left, right: W - pad.right },
      {
        seriesLookup: function (svgX) {
          // Find the nearest category index by inverting xOf.
          var nearestIdx = 0;
          var bestDelta = Math.abs(xOf(0) - svgX);
          for (var i = 1; i < categories.length; i++) {
            var d = Math.abs(xOf(i) - svgX);
            if (d < bestDelta) { bestDelta = d; nearestIdx = i; }
          }
          var rows = series.map(function (s) {
            var v = +(s.values && s.values[nearestIdx]) || 0;
            return { k: s.label || '', v: fmtReading(v) };
          });
          return { label: categories[nearestIdx], kv: rows };
        }
      }
    );
  }

  /* ---------------- Violin ----------------
     Kernel-density box-plot alternative. One violin per distribution.
     Shape: mirrored density curve, with median + IQR marked. */
  _renderViolin() {
    var x = (this._extras && this._extras.violin) || {};
    var distributions = (x.distributions || []).slice();
    if (!distributions.length) return;
    if (this.getAttribute('orientation') === 'vertical' || x.orientation === 'vertical') {
      return this._renderViolinVertical(distributions);
    }
    // Compute global range across all values.
    var allValues = [];
    distributions.forEach(function (d) {
      (d.values || []).forEach(function (v) { if (!isNaN(+v)) allValues.push(+v); });
    });
    if (allValues.length < 2) return;
    var vMin = Math.min.apply(null, allValues);
    var vMax = Math.max.apply(null, allValues);
    if (vMin === vMax) { vMin -= 1; vMax += 1; }
    var W = 640, H = 80 + distributions.length * 80;
    var labelFit = okuFitLabelGutter(distributions.map(function (d) { return d.label || ''; }), { width: W, fontPx: 11 });
    var pad = { top: this._title ? 36 : 16, bottom: 28, left: labelFit.gutter, right: 20 };
    var plotW = W - pad.left - pad.right;
    var rowH = (H - pad.top - pad.bottom) / distributions.length;
    var palette = __okuChartPalette;
    function xOf(v) { return pad.left + (v - vMin) / (vMax - vMin) * plotW; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Violin') + '" class="okc-svg okc-violin">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    distributions.forEach(function (dist, di) {
      var values = (dist.values || []).map(Number).filter(function (v) { return !isNaN(v); });
      if (values.length < 2) return;
      values.sort(function (a, b) { return a - b; });
      var color = palette[dist.color] || palette.accent;
      var rowMid = pad.top + di * rowH + rowH / 2;
      // KDE setup — Silverman bandwidth per distribution.
      var mean = values.reduce(function (s, v) { return s + v; }, 0) / values.length;
      var variance = values.reduce(function (s, v) { return s + (v - mean) * (v - mean); }, 0) / values.length;
      var stdev = Math.sqrt(variance) || 1;
      var bw = 1.06 * stdev * Math.pow(values.length, -1 / 5);
      var sampleCount = 80;
      var samples = [];
      var maxD = 0;
      var step = (vMax - vMin) / (sampleCount - 1);
      for (var i = 0; i < sampleCount; i++) {
        var xi = vMin + i * step;
        var sum = 0;
        for (var k = 0; k < values.length; k++) {
          var u = (xi - values[k]) / bw;
          sum += Math.exp(-0.5 * u * u);
        }
        var d = sum / (values.length * bw * Math.sqrt(2 * Math.PI));
        samples.push({ x: xi, d: d });
        if (d > maxD) maxD = d;
      }
      if (maxD === 0) return;
      var halfH = rowH * 0.4;
      // Build mirrored violin polygon.
      var topPath = samples.map(function (s, idx) {
        var y = rowMid - (s.d / maxD) * halfH;
        return (idx === 0 ? 'M ' : 'L ') + xOf(s.x).toFixed(1) + ' ' + y.toFixed(1);
      }).join(' ');
      var bottomPath = '';
      for (var j = samples.length - 1; j >= 0; j--) {
        var y = rowMid + (samples[j].d / maxD) * halfH;
        bottomPath += ' L ' + xOf(samples[j].x).toFixed(1) + ' ' + y.toFixed(1);
      }
      // Quartiles first: the body below carries them as its reading,
      // so they have to exist before the path string is built.
      function quantile(p) {
        var pos = (values.length - 1) * p;
        var i = Math.floor(pos);
        var frac = pos - i;
        return values[i] + frac * ((values[i + 1] || values[i]) - values[i]);
      }
      var q1 = quantile(0.25), median = quantile(0.5), q3 = quantile(0.75);
      // What the shape encodes and never names. The vertical cursor over
      // these rows is an alignment aid with no reading of its own, so
      // until this the chart answered the pointer with a line and no
      // numbers. `tabindex` because the same payload is the keyboard's
      // only way in — `rich()` binds focus and blur beside the pointer.
      var vRead = okuDistributionPayload(dist.label || '', values, q1, median, q3);
      parts.push('<path d="' + topPath + bottomPath + ' Z" fill="' + color + '" fill-opacity="0.32" stroke="' + color + '" stroke-width="1.2" class="okc-violin-body" tabindex="0" data-hover-payload="' + escapeXml(vRead.json) + '"><title>' + escapeXml(vRead.title) + '</title></path>');
      // IQR box.
      var vIqr = markSpan(xOf(q1), xOf(q3), 0);
      parts.push('<rect x="' + vIqr.start.toFixed(1) + '" y="' + (rowMid - 5).toFixed(1) + '" width="' + vIqr.size.toFixed(1) + '" height="10" fill="' + color + '" fill-opacity="0.7" stroke="none"/>');
      // Median line.
      parts.push('<line x1="' + xOf(median).toFixed(1) + '" y1="' + (rowMid - 10).toFixed(1) + '" x2="' + xOf(median).toFixed(1) + '" y2="' + (rowMid + 10).toFixed(1) + '" stroke="var(--bg)" stroke-width="2"/>');
      // Label on the left.
      parts.push('<text x="' + (pad.left - 12) + '" y="' + (rowMid + 4).toFixed(1) + '" text-anchor="end" class="okc-violin-label">' + escapeXml(labelFit.fit(dist.label || '')) + '<title>' + escapeXml(dist.label || '') + '</title></text>');
    });
    // Bottom axis ticks at vMin / mid / vMax.
    var tickVals = [vMin, (vMin + vMax) / 2, vMax], tickText = fmtTicks(tickVals);
    tickVals.forEach(function (v, ti) {
      parts.push('<text x="' + xOf(v).toFixed(1) + '" y="' + (H - 10) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[ti]) + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor({ top: pad.top, bottom: H - pad.bottom, left: pad.left, right: W - pad.right });
  }

  /* Vertical violin — value runs up the Y axis, each distribution
     gets its own column. The textbook violin shape in statistical
     contexts. */
  _renderViolinVertical(distributions) {
    var allValues = [];
    distributions.forEach(function (d) {
      (d.values || []).forEach(function (v) { if (!isNaN(+v)) allValues.push(+v); });
    });
    if (allValues.length < 2) return;
    var vMin = Math.min.apply(null, allValues);
    var vMax = Math.max.apply(null, allValues);
    if (vMin === vMax) { vMin -= 1; vMax += 1; }
    var W = Math.max(360, 80 + distributions.length * 96);
    var H = 360;
    var tickText = fmtTicks(evenTicks(vMin, vMax, 4));
    var pad = { top: this._title ? 36 : 16, bottom: 40, left: okuTickGutter(tickText, 56), right: 20 };
    var plotH = H - pad.top - pad.bottom;
    var colW = (W - pad.left - pad.right) / distributions.length;
    var palette = __okuChartPalette;
    function yOf(v) { return pad.top + plotH - (v - vMin) / (vMax - vMin) * plotH; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Violin') + '" class="okc-svg okc-violin">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Y axis ticks (5).
    for (var t = 0; t <= 4; t++) {
      var v = vMin + (t / 4) * (vMax - vMin);
      var y = yOf(v);
      parts.push('<line x1="' + (pad.left - 4) + '" y1="' + y + '" x2="' + pad.left + '" y2="' + y + '" class="okc-axis"/>');
      parts.push('<text x="' + (pad.left - 6) + '" y="' + (y + 4) + '" text-anchor="end" class="okc-tick">' + escapeXml(tickText[t]) + '</text>');
    }
    parts.push('<line x1="' + pad.left + '" y1="' + pad.top + '" x2="' + pad.left + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    distributions.forEach(function (dist, di) {
      var values = (dist.values || []).map(Number).filter(function (v) { return !isNaN(v); });
      if (values.length < 2) return;
      values.sort(function (a, b) { return a - b; });
      var color = palette[dist.color] || palette.accent;
      var colMid = pad.left + colW * (di + 0.5);
      // KDE on the value axis.
      var mean = values.reduce(function (s, v) { return s + v; }, 0) / values.length;
      var variance = values.reduce(function (s, v) { return s + (v - mean) * (v - mean); }, 0) / values.length;
      var stdev = Math.sqrt(variance) || 1;
      var bw = 1.06 * stdev * Math.pow(values.length, -1 / 5);
      var sampleCount = 80;
      var samples = [];
      var maxD = 0;
      var step = (vMax - vMin) / (sampleCount - 1);
      for (var i = 0; i < sampleCount; i++) {
        var vi = vMin + i * step;
        var sum = 0;
        for (var k = 0; k < values.length; k++) {
          var u = (vi - values[k]) / bw;
          sum += Math.exp(-0.5 * u * u);
        }
        var d = sum / (values.length * bw * Math.sqrt(2 * Math.PI));
        samples.push({ v: vi, d: d });
        if (d > maxD) maxD = d;
      }
      if (maxD === 0) return;
      var halfW = Math.min(colW * 0.4, 32);
      // Build mirrored violin polygon — left side then right.
      var leftPath = samples.map(function (s, idx) {
        var xx = colMid - (s.d / maxD) * halfW;
        return (idx === 0 ? 'M ' : 'L ') + xx.toFixed(1) + ' ' + yOf(s.v).toFixed(1);
      }).join(' ');
      var rightPath = '';
      for (var j = samples.length - 1; j >= 0; j--) {
        var xx = colMid + (samples[j].d / maxD) * halfW;
        rightPath += ' L ' + xx.toFixed(1) + ' ' + yOf(samples[j].v).toFixed(1);
      }
      // Quartiles first — the body carries them as its reading.
      function quantile(p) {
        var pos = (values.length - 1) * p;
        var i = Math.floor(pos);
        var frac = pos - i;
        return values[i] + frac * ((values[i + 1] || values[i]) - values[i]);
      }
      var q1 = quantile(0.25), median = quantile(0.5), q3 = quantile(0.75);
      // This orientation had no cursor either — see the note at the end
      // of this method — so before this it answered the pointer with
      // nothing whatsoever.
      var vRead = okuDistributionPayload(dist.label || '', values, q1, median, q3);
      parts.push('<path d="' + leftPath + rightPath + ' Z" fill="' + color + '" fill-opacity="0.32" stroke="' + color + '" stroke-width="1.2" class="okc-violin-body" tabindex="0" data-hover-payload="' + escapeXml(vRead.json) + '"><title>' + escapeXml(vRead.title) + '</title></path>');
      // IQR box (vertical).
      var vIqr = markSpan(yOf(q3), yOf(q1), 0);
      parts.push('<rect x="' + (colMid - 5).toFixed(1) + '" y="' + vIqr.start.toFixed(1) + '" width="10" height="' + vIqr.size.toFixed(1) + '" fill="' + color + '" fill-opacity="0.7" stroke="none"/>');
      // Median line.
      parts.push('<line x1="' + (colMid - 10) + '" y1="' + yOf(median).toFixed(1) + '" x2="' + (colMid + 10) + '" y2="' + yOf(median).toFixed(1) + '" stroke="var(--bg)" stroke-width="2"/>');
      // Category label at bottom.
      parts.push('<text x="' + colMid + '" y="' + (H - pad.bottom + 18) + '" text-anchor="middle" class="okc-violin-label">' + escapeXml(dist.label || '') + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    // A HORIZONTAL cursor would be the right sweep here — value runs up
    // the y axis in this orientation — and there is no generic helper
    // for that direction. It is an alignment aid rather than the
    // chart's reading, which the bodies above now carry, so its absence
    // no longer leaves the chart silent.
  }

  /* ---------------- Beeswarm ----------------
     One-axis distribution rendered as jittered dots, one per data
     point. Vertical position is force-balanced to avoid overlap so
     the dot density at any x-position visually encodes count. */
  _renderBeeswarm() {
    var x = (this._extras && this._extras.beeswarm) || {};
    var values = (x.values || []).map(Number).filter(function (v) { return !isNaN(v); });
    if (values.length < 1) return;
    var vMin = Math.min.apply(null, values);
    var vMax = Math.max.apply(null, values);
    if (vMin === vMax) { vMin -= 1; vMax += 1; }
    var W = 640, H = this._title ? 240 : 200;
    var pad = { top: this._title ? 36 : 16, bottom: 32, left: 24, right: 24 };
    var plotW = W - pad.left - pad.right, plotH = H - pad.top - pad.bottom;
    var dotR = +x.dot_radius || 5;
    var palette = __okuChartPalette;
    var color = palette[x.color] || palette.accent;
    function xOf(v) { return pad.left + (v - vMin) / (vMax - vMin) * plotW; }
    // Place dots greedily: for each value, compute its x. Then assign
    // y by checking existing placed dots in x-neighbourhood and
    // bumping above/below to avoid overlap. Output y centred around
    // the row mid.
    var placed = [];
    var mid = pad.top + plotH / 2;
    var sorted = values.slice().sort(function (a, b) { return a - b; });
    sorted.forEach(function (v) {
      var cx = xOf(v);
      var y = mid;
      var direction = 1; // try alternating up/down
      var step = 0;
      var safeIters = 200;
      while (safeIters-- > 0) {
        var clash = false;
        for (var i = 0; i < placed.length; i++) {
          var dx = placed[i].x - cx;
          var dy = placed[i].y - y;
          if (dx * dx + dy * dy < (dotR * 2.1) * (dotR * 2.1)) { clash = true; break; }
        }
        if (!clash) break;
        step++;
        y = mid + direction * step * (dotR * 1.4);
        direction *= -1;
        if (Math.abs(y - mid) > plotH / 2 - dotR) {
          y = mid + (Math.random() - 0.5) * (plotH - 2 * dotR);
        }
      }
      placed.push({ x: cx, y: y, v: v });
    });
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Beeswarm') + '" class="okc-svg okc-beeswarm">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    placed.forEach(function (p) {
      var payload = JSON.stringify({ label: '', kv: [{ k: 'value', v: fmtReading(p.v) }] });
      parts.push('<circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + dotR + '" fill="' + color + '" fill-opacity="0.78" class="okc-beeswarm-dot" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml(fmtReading(p.v)) + '</title></circle>');
    });
    // Bottom axis ticks at min / mid / max.
    var tickVals = [vMin, (vMin + vMax) / 2, vMax], tickText = fmtTicks(tickVals);
    tickVals.forEach(function (v, ti) {
      parts.push('<text x="' + xOf(v).toFixed(1) + '" y="' + (H - 10) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[ti]) + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor({ top: pad.top, bottom: pad.top + plotH, left: pad.left, right: W - pad.right });
  }

  /* ---------------- Waterfall chart ----------------
     Incremental changes connecting two totals: start → +A → −B →
     +C → end. Each step is a coloured bar floating at the running
     cumulative; positive bars rise from the prior cumulative,
     negative bars drop. Bookend bars (start / end) stand on the
     baseline. Bridges connect step tops to clarify the running
     line. */
  _renderWaterfall() {
    var x = (this._extras && this._extras.waterfall) || {};
    var steps = x.steps || [];
    if (!steps.length) return;
    // Pre-compute cumulative + per-step body extent.
    // step.kind: 'start' | 'plus' | 'minus' | 'end'
    var running = 0;
    var entries = steps.map(function (s) {
      var v = +s.value || 0;
      var top, bottom, kind = s.kind || (v >= 0 ? 'plus' : 'minus');
      if (kind === 'start' || kind === 'total') {
        top = v; bottom = 0; running = v;
      } else if (kind === 'end') {
        top = running; bottom = 0;
      } else if (kind === 'minus' || v < 0) {
        bottom = running;
        top = running + v;
        running += v;
      } else {
        bottom = running;
        top = running + v;
        running += v;
      }
      return { label: s.label || '', kind: kind, value: v, top: top, bottom: bottom, running: running };
    });
    var allValues = entries.flatMap(function (e) { return [e.top, e.bottom, 0]; });
    var vMin = Math.min.apply(null, allValues);
    var vMax = Math.max.apply(null, allValues);
    if (vMin === vMax) { vMin -= 1; vMax += 1; }
    var tickText = fmtTicks(evenTicks(vMin, vMax, 4));
    var pad = { top: this._title ? 36 : 16, bottom: 36, left: okuTickGutter(tickText, 56), right: 16 };
    var W = 640, H = this._title ? 360 : 320;
    var plotW = W - pad.left - pad.right, plotH = H - pad.top - pad.bottom;
    var step = plotW / entries.length;
    var bw = Math.min(step * 0.65, 48);
    var tickFit = okuFitAxisTicks(entries.map(function (e) { return e.label; }),
                                  { slot: plotW / Math.max(1, entries.length), fontPx: 11 });
    function yOf(v) { return pad.top + plotH - (v - vMin) / (vMax - vMin) * plotH; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Waterfall') + '" class="okc-svg okc-waterfall">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Y-axis ticks (5).
    for (var t = 0; t <= 4; t++) {
      var v = vMin + (t / 4) * (vMax - vMin);
      var ty = yOf(v);
      parts.push('<line x1="' + pad.left + '" y1="' + ty.toFixed(1) + '" x2="' + (W - pad.right) + '" y2="' + ty.toFixed(1) + '" class="okc-axis" stroke-dasharray="2 3"/>');
      parts.push('<text x="' + (pad.left - 6) + '" y="' + (ty + 4).toFixed(1) + '" text-anchor="end" class="okc-tick">' + escapeXml(tickText[t]) + '</text>');
    }
    // Zero baseline.
    parts.push('<line x1="' + pad.left + '" y1="' + yOf(0).toFixed(1) + '" x2="' + (W - pad.right) + '" y2="' + yOf(0).toFixed(1) + '" class="okc-axis"/>');
    // Bridges first (under the bars).
    entries.forEach(function (e, i) {
      if (i === 0) return;
      var prevRight = pad.left + step * i - (step - bw) / 2;
      var thisLeft  = pad.left + step * i + (step - bw) / 2;
      var prevRun = entries[i - 1].running;
      parts.push('<line x1="' + prevRight.toFixed(1) + '" y1="' + yOf(prevRun).toFixed(1) + '" x2="' + thisLeft.toFixed(1) + '" y2="' + yOf(prevRun).toFixed(1) + '" class="okc-waterfall-bridge" stroke-dasharray="2 3"/>');
    });
    entries.forEach(function (e, i) {
      var cx = pad.left + step * (i + 0.5);
      var color, kindClass;
      if (e.kind === 'start' || e.kind === 'end' || e.kind === 'total') {
        color = 'var(--accent)'; kindClass = 'okc-waterfall-total';
      } else if (e.kind === 'minus' || e.value < 0) {
        color = 'var(--danger)'; kindClass = 'okc-waterfall-minus';
      } else {
        color = 'var(--success)'; kindClass = 'okc-waterfall-plus';
      }
      var yT = yOf(Math.max(e.top, e.bottom));
      var yB = yOf(Math.min(e.top, e.bottom));
      var h  = Math.max(2, yB - yT);
      var payload = JSON.stringify({
        label: e.label,
        kv: [
          { k: 'change',     v: (e.value >= 0 ? '+' : '') + fmtReading(e.value) },
          { k: 'cumulative', v: fmtReading(e.running) }
        ]
      });
      parts.push('<rect x="' + (cx - bw / 2).toFixed(1) + '" y="' + yT.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + h.toFixed(1) + '" rx="2" fill="' + color + '" class="okc-waterfall-bar ' + kindClass + '" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml(e.label + ' · ' + (e.value >= 0 ? '+' : '') + fmtReading(e.value) + ' → ' + fmtReading(e.running)) + '</title></rect>');
      if (tickFit.shows(i)) {
        parts.push(tickFit.text(cx.toFixed(1), pad.top + plotH + 16, e.label, 'okc-tick', okuTickAnchor(cx, 0, W)));
      }
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor({ top: pad.top, bottom: pad.top + plotH, left: pad.left, right: W - pad.right });
  }

  /* ---------------- Lollipop chart ----------------
     Variant of dot-plot — same data shape, with a thin stem
     from the axis to the dot. Reads as a less-noisy bar chart
     when the value comparison is the headline. */
  _renderLollipop() {
    var x = (this._extras && this._extras.lollipop) || {};
    var rows = (x.rows || []).slice();
    if (!rows.length) return;
    var palette = __okuChartPalette;
    var vMin = x.min !== undefined ? +x.min : Math.min(0, Math.min.apply(null, rows.map(function (r) { return +r.value || 0; })));
    var vMax = x.max !== undefined ? +x.max : Math.max.apply(null, rows.map(function (r) { return +r.value || 0; }));
    if (vMin === vMax) { vMax += 1; }
    var W = 640, rowH = 28;
    var labelFit = okuFitLabelGutter(rows.map(function (r) { return r.label || ''; }), { width: W, fontPx: 11 });
    var pad = { top: this._title ? 36 : 12, bottom: 28, left: labelFit.gutter, right: 24 };
    var H = pad.top + rows.length * rowH + pad.bottom;
    var plotW = W - pad.left - pad.right;
    function xOf(v) { return pad.left + (v - vMin) / (vMax - vMin) * plotW; }
    var x0 = xOf(0);
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Lollipop') + '" class="okc-svg okc-lollipop">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    parts.push('<line x1="' + x0.toFixed(1) + '" y1="' + pad.top + '" x2="' + x0.toFixed(1) + '" y2="' + (H - pad.bottom) + '" class="okc-axis"/>');
    rows.forEach(function (r, i) {
      var y = pad.top + i * rowH + rowH / 2;
      var color = palette[r.color] || palette.accent;
      var cx = xOf(+r.value || 0);
      parts.push('<text x="' + (pad.left - 10) + '" y="' + (y + 4) + '" text-anchor="end" class="okc-lollipop-label">' + escapeXml(labelFit.fit(r.label || '')) + '<title>' + escapeXml(r.label || '') + '</title></text>');
      parts.push('<line x1="' + x0.toFixed(1) + '" y1="' + y + '" x2="' + cx.toFixed(1) + '" y2="' + y + '" stroke="' + color + '" stroke-width="2" class="okc-lollipop-stem"/>');
      var payload = JSON.stringify({ label: r.label || '', kv: [{ k: 'value', v: fmtReading(+r.value || 0) }] });
      parts.push('<circle cx="' + cx.toFixed(1) + '" cy="' + y + '" r="6" fill="' + color + '" class="okc-lollipop-dot" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((r.label || '') + ' · ' + fmtReading(+r.value || 0)) + '</title></circle>');
    });
    // Bottom ticks.
    var tickVals = [vMin, (vMin + vMax) / 2, vMax], tickText = fmtTicks(tickVals);
    tickVals.forEach(function (v, ti) {
      parts.push('<text x="' + xOf(v).toFixed(1) + '" y="' + (H - pad.bottom + 18) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[ti]) + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor({ top: pad.top, bottom: H - pad.bottom, left: pad.left, right: W - pad.right });
  }

  /* ---------------- Dumbbell / arrow plot ----------------
     Two dots per category joined by a line — before/after,
     men/women, 2010/2020. Compact alternative to the slope chart
     when many categories don't fit a slope layout. */
  _renderDumbbell() {
    var x = (this._extras && this._extras.dumbbell) || {};
    var rows = (x.rows || []).slice();
    if (!rows.length) return;
    var allVals = [];
    rows.forEach(function (r) { allVals.push(+r.from || 0, +r.to || 0); });
    var vMin = Math.min.apply(null, allVals);
    var vMax = Math.max.apply(null, allVals);
    if (vMin === vMax) { vMin -= 1; vMax += 1; }
    var palette = __okuChartPalette;
    var fromColor = palette[x.from_color] || palette.muted;
    var toColor   = palette[x.to_color]   || palette.accent;
    var W = 640, rowH = 32;
    var labelFit = okuFitLabelGutter(rows.map(function (r) { return r.label || ''; }), { width: W, fontPx: 11 });
    var pad = { top: this._title ? 36 : 12, bottom: 40, left: labelFit.gutter, right: 24 };
    var H = pad.top + rows.length * rowH + pad.bottom;
    var plotW = W - pad.left - pad.right;
    function xOf(v) { return pad.left + (v - vMin) / (vMax - vMin) * plotW; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Dumbbell') + '" class="okc-svg okc-dumbbell">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    rows.forEach(function (r, i) {
      var y = pad.top + i * rowH + rowH / 2;
      var fromX = xOf(+r.from || 0);
      var toX   = xOf(+r.to   || 0);
      var change = (+r.to || 0) - (+r.from || 0);
      var connectorColor = change >= 0 ? 'var(--success)' : 'var(--danger)';
      parts.push('<text x="' + (pad.left - 10) + '" y="' + (y + 4) + '" text-anchor="end" class="okc-dumbbell-label">' + escapeXml(labelFit.fit(r.label || '')) + '<title>' + escapeXml(r.label || '') + '</title></text>');
      parts.push('<line x1="' + fromX.toFixed(1) + '" y1="' + y + '" x2="' + toX.toFixed(1) + '" y2="' + y + '" stroke="' + connectorColor + '" stroke-width="3" stroke-opacity="0.4" class="okc-dumbbell-connector"/>');
      var fromPayload = JSON.stringify({ label: r.label + ' · ' + (x.from_label || 'from'), kv: [{ k: 'value', v: fmtReading(+r.from || 0) }] });
      var toPayload   = JSON.stringify({ label: r.label + ' · ' + (x.to_label || 'to'), kv: [{ k: 'value', v: fmtReading(+r.to || 0) }, { k: 'Δ', v: (change >= 0 ? '+' : '') + fmtReading(change) }] });
      parts.push('<circle cx="' + fromX.toFixed(1) + '" cy="' + y + '" r="5" fill="' + fromColor + '" class="okc-dumbbell-dot okc-dumbbell-from" tabindex="0" data-hover-payload="' + escapeXml(fromPayload) + '"><title>' + escapeXml((x.from_label || 'from') + ': ' + fmtReading(+r.from || 0)) + '</title></circle>');
      parts.push('<circle cx="' + toX.toFixed(1)   + '" cy="' + y + '" r="6" fill="' + toColor   + '" class="okc-dumbbell-dot okc-dumbbell-to"   tabindex="0" data-hover-payload="' + escapeXml(toPayload)   + '"><title>' + escapeXml((x.to_label   || 'to')   + ': ' + fmtReading(+r.to   || 0)) + '</title></circle>');
    });
    // Bottom ticks + legend.
    var tickVals = [vMin, (vMin + vMax) / 2, vMax], tickText = fmtTicks(tickVals);
    tickVals.forEach(function (v, ti) {
      parts.push('<text x="' + xOf(v).toFixed(1) + '" y="' + (H - pad.bottom + 18) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[ti]) + '</text>');
    });
    if (x.from_label || x.to_label) {
      // Two chips at constant offsets: `to` sat 86 units after `from`
      // whatever `from` said, so any label past a word was drawn under
      // the next swatch and through its text. Each chip takes half the
      // row, and the second one starts where the first one ends.
      var lyt = H - 10;
      var lgRoom = Math.max(70, (W - pad.left - 24) / 2);
      var lgFit = okuFitAxisTicks([x.from_label || 'from', x.to_label || 'to'],
                                  { slot: lgRoom, gap: 22, minChars: 1 });
      var chipX = pad.left + 4;
      [[x.from_label || 'from', fromColor, 4], [x.to_label || 'to', toColor, 5]].forEach(function (chip) {
        var short = lgFit.fit(chip[0], lgRoom);
        parts.push('<circle cx="' + chipX.toFixed(1) + '" cy="' + lyt + '" r="' + chip[2] + '" fill="' + chip[1] + '"/>');
        parts.push(lgFit.text(chipX + 10, lyt + 4, chip[0], 'okc-tick', 'start', lgRoom));
        chipX += 10 + short.length * 11 * OKU_EM_PER_CHAR + 18;
      });
    }
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor({ top: pad.top, bottom: H - pad.bottom, left: pad.left, right: W - pad.right });
  }

  /* ---------------- Polar area / Nightingale rose ----------------
     Bars laid out around a circle. Cyclical categorical data
     (months, hours, compass directions) where the cyclic shape
     itself carries meaning. Distinct from radar — bars not polygon. */
  _renderPolarArea() {
    var x = (this._extras && this._extras['polar-area']) || {};
    var sectors = x.sectors || [];
    if (!sectors.length) return;
    var palette = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)', 'var(--series-4)', 'var(--series-5)', 'var(--series-6)', 'var(--series-7)', 'var(--series-8)'];
    var vMax = Math.max.apply(null, sectors.map(function (s) { return +s.value || 0; }).concat([1]));
    var totalValue = sectors.reduce(function (s, c) { return s + Math.max(0, +c.value || 0); }, 0) || 1;
    var W = 420, H = 380;
    var cx = W / 2, cy = H / 2 + (this._title ? 8 : 0);
    var rMax = Math.min(W, H) / 2 - 36;
    var angleStep = (Math.PI * 2) / sectors.length;
    var startAngle = -Math.PI / 2 - angleStep / 2;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Polar area') + '" class="okc-svg okc-polar-area">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Reference rings.
    [0.25, 0.5, 0.75, 1].forEach(function (f) {
      parts.push('<circle cx="' + cx + '" cy="' + cy + '" r="' + (rMax * f).toFixed(1) + '" fill="none" stroke="var(--border-soft)" stroke-dasharray="2 3"/>');
    });
    sectors.forEach(function (s, i) {
      var v = Math.max(0, +s.value || 0);
      var r = (v / vMax) * rMax;
      var a0 = startAngle + i * angleStep;
      var a1 = a0 + angleStep;
      var p0 = [cx + r * Math.cos(a0), cy + r * Math.sin(a0)];
      var p1 = [cx + r * Math.cos(a1), cy + r * Math.sin(a1)];
      var large = angleStep > Math.PI ? 1 : 0;
      var d = 'M ' + cx + ' ' + cy +
              ' L ' + p0[0].toFixed(1) + ' ' + p0[1].toFixed(1) +
              ' A ' + r.toFixed(1) + ' ' + r.toFixed(1) + ' 0 ' + large + ' 1 ' + p1[0].toFixed(1) + ' ' + p1[1].toFixed(1) +
              ' Z';
      var color = palette[i % palette.length];
      var sharePct = Math.round((v / totalValue) * 100);
      var payload = JSON.stringify({
        label: s.label || '',
        kv: [
          { k: 'value', v: fmtReading(v) },
          { k: 'share', v: sharePct + '%' }
        ],
        footer: 'of ' + fmtReading(totalValue)
      });
      parts.push('<path d="' + d + '" fill="' + color + '" fill-opacity="0.72" stroke="var(--bg)" stroke-width="1" class="okc-polar-area-sector" tabindex="0" data-slice-idx="' + i + '" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((s.label || '') + ' · ' + fmtReading(v) + ' (' + sharePct + '%)') + '</title></path>');
      // Label on outer perimeter.
      var labelA = a0 + angleStep / 2;
      var labelR = rMax + 14;
      var lx = cx + labelR * Math.cos(labelA);
      var ly = cy + labelR * Math.sin(labelA);
      var anchor = Math.cos(labelA) > 0.1 ? 'start' : Math.cos(labelA) < -0.1 ? 'end' : 'middle';
      parts.push('<text x="' + lx.toFixed(1) + '" y="' + (ly + 3).toFixed(1) + '" text-anchor="' + anchor + '" class="okc-polar-area-label">' + escapeXml(s.label || '') + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Gantt chart ----------------
     Horizontal bars positioned on a time axis, one per task.
     Tasks: { label, start, end, color?, group? }. start/end are
     numeric (interpret as days, hours, or unitless ticks per the
     author's data — the renderer treats them as continuous). */
  _renderGantt() {
    var x = (this._extras && this._extras.gantt) || {};
    var tasks = (x.tasks || []).slice();
    if (!tasks.length) return;
    var palette = __okuChartPalette;
    var vMin = Math.min.apply(null, tasks.map(function (t) { return +t.start || 0; }));
    var vMax = Math.max.apply(null, tasks.map(function (t) { return +t.end   || 0; }));
    if (vMin === vMax) { vMax += 1; }
    var W = 720;
    var labelFit = okuFitLabelGutter(tasks.map(function (t) { return t.label || ''; }), { width: W, fontPx: 11 });
    var pad = { top: this._title ? 36 : 16, bottom: 36, left: labelFit.gutter, right: 16 };
    var rowH = 26;
    var H = pad.top + tasks.length * rowH + pad.bottom;
    var plotW = W - pad.left - pad.right;
    function xOf(v) { return pad.left + (v - vMin) / (vMax - vMin) * plotW; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Gantt') + '" class="okc-svg okc-gantt">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Vertical grid lines (5).
    var tickText = fmtTicks(evenTicks(vMin, vMax, 4));
    for (var t = 0; t <= 4; t++) {
      var v = vMin + (t / 4) * (vMax - vMin);
      var gx = xOf(v);
      parts.push('<line x1="' + gx.toFixed(1) + '" y1="' + pad.top + '" x2="' + gx.toFixed(1) + '" y2="' + (H - pad.bottom) + '" class="okc-axis" stroke-dasharray="2 3"/>');
      parts.push('<text x="' + gx.toFixed(1) + '" y="' + (H - pad.bottom + 18) + '" text-anchor="middle" class="okc-tick">' + (x.tick_format === 'date' ? new Date(+v).toISOString().slice(0, 10) : escapeXml(tickText[t])) + '</text>');
    }
    tasks.forEach(function (task, i) {
      var y = pad.top + i * rowH + 4;
      var bx = xOf(+task.start || 0);
      var bw = Math.max(2, xOf(+task.end || 0) - bx);
      var color = palette[task.color] || palette.accent;
      parts.push('<text x="' + (pad.left - 10) + '" y="' + (y + 14) + '" text-anchor="end" class="okc-gantt-label">' + escapeXml(labelFit.fit(task.label || '')) + '<title>' + escapeXml(task.label || '') + '</title></text>');
      var payload = JSON.stringify({
        label: task.label || '',
        kv: [
          { k: 'start',    v: x.tick_format === 'date' ? new Date(+task.start).toISOString().slice(0,10) : fmtReading(+task.start || 0) },
          { k: 'end',      v: x.tick_format === 'date' ? new Date(+task.end).toISOString().slice(0,10)   : fmtReading(+task.end   || 0) },
          { k: 'duration', v: fmtReading((+task.end || 0) - (+task.start || 0)) }
        ]
      });
      parts.push('<rect x="' + bx.toFixed(1) + '" y="' + y + '" width="' + bw.toFixed(1) + '" height="18" rx="3" fill="' + color + '" class="okc-gantt-bar" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((task.label || '') + ' · ' + fmtReading(+task.start || 0) + ' → ' + fmtReading(+task.end || 0)) + '</title></rect>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor({ top: pad.top, bottom: H - pad.bottom, left: pad.left, right: W - pad.right });
  }

  /* ---------------- Bump chart ----------------
     Line chart where the y-axis is RANK instead of value. Each
     series has values per category (e.g. years); the chart plots
     the series' rank-position at each category. "Who was #1 each
     year" — leaderboards, popularity drift. */
  _renderBump() {
    var x = (this._extras && this._extras.bump) || {};
    var categories = x.categories || [];
    var series = (x.series || []).slice();
    if (categories.length < 2 || !series.length) return;
    var palette = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)', 'var(--series-4)', 'var(--series-5)', 'var(--series-6)', 'var(--series-7)', 'var(--series-8)'];
    // Compute per-category ranks. Rank 1 = highest value at that
    // category index. Ties get the same rank (stable).
    var ranks = categories.map(function (_, ci) {
      var vals = series.map(function (s, si) { return { i: si, v: +(s.values && s.values[ci]) || 0 }; });
      vals.sort(function (a, b) { return b.v - a.v; });
      var rankBySeries = {};
      vals.forEach(function (entry, idx) { rankBySeries[entry.i] = idx + 1; });
      return rankBySeries;
    });
    var nSeries = series.length;
    var W = 720, H = this._title ? 320 : 280;
    // Series names are written at BOTH ends, so the two gutters come
    // out of the same width — hence the tighter cap than the one-sided
    // charts use. Sized from the names either way; the fixed 110 cut
    // anything longer than "Krakow" off the viewBox at both ends.
    var labelFit = okuFitLabelGutter(series.map(function (s) { return s.label || ''; }),
                                     { width: W, fontPx: 11, maxFrac: 0.3, pad: 12 });
    var pad = { top: this._title ? 36 : 16, bottom: 28, left: labelFit.gutter, right: labelFit.gutter };
    var plotW = W - pad.left - pad.right, plotH = H - pad.top - pad.bottom;
    function xOf(i) { return pad.left + (i / (categories.length - 1)) * plotW; }
    function yOf(rank) { return pad.top + ((rank - 1) / Math.max(1, nSeries - 1)) * plotH; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Bump') + '" class="okc-svg okc-bump">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Series ranking lines.
    series.forEach(function (s, si) {
      var color = palette[si % palette.length];
      var pathD = categories.map(function (_, ci) {
        return (ci === 0 ? 'M ' : 'L ') + xOf(ci).toFixed(1) + ' ' + yOf(ranks[ci][si]).toFixed(1);
      }).join(' ');
      parts.push('<path d="' + pathD + '" stroke="' + color + '" stroke-width="2.5" fill="none" stroke-linejoin="round" class="okc-bump-line"/>');
      // Dots at each rank.
      categories.forEach(function (_, ci) {
        var rank = ranks[ci][si];
        var payload = JSON.stringify({ label: (s.label || '') + ' · ' + categories[ci], kv: [
          { k: 'rank', v: '#' + rank },
          { k: 'value', v: fmtReading(+(s.values && s.values[ci]) || 0) }
        ]});
        parts.push('<circle cx="' + xOf(ci).toFixed(1) + '" cy="' + yOf(rank).toFixed(1) + '" r="5" fill="' + color + '" class="okc-bump-dot" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((s.label || '') + ' · ' + categories[ci] + ' · #' + rank) + '</title></circle>');
      });
      // Series label at each end.
      var firstRank = ranks[0][si];
      var lastRank  = ranks[categories.length - 1][si];
      var endLabel = escapeXml(labelFit.fit(s.label || '')) + '<title>' + escapeXml(s.label || '') + '</title>';
      parts.push('<text x="' + (pad.left - 8) + '" y="' + (yOf(firstRank) + 4) + '" text-anchor="end" class="okc-bump-end-label" fill="' + color + '">' + endLabel + '</text>');
      parts.push('<text x="' + (W - pad.right + 8) + '" y="' + (yOf(lastRank) + 4) + '" text-anchor="start" class="okc-bump-end-label" fill="' + color + '">' + endLabel + '</text>');
    });
    // Category ticks at bottom, fitted to the slot each one has.
    var tickFit = okuFitAxisTicks(categories, { slot: plotW / Math.max(1, categories.length), fontPx: 11 });
    categories.forEach(function (c, i) {
      if (!tickFit.shows(i)) return;
      parts.push(tickFit.text(xOf(i).toFixed(1), H - 10, c, 'okc-tick', okuTickAnchor(xOf(i), 0, W)));
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor(
      { top: pad.top, bottom: pad.top + plotH, left: pad.left, right: W - pad.right },
      {
        seriesLookup: function (svgX) {
          var nearestIdx = 0;
          var bestDelta = Math.abs(xOf(0) - svgX);
          for (var i = 1; i < categories.length; i++) {
            var d = Math.abs(xOf(i) - svgX);
            if (d < bestDelta) { bestDelta = d; nearestIdx = i; }
          }
          var rows = series.map(function (s, si) {
            return {
              k: s.label || ('series ' + (si + 1)),
              v: '#' + ranks[nearestIdx][si] + ' (' + fmtReading(+(s.values && s.values[nearestIdx]) || 0) + ')'
            };
          });
          return { label: categories[nearestIdx], kv: rows };
        }
      }
    );
  }

  /* ---------------- Population pyramid ----------------
     Diverging horizontal bar chart with a shared category axis
     down the middle. Two sides (typically male vs female, but
     can be any A/B comparison) extend outward from a zero line.
     Useful for any L/R demographic comparison.

     Payload:
       extras['population-pyramid'] = {
         categories: ['0-9', '10-19', '20-29', ...],
         left:  { label: 'Male',   values: [...], color: 'accent' },
         right: { label: 'Female', values: [...], color: 'success' }
       }
     Same values-length-aligned-to-categories shape as stacked-bar
     so authors who already use that pattern feel at home. */
  _renderPopulationPyramid() {
    var x = (this._extras && this._extras['population-pyramid']) || {};
    var categories = x.categories || [];
    var left = x.left || {};
    var right = x.right || {};
    var leftVals = (left.values || []).map(Number);
    var rightVals = (right.values || []).map(Number);
    if (!categories.length || !leftVals.length || !rightVals.length) return;
    var palette = __okuChartPalette;
    var W = 640, H = Math.max(280, 60 + categories.length * 26);
    var pad = { top: this._title ? 50 : 24, bottom: 36, left: 24, right: 24 };
    var centerLabelW = 76;
    var sideW = ((W - pad.left - pad.right) - centerLabelW) / 2;
    var maxAbs = Math.max.apply(null, leftVals.concat(rightVals).map(Math.abs));
    if (maxAbs <= 0) maxAbs = 1;
    var rowH = (H - pad.top - pad.bottom) / categories.length;
    var barH = Math.min(rowH * 0.7, 22);
    var leftColor = palette[left.color] || palette.accent;
    var rightColor = palette[right.color] || palette.success;
    var centerX = pad.left + sideW + centerLabelW / 2;
    var leftStart = pad.left + sideW; // bars grow LEFTWARD from here
    var rightStart = centerX + centerLabelW / 2; // bars grow RIGHTWARD from here
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Population pyramid') + '" class="okc-svg okc-pop-pyramid">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Legend chips at the top: left label on the left side, right label on the right.
    if (left.label) parts.push('<g><rect x="' + (pad.left) + '" y="' + (this._title ? 32 : 6) + '" width="11" height="11" rx="2" fill="' + leftColor + '"/><text x="' + (pad.left + 16) + '" y="' + (this._title ? 41 : 15) + '" class="okc-legend">' + escapeXml(left.label) + '</text></g>');
    if (right.label) parts.push('<g><rect x="' + (W - pad.right - 11 - 6 * (right.label.length || 1) - 16) + '" y="' + (this._title ? 32 : 6) + '" width="11" height="11" rx="2" fill="' + rightColor + '"/><text x="' + (W - pad.right) + '" y="' + (this._title ? 41 : 15) + '" text-anchor="end" class="okc-legend">' + escapeXml(right.label) + '</text></g>');
    // Center axis line.
    parts.push('<line x1="' + centerX + '" y1="' + pad.top + '" x2="' + centerX + '" y2="' + (H - pad.bottom) + '" class="okc-axis"/>');
    categories.forEach(function (cat, i) {
      var rowY = pad.top + i * rowH + rowH / 2;
      var lv = Math.abs(leftVals[i] || 0);
      var rv = Math.abs(rightVals[i] || 0);
      var lw = (lv / maxAbs) * sideW;
      var rw = (rv / maxAbs) * sideW;
      var leftPayload = JSON.stringify({ label: (left.label || 'Left') + ' · ' + cat, kv: [{ k: 'value', v: fmtReading(lv) }] });
      var rightPayload = JSON.stringify({ label: (right.label || 'Right') + ' · ' + cat, kv: [{ k: 'value', v: fmtReading(rv) }] });
      // Left bar — extends leftward from leftStart.
      parts.push('<rect x="' + (leftStart - lw) + '" y="' + (rowY - barH / 2) + '" width="' + lw + '" height="' + barH + '" rx="2" fill="' + leftColor + '" fill-opacity="0.78" class="okc-pop-bar" tabindex="0" data-hover-payload="' + escapeXml(leftPayload) + '"><title>' + escapeXml((left.label || 'left') + ' · ' + cat + ' · ' + fmtReading(lv)) + '</title></rect>');
      // Right bar — extends rightward from rightStart.
      parts.push('<rect x="' + rightStart + '" y="' + (rowY - barH / 2) + '" width="' + rw + '" height="' + barH + '" rx="2" fill="' + rightColor + '" fill-opacity="0.78" class="okc-pop-bar" tabindex="0" data-hover-payload="' + escapeXml(rightPayload) + '"><title>' + escapeXml((right.label || 'right') + ' · ' + cat + ' · ' + fmtReading(rv)) + '</title></rect>');
      // Category label in the centre.
      parts.push('<text x="' + centerX + '" y="' + (rowY + 4) + '" text-anchor="middle" class="okc-pop-cat">' + escapeXml(cat) + '</text>');
    });
    // Bottom axis ticks (max & 0 on each side).
    var tickText = fmtTicks([0, maxAbs]);
    [0, maxAbs].forEach(function (v, ti) {
      var lx = leftStart - (v / maxAbs) * sideW;
      var rx = rightStart + (v / maxAbs) * sideW;
      parts.push('<text x="' + lx + '" y="' + (H - pad.bottom + 14) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[ti]) + '</text>');
      parts.push('<text x="' + rx + '" y="' + (H - pad.bottom + 14) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[ti]) + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Connected scatter ----------------
     Scatter where consecutive points (per series) are joined by
     a line in sequence order. Shows a trajectory through 2D space
     over time — classic for life expectancy × income across years,
     or any "where did we move" comparison.

     Same series-of-points payload as scatter/line; the renderer
     uses series order as the connection sequence. */
  _renderConnectedScatter() {
    var series = this._series || [];
    if (!series.length) return;
    var allPts = [];
    series.forEach(function (s) {
      (s.data || []).forEach(function (p) {
        if (!isNaN(+p.x) && !isNaN(+p.y)) allPts.push({x: +p.x, y: +p.y});
      });
    });
    if (allPts.length < 2) return;
    var xMin = Math.min.apply(null, allPts.map(function (p) { return p.x; }));
    var xMax = Math.max.apply(null, allPts.map(function (p) { return p.x; }));
    var yMin = Math.min.apply(null, allPts.map(function (p) { return p.y; }));
    var yMax = Math.max.apply(null, allPts.map(function (p) { return p.y; }));
    if (xMin === xMax) { xMin -= 1; xMax += 1; }
    if (yMin === yMax) { yMin -= 1; yMax += 1; }
    var W = 640, H = 360;
    var yText = fmtTicks(evenTicks(yMin, yMax, 4)), xText = fmtTicks(evenTicks(xMin, xMax, 4));
    var pad = { top: this._title ? 36 : 16, bottom: 36, left: okuTickGutter(yText, 48), right: 16 };
    var plotW = W - pad.left - pad.right, plotH = H - pad.top - pad.bottom;
    function sx(v) { return pad.left + ((v - xMin) / (xMax - xMin)) * plotW; }
    function sy(v) { return pad.top + plotH - ((v - yMin) / (yMax - yMin)) * plotH; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Connected scatter') + '" class="okc-svg okc-conn-scatter">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Axes.
    parts.push('<line x1="' + pad.left + '" y1="' + pad.top + '" x2="' + pad.left + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    parts.push('<line x1="' + pad.left + '" y1="' + (pad.top + plotH) + '" x2="' + (W - pad.right) + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    // Y ticks (5).
    for (var t = 0; t <= 4; t++) {
      var vy = yMin + (t / 4) * (yMax - yMin);
      var ty = sy(vy);
      parts.push('<line x1="' + (pad.left - 4) + '" y1="' + ty + '" x2="' + pad.left + '" y2="' + ty + '" class="okc-axis"/>');
      parts.push('<text x="' + (pad.left - 6) + '" y="' + (ty + 4) + '" text-anchor="end" class="okc-tick">' + escapeXml(yText[t]) + '</text>');
    }
    // X ticks (5).
    for (var u = 0; u <= 4; u++) {
      var vx = xMin + (u / 4) * (xMax - xMin);
      var tx = sx(vx);
      parts.push('<line x1="' + tx + '" y1="' + (pad.top + plotH) + '" x2="' + tx + '" y2="' + (pad.top + plotH + 4) + '" class="okc-axis"/>');
      parts.push('<text x="' + tx + '" y="' + (pad.top + plotH + 16) + '" text-anchor="middle" class="okc-tick">' + escapeXml(xText[u]) + '</text>');
    }
    series.forEach(function (s, si) {
      var color = __okuPickColor(s.color, si);
      var pts = (s.data || []).filter(function (p) { return !isNaN(+p.x) && !isNaN(+p.y); });
      if (pts.length < 2) return;
      // Connecting polyline — series order IS the sequence.
      var dPath = pts.map(function (p, i) {
        return (i === 0 ? 'M ' : 'L ') + sx(+p.x).toFixed(1) + ' ' + sy(+p.y).toFixed(1);
      }).join(' ');
      parts.push('<path d="' + dPath + '" fill="none" stroke="' + color + '" stroke-width="2" stroke-linejoin="round" class="okc-conn-line"/>');
      // Dots at each point. First point gets a hollow ring, last gets an arrowhead-ish square.
      pts.forEach(function (p, i) {
        var px = sx(+p.x), py = sy(+p.y);
        var isFirst = i === 0;
        var isLast = i === pts.length - 1;
        var payload = JSON.stringify({
          label: (s.label || ('series ' + (si + 1))) + (p.label ? ' · ' + p.label : ''),
          kv: [{ k: 'x', v: fmtReading(+p.x) }, { k: 'y', v: fmtReading(+p.y) }, { k: 'step', v: String(i + 1) + '/' + pts.length }]
        });
        if (isFirst) {
          parts.push('<circle cx="' + px + '" cy="' + py + '" r="5" fill="var(--bg)" stroke="' + color + '" stroke-width="2" class="okc-conn-dot okc-conn-start" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>start: (' + fmtReading(+p.x) + ', ' + fmtReading(+p.y) + ')</title></circle>');
        } else if (isLast) {
          parts.push('<rect x="' + (px - 4) + '" y="' + (py - 4) + '" width="8" height="8" fill="' + color + '" class="okc-conn-dot okc-conn-end" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>end: (' + fmtReading(+p.x) + ', ' + fmtReading(+p.y) + ')</title></rect>');
        } else {
          parts.push('<circle cx="' + px + '" cy="' + py + '" r="4" fill="' + color + '" class="okc-conn-dot" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>(' + fmtReading(+p.x) + ', ' + fmtReading(+p.y) + ')</title></circle>');
        }
        if (p.label) {
          // The label sits to the RIGHT of its dot, which puts the last
          // point's label past the right edge — the trailing point is
          // the one the reader looks for, and "v5" arrived as "v". Past
          // the halfway mark, hang the label off the left of the dot
          // instead; the anchor then walks inward as the dot walks out.
          var onRight = px > pad.left + plotW * 0.55;
          // And the same one axis over: a dot at the top of the plot
          // has no room above it, so the label rises out of the plot
          // and lands on the title. Below the dot it is still that
          // dot's label; over the title it is nobody's.
          var lblY = (py - 14 < pad.top) ? (py + 16) : (py - 6);
          parts.push('<text x="' + (onRight ? px - 8 : px + 8) + '" y="' + lblY + '" text-anchor="' + (onRight ? 'end' : 'start') + '" class="okc-conn-label">' + escapeXml(String(p.label)) + '</text>');
        }
      });
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Horizon chart ----------------
     Compressed time series — each series rendered as a thin lane
     where extreme values fold into deeper color bands. Lets the
     reader compare many time series stacked vertically at a fraction
     of the height a single line/area chart would need.

     Payload:
       extras.horizon = {
         categories: [...],  // shared x-axis (time/sequence)
         series: [
           { label, color?, values: [...] },
           ...
         ],
         bands: 3            // optional, default 3 (bands above zero)
       }

     Each lane is `laneH` px tall. The series's value is mapped to a
     fraction of the band range; values outside the first band fold
     into the next deeper band, plotted as overlapped, deeper-colored
     bands. Negative values mirror below the baseline in a contrasting
     hue. */
  _renderHorizon() {
    var x = (this._extras && this._extras.horizon) || {};
    var categories = x.categories || [];
    var series = x.series || [];
    var bandCount = +x.bands || 3;
    if (categories.length < 2 || !series.length) return;
    var palette = __okuChartPalette;
    var W = 640, laneH = 36;
    var labelFit = okuFitLabelGutter(series.map(function (s, si) { return s.label || ('series ' + (si + 1)); }), { width: W, fontPx: 11 });
    var pad = { top: this._title ? 36 : 16, bottom: 28, left: labelFit.gutter, right: 16 };
    var H = pad.top + series.length * laneH + pad.bottom;
    var plotW = W - pad.left - pad.right;
    // Determine max abs value across all series for shared scale.
    var maxAbs = 0;
    series.forEach(function (s) {
      (s.values || []).forEach(function (v) {
        var n = Math.abs(+v) || 0;
        if (n > maxAbs) maxAbs = n;
      });
    });
    if (maxAbs <= 0) maxAbs = 1;
    var bandSize = maxAbs / bandCount;
    function xOf(i) {
      if (categories.length <= 1) return pad.left + plotW / 2;
      return pad.left + (i / (categories.length - 1)) * plotW;
    }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Horizon') + '" class="okc-svg okc-horizon">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    series.forEach(function (s, si) {
      var laneTop = pad.top + si * laneH;
      var laneMid = laneTop + laneH / 2;
      var color = palette[s.color] || palette.accent;
      // Background bg lane stripe so blank periods read as a row.
      parts.push('<rect x="' + pad.left + '" y="' + laneTop + '" width="' + plotW + '" height="' + markSize(laneH - 2) + '" fill="var(--surface-soft, rgba(127,127,127,0.06))" class="okc-horizon-lane"/>');
      // Label.
      parts.push('<text x="' + (pad.left - 8) + '" y="' + (laneMid + 4) + '" text-anchor="end" class="okc-horizon-label">' + escapeXml(labelFit.fit(s.label || ('series ' + (si + 1)))) + '<title>' + escapeXml(s.label || ('series ' + (si + 1))) + '</title></text>');
      var values = (s.values || []).map(Number);
      // For each band, draw a path with values clipped to that band's range.
      for (var b = 0; b < bandCount; b++) {
        var bandFloor = b * bandSize;
        var pathPts = ['M ' + xOf(0) + ' ' + (laneTop + laneH - 2)];
        values.forEach(function (v, i) {
          var abs = Math.abs(v) || 0;
          var clip = Math.max(0, Math.min(bandSize, abs - bandFloor));
          var frac = clip / bandSize;
          var y = (laneTop + laneH - 2) - frac * markSize(laneH - 2);
          pathPts.push('L ' + xOf(i) + ' ' + y.toFixed(1));
        });
        pathPts.push('L ' + xOf(categories.length - 1) + ' ' + (laneTop + laneH - 2) + ' Z');
        // Deeper bands → higher opacity for the same fill color.
        var opacity = (0.32 + b * 0.22).toFixed(2);
        parts.push('<path d="' + pathPts.join(' ') + '" fill="' + color + '" fill-opacity="' + opacity + '" class="okc-horizon-band"/>');
      }
      // Hover-payload rects sit on top of each x slice so the cursor
      // tooltip pulls the right value per category.
      values.forEach(function (v, i) {
        var w = plotW / categories.length;
        var rectX = xOf(i) - w / 2;
        var payload = JSON.stringify({
          label: (s.label || '') + ' · ' + categories[i],
          kv: [{ k: 'value', v: fmtReading(v) }]
        });
        parts.push('<rect x="' + rectX + '" y="' + laneTop + '" width="' + w + '" height="' + markSize(laneH - 2) + '" fill="transparent" class="okc-horizon-hit" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((s.label || '') + ' · ' + categories[i] + ' · ' + fmtReading(v)) + '</title></rect>');
      });
    });
    // X-axis category ticks at the bottom, sampled (≤6).
    var stride = Math.max(1, Math.floor(categories.length / 6));
    // The stride thinned the ticks by COUNT; the fitter thins by the
    // room each label actually has, and shortens what is left.
    var tickFit = okuFitAxisTicks(categories, { slot: plotW / Math.max(1, categories.length), fontPx: 11 });
    categories.forEach(function (c, i) {
      if (!tickFit.shows(i)) return;
      if (i % stride !== 0 && i !== categories.length - 1) return;
      parts.push(tickFit.text(xOf(i), H - 10, c, 'okc-tick', okuTickAnchor(xOf(i), 0, W)));
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
    this._wireGenericVerticalCursor(
      { top: pad.top, bottom: pad.top + series.length * laneH, left: pad.left, right: W - pad.right },
      {
        seriesLookup: function (svgX) {
          var nearest = 0;
          var bestDelta = Math.abs(xOf(0) - svgX);
          for (var i = 1; i < categories.length; i++) {
            var d = Math.abs(xOf(i) - svgX);
            if (d < bestDelta) { bestDelta = d; nearest = i; }
          }
          var rows = series.map(function (s) {
            return { k: s.label || '', v: fmtReading(+(s.values && s.values[nearest]) || 0) };
          });
          return { label: categories[nearest], kv: rows };
        }
      }
    );
  }

  /* ---------------- Hexbin ----------------
     Tile the plot region with hexagonal cells, color each by the
     count of data points falling inside. Useful when scatter
     overplots — e.g. 10,000+ points where each individual marker
     loses meaning.

     Payload:
       extras.hexbin = {
         points: [{x, y}, ...],
         radius: 14,        // optional, viewBox px per hex
         scale: 'count'     // optional (only mode for now)
       }

     Uses pointy-top hexagons; each hex centre at (col*sqrt(3)*r,
     row*1.5*r) with col offset by 0.5 on odd rows. */
  _renderHexbin() {
    var x = (this._extras && this._extras.hexbin) || {};
    var points = (x.points || []).filter(function (p) { return !isNaN(+p.x) && !isNaN(+p.y); });
    if (points.length < 1) return;
    var radius = +x.radius || 14;
    var xMin = Math.min.apply(null, points.map(function (p) { return +p.x; }));
    var xMax = Math.max.apply(null, points.map(function (p) { return +p.x; }));
    var yMin = Math.min.apply(null, points.map(function (p) { return +p.y; }));
    var yMax = Math.max.apply(null, points.map(function (p) { return +p.y; }));
    if (xMin === xMax) { xMin -= 1; xMax += 1; }
    if (yMin === yMax) { yMin -= 1; yMax += 1; }
    var W = 640, H = 360;
    var xText = fmtTicks(evenTicks(xMin, xMax, 4)), yText = fmtTicks(evenTicks(yMin, yMax, 4));
    var pad = { top: this._title ? 36 : 16, bottom: 36, left: okuTickGutter(yText, 48), right: 16 };
    var plotW = W - pad.left - pad.right, plotH = H - pad.top - pad.bottom;
    function sx(v) { return pad.left + ((v - xMin) / (xMax - xMin)) * plotW; }
    function sy(v) { return pad.top + plotH - ((v - yMin) / (yMax - yMin)) * plotH; }
    // Hex geometry — pointy-top.
    var hexW = Math.sqrt(3) * radius;
    var hexH = 2 * radius;
    function hexAt(col, row) {
      var hx = pad.left + col * hexW + (row % 2 ? hexW / 2 : 0);
      var hy = pad.top + row * (hexH * 0.75);
      return {hx: hx, hy: hy};
    }
    // Map each point to its containing hex by inverse transform.
    var bins = {};
    points.forEach(function (p) {
      var px = sx(+p.x), py = sy(+p.y);
      var row = Math.round((py - pad.top) / (hexH * 0.75));
      var rowOffset = row % 2 ? hexW / 2 : 0;
      var col = Math.round((px - pad.left - rowOffset) / hexW);
      var key = col + '|' + row;
      bins[key] = (bins[key] || 0) + 1;
    });
    var maxCount = 0;
    Object.keys(bins).forEach(function (k) { if (bins[k] > maxCount) maxCount = bins[k]; });
    if (maxCount === 0) maxCount = 1;
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Hexbin') + '" class="okc-svg okc-hexbin">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Axes.
    parts.push('<line x1="' + pad.left + '" y1="' + pad.top + '" x2="' + pad.left + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    parts.push('<line x1="' + pad.left + '" y1="' + (pad.top + plotH) + '" x2="' + (W - pad.right) + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    // Axis ticks (5 each).
    for (var t = 0; t <= 4; t++) {
      var vx = xMin + (t / 4) * (xMax - xMin);
      var vy = yMin + (t / 4) * (yMax - yMin);
      var tx = sx(vx), ty = sy(vy);
      parts.push('<text x="' + tx + '" y="' + (pad.top + plotH + 16) + '" text-anchor="middle" class="okc-tick">' + escapeXml(xText[t]) + '</text>');
      parts.push('<text x="' + (pad.left - 6) + '" y="' + (ty + 4) + '" text-anchor="end" class="okc-tick">' + escapeXml(yText[t]) + '</text>');
    }
    // Build hex path once.
    function hexPath(cx, cy) {
      var pts = [];
      for (var i = 0; i < 6; i++) {
        var ang = (Math.PI / 3) * i + Math.PI / 6;
        pts.push((cx + radius * Math.cos(ang)).toFixed(1) + ',' + (cy + radius * Math.sin(ang)).toFixed(1));
      }
      return 'M ' + pts.join(' L ') + ' Z';
    }
    Object.keys(bins).forEach(function (key) {
      var parts2 = key.split('|');
      var col = +parts2[0], row = +parts2[1];
      var h = hexAt(col, row);
      var count = bins[key];
      var alpha = (0.25 + (count / maxCount) * 0.7).toFixed(2);
      var payload = JSON.stringify({ label: 'cell', kv: [{ k: 'count', v: String(count) }] });
      parts.push('<path d="' + hexPath(h.hx, h.hy) + '" fill="var(--accent)" fill-opacity="' + alpha + '" stroke="var(--bg)" stroke-width="0.6" class="okc-hex-cell" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>count: ' + count + '</title></path>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Arc diagram ----------------
     Nodes positioned evenly on a horizontal baseline; each link is a
     semicircular arc above the baseline connecting its source and
     target nodes. Arc thickness scales with link value (default
     min/max mapped to 1.5–6 px stroke). Arc colour follows the
     source node's colour token.

     Same nodes + links payload as sankey/network — what changes is
     the layout. Use when the *order* of nodes matters (genealogy,
     chronology, sentence-level word adjacency, co-author timeline)
     and a force-relaxed network would obscure that order. */
  _renderArcDiagram() {
    var x = (this._extras && this._extras['arc-diagram']) || {};
    var nodes = x.nodes || [];
    var links = x.links || [];
    if (nodes.length < 2 || !links.length) return;
    var palette = __okuChartPalette;
    var W = 640, H = 320;
    var pad = { top: this._title ? 32 : 12, bottom: 64, left: 32, right: 32 };
    var baselineY = H - pad.bottom;
    var nodeSpacingW = W - pad.left - pad.right;
    var idIndex = {};
    nodes.forEach(function (n, i) { idIndex[n.id] = i; });
    function xOf(i) {
      if (nodes.length <= 1) return pad.left + nodeSpacingW / 2;
      return pad.left + (i / (nodes.length - 1)) * nodeSpacingW;
    }
    // Stroke width = 1.5 + 4.5 * (val/maxVal); if no values given, use 2.
    var maxVal = 0;
    links.forEach(function (l) { var v = +l.value || 0; if (v > maxVal) maxVal = v; });
    function strokeOf(v) {
      if (!maxVal) return 2;
      return (1.5 + ((+v || 0) / maxVal) * 4.5).toFixed(1);
    }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Arc diagram') + '" class="okc-svg okc-arc-diagram">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="20" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Draw arcs first so node markers render on top.
    links.forEach(function (l) {
      var si = idIndex[l.source], ti = idIndex[l.target];
      if (si == null || ti == null) return;
      var sx = xOf(si), tx = xOf(ti);
      var x1 = Math.min(sx, tx), x2 = Math.max(sx, tx);
      var rx = (x2 - x1) / 2;
      var srcNode = nodes[si];
      var color = palette[srcNode && srcNode.color] || palette.accent;
      // SVG arc — sweep above the baseline. A is elliptical with rx,ry,
      // x-axis-rotation, large-arc-flag, sweep-flag, x, y.
      var d = 'M ' + x1.toFixed(1) + ' ' + baselineY + ' A ' + rx.toFixed(1) + ' ' + rx.toFixed(1) + ' 0 0 1 ' + x2.toFixed(1) + ' ' + baselineY;
      var label = (srcNode.label || l.source) + ' → ' + ((nodes[ti] && nodes[ti].label) || l.target);
      var v = +l.value || 0;
      var payload = JSON.stringify({ label: label, kv: v ? [{ k: 'value', v: fmtReading(v) }] : [] });
      parts.push('<path d="' + d + '" fill="none" stroke="' + color + '" stroke-width="' + strokeOf(v) + '" stroke-opacity="0.62" class="okc-arc-link" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml(label + (v ? ' · ' + fmtReading(v) : '')) + '</title></path>');
    });
    // Node markers + labels (rotated 35° so long labels do not collide).
    nodes.forEach(function (n, i) {
      var nx = xOf(i);
      var color = palette[n.color] || palette.accent;
      var label = n.label || n.id;
      var payload = JSON.stringify({ label: label, kv: [] });
      parts.push('<circle cx="' + nx.toFixed(1) + '" cy="' + baselineY + '" r="5" fill="' + color + '" stroke="var(--bg)" stroke-width="1.5" class="okc-arc-node" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml(label) + '</title></circle>');
      parts.push('<text x="' + nx.toFixed(1) + '" y="' + (baselineY + 16) + '" text-anchor="end" transform="rotate(-35 ' + nx.toFixed(1) + ' ' + (baselineY + 16) + ')" class="okc-arc-label">' + escapeXml(label) + '</text>');
    });
    // Baseline.
    parts.push('<line x1="' + pad.left + '" y1="' + baselineY + '" x2="' + (W - pad.right) + '" y2="' + baselineY + '" class="okc-axis"/>');
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Range bar ----------------
     One row per item; each row carries a [low, high] interval drawn
     as a horizontal band, with an optional `mid` point marked as a
     vertical tick inside the band. Use for confidence intervals,
     election polls (margin of error), price ranges, salary bands —
     anything where the *interval* is the data, not a single value.

     Payload:
       extras.range-bar = {
         rows: [{ label, low, high, mid?, color? }, ...]
       }
     Domain auto-derived from min(low) and max(high). The renderer
     reuses the bar-family x-axis ticks and styling so it sits visually
     next to other bar charts on the same page. */
  _renderRangeBar() {
    var x = (this._extras && this._extras['range-bar']) || {};
    var rows = x.ranges || [];
    if (!rows.length) return;
    var palette = __okuChartPalette;
    var W = 640, H = Math.max(180, 60 + rows.length * 32);
    var labelFit = okuFitLabelGutter(rows.map(function (r) { return r.label || ''; }),
                                     { width: W, fontPx: 11.5 });
    // The endpoint readout is anchored end, so its glyphs sit INSIDE the
    // plot area, and the widest bar always reaches them — one row's two
    // numbers were drawn across its own band. Reserve the column instead.
    var readoutFit = okuFitLabelGutter(rows.map(function (r) {
      return fmtNum(+r.low) + '\u2013' + fmtNum(+r.high);
    }), { width: W, fontPx: 11.5, maxFrac: 0.28, minW: 32, pad: 16 });
    var pad = { top: this._title ? 40 : 16, bottom: 32, left: labelFit.gutter, right: readoutFit.gutter };
    var plotW = W - pad.left - pad.right;
    var rowH = (H - pad.top - pad.bottom) / rows.length;
    var bandH = Math.min(rowH * 0.55, 18);
    // Derive domain.
    var lo = Infinity, hi = -Infinity;
    rows.forEach(function (r) {
      var rl = +r.low, rh = +r.high;
      if (!isNaN(rl)) { if (rl < lo) lo = rl; if (rl > hi) hi = rl; }
      if (!isNaN(rh)) { if (rh < lo) lo = rh; if (rh > hi) hi = rh; }
    });
    if (!isFinite(lo) || !isFinite(hi) || lo === hi) {
      lo = isFinite(lo) ? lo - 1 : 0;
      hi = isFinite(hi) ? hi + 1 : 1;
    }
    function sx(v) { return pad.left + ((v - lo) / (hi - lo)) * plotW; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Range bar') + '" class="okc-svg okc-range-bar">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // X-axis baseline at top of plot area.
    parts.push('<line x1="' + pad.left + '" y1="' + (H - pad.bottom) + '" x2="' + (W - pad.right) + '" y2="' + (H - pad.bottom) + '" class="okc-axis"/>');
    // Ticks at lo, mid, hi.
    var tickVals = [lo, (lo + hi) / 2, hi], tickText = fmtTicks(tickVals);
    tickVals.forEach(function (v, ti) {
      var tx = sx(v);
      parts.push('<line x1="' + tx + '" y1="' + (H - pad.bottom) + '" x2="' + tx + '" y2="' + (H - pad.bottom + 4) + '" class="okc-axis"/>');
      parts.push('<text x="' + tx + '" y="' + (H - pad.bottom + 16) + '" text-anchor="middle" class="okc-tick">' + escapeXml(tickText[ti]) + '</text>');
    });
    rows.forEach(function (r, i) {
      var rowY = pad.top + i * rowH + rowH / 2;
      var color = palette[r.color] || palette.accent;
      var rl = +r.low, rh = +r.high;
      if (isNaN(rl) || isNaN(rh)) return;
      var xLo = sx(rl), xHi = sx(rh);
      var band = markSpan(xLo, xHi, 0);
      var label = r.label || ('row ' + (i + 1));
      var midDisplay = r.mid != null ? fmtReading(+r.mid) : '';
      var payload = JSON.stringify({
        label: label,
        kv: [
          { k: 'low', v: fmtReading(rl) },
          { k: 'high', v: fmtReading(rh) }
        ].concat(midDisplay ? [{ k: 'mid', v: midDisplay }] : [])
      });
      // Row label on the left.
      parts.push('<text x="' + (pad.left - 8) + '" y="' + (rowY + 4) + '" text-anchor="end" class="okc-range-row-label">' + escapeXml(labelFit.fit(label)) + '<title>' + escapeXml(label) + '</title></text>');
      // Range band — filled rect.
      parts.push('<rect x="' + band.start.toFixed(1) + '" y="' + (rowY - bandH / 2) + '" width="' + band.size.toFixed(1) + '" height="' + bandH + '" rx="3" fill="' + color + '" fill-opacity="0.45" stroke="' + color + '" stroke-opacity="0.85" class="okc-range-band" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml(label + ' · [' + fmtReading(rl) + ', ' + fmtReading(rh) + ']' + (midDisplay ? ' · mid ' + midDisplay : '')) + '</title></rect>');
      // Optional midpoint tick.
      if (r.mid != null && !isNaN(+r.mid)) {
        var mx = sx(+r.mid);
        parts.push('<line x1="' + mx.toFixed(1) + '" y1="' + (rowY - bandH / 2 - 3) + '" x2="' + mx.toFixed(1) + '" y2="' + (rowY + bandH / 2 + 3) + '" stroke="' + color + '" stroke-width="2" class="okc-range-mid"/>');
      }
      // Endpoint readout on the right.
      parts.push('<text x="' + (W - 6) + '" y="' + (rowY + 4) + '" text-anchor="end" class="okc-range-readout">' + escapeXml(fmtNum(rl) + '–' + fmtNum(rh)) + '</text>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  /* ---------------- Pareto chart ----------------
     Bars sorted descending by value + a cumulative-percentage line
     on a secondary axis. Classic 80/20 reading shape — "the top N
     causes account for X% of issues" in operations, defect-cause
     audits, support-ticket triage.

     Payload:
       extras.pareto = { rows: [{ label, value, color? }, ...] }
     Sort is enforced by the renderer (caller can pass any order;
     descending by value is computed here). The cumulative line
     rides over the bars touching each bar's top-right corner. */
  _renderPareto() {
    var x = (this._extras && this._extras.pareto) || {};
    var rows = (x.rows || []).filter(function (r) { return !isNaN(+r.value); });
    if (!rows.length) return;
    rows = rows.slice().sort(function (a, b) { return (+b.value || 0) - (+a.value || 0); });
    var palette = __okuChartPalette;
    var total = rows.reduce(function (s, r) { return s + Math.max(0, +r.value || 0); }, 0);
    if (total <= 0) return;
    // Cumulative % per row.
    var cum = 0;
    var cumPct = rows.map(function (r) { cum += Math.max(0, +r.value || 0); return cum / total; });
    var W = 640, H = 320;
    var pad = { top: this._title ? 40 : 16, bottom: 56, left: 56, right: 56 };
    var plotW = W - pad.left - pad.right, plotH = H - pad.top - pad.bottom;
    var maxVal = +rows[0].value || 1;
    // The gap shrinks with the cell, or past ~131 rows it ate the whole
    // cell and the bar width went negative (see markSize).
    var barGap = Math.min(4, plotW / rows.length / 4);
    var barW = markSize((plotW - barGap * (rows.length + 1)) / rows.length);
    function barTop(v) { return pad.top + plotH - (v / maxVal) * plotH; }
    function cumY(p) { return pad.top + plotH - p * plotH; }
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + escapeXml(this._title || 'Pareto') + '" class="okc-svg okc-pareto">');
    if (this._title) parts.push('<text x="' + (W / 2) + '" y="22" text-anchor="middle" class="okc-title">' + escapeXml(this._title) + '</text>');
    // Axes.
    parts.push('<line x1="' + pad.left + '" y1="' + pad.top + '" x2="' + pad.left + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    parts.push('<line x1="' + (W - pad.right) + '" y1="' + pad.top + '" x2="' + (W - pad.right) + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    parts.push('<line x1="' + pad.left + '" y1="' + (pad.top + plotH) + '" x2="' + (W - pad.right) + '" y2="' + (pad.top + plotH) + '" class="okc-axis"/>');
    // Y ticks (left = absolute value, right = cumulative %).
    var tickText = fmtTicks(evenTicks(0, maxVal, 4));
    for (var t = 0; t <= 4; t++) {
      var v = (maxVal * t) / 4;
      var ty = barTop(v);
      parts.push('<text x="' + (pad.left - 6) + '" y="' + (ty + 4) + '" text-anchor="end" class="okc-tick">' + escapeXml(tickText[t]) + '</text>');
      parts.push('<line x1="' + pad.left + '" y1="' + ty + '" x2="' + (pad.left + 4) + '" y2="' + ty + '" class="okc-axis"/>');
      var pctY = cumY(t / 4);
      parts.push('<text x="' + (W - pad.right + 6) + '" y="' + (pctY + 4) + '" class="okc-tick">' + escapeXml(Math.round((t / 4) * 100) + '%') + '</text>');
      parts.push('<line x1="' + (W - pad.right - 4) + '" y1="' + pctY + '" x2="' + (W - pad.right) + '" y2="' + pctY + '" class="okc-axis"/>');
    }
    // 80% guide.
    var y80 = cumY(0.8);
    parts.push('<line x1="' + pad.left + '" y1="' + y80.toFixed(1) + '" x2="' + (W - pad.right) + '" y2="' + y80.toFixed(1) + '" stroke="var(--text-soft)" stroke-width="1" stroke-dasharray="3 4" class="okc-pareto-80"/>');
    parts.push('<text x="' + (W - pad.right - 6) + '" y="' + (y80 - 4) + '" text-anchor="end" class="okc-pareto-80-label" fill="var(--text-soft)">80%</text>');
    // Bars + cumulative line points.
    var lineCoords = [];
    rows.forEach(function (r, i) {
      var v = Math.max(0, +r.value || 0);
      var color = palette[r.color] || palette.accent;
      var bx = pad.left + barGap + i * (barW + barGap);
      var by = barTop(v);
      var bh = pad.top + plotH - by;
      var payload = JSON.stringify({
        label: r.label || ('row ' + (i + 1)),
        kv: [
          { k: 'value', v: fmtReading(v) },
          { k: 'cumulative', v: Math.round(cumPct[i] * 100) + '%' }
        ]
      });
      parts.push('<rect x="' + bx.toFixed(1) + '" y="' + by.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + bh.toFixed(1) + '" rx="2" fill="' + color + '" fill-opacity="0.78" class="okc-pareto-bar" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>' + escapeXml((r.label || '') + ' · ' + fmtReading(v) + ' · cum ' + Math.round(cumPct[i] * 100) + '%') + '</title></rect>');
      // Category label below the bar (rotated -30° if many rows).
      var labelX = bx + barW / 2;
      var labelY = pad.top + plotH + 14;
      var labelText = r.label || ('row ' + (i + 1));
      var labelRotate = rows.length > 6 ? ' transform="rotate(-30 ' + labelX.toFixed(1) + ' ' + labelY + ')"' : '';
      var labelAnchor = rows.length > 6 ? 'end' : 'middle';
      parts.push('<text x="' + labelX.toFixed(1) + '" y="' + labelY + '" text-anchor="' + labelAnchor + '"' + labelRotate + ' class="okc-pareto-cat-label">' + escapeXml(labelText) + '</text>');
      lineCoords.push({ x: bx + barW, y: cumY(cumPct[i]) });
    });
    // Cumulative line — starts at the baseline (0%) on the left edge.
    var pathParts = ['M ' + (pad.left).toFixed(1) + ' ' + (pad.top + plotH).toFixed(1)];
    lineCoords.forEach(function (p) {
      pathParts.push('L ' + p.x.toFixed(1) + ' ' + p.y.toFixed(1));
    });
    parts.push('<path d="' + pathParts.join(' ') + '" fill="none" stroke="var(--danger)" stroke-width="2" class="okc-pareto-line"/>');
    lineCoords.forEach(function (p, i) {
      var payload = JSON.stringify({
        label: rows[i].label || '',
        kv: [{ k: 'cumulative', v: Math.round(cumPct[i] * 100) + '%' }]
      });
      parts.push('<circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="3" fill="var(--bg)" stroke="var(--danger)" stroke-width="2" class="okc-pareto-line-dot" tabindex="0" data-hover-payload="' + escapeXml(payload) + '"><title>cum ' + Math.round(cumPct[i] * 100) + '%</title></circle>');
    });
    parts.push('</svg>');
    this.appendChild(document.createRange().createContextualFragment(parts.join('')));
  }

  _attachToolbar() {
    var self = this;
    var chartTitle = self._title || (self._type + '-chart');
    // Order (per user feedback): data-output actions (reset / copy /
    // download) on the left, then a separator, then the chart-side
    // affordances (configure, expand). The separator is a special
    // toolbar entry the visual-tools module recognises.
    __okuVisualTools.makeToolbar(this, [
      {
        title: 'Reset zoom',
        icon: ICON_RESET,
        run: function (btn) { self.resetView(); __okuVisualTools.flash(btn, 'ok', ICON_RESET); }
      },
      {
        title: 'Copy data (TSV)',
        icon: ICON_CLIPBOARD,
        run: function (btn) {
          // Emit one TSV row per data point. Series label first so a
          // multi-series chart is still a single table; spreadsheet
          // tools (Google Sheets, Numbers, Excel) all import TSV
          // directly from clipboard.
          var lines = ['series\tx\ty\tlabel'];
          (self._series || []).forEach(function (s) {
            var sLabel = s.label != null ? String(s.label) : '';
            (s.data || []).forEach(function (p) {
              var pLabel = p.label != null ? String(p.label).replace(/[\t\n\r]+/g, ' ') : '';
              lines.push(sLabel + '\t' + p.x + '\t' + p.y + '\t' + pLabel);
            });
          });
          __okuVisualTools.copyText(btn, lines.join('\n'), ICON_CLIPBOARD);
        }
      },
      {
        title: 'Download as PNG',
        icon: ICON_CAMERA,
        run: function (btn) {
          var svg = self.querySelector('.okc-svg');
          __okuVisualTools.svgToPng(svg, chartTitle)
            .then(function () { __okuVisualTools.flash(btn, 'ok', ICON_CAMERA); })
            .catch(function () { __okuVisualTools.flash(btn, 'fail', ICON_CAMERA); });
        }
      },
      { separator: true },
      {
        title: 'Configure chart',
        icon: ICON_GEAR,
        run: function (btn) { __okuChartConfig.open(self, btn); }
      },
      {
        title: 'Expand to fullscreen',
        icon: ICON_EXPAND,
        run: function () {
          if (!self.parentNode || !window.__okuLightbox) return;
          // Move (not clone) the entire <oku-chart> host into the
          // lightbox so all CSS selectors scoped to `oku-chart .okc-*`
          // keep matching — moving just the SVG breaks edge/node/slice
          // styling because the rules no longer match an oku-chart
          // ancestor. The connectedCallback guard above prevents
          // re-init when the host is reparented. A placeholder takes
          // the host's slot inline so the page layout doesn't
          // collapse; onClose returns the host to its origin.
          var placeholder = document.createComment('okc-fullscreen-placeholder');
          var origInlineMaxHeight = self.style.maxHeight;
          var origInlineMaxWidth  = self.style.maxWidth;
          self.parentNode.insertBefore(placeholder, self);
          self.classList.add('okc-fullscreen');
          __okuLightbox.open(self, {
            title: chartTitle,
            onClose: function () {
              self.classList.remove('okc-fullscreen');
              self.style.maxHeight = origInlineMaxHeight || '';
              self.style.maxWidth  = origInlineMaxWidth  || '';
              if (placeholder.parentNode) {
                placeholder.parentNode.insertBefore(self, placeholder);
                placeholder.parentNode.removeChild(placeholder);
              }
            }
          });
        }
      }
    ]);
  }

  resetView() {
    this._view = Object.assign({}, this._origView);
    this._render();
  }

  _attachPanZoom() {
    var self = this;
    var drag = null;
    var pinch = null;

    function getSvg() { return self.querySelector(':scope > .okc-svg'); }

    // Map a clientX/Y to data coordinates via SVG viewBox.
    function dataAtPointer(clientX, clientY) {
      var svg = getSvg();
      if (!svg) return null;
      var rect = svg.getBoundingClientRect();
      var sxPos = ((clientX - rect.left) / rect.width)  * self._W;
      var syPos = ((clientY - rect.top)  / rect.height) * self._H;
      var pad = self._pad, plotW = self._plotW, plotH = self._plotH, v = self._view;
      // Clamp to plot area
      sxPos = Math.max(pad.left, Math.min(pad.left + plotW, sxPos));
      syPos = Math.max(pad.top,  Math.min(pad.top  + plotH, syPos));
      var xLog = self._xScale === 'log', yLog = self._yScale === 'log';
      var dx, dy;
      if (xLog) {
        var fx = (sxPos - pad.left) / plotW;
        dx = v.xMin * Math.pow(v.xMax / v.xMin, fx);
      } else {
        dx = v.xMin + ((sxPos - pad.left) / plotW) * (v.xMax - v.xMin);
      }
      if (yLog) {
        var fy = (pad.top + plotH - syPos) / plotH;
        dy = v.yMin * Math.pow(v.yMax / v.yMin, fy);
      } else {
        dy = v.yMin + ((pad.top + plotH - syPos) / plotH) * (v.yMax - v.yMin);
      }
      return { dx: dx, dy: dy };
    }

    function zoomAround(pt, factor) {
      if (!pt) return;
      var v = self._view;
      var xLog = self._xScale === 'log', yLog = self._yScale === 'log';
      if (xLog) {
        v.xMin = Math.exp(Math.log(pt.dx) - (Math.log(pt.dx) - Math.log(v.xMin)) * factor);
        v.xMax = Math.exp(Math.log(pt.dx) + (Math.log(v.xMax) - Math.log(pt.dx)) * factor);
      } else {
        v.xMin = pt.dx - (pt.dx - v.xMin) * factor;
        v.xMax = pt.dx + (v.xMax - pt.dx) * factor;
      }
      if (yLog) {
        v.yMin = Math.exp(Math.log(pt.dy) - (Math.log(pt.dy) - Math.log(v.yMin)) * factor);
        v.yMax = Math.exp(Math.log(pt.dy) + (Math.log(v.yMax) - Math.log(pt.dy)) * factor);
      } else {
        v.yMin = pt.dy - (pt.dy - v.yMin) * factor;
        v.yMax = pt.dy + (v.yMax - pt.dy) * factor;
      }
      self._render();
    }

    // Wheel zoom — preventDefault to stop page scroll over the chart.
    this.addEventListener('wheel', function (e) {
      if (e.target.closest('.okt-bar, .okc-legend-chip')) return;
      e.preventDefault();
      var factor = e.deltaY > 0 ? 1.12 : (1 / 1.12);
      zoomAround(dataAtPointer(e.clientX, e.clientY), factor);
    }, { passive: false });

    // Drag pan.
    this.addEventListener('mousedown', function (e) {
      if (e.button !== 0) return;
      if (e.target.closest('.okt-bar, .okc-legend-chip, .okc-dot, .okc-point-label')) return;
      var svg = getSvg(); if (!svg) return;
      drag = {
        startClientX: e.clientX,
        startClientY: e.clientY,
        startView: Object.assign({}, self._view),
        rect: svg.getBoundingClientRect(),
      };
      svg.style.cursor = 'grabbing';
      bindDrag();
      e.preventDefault();
    });
    function onMove(e) {
      if (!drag) return;
      var dxPx = e.clientX - drag.startClientX;
      var dyPx = e.clientY - drag.startClientY;
      var v0 = drag.startView, v = self._view;
      var xLog = self._xScale === 'log', yLog = self._yScale === 'log';
      // Convert pixel delta to data delta using the original view range.
      if (xLog) {
        var fx = -dxPx / drag.rect.width;
        var rx = Math.pow(v0.xMax / v0.xMin, fx);
        v.xMin = v0.xMin * rx; v.xMax = v0.xMax * rx;
      } else {
        var dxData = (dxPx / drag.rect.width) * (v0.xMax - v0.xMin);
        v.xMin = v0.xMin - dxData; v.xMax = v0.xMax - dxData;
      }
      if (yLog) {
        var fy = dyPx / drag.rect.height;
        var ry = Math.pow(v0.yMax / v0.yMin, fy);
        v.yMin = v0.yMin * ry; v.yMax = v0.yMax * ry;
      } else {
        var dyData = (dyPx / drag.rect.height) * (v0.yMax - v0.yMin);
        v.yMin = v0.yMin + dyData; v.yMax = v0.yMax + dyData;
      }
      self._render();
    }
    function onUp() {
      if (drag) {
        drag = null;
        var svg = getSvg();
        if (svg) svg.style.cursor = 'grab';
      }
      releaseDrag();
    }
    // Bound on press, released on release. Permanent, this was one
    // mousemove and one mouseup per zoomable chart on the page — ten of
    // each on this repo's own charts page, all of them running on every
    // pointer move for the life of the document, and all of them holding
    // a chart the reconfigure popover may since have replaced.
    function bindDrag() {
      document.addEventListener('mousemove', onMove);
      document.addEventListener('mouseup',   onUp);
    }
    function releaseDrag() {
      document.removeEventListener('mousemove', onMove);
      document.removeEventListener('mouseup',   onUp);
    }

    // Touch — single finger pan, two finger pinch zoom.
    this.addEventListener('touchstart', function (e) {
      var svg = getSvg(); if (!svg) return;
      if (e.touches.length === 1) {
        drag = {
          startClientX: e.touches[0].clientX,
          startClientY: e.touches[0].clientY,
          startView: Object.assign({}, self._view),
          rect: svg.getBoundingClientRect(),
        };
      } else if (e.touches.length === 2) {
        var t1 = e.touches[0], t2 = e.touches[1];
        var midX = (t1.clientX + t2.clientX) / 2;
        var midY = (t1.clientY + t2.clientY) / 2;
        var dx = t1.clientX - t2.clientX, dy = t1.clientY - t2.clientY;
        pinch = {
          startDist: Math.sqrt(dx * dx + dy * dy),
          mid: { clientX: midX, clientY: midY },
          startView: Object.assign({}, self._view),
        };
        drag = null;
      }
    }, { passive: true });
    this.addEventListener('touchmove', function (e) {
      if (pinch && e.touches.length === 2) {
        var t1 = e.touches[0], t2 = e.touches[1];
        var dx = t1.clientX - t2.clientX, dy = t1.clientY - t2.clientY;
        var dist = Math.sqrt(dx * dx + dy * dy);
        var factor = pinch.startDist / dist;
        self._view = Object.assign({}, pinch.startView);
        zoomAround(dataAtPointer(pinch.mid.clientX, pinch.mid.clientY), factor);
        e.preventDefault();
      } else if (drag && e.touches.length === 1) {
        onMove(e.touches[0]);
        e.preventDefault();
      }
    }, { passive: false });
    this.addEventListener('touchend', function () { drag = null; pinch = null; });

    // Double-click resets.
    this.addEventListener('dblclick', function (e) {
      if (e.target.closest('.okt-bar, .okc-legend-chip')) return;
      self.resetView();
    });

    var svg = getSvg();
    if (svg) svg.style.cursor = 'grab';
  }

  _wireInteractivity() {
    var self = this;

    /* Hover tooltip — one shared element per chart, lazily created.
       The persistent close button sits in the top-right; CSS hides
       it unless the tooltip is `.pinned`. Clicking it unpins (same
       path as the Escape key handler at the bottom of this
       function). */
    function ensureTip() {
      var t = self.querySelector(':scope > .okc-tooltip');
      if (t) return t;
      t = document.createElement('div');
      t.className = 'okc-tooltip';
      t.setAttribute('role', 'tooltip');
      t.setAttribute('aria-hidden', 'true');
      var closeBtn = document.createElement('button');
      closeBtn.type = 'button';
      closeBtn.className = 'okc-tt-close';
      closeBtn.setAttribute('aria-label', okuT('Close tooltip'));
      closeBtn.setAttribute('title', okuT('Close (Esc)'));
      closeBtn.textContent = '×'; // ×
      closeBtn.addEventListener('click', function (ev) {
        ev.stopPropagation();
        unpinAny();
      });
      t.appendChild(closeBtn);
      self.appendChild(t);
      return t;
    }
    /* Place the (position: fixed) tooltip at viewport coords
       (anchorX, anchorY) but clamp it to stay inside the viewport.
       The tooltip's CSS transform is translate(-50%, -100%) so the
       requested point ends up at the centre-bottom of the box.
       We re-measure post-paint so the clamp uses the tooltip's
       actual width / height after the content swap. Without clamp,
       anchors near the viewport's right / top edges push the
       tooltip off-screen — the user has reported both. */
    function placeTooltipAt(tip, anchorX, anchorY) {
      __okuPlaceTooltipAt(tip, anchorX, anchorY);
    }
    /* Reposition a tooltip to track its anchor's current viewport
       position. Used by the global scroll/resize handler so a tip
       opened when the page is at scrollY=0 keeps appearing next
       to the same data point after the reader scrolls. */
    function placeTooltipAtAnchor(tip, anchor, anchorOffset) {
      if (!anchor || !anchor.isConnected) return;
      var r = anchor.getBoundingClientRect();
      var ax = r.left + r.width / 2;
      var ay = r.top - (anchorOffset || 8);
      placeTooltipAt(tip, ax, ay);
    }
    // Global listener — keep every visible tooltip pinned to its
    // anchor element while the reader scrolls or resizes. Without
    // this, position:fixed tooltips appear glued to the viewport
    // and drift away from the chart they describe.
    if (!window.__okuTipScrollWired) {
      window.__okuTipScrollWired = true;
      var rafPending = false;
      function repositionAll() {
        rafPending = false;
        document.querySelectorAll('.okc-tooltip.visible').forEach(function (tip) {
          var anchor = tip.__okuAnchor;
          if (!anchor) return;
          placeTooltipAtAnchor(tip, anchor, tip.__okuAnchorOffset || 8);
        });
      }
      function schedule() {
        if (rafPending) return;
        rafPending = true;
        requestAnimationFrame(repositionAll);
      }
      window.addEventListener('scroll', schedule, true);
      window.addEventListener('resize', schedule);
    }
    function rebuildTipBody(tip, innerHtml) {
      // Replace the tooltip body without clobbering the persistent
      // close button. Anything inside `.okc-tt-body` is volatile;
      // siblings (the close button) survive.
      var body = tip.querySelector(':scope > .okc-tt-body');
      if (!body) {
        body = document.createElement('div');
        body.className = 'okc-tt-body';
        tip.insertBefore(body, tip.firstChild);
      }
      body.innerHTML = innerHtml;
    }
    // One tooltip element, three writers: the Cartesian dot path just
    // below, the per-mark anchors further down, and the vertical cursor a
    // dozen renderers wire. Whoever showed it owns it, and only its owner
    // may hide it.
    //
    // Without the rule the cursor's own guard deleted readings it never
    // wrote. Measured on beeswarm, bump and horizon: hovering a mark
    // built the right tooltip — "Berlin · 2020 rank #1 value 80" — and
    // it never became visible, because `_wireGenericVerticalCursor`
    // calls `_hideCursorTip()` on the same branch where it hides its own
    // line: the mousemove that falls outside the plot band, on either
    // axis. A data mark can sit outside the band its own chart declares.
    // Measured in viewBox units, against the band the cursor line spans:
    // beeswarm's leftmost dot at x=22 and horizon's first hit rect at
    // x=65 are left of `pad.left`, and bump's top dot at y=34 is above a
    // band top of 36 — the cursor line is `hidden` at each of those three
    // points and `visible` at the middle of the same plot.
    //
    // Whether the renderer registered a `seriesLookup` does not enter
    // into it: that is read on the IN-band branch, so bump and horizon
    // have one and still never got to use it here.
    //
    // The dot path claims ownership too, and it is the reason this is
    // declared here rather than beside the anchors that found the bug: a
    // rule covering two of three writers is a rule with a new asymmetry
    // in it, where a `.okc-dot` reading is still the cursor's to delete.
    var tipOwner = null;
    function showTip(dot) {
      // A pinned reading is the reader's. The dot path predates pinning
      // entirely — dots could not pin, so nothing it did could disturb a
      // pin — and that stopped being true once the cursor's reading
      // became pinnable, because the pointer sits ON a dot while the
      // cursor's cross-series readout is what the reader pinned.
      if (pinnedAnchor || pinnedFree) return;
      tipOwner = 'dot';
      var tip = ensureTip();
      var seriesLbl = dot.getAttribute('data-series-label') || '';
      var pointLbl  = dot.getAttribute('data-point-label')  || '';
      var x = dot.getAttribute('data-x');
      var y = dot.getAttribute('data-y');
      var html = '';
      if (seriesLbl) html += '<div class="okc-tt-series">' + escapeXml(seriesLbl) + '</div>';
      if (pointLbl)  html += '<div class="okc-tt-label">'  + escapeXml(pointLbl)  + '</div>';
      html += '<div class="okc-tt-coords">(' + fmtReading(parseFloat(x)) + ', ' + fmtReading(parseFloat(y)) + ')</div>';
      // The dot's reading is holdable now, so it says so. On a chart
      // that also wires a cursor this reading is replaced by the
      // cursor's on the next mousemove and the offer carries over
      // unchanged; on one that does not -- `quadrant` is the only
      // shipped example -- this was the one reading in the kit a reader
      // could see and had no way to keep.
      html += '<span class="okc-tt-pin-hint">' + escapeXml(okuT('click to pin')) + '</span>';
      rebuildTipBody(tip, html);
      tip.setAttribute('aria-hidden', 'false');
      // `position: fixed` tooltip — anchor at viewport coords so the
      // tip lands consistently whether it lives inside the chart
      // host or temporarily inside the lightbox content (chart
      // fullscreen). Viewport-clamped so the box stays on-screen
      // even at the rightmost / topmost extents of the plot.
      var dotRect = dot.getBoundingClientRect();
      placeTooltipAt(tip, dotRect.left + dotRect.width / 2, dotRect.top - 8);
      tip.__okuAnchor = dot;
      tip.__okuAnchorOffset = 8;
      tip.classList.add('visible');
    }
    function hideTip() {
      // The half that was actually losing the pin: leaving a dot hid
      // the tooltip whoever owned it. Measured on scatter — the click
      // pinned, and moving the pointer off the dot took the pinned
      // reading down with it.
      if (pinnedAnchor || pinnedFree) return;
      tipOwner = null;
      var tip = self.querySelector(':scope > .okc-tooltip');
      if (tip) { tip.classList.remove('visible'); tip.setAttribute('aria-hidden', 'true'); }
    }
    /* Bidirectional hover/focus: a dot and its inline label share a
       data-point-key. Either being hovered or focused adds .hovered to
       both, so the user can hover the label and see the dot react (and
       vice versa) — a small detail signaling we take UX seriously. */
    function setHover(key, on) {
      if (!key) return;
      self.querySelectorAll('[data-point-key="' + key + '"]').forEach(function (el) {
        el.classList.toggle('hovered', on);
      });
    }
    // `:focus-visible`, not `focus`. A mouse click focuses a dot too,
    // and on a Cartesian chart the tooltip the reader is looking at when
    // they click is the CURSOR's cross-series readout — which says
    // "click to pin". Showing the dot's own reading from the click's
    // focus event swapped that readout for a single point's coordinates
    // and left `tipOwner` on the anchor, so the click that followed
    // found a tooltip nobody had offered to pin and pinned nothing.
    // Measured on scatter: 'Engineering cost ≈ 4 / Showstoppers + High
    // 9' became 'Showstoppers + High / H3 / (4, 9)' between the mouse
    // going down and coming up. Keyboard focus still shows the dot —
    // that is what `:focus-visible` is for, and it is the same rule the
    // filepath chip's card controller already follows.
    function focusShowsTip(el) { return !el.matches || el.matches(':focus-visible'); }
    this.querySelectorAll('.okc-dot').forEach(function (dot) {
      var key = dot.getAttribute('data-point-key');
      dot.addEventListener('mouseenter', function () { setHover(key, true);  showTip(dot); });
      dot.addEventListener('mouseleave', function () { setHover(key, false); hideTip();   });
      dot.addEventListener('focus',      function () {
        if (!focusShowsTip(dot)) return;
        setHover(key, true); showTip(dot);
      });
      dot.addEventListener('blur',       function () { setHover(key, false); hideTip();   });
    });
    this.querySelectorAll('.okc-point-label').forEach(function (label) {
      var key = label.getAttribute('data-point-key');
      label.addEventListener('mouseenter', function () {
        setHover(key, true);
        var dot = self.querySelector('.okc-dot[data-point-key="' + key + '"]');
        if (dot) showTip(dot);
      });
      label.addEventListener('mouseleave', function () { setHover(key, false); hideTip(); });
      label.addEventListener('focus', function () {
        if (!focusShowsTip(label)) return;
        setHover(key, true);
        var dot = self.querySelector('.okc-dot[data-point-key="' + key + '"]');
        if (dot) showTip(dot);
      });
      label.addEventListener('blur', function () { setHover(key, false); hideTip(); });
    });

    /* Legend chip — click toggles `.dim` on the matching
       <g class="okc-series"> so the user can mute series visually.

       Modifier+click (Cmd on Mac, Ctrl elsewhere) solos: only the
       clicked series stays visible, every other series is dimmed.
       A second modifier+click on the same chip (when it's the only
       un-dimmed series) restores ALL series. Useful when a chart
       has many series and the reader wants to focus on one without
       individually muting the rest. */
    function setSeriesDim(idx, dim) {
      var chip = self.querySelector('.okc-legend-chip[data-series-idx="' + idx + '"]');
      var series = self.querySelector('.okc-series[data-series-idx="' + idx + '"]');
      if (series) series.classList.toggle('dim', dim);
      if (chip) {
        chip.classList.toggle('off', dim);
        chip.setAttribute('aria-pressed', dim ? 'true' : 'false');
      }
    }
    function toggleSeries(chip) {
      var idx = chip.getAttribute('data-series-idx');
      var series = self.querySelector('.okc-series[data-series-idx="' + idx + '"]');
      if (!series) return;
      setSeriesDim(idx, !series.classList.contains('dim'));
    }
    function soloSeries(idx) {
      // If `idx` is already the only visible series, restore all.
      var allChips = self.querySelectorAll('.okc-legend-chip[data-series-idx]');
      var visibleIdxs = [];
      allChips.forEach(function (c) {
        var i = c.getAttribute('data-series-idx');
        var s = self.querySelector('.okc-series[data-series-idx="' + i + '"]');
        if (s && !s.classList.contains('dim')) visibleIdxs.push(i);
      });
      var alreadySolo = visibleIdxs.length === 1 && visibleIdxs[0] === idx;
      allChips.forEach(function (c) {
        var i = c.getAttribute('data-series-idx');
        setSeriesDim(i, alreadySolo ? false : i !== idx);
      });
    }
    /* Hover highlight — putting a pointer on a legend entry
       emphasizes the matching series. (Earlier behaviour dimmed
       the rest, which made the reader's eye track the change-points
       instead of the target; flipped to emphasis-only via CSS in
       chrome.css's `.okc-legend-hovering` rules.) */
    function setHoverHighlight(idx) {
      self.classList.toggle('okc-legend-hovering', idx != null);
      self.setAttribute('data-legend-hover', idx == null ? '' : String(idx));
    }
    this.querySelectorAll('.okc-legend-chip').forEach(function (chip) {
      chip.setAttribute('aria-pressed', 'false');
      chip.addEventListener('click', function (e) {
        if (e.metaKey || e.ctrlKey) {
          e.preventDefault();
          soloSeries(chip.getAttribute('data-series-idx'));
        } else {
          toggleSeries(chip);
        }
      });
      chip.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          if (e.metaKey || e.ctrlKey) {
            soloSeries(chip.getAttribute('data-series-idx'));
          } else {
            toggleSeries(chip);
          }
        }
      });
      chip.addEventListener('mouseenter', function () { setHoverHighlight(chip.getAttribute('data-series-idx')); });
      chip.addEventListener('mouseleave', function () { setHoverHighlight(null); });
      chip.addEventListener('focus', function () { setHoverHighlight(chip.getAttribute('data-series-idx')); });
      chip.addEventListener('blur',  function () { setHoverHighlight(null); });
      // Tooltip hint so first-time users know the modifier exists.
      var prevTitle = chip.getAttribute('title') || '';
      if (!prevTitle.includes('solo')) {
        chip.setAttribute('title', (prevTitle ? prevTitle + ' · ' : '') + 'click toggles · ' + (navigator.platform.toLowerCase().includes('mac') ? '⌘' : 'Ctrl') + '+click solos');
      }
    });

    /* Legend interactivity for non-Cartesian charts. Each legend item
       carries an index attribute (`data-slice-idx` for donut/pie,
       `data-segment-idx` for waffle, `data-series-idx` for radar)
       and toggling adds `.okc-hidden` to every matching shape. CSS
       collapses opacity / pointer events for hidden shapes so the
       reader can mute parts of the breakdown without re-rendering. */
    function wireNonCartesianLegend(legendSel, idxAttr, targetSel) {
      var items = self.querySelectorAll(legendSel);
      function setHidden(idx, hidden) {
        var item = self.querySelector(legendSel + '[' + idxAttr + '="' + CSS.escape(idx) + '"]');
        var targets = self.querySelectorAll(targetSel + '[' + idxAttr + '="' + CSS.escape(idx) + '"]');
        targets.forEach(function (t) { t.classList.toggle('okc-hidden', hidden); });
        if (item) {
          item.classList.toggle('okc-legend-off', hidden);
          item.setAttribute('aria-pressed', hidden ? 'true' : 'false');
        }
      }
      function getIdx(item) { return item.getAttribute(idxAttr); }
      function solo(idx) {
        // Already solo? Restore all.
        var visibleIdxs = [];
        items.forEach(function (it) {
          var i = getIdx(it);
          var targets = self.querySelectorAll(targetSel + '[' + idxAttr + '="' + CSS.escape(i) + '"]');
          if (!targets.length) return;
          if (!targets[0].classList.contains('okc-hidden')) visibleIdxs.push(i);
        });
        var alreadySolo = visibleIdxs.length === 1 && visibleIdxs[0] === idx;
        items.forEach(function (it) {
          var i = getIdx(it);
          setHidden(i, alreadySolo ? false : i !== idx);
        });
      }
      items.forEach(function (legendItem) {
        function toggle() {
          var idx = legendItem.getAttribute(idxAttr);
          if (idx == null) return;
          var targets = self.querySelectorAll(targetSel + '[' + idxAttr + '="' + CSS.escape(idx) + '"]');
          if (!targets.length) return;
          setHidden(idx, !targets[0].classList.contains('okc-hidden'));
        }
        function setHover(on) {
          var idx = legendItem.getAttribute(idxAttr);
          self.classList.toggle('okc-legend-hovering', on);
          self.setAttribute('data-legend-hover-attr', idxAttr);
          self.setAttribute('data-legend-hover', on ? (idx || '') : '');
        }
        legendItem.addEventListener('click', function (e) {
          if (e.metaKey || e.ctrlKey) { e.preventDefault(); solo(getIdx(legendItem)); }
          else toggle();
        });
        legendItem.addEventListener('keydown', function (e) {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            if (e.metaKey || e.ctrlKey) solo(getIdx(legendItem));
            else toggle();
          }
        });
        legendItem.addEventListener('mouseenter', function () { setHover(true); });
        legendItem.addEventListener('mouseleave', function () { setHover(false); });
        legendItem.addEventListener('focus', function () { setHover(true); });
        legendItem.addEventListener('blur',  function () { setHover(false); });
      });
    }
    wireNonCartesianLegend('.okc-donut-legend',  'data-slice-idx',   '.okc-slice');
    wireNonCartesianLegend('.okc-waffle-legend', 'data-segment-idx', '.okc-waffle-cell');
    wireNonCartesianLegend('.okc-radar-legend',  'data-series-idx',  '.okc-radar-series');

    /* Rich-tooltip wiring for non-dot chart shapes. Reads the data
       payload from the element's own attributes (label, value, share,
       series) — each renderer below tags its shapes accordingly. The
       tooltip element is the same .okc-tooltip the dot-tip uses, so
       only one tip is visible at a time. */
    // Click-pinned anchor state. When set, hover-leave does NOT
    // hide the tooltip; only another click (on the same anchor or
    // anywhere outside) unpins it. Lets readers select tooltip
    // text or follow values without the popup auto-closing.
    var pinnedAnchor = null;
    // A reading with no anchor element can be pinned too, and it needs a
    // flag of its own because there is nothing for `pinnedAnchor` to
    // hold and nothing to carry `.okc-pinned`. Two writers are in that
    // position: the vertical cursor, which places its tooltip at a
    // coordinate rather than against an element, and the Cartesian dot
    // path on a chart that wires no cursor, where the dot's own reading
    // is the one on screen — `quadrant` is the only shipped example.
    //
    // For the cursor the frozen line is the indicator the mark's class
    // would be: pinning makes `_tipPinned` true, every cursor already
    // returns early on that, and the line stops tracking at the same
    // moment the reading does.
    //
    // Measured before this: the cursor's tooltip renders "click to pin"
    // like every other tooltip in the kit, and on density and bump a
    // click pinned nothing and moving the pointer away took the reading
    // down. Two of the three writers that print that hint honoured it —
    // the anchor path through `rich()`, and the div bar chart through
    // its own handler — and this one printed it into five call sites
    // with no click bound anywhere.
    var pinnedFree = false;
    var cursorReading = null;
    // Expose tip-pinned state to other methods on the instance —
    // cursor-driven charts (ridgeline, sparkline) check this before
    // overwriting the pinned tooltip content with the cursor's
    // payload.
    Object.defineProperty(self, '_tipPinned', {
      configurable: true,
      get: function () { return !!pinnedAnchor || pinnedFree; }
    });
    // Cursor-driven update path used by _wireRidgelineCursor /
    // _wireSparklineCursor — render a payload near the screen
    // coordinates (clientX/Y) without binding to a DOM anchor.
    self._showCursorTip = function (payload, sx, sy) {
      if (pinnedAnchor || pinnedFree) return;
      tipOwner = 'cursor';
      // Kept so the host's click has something to pin. Guarding here as
      // well as at the call sites is deliberate: five renderers reach
      // this and only some of them test `_tipPinned` first.
      cursorReading = payload;
      var tip = ensureTip();
      var html = '';
      if (payload.label) html += '<div class="okc-tt-label">' + escapeXml(payload.label) + '</div>';
      if (payload.kv && payload.kv.length) {
        html += '<dl class="okc-tt-kv">';
        payload.kv.forEach(function (row) {
          html += '<dt>' + escapeXml(row.k) + '</dt><dd>' + escapeXml(row.v) + '</dd>';
        });
        html += '</dl>';
      }
      if (payload.footer) html += '<div class="okc-tt-coords">' + escapeXml(payload.footer) + '</div>';
      html += '<span class="okc-tt-pin-hint">' + escapeXml(okuT('click to pin')) + '</span>';
      rebuildTipBody(tip, html);
      tip.setAttribute('aria-hidden', 'false');
      placeTooltipAt(tip, sx, sy - 8);
      tip.classList.add('visible');
    };
    self._hideCursorTip = function () {
      if (pinnedAnchor || pinnedFree) return;
      // Not the cursor's to hide. The anchor path clears the owner from
      // its own mouseleave, so this is not sticky: move off the mark and
      // `hideRich` takes the tooltip down.
      if (tipOwner !== 'cursor') return;
      tipOwner = null;
      var tip = self.querySelector(':scope > .okc-tooltip');
      if (tip) { tip.classList.remove('visible'); tip.setAttribute('aria-hidden', 'true'); }
    };
    function showRich(anchor, payload) {
      // A pinned reading is the reader's, whichever path pinned it.
      // Without this, hovering any mark overwrote a pinned cursor
      // reading in place while the cursor line stayed frozen elsewhere.
      if (pinnedFree) return;
      var tip = ensureTip();
      var html = '';
      if (payload.series) html += '<div class="okc-tt-series">' + escapeXml(payload.series) + '</div>';
      if (payload.label)  html += '<div class="okc-tt-label">'  + escapeXml(payload.label)  + '</div>';
      if (payload.kv && payload.kv.length) {
        html += '<dl class="okc-tt-kv">';
        payload.kv.forEach(function (row) {
          html += '<dt>' + escapeXml(row.k) + '</dt><dd>' + escapeXml(row.v) + '</dd>';
        });
        html += '</dl>';
      }
      if (payload.footer) html += '<div class="okc-tt-coords">' + escapeXml(payload.footer) + '</div>';
      // A mark whose gesture is already spoken for makes no pin offer.
      // A network node is DRAGGED, and the drag takes the pointer with
      // it: `_wireNetworkDrag` calls `svg.setPointerCapture` on
      // pointerdown, so every event after that goes to the SVG and the
      // node never sees a mousedown, a mouseup or a click. Measured —
      // `elementFromPoint` names the node's own `<circle>` and the click
      // arrives at `svg.okc-svg`, with capture-phase listeners on the
      // node group recording nothing at all. The pin could never fire,
      // and printing the offer anyway is the kit telling a reader to do
      // something that does nothing.
      if (payload.pinnable !== false) html += '<span class="okc-tt-pin-hint">' + escapeXml(okuT('click to pin')) + '</span>';
      rebuildTipBody(tip, html);
      tip.setAttribute('aria-hidden', 'false');
      // Viewport-relative + clamped position (tooltip is
      // `position: fixed`). Robust across "tooltip in chart host"
      // and "tooltip moved into lightbox content during chart-
      // fullscreen" paths, and never leaks past the viewport edges.
      var aRect = anchor.getBoundingClientRect();
      placeTooltipAt(tip, aRect.left + aRect.width / 2, aRect.top - 8);
      tip.__okuAnchor = anchor;
      tip.__okuAnchorOffset = 8;
      tip.classList.add('visible');
      tipOwner = 'anchor';
    }
    function hideRich(force) {
      if (pinnedAnchor && !force) return;
      var tip = self.querySelector(':scope > .okc-tooltip');
      if (tip) {
        tip.classList.remove('visible', 'pinned');
        tip.setAttribute('aria-hidden', 'true');
      }
      tipOwner = null;
    }
    function pinRich(anchor, payload) {
      // Pinning is exclusive — one reading is held at a time, so taking
      // a mark releases the cursor's. This runs BEFORE showRich's guard
      // above would refuse the call.
      pinnedFree = false;
      // Drop the pinned-marker from any previous pin before applying
      // the new one — keeps a single "selected" indicator across the
      // chart at any time.
      self.querySelectorAll('.okc-pinned').forEach(function (el) { el.classList.remove('okc-pinned'); });
      pinnedAnchor = anchor;
      anchor.classList.add('okc-pinned');
      showRich(anchor, payload);
      var tip = self.querySelector(':scope > .okc-tooltip');
      if (tip) tip.classList.add('pinned');
    }
    function unpinRich() {
      self.querySelectorAll('.okc-pinned').forEach(function (el) { el.classList.remove('okc-pinned'); });
      pinnedAnchor = null;
      hideRich(true);
    }
    function pinFree() {
      pinnedFree = true;
      var tip = self.querySelector(':scope > .okc-tooltip');
      if (!tip) return;
      tip.classList.add('pinned');
      // The pin takes focus, because Escape is advertised on the close
      // button's own title and the host's keydown only fires when focus
      // is inside the host. The anchor path gets that for free — a click
      // focuses the mark, which carries `tabindex` — and a cursor pin
      // has no anchor: an `<svg>` is not focusable, so the click focused
      // nothing and Escape went to the document. Measured: the reading
      // stayed pinned and the key did nothing.
      var close = tip.querySelector('.okc-tt-close');
      if (close) close.focus({ preventScroll: true });
    }
    function unpinAny() {
      // Whichever pin is up. The close button used to call `unpinRich`
      // unconditionally, which clears `pinnedAnchor` and not
      // `pinnedFree` — so on a cursor pin it hid the tooltip and left
      // `_tipPinned` true forever, and every cursor returns early on
      // that. Measured: click the ×, and the chart never answers the
      // pointer again. A control that silently stops the figure is worse
      // than one that does nothing.
      if (pinnedFree) unpinFree();
      else if (pinnedAnchor) unpinRich();
    }
    function unpinFree() {
      // Takes the reading down itself rather than delegating to
      // `_hideCursorTip`, which declines unless the CURSOR owns the
      // tooltip — an owner check that exists for a different purpose.
      // Releasing a dot's pin therefore left the reading on screen, and
      // it passed in isolation only because the mouseleave that follows
      // a click sometimes hid it first. The full suite caught it and a
      // single-module run did not.
      pinnedFree = false;
      tipOwner = null;
      var tip = self.querySelector(':scope > .okc-tooltip');
      if (tip) {
        tip.classList.remove('pinned', 'visible');
        tip.setAttribute('aria-hidden', 'true');
      }
    }
    function rich(selector, payloadFn) {
      self.querySelectorAll(selector).forEach(function (el) {
        el.addEventListener('mouseenter', function () {
          if (pinnedAnchor && pinnedAnchor !== el) return;
          showRich(el, payloadFn(el));
        });
        el.addEventListener('mouseleave', function () {
          if (pinnedAnchor === el) return;
          hideRich();
        });
        el.addEventListener('focus',      function () { showRich(el, payloadFn(el)); });
        el.addEventListener('blur',       function () {
          if (pinnedAnchor === el) return;
          hideRich();
        });
        el.addEventListener('click', function (ev) {
          ev.stopPropagation();
          if (pinnedAnchor === el) {
            unpinRich();
          } else {
            pinRich(el, payloadFn(el));
          }
        });
      });
    }
    // Outside-click + Escape unpin handlers (host-scoped).
    self.addEventListener('click', function (ev) {
      if (pinnedFree) { unpinFree(); return; }
      if (pinnedAnchor) {
        // Bubble guard — only unpin when the click landed somewhere
        // OTHER than the pinned anchor (the rich handler already
        // stops the anchor's own click from reaching here).
        if (!pinnedAnchor.contains(ev.target)) unpinRich();
        return;
      }
      // Nothing pinned, and the reading on screen has no anchor to take
      // the click, so the host takes it. A `rich()` mark's click never
      // arrives here — that path stops propagation before it can — and
      // the owner is checked rather than merely "something is visible",
      // so a click on empty plot does not pin a reading an anchor put
      // there and the pointer has since left.
      if (tipOwner === 'dot' || (tipOwner === 'cursor' && cursorReading)) pinFree();
    });
    self.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape') unpinAny();
    });
    // Donut slices — label, value, share-of-total.
    rich('.okc-slice', function (el) {
      var label = el.getAttribute('data-slice-label') || '';
      var value = +el.getAttribute('data-slice-value') || 0;
      var share = +el.getAttribute('data-slice-share') || 0;
      var total = +el.getAttribute('data-slice-total') || 0;
      return {
        label: label,
        kv: [
          { k: 'value', v: fmtReading(value) },
          { k: 'share', v: Math.round(share * 100) + '%' }
        ],
        footer: 'of ' + fmtReading(total)
      };
    });
    // Treemap cells — already tagged from renderer.
    rich('.okc-treemap-cell rect', function (el) {
      var label = el.getAttribute('data-cell-label') || '';
      var value = +el.getAttribute('data-cell-value') || 0;
      var share = +el.getAttribute('data-cell-share') || 0;
      return {
        label: label,
        kv: [
          { k: 'value', v: fmtReading(value) },
          { k: 'share', v: Math.round(share * 100) + '%' }
        ]
      };
    });
    // Funnel bands — stage value, share-of-first, drop-off to next.
    rich('.okc-funnel-band', function (el) {
      var label = el.getAttribute('data-stage-label') || '';
      var value = +el.getAttribute('data-stage-value') || 0;
      var share = +el.getAttribute('data-stage-share') || 0;
      var dropPct = el.getAttribute('data-stage-drop');
      var kv = [
        { k: 'value', v: fmtReading(value) },
        { k: 'share', v: Math.round(share * 100) + '%' }
      ];
      if (dropPct !== null) kv.push({ k: 'drop-off', v: dropPct + '%' });
      return { label: label, kv: kv };
    });
    // Histogram bins, heatmap cells, waffle units — generic
    // data-hover-payload attribute carrying pre-built JSON. Keeps
    // future chart types cheap to instrument.
    rich('[data-hover-payload]', function (el) {
      try { return JSON.parse(el.getAttribute('data-hover-payload')); }
      catch (e) { return { label: el.getAttribute('data-hover-payload') }; }
    });
  }
}
__okuDefine('oku-chart', OkuChart);

/* ============ .bar-chart hover enhancer ============ *
 * bar / stacked-bar / grouped-bar charts render via renderer.js as
 * <div class="bar-chart"> (single) or <div class="bar-chart-multi">
 * (stacked/grouped) — outside the <oku-chart> custom-element
 * lifecycle. This enhancer attaches the same rich tooltip to those
 * DIV-based charts by walking .bar-fill elements and reading their
 * data-hover-payload JSON.
 * --------------------------------------------------------------------- */
/* Same viewport-clamped placement as OkuChart's tooltip — exposed
   at module scope so the bar enhancer (and any future DIV-based
   chart family) can use it without re-implementing the clamp math.
   The tooltip is `position: fixed`, so left/top are VIEWPORT coords,
   not document coords. */
/* Write a VIEWPORT coordinate onto a `position: fixed` element.
 *
 * Fixed positioning is relative to the viewport, so the two are normally
 * the same number and every site below used to assign it directly. They
 * stop being the same number the moment the element sits inside a zoomed
 * subtree: the reader's text scale is `zoom` on `main` (see "Reader text
 * scale"), a length written into `left` is interpreted in the zoomed
 * coordinate space, and the coordinate being written was read out of
 * `getBoundingClientRect()` — which reports client space. At 1.5 a
 * tooltip anchored to a bar 600px across the page landed 300px past it.
 *
 * Dividing by the element's zoom converts client space back to the
 * space the style is read in. Outside a zoomed subtree it is 1 and this
 * is the assignment it replaced.
 *
 * The other half: "fixed is relative to the viewport" stops being true
 * inside an ancestor that establishes a containing block for fixed
 * descendants, and the expanded figure's pan/zoom stage is a transform.
 * A chart's reading written in viewport coordinates there landed at the
 * stage's origin plus the coordinate times the stage's scale: 8px off at
 * fit, off the screen after two zoom steps. So the coordinate is taken
 * into that box's frame, origin and scale both. */
function __okuSetFixedPos(el, x, y) {
  var cb = __okuFixedContainer(el), ox = 0, oy = 0, k = 1, zcb = 1;
  if (cb) {
    var r = cb.getBoundingClientRect();
    // The box's own scale and zoom together.
    k = cb.offsetWidth ? r.width / cb.offsetWidth : 1;
    zcb = __okuZoomOf(cb);
    ox = r.left + cb.clientLeft * k;
    oy = r.top + cb.clientTop * k;
  }
  /* Inside the box the element is drawn at the box's scale too — an
     expanded figure's reading went from a quarter of its size to twelve
     times it with the stage. Its own zoom undoes the transform's part,
     and only that part: the text scale is the reader's and stays. */
  var t = k / zcb;
  var unscale = Math.abs(t - 1) > 0.001 ? String(1 / t) : '';
  if (unscale || el.__okuUnscaled) {
    el.style.zoom = unscale;
    el.__okuUnscaled = !!unscale;
  }
  // Then the frame `left` is read in: the box's, through every zoom
  // between it and the element, its own included.
  var s = k * __okuZoomOf(el) / zcb;
  if (x !== null && x !== undefined) el.style.left = ((x - ox) / s) + 'px';
  if (y !== null && y !== undefined) el.style.top  = ((y - oy) / s) + 'px';
}

/* The factor between a length written into an element's style or
 * scrollTop and the client pixels it covers: the effective `zoom` on it.
 * A client measurement — getBoundingClientRect, clientX — is divided by
 * this before it is written, or at a text scale of 1.25 it lands a
 * quarter further than it was measured. `currentCSSZoom` where the
 * engine has it; elsewhere the client box over the layout box, which is
 * the same number while nothing between is transformed. */
function __okuZoomOf(el) {
  if (!el) return 1;
  if (typeof el.currentCSSZoom === 'number' && el.currentCSSZoom > 0) return el.currentCSSZoom;
  var h = el.offsetHeight;
  return h ? (el.getBoundingClientRect().height / h) || 1 : 1;
}

/* The box a `position: fixed` element is placed against: null for the
 * viewport, else the nearest ancestor whose style establishes a
 * containing block for fixed descendants. Asked of the style rather than
 * of the kit's markup, so the next host that transforms is answered the
 * day it lands. The list is held against the browser's own placement by
 * test_lengths_in_their_frame.py, property by property. */
function __okuFixedContainer(el) {
  var set = function (v) { return !!v && v !== 'none'; };
  for (var a = el && el.parentElement; a; a = a.parentElement) {
    var cs = getComputedStyle(a);
    if (set(cs.transform) || set(cs.translate) || set(cs.rotate) || set(cs.scale) ||
        set(cs.perspective) || set(cs.filter) || set(cs.backdropFilter) ||
        /\b(transform|translate|rotate|scale|perspective|filter)\b/.test(cs.willChange || '') ||
        /\b(layout|paint|strict|content)\b/.test(cs.contain || '') ||
        cs.contentVisibility === 'auto') return a;
  }
  return null;
}

/* Where a fixed element can be seen: the viewport, cut by each box that
 * clips it. Fixed positioning escapes the overflow of everything above
 * its containing block, so with the viewport as that block nothing cuts
 * it — but an expanded figure's stage clips the transformed layer the
 * reading lives in, and a reading clamped to the viewport was drawn
 * outside the stage and cut away. */
function __okuVisibleBox(el) {
  var b = { left: 0, top: 0, right: window.innerWidth, bottom: window.innerHeight };
  for (var a = __okuFixedContainer(el); a; a = a.parentElement) {
    var cs = getComputedStyle(a);
    if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
      var r = a.getBoundingClientRect();
      b.left = Math.max(b.left, r.left); b.top = Math.max(b.top, r.top);
      b.right = Math.min(b.right, r.right); b.bottom = Math.min(b.bottom, r.bottom);
    }
    // Nothing above a fixed box clips it.
    if (cs.position === 'fixed') break;
  }
  return b;
}

/* The one placement every tooltip uses: anchored, then kept inside the
 * box it can be seen in. The chart element used to carry a copy of this,
 * and two copies of a clamp is how one of them stops being fixed. */
function __okuPlaceTooltipAt(tip, anchorX, anchorY) {
  __okuSetFixedPos(tip, anchorX, anchorY);
  // Only the latest placement is clamped. A dot and the cursor both place
  // the one tooltip in a single mousemove, and each clamp measured the box
  // where the OTHER had just put it, then wrote its own anchor back
  // unclamped: a chart near the top of the window drew its reading 70px
  // above it.
  var seq = tip.__okuPlaceSeq = (tip.__okuPlaceSeq || 0) + 1;
  requestAnimationFrame(function () {
    if (tip.__okuPlaceSeq !== seq) return;
    var rect = tip.getBoundingClientRect();
    var box = __okuVisibleBox(tip);
    var pad = 8;
    var left = anchorX, top = anchorY;
    if (rect.left < box.left + pad) left += (box.left + pad - rect.left);
    else if (rect.right > box.right - pad) left -= (rect.right - (box.right - pad));
    // Flip below the anchor when the tooltip would render above the box —
    // and further, when the anchor itself is above it: a cursor reading
    // is anchored to the plot's top edge, which a zoomed figure or a
    // tall chart scrolled half away puts out of sight.
    if (rect.top < box.top + pad) top += Math.max(rect.height + 16, box.top + pad - rect.top);
    else if (rect.bottom > box.bottom - pad) top -= (rect.bottom - (box.bottom - pad));
    __okuSetFixedPos(tip, left, top);
  });
}

function __okuEnhanceBarCharts(root) {
  var charts = (root || document).querySelectorAll('.bar-chart, .bar-chart-multi');
  charts.forEach(function (host) {
    if (host.dataset.hdcBarsBound === '1') return;
    host.dataset.hdcBarsBound = '1';
    // Bar-chart toolbar — minimal mirror of OkuChart's toolbar.
    // DIV-based bars used to have no controls at all; the user
    // explicitly flagged that (Q14). Add a thin .okt-bar with three
    // affordances: Copy data (TSV), Configure (gear → popover), and
    // Expand (lightbox). The toolbar is the host's first row, as on
    // SVG charts.
    if (!host.querySelector(':scope > .okt-bar')) {
      // .okt-host is the class the shared `.okt-host:hover .okt-bar`
      // CSS rule keys off — without it the toolbar stays at opacity 0
      // even on hover. The diagram and SVG-chart toolbars get it via
      // __okuVisualTools.makeToolbar; we stamp it directly here.
      host.classList.add('okt-host');
      var bar = document.createElement('div');
      bar.className = 'okt-bar';
      bar.innerHTML =
        '<button type="button" title="Copy data (TSV)" aria-label="Copy data as TSV">' +
          '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>' +
        '</button>' +
        '<span class="okt-bar-sep" aria-hidden="true"></span>' +
        '<button type="button" title="Expand to fullscreen" aria-label="Expand to fullscreen">' +
          '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="4 14 4 20 10 20"/><polyline points="20 10 20 4 14 4"/><line x1="14" y1="10" x2="20" y2="4"/><line x1="10" y1="14" x2="4" y2="20"/></svg>' +
        '</button>';
      host.prepend(bar);
      var btns = bar.querySelectorAll('button');
      // Copy data (TSV) — walk .bar-row to emit label \t value per row.
      // For .bar-chart-multi (stacked / grouped), emit one column per
      // series so a spreadsheet paste gets the full payload.
      btns[0].addEventListener('click', function () {
        var rows = host.querySelectorAll('.bar-row');
        if (!rows.length) return;
        var isMulti = host.classList.contains('bar-chart-multi');
        var lines = [];
        var seriesLabels = [];
        if (isMulti) {
          host.querySelectorAll('.bar-chart-legend-chip').forEach(function (c) {
            seriesLabels.push((c.textContent || '').trim().replace(/[\t\n\r]+/g, ' '));
          });
          lines.push(['category'].concat(seriesLabels).join('\t'));
        } else {
          lines.push('label\tvalue');
        }
        rows.forEach(function (r) {
          var label = (r.querySelector('.bar-label')?.textContent || '').trim().replace(/[\t\n\r]+/g, ' ');
          if (isMulti) {
            var fills = r.querySelectorAll('.bar-fill');
            var vals = [label];
            fills.forEach(function (f) {
              try {
                var p = JSON.parse(f.getAttribute('data-hover-payload') || '{}');
                var v = '';
                (p.kv || []).forEach(function (kv) { if (kv.k === 'value') v = String(kv.v); });
                vals.push(v);
              } catch (e) { vals.push(''); }
            });
            lines.push(vals.join('\t'));
          } else {
            var value = (r.querySelector('.bar-value')?.textContent || '').trim().replace(/[\t\n\r]+/g, ' ');
            lines.push(label + '\t' + value);
          }
        });
        var tsv = lines.join('\n');
        __okuClipboardWrite(tsv).then(
          function () { btns[0].classList.add('okt-flash-ok'); setTimeout(function () { btns[0].classList.remove('okt-flash-ok'); }, 1200); },
          function () { btns[0].classList.add('okt-flash-fail'); setTimeout(function () { btns[0].classList.remove('okt-flash-fail'); }, 1200); }
        );
      });
      // Expand → lightbox. Move-not-clone so legend chip handlers
      // continue to fire inside the lightbox.
      btns[1].addEventListener('click', function () {
        if (!window.__okuLightbox || !host.parentNode) return;
        var placeholder = document.createComment('bar-chart-fullscreen-placeholder');
        host.parentNode.insertBefore(placeholder, host);
        host.dataset.fullscreen = '1';
        __okuLightbox.open(host, {
          title: (host.querySelector('.bar-chart-title')?.textContent || 'Bar chart'),
          panZoom: false,
          onClose: function () {
            delete host.dataset.fullscreen;
            if (placeholder.parentNode) placeholder.parentNode.replaceChild(host, placeholder);
          }
        });
      });
    }
    // Vertical cursor — absolute-positioned line following the
    // pointer within the chart wrap. SVG charts get an SVG cursor
    // via _wireGenericVerticalCursor; bar charts are DIV-based, so
    // the same affordance lives as a DOM line.
    var cursor = document.createElement('div');
    cursor.className = 'okc-bar-cursor';
    cursor.setAttribute('aria-hidden', 'true');
    host.appendChild(cursor);
    // Plot region is the .bar-row stack — exclude the title (.bar-chart-title)
    // and the legend rack so the cursor never extends over them.
    function plotYBounds() {
      var rows = host.querySelectorAll('.bar-row');
      if (!rows.length) return null;
      var hostRect = host.getBoundingClientRect();
      var firstRect = rows[0].getBoundingClientRect();
      var lastRect = rows[rows.length - 1].getBoundingClientRect();
      return {
        top: firstRect.top - hostRect.top,
        bottom: lastRect.bottom - hostRect.top,
      };
    }
    host.addEventListener('mousemove', function (ev) {
      if (pinned) return;
      var r = host.getBoundingClientRect();
      var x = ev.clientX - r.left;
      var y = ev.clientY - r.top;
      var pyb = plotYBounds();
      if (x < 0 || x > r.width || !pyb || y < pyb.top || y > pyb.bottom) {
        cursor.style.opacity = '0';
        hide();
        return;
      }
      // Recompute on every move so a window resize / fold doesn't
      // leave the cursor stuck at the prior plot extent. Measured in
      // client px, written inside the zoomed column.
      var z = __okuZoomOf(cursor);
      cursor.style.top    = (pyb.top / z) + 'px';
      cursor.style.height = ((pyb.bottom - pyb.top) / z) + 'px';
      cursor.style.left = (x / z) + 'px';
      cursor.style.opacity = '1';
      showCrossing(ev.clientX, ev.clientY, ev.target.closest && ev.target.closest('.bar-fill'));
    });
    host.addEventListener('mouseleave', function () {
      if (pinned) return;
      cursor.style.opacity = '0';
      hide();
    });
    var tip = null;
    function ensureTip() {
      if (tip) return tip;
      tip = document.createElement('div');
      tip.className = 'okc-tooltip';
      tip.setAttribute('role', 'tooltip');
      tip.setAttribute('aria-hidden', 'true');
      host.appendChild(tip);
      return tip;
    }
    var pinned = null;   // frozen client-x while the reader has pinned the read

    function payloadOf(fill) {
      try { return JSON.parse(fill.getAttribute('data-hover-payload') || '{}'); }
      catch (e) { return null; }
    }

    /* Every bar the cursor line passes through, in row order.
       A vertical cursor is a statement about a position on the value
       axis, so what answers it is every bar that reaches that position —
       reading one bar out of the set the reader is looking at throws
       away the comparison the cursor just drew. The rule is the same one
       the line obeys: the fill's horizontal extent contains the cursor.
       That also does the right thing for the other families — a stacked
       row contributes the one segment the line falls inside, a vertical
       chart contributes the column under the pointer.
       Dimmed series are left out; the reader turned them off. */
    function crossingAt(clientX) {
      var out = [];
      host.querySelectorAll('.bar-fill[data-hover-payload]').forEach(function (fill) {
        if (fill.classList.contains('dim')) return;
        var r = fill.getBoundingClientRect();
        if (r.width <= 0) return;
        if (clientX >= r.left - 0.5 && clientX <= r.right + 0.5) out.push(fill);
      });
      return out;
    }

    /* The bar's own colour, so a row in the list maps to a bar on the
       page without counting positions. Read back from computed style
       rather than the payload — the fill may be themed by a class, an
       inline gradient, or the series palette. It goes through innerHTML,
       so only a plain colour value is allowed through. */
    function swatchOf(fill) {
      var bg = window.getComputedStyle(fill).backgroundColor || '';
      return /^(rgba?\([\d.,\s%/]+\)|#[0-9a-fA-F]{3,8})$/.test(bg) ? bg : '';
    }

    function entryHtml(fill, underPointer, showSwatch) {
      var p = payloadOf(fill);
      if (!p) return '';
      var value = '', share = '';
      (p.kv || []).forEach(function (kv) {
        if (kv.k === 'value') value = kv.v;
        else if (kv.k === 'share') share = kv.v;
      });
      var name = p.series ? ((p.label ? p.label + ' · ' : '') + p.series) : (p.label || '');
      var sw = showSwatch ? swatchOf(fill) : '';
      var hi = underPointer ? ' is-cursor' : '';
      return '<dt class="okc-tt-name' + hi + '">' +
               (sw ? '<span class="okc-tt-swatch" style="background:' + sw + '"></span>' : '') +
               '<span class="okc-tt-nametext">' + escapeXml(name) + '</span>' +
             '</dt>' +
             '<dd class="okc-tt-val' + hi + '">' + escapeXml(value) + '</dd>' +
             '<dd class="okc-tt-share' + hi + '">' + escapeXml(share) + '</dd>';
    }

    function showCrossing(clientX, clientY, underFill) {
      var fills = crossingAt(clientX);
      if (!fills.length) { hide(); return; }
      var t = ensureTip();
      // A colour chip earns its column only where colour means
      // something. On a single-series chart every bar is the accent, so
      // it would be six identical squares stealing width from the names.
      var colours = {};
      fills.forEach(function (f) { colours[swatchOf(f)] = 1; });
      var showSwatch = Object.keys(colours).length > 1;
      var html = '<dl class="okc-tt-kv okc-tt-cross">';
      fills.forEach(function (f) { html += entryHtml(f, f === underFill, showSwatch); });
      html += '</dl>';
      // The footer says what the shares are shares OF. On a single-series
      // chart that is the chart's total and holds for every row; on a
      // stacked one it names the row, so it is only printed when every
      // crossing entry agrees — otherwise it would state one row's total
      // over a list spanning several.
      var feet = fills.map(function (f) { var p = payloadOf(f); return (p && p.footer) || ''; });
      if (feet[0] && feet.every(function (s) { return s === feet[0]; })) {
        html += '<div class="okc-tt-coords">' + escapeXml(feet[0]) + '</div>';
      }
      html += '<span class="okc-tt-pin-hint">' + escapeXml(okuT('click to pin')) + '</span>';
      t.innerHTML = html;
      // A list of rows needs more width than a single reading, and the
      // 240px clamp squeezed the numbers until "26.9 GB" wrapped and
      // "43%" was cut to "4". The wider clamp is on the crossing read
      // only, so the single-value tooltips keep their stable box.
      t.classList.add('okc-tt-wide');
      t.setAttribute('aria-hidden', 'false');
      // `.okc-tooltip` is `position: fixed`, so left/top are VIEWPORT
      // coords. Anchored to the cursor's x at the TOP of the plot, not
      // to the pointer: a list of rows is tall, and hung off the pointer
      // it covers the very bars it is listing. This is what the SVG
      // cursor readouts already do (`svg.getBoundingClientRect().top`).
      var hostRect = host.getBoundingClientRect();
      var pyb2 = plotYBounds();
      var topY = pyb2 ? hostRect.top + pyb2.top : clientY - 14;
      __okuPlaceTooltipAt(t, clientX, topY - 8);
      t.__okuAnchor = cursor;
      t.__okuAnchorOffset = 8;
      t.classList.add('visible');
    }

    function hide(force) {
      if (pinned && !force) return;
      if (tip) {
        tip.classList.remove('visible', 'pinned');
        tip.setAttribute('aria-hidden', 'true');
      }
    }

    // Drop the native tooltips — the crossing read replaces them, and a
    // browser tooltip on top of it says something different about the
    // same pixel.
    host.querySelectorAll('.bar-fill[title]').forEach(function (fill) {
      fill.removeAttribute('title');
    });

    host.addEventListener('click', function (ev) {
      if (ev.target.closest('.okt-bar, .bar-chart-legend-chip, .okc-tooltip')) return;
      if (pinned) {
        pinned = null;
        hide(true);
        cursor.style.opacity = '0';
        return;
      }
      var pyb = plotYBounds();
      var r = host.getBoundingClientRect();
      var y = ev.clientY - r.top;
      if (!pyb || y < pyb.top || y > pyb.bottom) return;
      if (!crossingAt(ev.clientX).length) return;
      pinned = ev.clientX;
      showCrossing(ev.clientX, ev.clientY, ev.target.closest && ev.target.closest('.bar-fill'));
      if (tip) tip.classList.add('pinned');
    });
    // Escape is wired ONCE for every bar chart (below the wiring), not
    // per host: a listener per chart on `document` was never removed and
    // held each chart alive after an in-place navigation replaced it.
    host._okuUnpin = function () {
      if (!pinned) return;
      pinned = null;
      hide(true);
      cursor.style.opacity = '0';
    };
    if (!window.__okuBarEscapeWired) {
      window.__okuBarEscapeWired = true;
      document.addEventListener('keydown', function (ev) {
        if (ev.key !== 'Escape') return;
        document.querySelectorAll('[data-hdc-bars-bound="1"]').forEach(function (h) {
          if (h._okuUnpin) h._okuUnpin();
        });
      });
    }
    // Legend toggle — click a chip to dim the matching series across
    // every category row. Mirrors the Cartesian chart legend chip
    // behaviour. State is purely visual (CSS class), no data
    // recompute — kept simple so the page doesn't repaint heavily.
    var allLegendChips = host.querySelectorAll('.bar-chart-legend-chip[data-series-idx]');
    function setChipDim(chip, dim) {
      var idx = chip.getAttribute('data-series-idx');
      chip.classList.toggle('off', dim);
      chip.setAttribute('aria-pressed', dim ? 'true' : 'false');
      host.querySelectorAll('.bar-fill[data-series="' + idx + '"]').forEach(function (f) {
        f.classList.toggle('dim', dim);
      });
    }
    function soloBarSeries(idx) {
      // Restore-all if this idx is already the only un-dimmed.
      var visibleIdxs = [];
      allLegendChips.forEach(function (c) {
        if (!c.classList.contains('off')) visibleIdxs.push(c.getAttribute('data-series-idx'));
      });
      var alreadySolo = visibleIdxs.length === 1 && visibleIdxs[0] === idx;
      allLegendChips.forEach(function (c) {
        var i = c.getAttribute('data-series-idx');
        setChipDim(c, alreadySolo ? false : i !== idx);
      });
    }
    allLegendChips.forEach(function (chip) {
      chip.addEventListener('click', function (e) {
        if (e.metaKey || e.ctrlKey) {
          e.preventDefault();
          soloBarSeries(chip.getAttribute('data-series-idx'));
        } else {
          setChipDim(chip, !chip.classList.contains('off'));
        }
      });
      var prevTitle = chip.getAttribute('title') || '';
      if (!prevTitle.includes('solo')) {
        chip.setAttribute('title', (prevTitle ? prevTitle + ' · ' : '') + 'click toggles · ' + (navigator.platform.toLowerCase().includes('mac') ? '⌘' : 'Ctrl') + '+click solos');
      }
    });
  });
}
document.addEventListener('DOMContentLoaded', function () {
  __okuEnhanceBarCharts(document);
});
// Renderer dispatches oku:rendered on window after each async
// page render; re-enhance then to catch fresh bar-charts.
window.addEventListener('oku:rendered', function () {
  __okuEnhanceBarCharts(document);
  // And once more for the page as a whole, because a chart that drew
  // before this event may have been measured while the column was still
  // settling. The pass restores each full string before re-deciding, so
  // running it again can only improve the answer.
  __okuScheduleFit(function () {
    document.querySelectorAll('svg.okc-svg').forEach(__okuFitSvgTextToViewBox);
  });
});

function escapeXml(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
/* A URL from a registry, ready to sit inside an href attribute.
   Empty for anything carrying a scheme that is not http, https or
   mailto — `javascript:` and `data:` in a glossary entry would run on
   click, and a registry travels between projects. A relative path, a
   `#fragment` and a bare query carry no scheme and pass through. */
function __okuSafeUrl(u) {
  var raw = String(u == null ? '' : u).trim();
  // Judged on what the browser will parse: it drops C0 controls and
  // spaces before a scheme and tabs/newlines inside one, so
  // `java<TAB>script:` and `\x01javascript:` were schemes to it and
  // relative paths to a test of the raw string.
  var probe = raw.replace(/[\u0000-\u0020]/g, '');
  if (/^[a-z][a-z0-9+.-]*:/i.test(probe) && !/^(https?|mailto):/i.test(probe)) return '';
  return escapeXml(raw);
}
/* Size a left label gutter to the labels it must hold.
   Renderers that put row labels in a left gutter used a FIXED pad
   (gantt: 160). Any label wider than that was clipped at the SVG's
   left edge — silently, and worse on narrow viewports. Callers pass
   their label set and the chart width; they get back a gutter width
   plus a `fit()` that ellipsises anything still too long, so text is
   never cut mid-glyph.

   Width is estimated, not measured: the SVG string is built before it
   is in the DOM, so getComputedTextLength() is unavailable. 0.66em per
   character is the observed mean for Inter at mixed-case Latin +
   Turkish; capitals and CJK run wider, which the maxFrac clamp and
   fit() absorb. The estimate errs HIGH on purpose — too wide costs a
   few pixels of plot, too narrow costs the end of a label, and the
   measured pass that runs after paint can only take characters away. */
function okuFitLabelGutter(labels, opts) {
  var o = opts || {};
  var fontPx = o.fontPx || 11;
  var chW = fontPx * (o.emPerChar || OKU_EM_PER_CHAR);
  var pad = o.pad === undefined ? 10 : o.pad;
  var maxW = Math.max(40, (o.width || 720) * (o.maxFrac || 0.42));
  var minW = o.minW || 60;
  var widest = 0;
  (labels || []).forEach(function (l) {
    widest = Math.max(widest, String(l == null ? '' : l).length * chW);
  });
  var gutter = Math.min(maxW, Math.max(minW, widest + pad));
  var maxChars = Math.max(3, Math.floor((gutter - pad) / chW));
  /* How many lines the caller's rows have room for. One by default:
     a chart with 20px rows cannot take a second line without the
     labels colliding. Charts with tall rows (bullet 42px, box-plot
     56px) pass 2, and a label the cap would have cut keeps its tail. */
  var maxLines = Math.max(1, o.maxLines || 1);
  var lineH = o.lineH || (fontPx + 2);
  function wrap(l) {
    var s = String(l == null ? '' : l).trim();
    if (s.length <= maxChars) return [s];
    var words = s.split(/\s+/), out = [], cur = '';
    for (var i = 0; i < words.length && out.length < maxLines; i++) {
      var w = words[i];
      var next = cur ? cur + ' ' + w : w;
      if (next.length <= maxChars) { cur = next; continue; }
      if (cur) { out.push(cur); cur = w; }
      else { out.push(w.slice(0, maxChars)); cur = w.slice(maxChars); }
      // A single word longer than the gutter keeps spilling; break it
      // across the remaining lines rather than dropping the tail.
      while (cur.length > maxChars && out.length < maxLines) {
        out.push(cur.slice(0, maxChars));
        cur = cur.slice(maxChars);
      }
    }
    if (cur && out.length < maxLines) out.push(cur);
    var used = out.join(' ').length;
    if (used < s.replace(/\s+/g, ' ').length) {
      var last = out[out.length - 1] || '';
      out[out.length - 1] = last.slice(0, Math.max(1, maxChars - 1)).replace(/\s+$/, '') + '…';
    }
    return out;
  }
  return {
    gutter: Math.round(gutter),
    lineH: lineH,
    /* Returns the label unchanged when it fits, else clipped to
       maxChars-1 plus an ellipsis. Callers keep the full string in a
       <title> so the hidden tail stays reachable. */
    fit: function (l) {
      var s = String(l == null ? '' : l);
      return s.length <= maxChars ? s : s.slice(0, maxChars - 1).trimEnd() + '…';
    },
    lines: wrap,
    /* The whole gutter label as markup: one line when it fits, tspans
       when it wraps, centred on `cy` either way, full string in a
       <title>. Callers that build the <text> themselves get `fit()`
       instead — this exists so the multi-line arithmetic is written
       once rather than at each of the row-label renderers. */
    text: function (x, cy, cls, l) {
      var rows = wrap(l);
      var full = String(l == null ? '' : l);
      var head = '<text x="' + x + '" y="' + (cy + 4 - (rows.length - 1) * lineH / 2).toFixed(1) +
                 '" text-anchor="end" class="' + cls + '">';
      var body = rows.length === 1
        ? escapeXml(rows[0])
        : rows.map(function (line, i) {
            return '<tspan x="' + x + '"' + (i ? ' dy="' + lineH + '"' : '') + '>' + escapeXml(line) + '</tspan>';
          }).join('');
      return head + body + '<title>' + escapeXml(full) + '</title></text>';
    }
  };
}
/* One character-width estimate, for everything that has to guess.

   An SVG string is built before it is in the DOM, where nothing can
   measure it, so every renderer that reserves room for text estimates
   from the character count. There were three estimates: 0.66em in
   okuFitLabelGutter, 0.62em in the tick fitter, and 5.6px at 11px —
   0.51em — in the series legend. The legend's is the one that showed:
   it packs chips left to right and wraps when the next one will not
   fit, so an 18% under-estimate is chips drawn over each other, which
   is what a reader saw on a radar legend with real series names.

   0.66em, measured as the mean advance for Inter at mixed-case Latin
   plus Turkish. It errs HIGH on purpose, in the direction every caller
   wants: too wide costs a few pixels of plot, too narrow costs the end
   of a label or one chip painted over another. Capitals and CJK run
   wider still, which the post-paint fit absorbs. */
var OKU_EM_PER_CHAR = 0.66;

/* Fit a row of category ticks to the slots they actually have.

   A gutter label has okuFitLabelGutter; a tick along an x axis had
   nothing. Every renderer drawing author text under an axis emitted
   `<text>` at the category's centre and hoped: measured with real
   labels, a stream chart's ticks overlapped 19 times, horizon 14,
   bump 10, waterfall 11. Overlapping text is worse than shortened
   text — two labels crossing are both unreadable, and the reader
   cannot tell there were two.

   Two moves, in this order. Shorten to the slot, keeping the whole
   string in a <title>. And when even a shortened label would be
   narrower than `minChars`, label FEWER categories rather than drawing
   a row of stubs: `k…` under every column says nothing at all, where
   every third label under a dense axis still says what the axis is.

   The index set is computed up front so the last category — the end of
   the range, which a reader looks for — is always labelled, and the
   one before it is dropped when including both would put them closer
   than 0.6 of a step. */
function okuFitAxisTicks(labels, opts) {
  var o = opts || {};
  var list = (labels || []).map(function (l) { return String(l == null ? '' : l); });
  var fontPx = o.fontPx || 11;
  var chW = fontPx * (o.emPerChar || OKU_EM_PER_CHAR);
  var gap = o.gap === undefined ? 12 : o.gap;
  var minChars = Math.max(2, o.minChars || 4);
  var slot = Math.max(1, o.slot || ((o.width || 640) / Math.max(1, list.length)));
  var step = 1;
  var chars = Math.floor((slot - gap) / chW);
  while (chars < minChars && step < list.length) {
    step++;
    chars = Math.floor((slot * step - gap) / chW);
  }
  var shown = [];
  for (var i = 0; i < list.length; i += step) shown.push(i);
  var last = list.length - 1;
  if (shown.length && shown[shown.length - 1] !== last) {
    if (last - shown[shown.length - 1] < step * 0.6) shown.pop();
    shown.push(last);
  }
  var isShown = {};
  shown.forEach(function (i) { isShown[i] = true; });
  function cut(sTxt, room) {
    var max = room === undefined ? chars : Math.floor((room - gap) / chW);
    if (max < 1) max = 1;
    return sTxt.length <= max ? sTxt : sTxt.slice(0, Math.max(1, max - 1)).replace(/\s+$/, '') + '…';
  }
  return {
    step: step,
    maxChars: chars,
    shows: function (i) { return !!isShown[i]; },
    /* `room` overrides the shared slot for an axis whose columns are
       not equal — a marimekko sizes each column by its own weight. */
    fit: function (l, room) { return cut(String(l == null ? '' : l), room); },
    /* The tick as markup: shortened text, full string in a <title>. */
    text: function (xPos, yPos, l, cls, anchorAttr, room) {
      var full = String(l == null ? '' : l);
      var short = cut(full, room);
      return '<text x="' + xPos + '" y="' + yPos + '" text-anchor="' + (anchorAttr || 'middle') +
             '" class="' + (cls || 'okc-tick') + '">' + escapeXml(short) +
             (short === full ? '' : '<title>' + escapeXml(full) + '</title>') + '</text>';
    }
  };
}
/* Shorten any SVG text that still leaves its viewBox.

   Every gutter in this file is sized before the string is in the DOM,
   where nothing can measure it — okuFitLabelGutter estimates from the
   character count, the rest guess a constant. Both are wrong for some
   label: a wide font, CJK, an author writing a sentence where the
   renderer expected a word. An <svg> clips at the viewBox, so the miss
   arrives as text cut mid-glyph with no ellipsis, no scrollbar and
   nothing to hover — the reader cannot tell there is more.

   This runs once the SVG is in the document, where the real rect
   exists, and shortens ONLY what overflows, keeping the full string in
   a <title>. Screen rects are used rather than getBBox() because a
   rotated label (heatmap columns, pareto categories) measures as if it
   were horizontal otherwise.

   It is a backstop, not the layout. A renderer that sizes its gutter
   from its own labels never reaches it; the ones that cannot — a label
   inside a treemap cell, a node name in a network — are why it exists. */
/* Negative on purpose: a label counts as fitted only once it clears the
   edge by 2px, not when it merely touches it. Glyph advances round to
   device pixels, so a label trimmed to exactly the edge crosses it again
   the next time the text is rasterised at a different size.

   The 2px is in SCREEN pixels, and an SVG is drawn at whatever size its
   column gives it — so the same margin costs a chart at 286px two and a
   half times as much of its own drawing as it costs one at 720. That is
   how a y-axis label reading `Value`, anchored 14 units from the edge
   of a 640-unit viewBox and sitting 1.3px inside the frame at 360px
   wide, came out as `V…`: it was not over the edge, it was inside the
   margin. `__okuFitSlack` scales the demand with the drawing and never
   asks for more than the 2px, so a full-size chart is unchanged. */
var __OKU_FIT_SLACK = -2;
function __okuFitSlack(svg, box) {
  var vb = svg && svg.viewBox && svg.viewBox.baseVal;
  if (!vb || !vb.width) return __OKU_FIT_SLACK;
  return __OKU_FIT_SLACK * Math.min(1, (box.right - box.left) / vb.width);
}

/* Run a fit when the page is quiet. Not in a frame and not inline in a
   ResizeObserver callback: a text rect read while layout is still in
   flight comes back stale, and a pass measuring stale rects agrees with
   itself about the wrong width — the label ends one glyph over the edge
   and nothing reports it. Idle time is the first moment the answer is
   the one the reader will see; the timeout is the fallback for browsers
   without requestIdleCallback and for a page that never goes idle. */
function __okuScheduleFit(fn) {
  function whenIdle() {
    if (typeof requestIdleCallback === 'function') requestIdleCallback(fn, { timeout: 400 });
    else setTimeout(fn, 120);
  }
  // Wait for the fonts before measuring anything. A face the page names
  // but has not resolved yet — Inter here, installed locally on some
  // machines and absent on others — is drawn in the fallback, and the
  // SAME string measures about 5% narrower in it. Measured on the donut
  // legend: 271px during load, 284px once Inter landed, identical
  // computed style at both readings. Every label then passes a fit that
  // was decided against a width the reader never sees, and lands one
  // glyph over the edge with nothing reporting it.
  if (document.fonts && document.fonts.ready && typeof document.fonts.ready.then === 'function') {
    document.fonts.ready.then(whenIdle, whenIdle);
  } else {
    whenIdle();
  }
}

function __okuTextOverflow(el, box) {
  var r = el.getBoundingClientRect();
  if (!r.width && !r.height) return 0;
  return Math.max(box.left - r.left, r.right - box.right, box.top - r.top, r.bottom - box.bottom);
}

/* The one text run a label is allowed to have. A wrapped label owns
   several <tspan> lines and has already been fitted by its renderer;
   trimming its first line would leave the rest hanging outside. */
function __okuSoleTextRun(el) {
  var run = null;
  for (var n = el.firstChild; n; n = n.nextSibling) {
    if (n.nodeType === 3) { if (run) return null; run = n; }
    else if (n.nodeName !== 'title') return null;
  }
  return run && run.nodeValue.length > 1 ? run : null;
}

/* The box that would actually cut this label.

   The viewBox is the outer one, and for a great many labels it is the
   only one — but a renderer that clips its plot (every Cartesian one
   does, so points panned off the axes do not leak) cuts its labels at
   a rect well inside it. A point label beside a dot near the right
   edge is cut there and the viewBox never noticed: measured on the
   SHIPPED bubble and quadrant examples, a one-character label was
   16.9px past the clip with the fit reporting nothing to do.

   Walks to the nearest clip in force and intersects. Returns the
   viewBox box unchanged where there is no clip, which is the common
   case and costs one attribute read. */
function __okuClipBoxFor(el, svg, outer) {
  for (var n = el; n && n !== svg; n = n.parentElement) {
    var raw = n.getAttribute && n.getAttribute('clip-path');
    if (!raw || raw === 'none') continue;
    var id = (raw.match(/url\(["']?#([^"')]+)/) || [])[1];
    if (!id) continue;
    var cp = svg.ownerDocument.getElementById(id);
    if (!cp) continue;
    var m = n.getScreenCTM && n.getScreenCTM();
    if (!m) continue;
    var box = null;
    for (var k = 0; k < cp.children.length; k++) {
      var bb;
      try { bb = cp.children[k].getBBox(); } catch (e) { continue; }
      if (!bb || (!bb.width && !bb.height)) continue;
      var pt = function (x, y) { var q = svg.createSVGPoint(); q.x = x; q.y = y; return q.matrixTransform(m); };
      var ps = [pt(bb.x, bb.y), pt(bb.x + bb.width, bb.y), pt(bb.x, bb.y + bb.height), pt(bb.x + bb.width, bb.y + bb.height)];
      var xs = ps.map(function (q) { return q.x; }), ys = ps.map(function (q) { return q.y; });
      var one = { left: Math.min.apply(null, xs), right: Math.max.apply(null, xs),
                  top: Math.min.apply(null, ys), bottom: Math.max.apply(null, ys) };
      box = box ? { left: Math.min(box.left, one.left), right: Math.max(box.right, one.right),
                    top: Math.min(box.top, one.top), bottom: Math.max(box.bottom, one.bottom) } : one;
    }
    if (!box) continue;
    return {
      left: Math.max(outer.left, box.left), right: Math.min(outer.right, box.right),
      top: Math.max(outer.top, box.top), bottom: Math.min(outer.bottom, box.bottom)
    };
  }
  return outer;
}

/* How far along its own row each label may reach.

   Every gutter and tick in this file is sized from a character count,
   which is the only thing available before the string is in the
   document — and a character count cannot see what CSS does to the
   glyphs. `.okc-parcoord-label` was set with
   `text-transform: uppercase` and `letter-spacing: 0.06em`, so a
   lowercase label was drawn in capitals about 40% wider than the count
   predicted, and four axis names ran 279 units into each other with the
   fitter reporting them fitted. The capitals are gone; the next rule
   that widens glyphs is what this still guards against.

   Tuning a per-class constant is the fragile version of this: it fixes
   the class somebody measured and leaves the next one. The bound is
   taken from the neighbours instead — halfway to the next anchor on
   the same row, which is where one label stops being this label's
   business — and handed to the post-paint fit, which measures real
   glyphs. Rotated labels sit this out: their box is not their row.

   Same class only. Two different classes at one baseline (a title and
   a tick that happen to line up) is a spacing question for the
   renderer, and shortening one of them would be answering a question
   nobody asked. */
function __okuTextRowBounds(svg) {
  var rows = [];
  Array.prototype.forEach.call(svg.querySelectorAll('text'), function (el) {
    if (el.closest('.okc-tooltip, defs, clipPath')) return;
    // Everything here is measured in SCREEN space, so a translated
    // ancestor is already accounted for — but a rotated one is not:
    // its box is the axis-aligned bounds of a turned label, which is
    // not a row and not a width. Reading the `y` ATTRIBUTE instead was
    // the earlier version's mistake, and a network's node labels are
    // exactly where it showed: each sits in its own translated group,
    // so two unrelated nodes shared a `y` of 0 and were bounded
    // against each other into single letters.
    for (var n = el; n && n !== svg; n = n.parentElement) {
      var tf = n.getAttribute && n.getAttribute('transform');
      if (tf && /rotate|matrix|skew/.test(tf)) return;
    }
    var r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    var cls = el.getAttribute('class') || '';
    var mid = (r.top + r.bottom) / 2;
    for (var i = 0; i < rows.length; i++) {
      if (rows[i].cls !== cls) continue;
      if (Math.abs(rows[i].mid - mid) > r.height * 0.4) continue;
      rows[i].items.push({ el: el, r: r });
      return;
    }
    rows.push({ cls: cls, mid: mid, items: [{ el: el, r: r }] });
  });

  // Only a pair that ACTUALLY runs together is bounded, and the bound
  // splits the contested space between the two. Bounding every row at
  // the midpoint of its anchors was wrong wherever the anchors are
  // packed to content rather than spaced along an axis: a legend puts
  // the next chip's anchor just past this chip's text, so halfway is
  // inside the word — measured, a 3-character marimekko series name
  // went to one letter with nothing colliding.
  var out = new Map();
  function narrow(el, lo, hi) {
    var had = out.get(el);
    out.set(el, { lo: had ? Math.max(had.lo, lo) : lo, hi: had ? Math.min(had.hi, hi) : hi });
  }
  rows.forEach(function (row) {
    if (row.items.length < 2) return;
    row.items.sort(function (a, b) { return a.r.left - b.r.left; });
    for (var i = 1; i < row.items.length; i++) {
      var a = row.items[i - 1], b = row.items[i];
      if (a.r.right <= b.r.left + 1) continue;
      var split = (a.r.right + b.r.left) / 2;
      narrow(a.el, -Infinity, split - 2);
      narrow(b.el, split + 2, Infinity);
    }
  });
  return out;
}

function __okuFitSvgTextToViewBox(svg) {
  var vb = svg && svg.viewBox && svg.viewBox.baseVal;
  var m = svg && svg.getScreenCTM && svg.getScreenCTM();
  if (!vb || !vb.width || !m) return false;
  function corner(x, y) { var p = svg.createSVGPoint(); p.x = x; p.y = y; return p.matrixTransform(m); }
  var a = corner(vb.x, vb.y), c = corner(vb.x + vb.width, vb.y + vb.height);
  var outer = {
    left: Math.min(a.x, c.x), right: Math.max(a.x, c.x),
    top: Math.min(a.y, c.y), bottom: Math.max(a.y, c.y)
  };
  // A chart inside a closed fold or an unpainted tab has no box yet.
  // Report the miss so the caller can wait for one instead of trimming
  // every label to a single character.
  if (outer.right - outer.left < 1) return false;
  // Put every label back to its full text FIRST. The row bounds are
  // decided from measured boxes, and a box still carrying the previous
  // pass's shortening under-reports the collision that caused it — the
  // fit would then converge on whatever the first pass happened to do.
  Array.prototype.forEach.call(svg.querySelectorAll('text'), function (el) {
    var r = __okuSoleTextRun(el);
    if (r && el.__okuFullText != null) r.nodeValue = el.__okuFullText;
    if (el.__okuAnchor) el.setAttribute('text-anchor', el.__okuAnchor);
  });
  var slack = __okuFitSlack(svg, outer);
  var rows = __okuTextRowBounds(svg);
  Array.prototype.forEach.call(svg.querySelectorAll('text'), function (el) {
    var clipped = __okuClipBoxFor(el, svg, outer);
    // A clip narrower than a couple of characters is a plot that has
    // not been laid out yet, not a label to trim to nothing.
    if (clipped.right - clipped.left < 12 || clipped.bottom - clipped.top < 6) clipped = outer;
    var box = { left: clipped.left, right: clipped.right, top: clipped.top, bottom: clipped.bottom };
    var rb = rows.get(el);
    if (rb) {
      if (isFinite(rb.lo)) box.left = Math.max(box.left, rb.lo);
      if (isFinite(rb.hi)) box.right = Math.min(box.right, rb.hi);
    }
    var run = __okuSoleTextRun(el);
    // A number under a gridline is no use shortened, and an axis's end
    // ticks sit ON the plot's edges, where a centred label hangs half its
    // width outside the frame. Anchored inward it keeps every digit and
    // still ends on its gridline — what okuTickAnchor does for category
    // labels, decided here by measurement because a number's width is
    // known only once fmtTicks has chosen its precision.
    if (el.classList.contains('okc-tick') && el.getAttribute('text-anchor') === 'middle' &&
        __okuTextOverflow(el, box) > slack) {
      var tr = el.getBoundingClientRect();
      el.__okuAnchor = 'middle';
      el.setAttribute('text-anchor', tr.right - box.right > box.left - tr.left ? 'end' : 'start');
      if (__okuTextOverflow(el, box) > slack) el.setAttribute('text-anchor', 'middle');
    }
    // Glyph advances round to device pixels, so the same label measures
    // a few units wider at one rendered size than another — a fit made
    // while the page was still settling under-trims once it stops. The
    // whole label went back above; here it is re-decided at the size on
    // screen, which is also what lets the lightbox show it in full.
    if (__okuTextOverflow(el, box) <= slack) return;
    if (!run) return;
    var full = run.nodeValue;
    el.__okuFullText = full;
    // Longest prefix that fits. Shortening always moves the box inward
    // whatever the text-anchor, so the predicate is monotonic.
    var lo = 1, hi = full.length - 1, best = null;
    while (lo <= hi) {
      var mid = (lo + hi) >> 1;
      run.nodeValue = full.slice(0, mid).replace(/\s+$/, '') + '…';
      if (__okuTextOverflow(el, box) <= slack) { best = run.nodeValue; lo = mid + 1; }
      else hi = mid - 1;
    }
    // Nothing fits when the anchor itself sits outside the box. One
    // character plus the ellipsis still says "there is more here", and
    // the title carries the whole of it.
    run.nodeValue = best === null ? full.slice(0, 1) + '…' : best;
    // Then check the answer instead of trusting it. Reading a rect back
    // in the same task as the write that caused it can return the
    // measurement of the PREVIOUS string, which lands the search one
    // character long — the label looks fitted and is still over the edge
    // by about one glyph. Verified: re-running the identical search a
    // task later converged every time. Shaving with a fresh read each
    // time settles it in one or two steps, and the worst case is one
    // character shorter than strictly needed.
    var guard = 8;
    while (guard-- > 0 && __okuTextOverflow(el, box) > slack) {
      var shown = run.nodeValue.replace(/…$/, '');
      if (shown.length < 2) break;
      run.nodeValue = shown.slice(0, shown.length - 1).replace(/\s+$/, '') + '…';
    }
    if (!el.querySelector('title')) {
      var t = document.createElementNS('http://www.w3.org/2000/svg', 'title');
      t.textContent = full;
      el.appendChild(t);
    }
  });
  return true;
}

/* Anchor for a category label written under a tick.

   The first and last ticks of a categorical axis sit ON the plot's edge,
   and a centred label there puts half its width outside the viewBox —
   "20:00" arrived as "20:" on the horizon chart's reference payload,
   with nothing longer than five characters involved. Anchoring the two
   edge labels inward costs a few pixels of alignment with their tick and
   keeps the word. */
function okuTickAnchor(x, left, right) {
  if (x - left < 26) return 'start';
  if (right - x < 26) return 'end';
  return 'middle';
}

/* The gutter a y axis needs for its own tick labels.

   The labels are numbers in the tick face, right-anchored a few units
   left of the plot, so the room they take is known before anything is
   drawn. Each renderer's old constant is the floor: it was sized for
   fmtNum's compact labels, which never ran past five characters, and a
   chart whose labels fit keeps exactly the layout it had. A label
   fmtTicks had to spell out — `2002.53` — widens the gutter instead of
   being cut to `2002.…` beside four more of the same, which is an axis
   saying nothing by another road. */
function okuTickGutter(labels, floor) {
  var widest = 0;
  labels.forEach(function (s) { widest = Math.max(widest, String(s).length); });
  return Math.max(floor, Math.ceil(widest * 10.5 * OKU_EM_PER_CHAR) + 10);
}

/* The smallest extent a mark is drawn at. Sub-pixel, because at 900
   bins across 576px the honest picture IS a dense band and a 1px floor
   would make every bar overlap its neighbour; positive, because a rect
   of width 0 is drawn as nothing and cannot be hovered. */
var MIN_MARK_PX = 0.5;

/* A rect the kit draws never gets a negative width or height.

   Chrome refuses the attribute outright — the mark is not drawn at all,
   and the console says `<rect> attribute width: A negative value is not
   valid`, which names the attribute and not the chart. One page of
   adversarial payloads produced 904 of those lines.

   Two things produce one, and they need the same two lines. A gap
   subtracted from a cell thinner than the gap: a histogram of 900 bins
   across a 576px plot gives each bin 0.64px, and the 1px inter-bar gap
   takes it to -0.36. And a pair the author wrote the wrong way round —
   q3 below q1, high below low — where the span is the difference of two
   scaled coordinates. `oku check` reports the second as a data error,
   because it is one; the renderer still draws it, ordered, rather than
   dropping the mark and blaming the browser.

   `gap` is shared between the two sides, matching the `x + 0.5` /
   `width - 1` idiom this replaces, and is never allowed to eat more
   than half the span. */
/* A log axis drawn over the positive values only, at least one decade
   wide so a single value is not a domain of zero width. */
function __okuLogDomainFits(vs) {
  return vs.some(function (v) { return v > 0; });
}
function __okuLogDomain(vs) {
  var pos = vs.filter(function (v) { return v > 0; });
  var lo = Math.min.apply(null, pos), hi = Math.max.apply(null, pos);
  if (!(hi > lo)) { lo = lo / Math.sqrt(10); hi = lo * 10; }
  return [lo, hi];
}

function markSize(px) {
  return px > MIN_MARK_PX ? px : MIN_MARK_PX;
}

function markSpan(a, b, gap) {
  var lo = a < b ? a : b;
  var hi = a < b ? b : a;
  var g = Math.min(gap || 0, (hi - lo) / 2);
  return { start: lo + g / 2, size: markSize(hi - lo - g) };
}

function fmtNum(n) {
  if (n === undefined || n === null) return '';
  var abs = Math.abs(n);
  if (abs >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  if (abs >= 10) return n.toFixed(0);
  if (abs >= 1) return n.toFixed(1).replace(/\.0$/, '');
  return n.toFixed(2);
}

/* A reading says the value, not a rounded stand-in for it.
 *
 * fmtNum is for what the figure itself prints, where room is short. A
 * reading — the tooltip, a mark's <title>, its aria-label — is where the
 * reader goes FOR the number, and fmtNum gave a gantt bar over 2024 to
 * 2025 the reading `start 2k`, `end 2k`. This is renderer.js's numText,
 * the rule the bar charts' readings already follow: float noise cut at
 * the sixth decimal (26.9 + 10.4 + … prints 62.300000000000004), which
 * leaves every value an author typed exactly as typed. */
function fmtReading(n) {
  if (n === undefined || n === null || n === '') return '';
  var v = typeof n === 'number' ? n : parseFloat(n);
  if (!isFinite(v)) return String(n);
  return String(parseFloat(v.toFixed(6)));
}

/* A value read off the pointer's position, which is only as precise as
 * the pointer: `unit` is what one unit of the drawing spans in data. One
 * decimal finer than that is noise nobody aimed at; one coarser and two
 * positions read the same. */
function fmtAt(v, unit) {
  var dp = unit > 0 ? Math.max(0, Math.min(6, Math.ceil(-Math.log10(unit)))) : 6;
  return String(parseFloat((+v).toFixed(dp)));
}

/* An axis label names a gridline, so it has to say that gridline's value.
 *
 * fmtNum takes its precision from a number's MAGNITUDE — a `k` with one
 * decimal from 1000 up, no decimals from 10 up — which suits one reading
 * and fails an axis whose ticks sit closer together than that: a gantt
 * over 2024 to 2026.5 labelled all five ticks `2k`, and a box plot of
 * values between 10 and 12 read `10 11 11 12 12`. The marks were right and
 * the axis said nothing, or something false.
 *
 * So an axis is judged whole, against its own step. fmtNum's labels stand
 * when each lands within a tenth of a step of its tick — every axis the
 * kit drew correctly keeps the labels it had. Otherwise every tick gets
 * the fewest decimals that do, so one axis never mixes `2k` with
 * `2024.5`. */
function fmtTicks(values) {
  var labels = values.map(fmtNum);
  var step = Infinity;
  for (var i = 1; i < values.length; i++) {
    var d = Math.abs(values[i] - values[i - 1]);
    if (d > 0 && d < step) step = d;
  }
  if (!isFinite(step)) return labels;
  function near(s, v) {
    return Math.abs(parseFloat(s) * (/k$/.test(s) ? 1000 : 1) - v) <= step / 10;
  }
  if (labels.every(function (s, i) { return near(s, values[i]); })) return labels;
  for (var dp = 0; dp <= 6; dp++) {
    var fixed = values.map(function (v) { return v.toFixed(dp); });
    if (fixed.every(function (s, i) { return near(s, values[i]); })) {
      return fixed.map(function (s) { return dp ? s.replace(/\.?0+$/, '') : s; });
    }
  }
  return values.map(String);
}

/* The n + 1 values an axis split evenly into n steps puts gridlines at. */
function evenTicks(lo, hi, n) {
  var out = [];
  for (var t = 0; t <= n; t++) out.push(lo + (t / n) * (hi - lo));
  return out;
}

/* The five-number summary a violin's shape encodes and never names.
 *
 * Written once because there are two violin renderers — the value runs
 * along x in one and up y in the other — and they share nothing else.
 * Two copies of a chart's reading is how the two orientations stop
 * agreeing about what the chart says.
 *
 * `sorted` is ascending; both callers have already sorted to compute
 * their quantiles, so this does not sort again and does not check.
 */
function okuDistributionPayload(label, sorted, q1, median, q3) {
  return {
    json: JSON.stringify({
      label: label,
      kv: [
        { k: 'n',      v: String(sorted.length) },
        { k: 'min',    v: fmtReading(sorted[0]) },
        { k: 'q1',     v: fmtReading(q1) },
        { k: 'median', v: fmtReading(median) },
        { k: 'q3',     v: fmtReading(q3) },
        { k: 'max',    v: fmtReading(sorted[sorted.length - 1]) }
      ]
    }),
    title: label + ' · median ' + fmtReading(median) + ' · IQR ' + fmtReading(q1) + '–' + fmtReading(q3)
  };
}

/* ============ Visual-tools toolbar (diagrams + charts) ============ *
 * Shared helpers for icon-only Copy / Screenshot buttons on charts and
 * diagrams. Toolbar reveals on hover/focus-within; buttons flash green
 * (success) or red (failure) for 1.5s.
 * -------------------------------------------------------------------- */
var __okuVisualTools = (function () {
  function flash(btn, kind, restoreIcon) {
    var icon = kind === 'ok' ? ICON_CHECK : ICON_CROSS;
    var cls  = kind === 'ok' ? 'flash-ok' : 'flash-fail';
    btn.innerHTML = icon;
    btn.classList.add(cls);
    setTimeout(function () {
      btn.classList.remove(cls);
      btn.innerHTML = restoreIcon;
    }, 1500);
  }

  function copyText(btn, text, restoreIcon) {
    __okuClipboardWrite(text)
      .then(function () { flash(btn, 'ok', restoreIcon); })
      .catch(function () { flash(btn, 'fail', restoreIcon); });
  }

  function slugifyFilename(s) {
    return String(s || 'diagram')
      .toLowerCase()
      .replace(/[^a-z0-9-]+/g, '-')
      .replace(/-+/g, '-')
      .replace(/^-|-$/g, '')
      .slice(0, 60) || 'diagram';
  }

  /* Render an SVG element to PNG and trigger a download.
     CSS variables don't survive serialization (they resolve against
     the document, not the cloned SVG), so we inline currentColor and
     a fixed --bg fallback. 2× DPR for crisp output. */
  function svgToPng(svgEl, filename) {
    if (!svgEl) { return Promise.reject(new Error('no svg')); }
    return new Promise(function (resolve, reject) {
      try {
        var bbox = svgEl.getBoundingClientRect();
        var w = bbox.width || (svgEl.viewBox && svgEl.viewBox.baseVal && svgEl.viewBox.baseVal.width)  || 800;
        var h = bbox.height || (svgEl.viewBox && svgEl.viewBox.baseVal && svgEl.viewBox.baseVal.height) || 600;

        // Clone so we don't mutate the live diagram.
        var clone = svgEl.cloneNode(true);
        if (!clone.getAttribute('xmlns')) {
          clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
        }
        if (!clone.getAttribute('width'))  clone.setAttribute('width',  w);
        if (!clone.getAttribute('height')) clone.setAttribute('height', h);
        // Inline computed CSS so var(--token) usages resolve through the
        // browser before serialization.
        inlineComputedStyles(svgEl, clone);

        var xml = new XMLSerializer().serializeToString(clone);
        var bg  = getComputedStyle(document.body).backgroundColor || '#ffffff';
        var blob = new Blob([xml], { type: 'image/svg+xml;charset=utf-8' });
        var url = URL.createObjectURL(blob);
        var img = new Image();
        img.onload = function () {
          var scale = Math.max(window.devicePixelRatio || 1, 2);
          var canvas = document.createElement('canvas');
          canvas.width  = Math.round(w * scale);
          canvas.height = Math.round(h * scale);
          var ctx = canvas.getContext('2d');
          ctx.fillStyle = bg;
          ctx.fillRect(0, 0, canvas.width, canvas.height);
          ctx.setTransform(scale, 0, 0, scale, 0, 0);
          ctx.drawImage(img, 0, 0, w, h);
          URL.revokeObjectURL(url);
          canvas.toBlob(function (pngBlob) {
            if (!pngBlob) { reject(new Error('toBlob failed')); return; }
            var a = document.createElement('a');
            a.href = URL.createObjectURL(pngBlob);
            a.download = slugifyFilename(filename) + '.png';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            setTimeout(function () { URL.revokeObjectURL(a.href); }, 100);
            resolve();
          }, 'image/png');
        };
        img.onerror = function (e) { URL.revokeObjectURL(url); reject(e); };
        img.src = url;
      } catch (e) { reject(e); }
    });
  }

  /* Inline computed styles from a live element tree onto a clone so
     CSS-variable-driven colors survive serialization. Walks both trees
     in lockstep. Property list kept short; pulling all of getComputedStyle
     bloats the SVG and slows large diagrams. */
  var STYLE_PROPS = ['fill', 'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin', 'stroke-dasharray', 'font-family', 'font-size', 'font-weight', 'text-anchor', 'color', 'opacity'];
  function inlineComputedStyles(live, clone) {
    if (!live || !clone) return;
    if (live.nodeType === 1 && clone.nodeType === 1) {
      var cs = getComputedStyle(live);
      var s = '';
      for (var i = 0; i < STYLE_PROPS.length; i++) {
        var v = cs.getPropertyValue(STYLE_PROPS[i]);
        if (v && v !== 'normal' && v !== 'none' && v !== '') {
          s += STYLE_PROPS[i] + ':' + v + ';';
        }
      }
      if (s) {
        var existing = clone.getAttribute('style') || '';
        clone.setAttribute('style', s + existing);
      }
    }
    var lc = live.children, cc = clone.children;
    if (!lc || !cc) return;
    for (var j = 0; j < lc.length && j < cc.length; j++) {
      inlineComputedStyles(lc[j], cc[j]);
    }
  }

  function makeToolbar(host, actions) {
    if (!host) return null;
    var existing = host.querySelector(':scope > .okt-bar');
    if (existing) existing.remove();
    host.classList.add('okt-host');
    var bar = document.createElement('div');
    bar.className = 'okt-bar';
    actions.forEach(function (a) {
      if (a && a.separator) {
        var sep = document.createElement('span');
        sep.className = 'okt-bar-sep';
        sep.setAttribute('aria-hidden', 'true');
        bar.appendChild(sep);
        return;
      }
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.title = a.title;
      btn.setAttribute('aria-label', a.title);
      btn.innerHTML = a.icon;
      btn.addEventListener('click', function (e) {
        e.stopPropagation();
        try { a.run(btn); }
        catch (err) { flash(btn, 'fail', a.icon); }
      });
      bar.appendChild(btn);
    });
    host.prepend(bar);
    return bar;
  }

  return { makeToolbar: makeToolbar, copyText: copyText, svgToPng: svgToPng, flash: flash };
})();

/* ============ Prism syntax highlighter (lazy CDN) ============ *
 * Loads Prism.js + autoloader on first call. Autoloader fetches
 * per-language components on demand, so this page-level script
 * stays small and Prism only pays for languages the page actually
 * uses. Tokens themed via chrome.css custom properties — no second
 * Prism theme stylesheet needed.
 * --------------------------------------------------------------- */
/* Where the shared runtime dependencies live.
 *
 * mermaid and Prism are identical bytes for every document, so `oku
 * vendor` fetches them once into the kit and every page reads that copy
 * — offline, and without a browser re-fetching 3.3 MB per cold load.
 * `__okuVendorBase` is set by build_standalone, whose pages carry no
 * `_oku/` link tag for __okuDocsRoot to derive a root from.
 *
 * Assigned lazily, never at module scope: __okuDocsRoot is a `var`
 * declared thousands of lines below, and reading it early yields
 * `undefined_oku/…` — the same trap the i18n table documents. */
function __okuVendorPath(part) {
  if (typeof window.__okuVendorBase === 'string') return window.__okuVendorBase;
  /* A page packed against an exported kit (`oku pack --kit`) loads each
     vendored dependency from a layer of its own, named for its content,
     so a new oku release leaves mermaid's address, and every reader's
     cached copy, as they were. The stub names each layer. */
  var layer = document.querySelector('meta[name="oku-vendor-' + part + '"]');
  if (layer && layer.content) return layer.content;
  return (typeof __okuKitBase === 'string' ? __okuKitBase : '_oku/') + 'vendor/';
}

var __prismLoader = (function () {
  var loadPromise = null;
  var VERSION = '1.29.0';
  var CDN = 'https://cdn.jsdelivr.net/npm/prismjs@' + VERSION + '/';

  function ensureScript(src) {
    return new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = src;
      s.async = true;
      // Only cross-origin when it IS cross-origin: a local vendored copy
      // over file:// is refused outright when marked anonymous.
      if (/^https?:/i.test(src)) s.crossOrigin = 'anonymous';
      s.onload = function () { resolve(); };
      s.onerror = function () { reject(new Error('failed to load ' + src)); };
      document.head.appendChild(s);
    });
  }

  /* Vendored copy first, CDN second. `rel` is the path under vendor/,
   * `cdnUrl` the original. A page that travels away from its vendor
   * directory still works — it just pays the network again. */
  // Which source actually served Prism's core. The autoloader's base has
  // to match it, and this is the only place that knows — see the comment
  // where languages_path is set.
  var servedLocally = false;

  /* `marksSource` says whether this file's outcome is the answer to
     "where did Prism come from". Only the core and the autoloader are:
     they decide what `languages_path` points at. Every later fetch used
     to write the flag too, so ONE optional preload failing flipped it to
     false long after the base was set — and the refusal below, which
     reads it, quietly stopped applying. Measured on a cold vendor
     directory: two preloads 404, and whether a third fence's grammar was
     refused depended on which promise settled first. */
  function ensureVendored(rel, cdnUrl, marksSource) {
    return ensureScript(__okuVendorPath('prism') + rel).then(
      function () { if (marksSource) servedLocally = true; },
      function () {
        if (marksSource) servedLocally = false;
        return ensureScript(cdnUrl);
      }
    );
  }

  function load() {
    if (loadPromise) return loadPromise;
    // Set the manual flag BEFORE prism.min.js runs so Prism doesn't
    // auto-highlight on DOMContentLoaded — we control the timing.
    window.Prism = window.Prism || {};
    window.Prism.manual = true;

    loadPromise = ensureVendored('prism/prism.min.js', CDN + 'prism.min.js', true)
      .then(function () {
        return ensureVendored(
          'prism/plugins/autoloader/prism-autoloader.min.js',
          CDN + 'plugins/autoloader/prism-autoloader.min.js',
          true
        );
      })
      .then(function () {
        /* What the vendored directory can actually serve, declared by
           the directory itself — `oku vendor` writes carried.js beside
           the components. A script rather than JSON because a
           standalone page is opened over file://, where fetch is
           refused before a request is made.

           Absent (no vendor, or a kit from before this) leaves
           `__okuPrismCarried` undefined and the refusal below stands
           down, which is the behaviour every page had until now. */
        if (!servedLocally || window.__okuPrismCarried) return null;
        return ensureScript(__okuVendorPath('prism') + 'prism/carried.js').catch(function () {});
      })
      .then(function () {
        if (window.Prism && window.Prism.plugins && window.Prism.plugins.autoloader) {
          // The autoloader takes ONE base, so a language outside the
          // vendored set cannot fall back to the CDN per-language. It
          // points at the vendored components when they are there —
          // an unvendored language then renders unhighlighted, the same
          // degradation as an offline page has today.
          //
          // The test is what just LOADED, not a build-time flag.
          // `__okuVendoredPrism` is injected by build_standalone only, so
          // in dist/site and under `oku serve` this read as "no vendored
          // Prism" however complete the copy sitting next to the page
          // was, and every component came from the CDN: with the network
          // gone, a dist/site page highlighted only the grammars inside
          // prism.min.js. Measured on architecture.html — five Mermaid
          // fences at 0 tokens against 83/50/72/25/24 in the standalone
          // build of the same page. If the core came from the local copy,
          // its components are in the same directory by construction.
          window.Prism.plugins.autoloader.languages_path =
            (servedLocally ? __okuVendorPath('prism') + 'prism/components/' : CDN + 'components/');

          /* A grammar can ask for a component out of the DOCUMENT's own
             content, and Prism's markdown grammar does: its `wrap` hook
             reads a fence's info string and calls
             `autoloader.loadLanguages(thatString)` directly. So a page
             that DOCUMENTS this kit — one showing an `oku-chart` fence
             inside a markdown sample — makes the reader's browser fetch
             `prism-oku-chart.min.js`, which cannot exist. Measured on
             this repo's own reference page: one net::ERR_FILE_NOT_FOUND
             per load, the page otherwise correct, and nothing in the
             build saying anything was wrong.

             The call comes through this property, which is why the fix
             sits here rather than in a hook: neither the autoloader's
             own `complete` hook nor the kit's nested-language pass is on
             that path, and both were tried before the stack trace said
             so. Refusing is the whole of it — a name the kit cannot
             serve leaves the block as text, which is what the 404 left
             behind anyway, minus the request.

             The `oku-` prefix is refused wherever Prism came from: it
             can never be a grammar. Everything else is judged against
             what the LOCAL directory says it carries, which is a fact
             rather than a guess — a component that is not there answers
             404 and leaves the block as text, so refusing it loses
             nothing and costs no request. Measured on this repo's own
             docs before the rule existed: 16 ```text fences, one failed
             request each, plus one per ```hcl or any other grammar the
             baseline list had not thought of.

             Two things keep it from silently dropping highlighting.
             It only applies when the core was served locally — from the
             CDN every real grammar is reachable and none of this
             applies. And the alias map comes with the list, resolved
             the way the autoloader resolves it (```rb is ruby,
             ```adoc is asciidoc), because a rule reading ids alone
             refuses every alias of a language it is carrying. */
          var _load = window.Prism.plugins.autoloader.loadLanguages;
          if (typeof _load === 'function') {
            window.Prism.plugins.autoloader.loadLanguages = function (langs, success, error) {
              var want = typeof langs === 'string' ? [langs] : (langs || []);
              var have = servedLocally ? window.__okuPrismCarried : null;
              var refused = want.filter(function (l) {
                var name = String(l);
                if (/^oku-/.test(name)) return true;
                if (!have || !have.ids) return false;
                var id = (have.aliases && have.aliases[name.toLowerCase()]) || name.toLowerCase();
                return have.ids.indexOf(id) < 0;
              });
              if (refused.length) {
                if (typeof error === 'function') error(refused);
                return;
              }
              return _load.apply(this, arguments);
            };
          }
        }
        // Eagerly preload the languages most commonly nested inside
        // other languages — bash inside Markdown fences, JSON and YAML
        // inside fences. Prism's markup grammar inlines a <script> /
        // <style> body ONLY when the embedded grammar is already loaded
        // at first-highlight time. Without this preload the body shows
        // as raw text until the autoloader's second pass — which we
        // can't safely re-trigger because our line-wrap mutation
        // invalidates the anchor.
        //
        // javascript and css were on this list and are NOT here now:
        // both are compiled into prism.min.js, so their grammars are
        // registered before this runs and there is no component file to
        // fetch. Asking for one was two 404s per page on any vendor
        // directory built from the component list as resolved — visible
        // only after that list stopped fetching what the core already
        // had, and silent before it because the request happened to
        // succeed. Nested <script> / <style> highlighting is held by
        // browser/test_nested_code_highlighting.py.
        return Promise.all(['bash', 'json', 'yaml'].map(function (lang) {
          return ensureVendored(
            'prism/components/prism-' + lang + '.min.js',
            CDN + 'components/prism-' + lang + '.min.js'
          ).catch(function () {});
        }));
      })
      .then(function () {
        // Register the per-element post-process exactly once. The
        // autoloader replaces innerHTML asynchronously per block as
        // its language module arrives — wrapping in a .then() after
        // highlightAll() is racy. The `complete` hook fires after each
        // element's final highlight pass, which is the safe handoff.
        if (window.Prism && window.Prism.hooks && typeof _hdtAfterPrismHighlight === 'function') {
          window.Prism.hooks.add('complete', function (env) {
            _hdtAfterPrismHighlight(env);
          });
        }
        /* Never re-highlight a block that no longer contains only code.
         *
         * highlightElement reads `element.textContent` and then writes
         * `element.innerHTML`. Once <oku-annotated-code> has built, the
         * code element also holds its marker chips and the hover
         * tooltips carrying the annotation bodies — so a second pass
         * reads the commentary as if it were program text, highlights
         * it as source, and wipes the chips on the way out. That is the
         * reported defect: a page inflated by the full length of its
         * own annotations.
         *
         * More than one driver highlights a given block — the element
         * does its own, and the page-level highlightAll sweeps the
         * whole document on `oku:rendered` — and neither can see the
         * other's timing. So the guard cannot live at a call site; it
         * has to live at the one point every path goes through.
         *
         * Blanking env.code makes Prism fire `complete` and return
         * WITHOUT touching innerHTML, which is the same suppression the
         * autoloader itself uses while a grammar is in flight. */
        if (window.Prism && window.Prism.hooks) {
          window.Prism.hooks.add('before-sanity-check', function (env) {
            var el = env && env.element;
            var host = el && el.closest && el.closest('oku-annotated-code');
            if (host && host._okuMarkersBuilt) env.code = '';
          });
        }
        return window.Prism;
      });
    return loadPromise;
  }

  function highlightAll(root) {
    // Skip if no language-tagged blocks exist on the page — saves the
    // CDN round-trip for plain-text-only pages.
    var ctx = root || document;
    var blocks = ctx.querySelectorAll('code[class*="language-"]');
    if (!blocks.length) return Promise.resolve();
    return load().then(function (Prism) {
      if (Prism && typeof Prism.highlightAllUnder === 'function') {
        Prism.highlightAllUnder(ctx);
      } else if (Prism && typeof Prism.highlightAll === 'function') {
        Prism.highlightAll();
      }
    }).catch(function (e) {
      window.dispatchEvent(new CustomEvent('oku:warnings', {
        detail: [{ code: 'prism-load-failed', msg: 'Could not load Prism: ' + (e.message || e), level: 'info' }]
      }));
    });
  }
  /* Highlight `root` in ONE pass, for a caller that has to decorate the
     result afterwards.
   *
   * highlightAll cannot serve that caller. It hands the element to the
   * autoloader, which — when the grammar is not loaded yet — blanks the
   * pass, fetches the module, and calls highlightElement AGAIN. The
   * second call re-reads `code.textContent`. Anything the caller put
   * inside the block in between is read as if it were program text and
   * baked into the code: <oku-annotated-code> injected its marker chips
   * and hover tooltips there, so a 4-line program came back 4695px tall
   * with its own commentary highlighted as source, and the markers and
   * tooltips wiped. The promise from highlightAll resolves when the
   * highlight was REQUESTED, which is inside that window, so no amount
   * of waiting on it is safe.
   *
   * So load the grammar first and only then highlight. With the module
   * present the autoloader does not suppress anything, one `complete`
   * fires, and there is no second read to lose the race to.
   *
   * Never rejects — resolves false when Prism could not be used at all,
   * so the caller can decorate the plain block instead of dropping its
   * decoration on an offline page. */
  function highlightOnce(root, lang) {
    var blocks = root ? root.querySelectorAll('code[class*="language-"]') : [];
    if (!blocks.length) return Promise.resolve(false);
    return load().then(function (Prism) {
      if (!Prism || typeof Prism.highlightAllUnder !== 'function') return false;
      var auto = Prism.plugins && Prism.plugins.autoloader;
      var ready = (!lang || !auto)
        ? Promise.resolve()
        // loadLanguages resolves aliases (js → javascript) and pulls
        // dependencies, is a no-op when already loaded, and calls the
        // error arm for a language that does not exist. Every one of
        // those ends the same way here: highlight with what we have.
        : new Promise(function (resolve) { auto.loadLanguages([lang], resolve, resolve); });
      return ready.then(function () {
        Prism.highlightAllUnder(root);
        return true;
      });
    }).catch(function (e) {
      window.dispatchEvent(new CustomEvent('oku:warnings', {
        detail: [{ code: 'prism-load-failed', msg: 'Could not load Prism: ' + (e.message || e), level: 'info' }]
      }));
      return false;
    });
  }

  return { load: load, highlightAll: highlightAll, highlightOnce: highlightOnce };
})();

/* ============ <oku-diagram> — Mermaid (lazy-loaded) ============ */
var __mermaidLoader = (function () {
  var loadPromise = null;

  /* Build the Mermaid initialize() payload from the page's resolved CSS
     tokens. Using `theme: 'base'` gives us full control over node /
     edge / actor colors so flowcharts and sequence diagrams pick up
     the page's accent + surface palette in both light and dark modes.
     Mermaid requires concrete hex/rgb values, not CSS var() refs, so
     we resolve via getComputedStyle. */
  function token(name, fallback) {
    var v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v || fallback;
  }
  function buildConfig() {
    var accent       = token('--accent',         '#0f766e');
    var accentSoft   = token('--accent-soft',    '#ccfbf1');
    var accentStrong = token('--accent-strong',  '#115e59');
    var text         = token('--text',           '#1f1d2c');
    var textSoft     = token('--text-soft',      '#605d80');
    var textFaint    = token('--text-faint',     '#8b8aa0');
    var surface      = token('--surface',        '#ffffff');
    var surface2     = token('--surface-2',      '#f5f3ff');
    var border       = token('--border',         '#e6e2ef');
    var bg           = token('--bg',             '#fafaf9');
    var danger       = token('--danger',         '#b91c1c');
    var dangerSoft   = token('--danger-soft',    '#fee2e2');
    var isDark       = document.documentElement.getAttribute('data-theme') === 'dark';
    var series2      = token('--series-2',       '#b45309');
    var series3      = token('--series-3',       '#4338ca');
    var series5      = token('--series-5',       '#15803d');
    var series6      = token('--series-6',       '#be185d');
    var series7      = token('--series-7',       '#0369a1');
    return {
      startOnLoad: false,
      // Diagram text is not always trusted (agents write it, a board
      // opens any Markdown), so this is said, not left to a default;
      // Mermaid's `secure` list keeps both out of a %%{init}%%. With
      // suppressErrorRendering a failed render throws and leaves
      // nothing on <body>. Held by browser/test_mermaid_security.py.
      securityLevel: 'strict',
      suppressErrorRendering: true,
      theme: 'base',
      // 12.x defaults the graph types to the ELK layout and to the
      // 'neo' look, which ignore the spacing below and shade nodes
      // under the kit's palette. Other types keep their own layouts.
      look: 'classic',
      state: { layout: 'dagre' },
      class: { layout: 'dagre' },
      er: { layout: 'dagre' },
      requirement: { layout: 'dagre' },
      fontFamily: 'Inter, -apple-system, sans-serif',
      // Cap default font size so state / mindmap diagrams that have
      // few labels don't blow them up to 24-30px — Mermaid's default
      // scales the font with the diagram, which reads as cramped in
      // an example-pair render column. 13px is comfortable inline;
      // the lightbox still upscales when the reader opens it.
      fontSize: 13,
      // Flowchart geometry: curved edges + generous spacing read far
      // less "boring boxes-and-lines" than the sharp default.
      flowchart: { layout: 'dagre', curve: 'basis', useMaxWidth: true, padding: 14, nodeSpacing: 46, rankSpacing: 54, diagramPadding: 8 },
      themeVariables: {
        /* Mermaid derives the colours it is not given by lightening or
           darkening the ones it is, and `darkMode` is the flag that
           decides which direction. Left at its default (false) on a
           dark page, the mindmap root node computed to black — the one
           node whose fill Mermaid derives rather than reads from
           cScale0. Measured: rgb(0,0,0) on #1e1b29 before, the accent
           after. */
        darkMode: isDark,
        // Flowchart / generic
        background:       bg,
        primaryColor:     accentSoft,
        primaryTextColor: text,
        primaryBorderColor: accent,
        secondaryColor:   surface2,
        secondaryTextColor: text,
        secondaryBorderColor: border,
        tertiaryColor:    surface,
        tertiaryTextColor: text,
        tertiaryBorderColor: border,
        mainBkg:          surface,
        nodeBorder:       accent,
        clusterBkg:       surface2,
        clusterBorder:    border,
        lineColor:        accent,
        textColor:        text,
        titleColor:       text,
        edgeLabelBackground: bg,
        // Sequence
        actorBkg:         surface,
        actorBorder:      accent,
        actorTextColor:   text,
        actorLineColor:   textFaint,
        signalColor:      text,
        signalTextColor:  text,
        labelBoxBkgColor: accentSoft,
        labelBoxBorderColor: accent,
        labelTextColor:   accentStrong,
        loopTextColor:    text,
        noteBkgColor:     accentSoft,
        noteBorderColor:  accent,
        noteTextColor:    accentStrong,
        activationBkgColor: accentSoft,
        activationBorderColor: accent,
        sequenceNumberColor: bg,
        // State / class
        stateBkg:         surface,
        stateBorder:      accent,
        // Text colour on state-diagram labels — Mermaid defaults to
        // a white-ish stateLabelColor that's invisible against our
        // light surface. Pin to --text so it tracks the theme.
        stateLabelColor:  text,
        labelColor:       text,
        altBackground:    surface2,
        compositeBackground: surface2,
        compositeBorder:  border,
        compositeTitleBackground: bg,
        innerEndBackground: textSoft,
        // ER / class diagram colours — same family so the tokens
        // stay consistent.
        attributeBackgroundColorPrimary: surface,
        attributeBackgroundColorSecondary: surface2,
        classText:        text,
        relationColor:    textSoft,
        relationLabelColor: text,
        // Mindmap / timeline / journey. Every other value here is
        // resolved from a token; these five were literals, and the
        // literals are the LIGHT theme's values — so a mindmap node
        // stayed #b45309 after the reader switched to dark, on a page
        // where everything around it had inverted. The re-render on
        // `oku:theme-changed` was working the whole time; there was
        // nothing theme-dependent left in these six lines for it to
        // pick up. `--series-*` exists for exactly this and inverts
        // per theme.
        cScale0: accent,
        cScale1: series2,
        cScale2: series3,
        cScale3: series5,
        cScale4: series6,
        cScale5: series7,
        cScaleLabel0: text,
        cScaleLabel1: text,
        cScaleLabel2: text,
        cScaleLabel3: text,
        cScaleLabel4: text,
        cScaleLabel5: text,
        // Gantt
        gridColor:        border,
        sectionBkgColor:  surface2,
        sectionBkgColor2: surface,
        taskBkgColor:     accentSoft,
        taskTextColor:    text,
        taskTextDarkColor: text,
        taskTextLightColor: text,
        taskTextOutsideColor: text,
        taskTextClickableColor: accentStrong,
        activeTaskBkgColor: accent,
        activeTaskBorderColor: accentStrong,
        doneTaskBkgColor: surface,
        doneTaskBorderColor: textFaint,
        critBkgColor:     dangerSoft,
        critBorderColor:  danger,
      },
    };
  }
  function load() {
    if (loadPromise) return loadPromise;
    loadPromise = new Promise(function (resolve, reject) {
      var script = document.createElement('script');
      // Vendored copy first: mermaid is 3.3 MB and identical for every
      // page, so re-fetching it per document is the waste this avoids.
      script.src = __okuVendorPath('mermaid') + 'mermaid.min.js';
      script.async = true;
      // The release cli.py vendors, and its digest (test_vendor_pins).
      script.dataset.okuFallback = 'https://cdn.jsdelivr.net/npm/mermaid@12.4.1/dist/mermaid.min.js';
      script.onload = function () {
        try {
          window.mermaid.initialize(buildConfig());
          resolve(window.mermaid);
        } catch (e) { reject(e); }
      };
      script.onerror = function () {
        // The vendored copy is absent (a file that travelled away from
        // its vendor directory, or `oku vendor` never run). Fall back to
        // the CDN once, then give up — a diagram that cannot draw says
        // so rather than sitting on "loading" forever.
        var fallback = script.dataset.okuFallback;
        if (!fallback) { reject(new Error('Mermaid failed to load')); return; }
        var retry = document.createElement('script');
        retry.src = fallback;
        retry.integrity = 'sha384-z0cuOi4jvuyyFKlaE/uufTDT1IuX+FasUgwIYWcQpTQbzihEruzZs4waB7YMxREO';
        retry.crossOrigin = 'anonymous';
        retry.async = true;
        retry.onload = function () {
          try {
            window.mermaid.initialize(buildConfig());
            resolve(window.mermaid);
          } catch (e) { reject(e); }
        };
        retry.onerror = function () { reject(new Error('Mermaid failed to load')); };
        document.head.appendChild(retry);
      };
      document.head.appendChild(script);
    });
    return loadPromise;
  }
  // Re-initialize Mermaid on theme toggle so diagrams pick up dark/light tokens.
  function reset() {
    if (!loadPromise || !window.mermaid) return;
    window.mermaid.initialize(buildConfig());
  }
  return { load: load, reset: reset };
})();

/* Resolves once this document has a layout. Mermaid measures labels
 * with getBBox() on <body>, and in a frame whose box is display:none
 * every label is 0 x 0 and it throws; see CLAUDE.md, "A diagram is
 * drawn in a document that has a layout". */
var __okuLaidOut = (function () {
  var waiting = null;
  function laidOut() {
    return !!document.body && document.body.getClientRects().length > 0;
  }
  return function () {
    if (laidOut()) return Promise.resolve();
    if (!waiting) {
      waiting = new Promise(function (resolve) {
        var ro = new ResizeObserver(function () {
          if (!laidOut()) return;
          ro.disconnect();
          waiting = null;
          resolve();
        });
        ro.observe(document.documentElement);
      });
    }
    return waiting;
  };
})();

/* Mermaid measured this drawing without a layout: a label with text
 * in a 0 x 0 box, no sized label box at all, or (diagrams drawn in
 * <text>) a viewBox that is its padding around nothing. */
function __okuDrewBlind(svg) {
  var boxes = svg.querySelectorAll('foreignObject');
  var sized = 0;
  for (var i = 0; i < boxes.length; i++) {
    var w = parseFloat(boxes[i].getAttribute('width')) || 0;
    var h = parseFloat(boxes[i].getAttribute('height')) || 0;
    if (w > 0 && h > 0) sized++;
    else if (boxes[i].textContent.trim()) return true;
  }
  if (boxes.length && !sized) return true;
  var vb = svg.viewBox && svg.viewBox.baseVal;
  return !!vb && vb.width > 0 && vb.width <= 24 && vb.height <= 24;
}

/* Resolve `var(--token)` in a Mermaid source before Mermaid sees it.
 *
 * Mermaid's classDef/style grammar takes CSS *values*, not CSS
 * *functions* — it has no production for `(`, so
 *
 *     classDef fmt fill:var(--surface-2),stroke:var(--border)
 *
 * dies with `Expecting 'SEMI', 'NEWLINE', … got '(-'` and the whole
 * diagram is replaced by a parse-error card. Which put the kit at odds
 * with its own instruction: every other hand-drawn figure is told to
 * take its colour from the kit's tokens so it follows the accent and
 * both themes, and a diagram was the one place that advice did not work.
 *
 * Resolved HERE rather than in the source cleaning, so `_src` keeps the
 * token the author wrote. Every diagram re-renders on
 * `oku:theme-changed`, so resolving at hand-off means the colours are
 * re-read per theme instead of frozen at first paint — the token
 * behaves the way it does everywhere else in the kit.
 *
 * A token that resolves to nothing is left as written: the parse error
 * that follows names the token, which is more use to the author than a
 * silent substitution that renders the wrong colour. */
function __okuResolveCssVars(src) {
  if (!src || src.indexOf('var(--') < 0) return src;
  var probe = getComputedStyle(document.documentElement);
  var out = src;
  // `var(--a, var(--b))` needs more than one pass; the inner group
  // cannot match across the nested parens.
  for (var pass = 0; pass < 4 && out.indexOf('var(--') >= 0; pass++) {
    var before = out;
    out = out.replace(/var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*?)\s*)?\)/g, function (whole, name, fallback) {
      var value = (probe.getPropertyValue(name) || '').trim();
      if (value) return value;
      return (fallback !== undefined && fallback !== '') ? fallback : whole;
    });
    if (out === before) break;
  }
  return out;
}

/* Make every id inside a rendered diagram unique to that diagram.
 *
 * An id is document-global and `url(#name)` resolves through
 * getElementById, so the FIRST match in the document wins no matter
 * which SVG asked. Mermaid namespaces most of its ids with the diagram's
 * root id, and forgets some: on docs/diagrams.html three diagrams each
 * defined `<marker id="arrowhead">` and nine arrows referenced it. The
 * sequence diagram's marker is 12x12 with markerUnits="userSpaceOnUse";
 * the journey and timeline ones are 6x4 with the default strokeWidth
 * units — so both of those drew the sequence diagram's arrowhead, at the
 * wrong size, because it happened to come first in the page. The mindmap
 * and sankey diagrams likewise shared `node-1`..`node-5`.
 *
 * Renames only what Mermaid left unprefixed: an id already starting with
 * the root's is unique by construction, and rewriting it would mean
 * rewriting the <style> rules Mermaid builds around it for no gain.
 *
 * References are rewritten in the same pass — `url(#…)` in any
 * attribute, `href`/`xlink:href`, and `#…` inside the SVG's own <style>
 * — because a rename that leaves a reference behind trades a wrong
 * arrowhead for a missing one. */
function __okuNamespaceSvgIds(svg, uid) {
  if (!svg) return;
  var owned = svg.querySelectorAll('[id]');
  var renames = [];
  var taken = {};
  Array.prototype.forEach.call(owned, function (el) {
    var id = el.getAttribute('id');
    if (!id) return;
    // Mermaid 12 prefixes its own ids with the svg's: those keep their
    // name but are deduplicated too (a mindmap node's <g> and its
    // background <path> share one).
    var mine = svg.id && id.indexOf(svg.id) === 0;
    var to = mine ? id : uid + '-' + id;
    if (taken[to]) {
      // Mermaid can repeat an id WITHIN one diagram too: the timeline
      // renderer names 13 node backgrounds `node-undefined`, having
      // interpolated a value it never set. Nothing references them, but
      // a duplicate id is a hazard whatever today's references are, and
      // leaving them in makes "no duplicate ids" untestable. Only the
      // first keeps the plain name — it is the one getElementById would
      // have returned, so it is the one references below must follow.
      el.setAttribute('id', to + '-' + (++taken[to]));
      return;
    }
    taken[to] = 1;
    if (mine) return;
    renames.push([id, to]);
    el.setAttribute('id', to);
  });
  if (!renames.length) return;

  var all = svg.querySelectorAll('*');
  renames.forEach(function (pair) {
    var from = pair[0], to = pair[1];
    var urlFrom = 'url(#' + from + ')';
    var urlTo = 'url(#' + to + ')';
    Array.prototype.forEach.call(all, function (el) {
      Array.prototype.forEach.call(el.attributes, function (attr) {
        if (attr.value.indexOf(urlFrom) >= 0) {
          el.setAttribute(attr.name, attr.value.split(urlFrom).join(urlTo));
        } else if ((attr.name === 'href' || attr.name === 'xlink:href') && attr.value === '#' + from) {
          el.setAttribute(attr.name, '#' + to);
        }
      });
    });
    Array.prototype.forEach.call(svg.querySelectorAll('style'), function (style) {
      if (style.textContent.indexOf('#' + from) >= 0) {
        style.textContent = style.textContent.split('#' + from).join('#' + to);
      }
    });
  });
}

/* ============ Comparison-card previews ============ *
 *
 * A compare-card that links to a figure on the same page can show that
 * figure's silhouette under its title. `docs/charts.md` offers 43 chart
 * types as 43 cards; without this the reader picks a shape by reading
 * the word for it, which is the one thing a chooser of shapes should not
 * ask them to do.
 *
 * Three decisions, each load-bearing.
 *
 * **The preview is cloned from the rendered figure, never authored.** A
 * miniature payload beside the real one is a copy, and a copy drifts:
 * the card would keep previewing a shape its own section had stopped
 * drawing, and nothing would fail. Cloning cannot disagree with the
 * target because it IS the target.
 *
 * **The words go, the shape stays**, and it takes two mechanisms because
 * there are two media. The source figures are laid out for ~710px and a
 * card gives them ~170px, so a label lands near 3px — not small writing,
 * just dirt. SVG text is deleted here, exhaustively. The HTML bar family
 * cannot be treated that way: its row label and value readout ARE the
 * first and third columns of the chart's grid, and removing them
 * collapses the track between into a 9px speck, so those are hidden in
 * CSS instead, which keeps the columns.
 *
 * The stylesheet's `.compare-card.compare-card-link` block was already
 * here before this — legends, backdrops and zone chips hidden, strokes
 * thickened for exactly this reduction. The styling half of the feature
 * had shipped; the half that puts a figure in the card had not, which is
 * why the page has been promising a preview nobody could see.
 *
 * **Opt-in per grid.** Every compare-grid in the kit links somewhere;
 * switching this on globally would grow a thumbnail under cards whose
 * author never asked for one, on pages nobody re-checked.
 */
var __okuComparePreviewSeq = 0;
var __okuComparePreviewRO = null;

/* The figure this anchor owns: the first one after it in document order,
 * stopping at the next heading that carries an id — that heading owns
 * everything past it. `anchor.contains` is what lets the anchor be a
 * section as well as a heading; without it a `<section id=…>` would stop
 * on its own `<h2 id=…>` and report no figure. */
function __okuFigureForAnchor(anchor, scope) {
  var walker = document.createTreeWalker(scope, NodeFilter.SHOW_ELEMENT, null);
  walker.currentNode = anchor;
  while (walker.nextNode()) {
    var e = walker.currentNode;
    if (!anchor.contains(e) && /^H[1-6]$/.test(e.tagName) && e.id) return null;
    // `svg.okc-svg` is the plot, and the class is doing real work: an
    // oku-chart holds its toolbar icons as inline SVG too, and a plain
    // querySelector('svg') on this page finds 288 of them against 43
    // plots. The rail's thumbnail carries the same scar.
    if (e.matches('svg.okc-svg, .bar-chart.okt-host')) return e;
    if (e.matches('oku-diagram, .mermaid')) {
      var inner = e.querySelector('svg:not(.okt-bar *)');
      if (inner) return inner;
    }
  }
  return null;
}

function __okuBuildComparePreview(fig) {
  var wrap = document.createElement('div');
  wrap.className = 'okt-compare-preview';
  // The card's title names the figure; the picture repeats it in a form
  // a screen reader cannot use, so it is decoration here by definition.
  wrap.setAttribute('aria-hidden', 'true');

  /* aria-hidden and focusable is the one combination that is worse than
   * either alone: the keyboard lands on something the screen reader has
   * been told does not exist. The source figures are interactive — a
   * scatter-matrix gives every cell `tabindex="0"` — and a clone inherits
   * all of it. `pointer-events: none` covers the mouse and nothing else,
   * so the tab stops are removed outright. */
  function makeInert(root) {
    if (root.hasAttribute('tabindex')) root.removeAttribute('tabindex');
    Array.prototype.forEach.call(root.querySelectorAll('[tabindex]'), function (n) {
      n.removeAttribute('tabindex');
    });
  }

  // What kind of chart this is, so the stylesheet can tune the reduction
  // per type. Only one type needs it today (a bubble's radius carries a
  // value, so it is the one thing that must not be normalised), but the
  // alternative is a rule that cannot express the exception at all.
  var host = fig.closest && fig.closest('oku-chart');
  if (host && host.getAttribute('type')) {
    wrap.setAttribute('data-oku-figure', host.getAttribute('type'));
  }

  var seq = ++__okuComparePreviewSeq;
  if (fig.tagName.toLowerCase() === 'svg') {
    var copy = fig.cloneNode(true);
    if (copy.id) copy.id = 'okcp-' + seq + '-' + copy.id;
    // Gradients, clip paths and markers the figure defines internally
    // arrive as duplicate ids, and `url(#name)` takes the FIRST match in
    // the document. The preview sits above <main>'s figures on the page,
    // so without this the real chart starts drawing with the thumbnail's
    // definitions — the same defect the diagram thumbnails rewrite away.
    __okuNamespaceSvgIds(copy, 'okcp' + seq);
    copy.removeAttribute('width');
    copy.removeAttribute('height');
    copy.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    copy.setAttribute('aria-hidden', 'true');
    copy.removeAttribute('role');
    // Every remaining word goes, and this is deliberately blunt rather
    // than a list of label classes. The stylesheet's enumeration removes
    // FURNITURE — legend boxes, backdrops, zone chips, whole titled
    // groups — and it can do that because those are named things. Words
    // are not: dropping the enumerated ones left the gauge reading "92 /
    // of monthly window remaining" at 3px, and the row labels on
    // dot-plot, lollipop and dumbbell. A class list has to be extended
    // by whoever adds the next chart type; `text` cannot rot.
    Array.prototype.forEach.call(copy.querySelectorAll('text, title'), function (t) {
      t.parentNode.removeChild(t);
    });
    // The clone goes back inside an <oku-chart>, and it has to: 197 rules
    // in chrome.css are written `oku-chart .okc-…`, so a chart lifted out
    // of its host matches none of them and every fill falls back to the
    // initial value — BLACK. That is not a subtle shift; scatter-matrix
    // rendered as a black square on a white card and the sparkline's area
    // went from teal to black. Copying resolved colours onto the clone
    // instead would freeze them at clone time and break on a theme flip.
    //
    // The shell is inert by the kit's own reparent guard (`_initialized`,
    // the same flag that keeps a chart from re-rendering when the
    // lightbox moves it). `type` is carried over because rules are keyed
    // on it too, and the rail is taught to skip anything inside a
    // preview — otherwise this shell would claim a landmark.
    var shell = document.createElement('oku-chart');
    shell._initialized = true;
    shell.setAttribute('aria-hidden', 'true');
    // Deliberately NOT carrying `type`. No rule in chrome.css keys on
    // `oku-chart[type=…]`, so it bought nothing — and the shells sit
    // ABOVE the worked examples in document order, so a `type` on them
    // made `oku-chart[type="line"]` resolve to a preview. That is not a
    // hypothetical: it hovered a decoration instead of the real chart,
    // the toolbar never appeared, and the fullscreen click timed out.
    // Per-type tuning goes on `data-oku-figure`, on the wrap.
    shell.setAttribute('data-oku-preview-shell', '1');
    makeInert(copy);
    shell.appendChild(copy);
    wrap.appendChild(shell);
    return wrap;
  }

  // The bar family renders as HTML + CSS, so it has no viewBox to scale
  // through and is fitted by transform instead. Transform only — laying
  // it out at the smaller width would re-wrap the labels rather than
  // shrink the bars, and the point is the silhouette.
  var el = fig.cloneNode(true);
  el.removeAttribute('role');
  el.removeAttribute('aria-label');
  // The clone keeps `data-hdc-bars-bound` from its source, and that is
  // what keeps the bar wiring off a decoration: its guard skips a host
  // that already carries it. Removing it is what wired every clone.
  makeInert(el);
  wrap.appendChild(el);
  wrap._okuFitScale = function () {
    // The source is measured every time rather than cached: it is the
    // one element whose width tracks the reading column, so re-reading
    // it is what keeps the preview honest when the column changes.
    // In the clone's own frame, which is the zoomed column's: a client
    // width written as-is laid the clone out a quarter wider at 1.25.
    var natural = fig.getBoundingClientRect().width / __okuZoomOf(wrap);
    var avail = wrap.clientWidth;
    if (!natural || !avail) return;
    el.style.width = natural + 'px';
    // Fitted inside the box both ways, as the SVG previews are by their
    // viewBox. Width alone cropped a clone taller than the 104px box top
    // and bottom: any bar chart of a dozen rows, and every bar chart at
    // phone width once the clone stacks its rows as its source does.
    // `offsetHeight` is the clone's layout height at the source's width,
    // which the transform below does not change.
    var scale = Math.min(avail / natural, el.offsetHeight ? wrap.clientHeight / el.offsetHeight : Infinity);
    el.style.transformOrigin = 'center center';
    el.style.transform = 'scale(' + scale.toFixed(4) + ')';
  };
  return wrap;
}

function wireComparePreviews(root) {
  var scope = document.querySelector('main');
  if (!scope) return;
  var cards = (root || document).querySelectorAll(
    '.compare-grid[data-oku-preview] .compare-card[href^="#"]'
  );
  var pending = [];
  Array.prototype.forEach.call(cards, function (card) {
    if (card._okuPreviewBuilt) return;
    var target = document.getElementById(card.getAttribute('href').slice(1));
    if (!target) return;
    var fig = __okuFigureForAnchor(target, scope);
    if (!fig) return;
    var preview = __okuBuildComparePreview(fig);
    if (!preview) return;
    card._okuPreviewBuilt = true;
    // Under the title, above the body: the picture of the thing sits
    // with the name of the thing.
    var head = card.querySelector('.compare-card-head');
    if (head && head.nextSibling) card.insertBefore(preview, head.nextSibling);
    else card.appendChild(preview);
    if (preview._okuFitScale) pending.push(preview);
  });
  // One batched read after every write, rather than a read per card
  // interleaved with the inserts above.
  pending.forEach(function (p) { p._okuFitScale(); });
  // A transform-fitted preview has to be re-fitted whenever its box
  // changes, and a window-resize listener is not enough: pinning the
  // Contents drawer insets the reading column without resizing the
  // window, and so does the width control. Measured at 360px before
  // this: the SVG previews reflowed to 286px and the three bar previews
  // stayed at the 170px they were fitted to on the desktop layout.
  if (pending.length && window.ResizeObserver) {
    if (!__okuComparePreviewRO) {
      __okuComparePreviewRO = new ResizeObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.target._okuFitScale) entry.target._okuFitScale();
        });
      });
    }
    pending.forEach(function (p) { __okuComparePreviewRO.observe(p); });
  }
}

window.addEventListener('oku:rendered', function () {
  wireComparePreviews(document);
});

class OkuDiagram extends HTMLElement {
  connectedCallback() {
    // Guard against re-init when the host is moved (same reason as
    // OkuChart). "Expand to fullscreen" moves the LIVE element into the
    // lightbox and back on close, and every reparent fires
    // connectedCallback again. The first init CONSUMES the
    // <script type="text/x-mermaid"> source node — the innerHTML write
    // below replaces it — so a second pass reads an empty string,
    // mermaid.parse('') rejects with "No diagram type detected matching
    // given configuration for text:", and the rendered diagram is
    // replaced by the parse-error card in the lightbox AND back in the
    // page, with one bogus mermaid-render-failed warning per move.
    if (this._initialized) return;
    this._initialized = true;
    var srcNode = this.querySelector('script[type="text/x-mermaid"]');
    var src = srcNode ? srcNode.textContent.trim() : '';
    var caption = this.getAttribute('caption') || '';
    this.classList.add('okd-wrap');
    // Two stacked views: rendered SVG and the raw Mermaid source. The
    // toolbar's first button toggles between them. Source is wrapped
    // in a language-mermaid <code> so the existing Prism + line-number
    // pipeline picks it up.
    this.innerHTML =
      '<div class="okd-render" aria-label="Diagram loading">Rendering…</div>' +
      '<pre class="okd-source" hidden><code class="language-mermaid">' + escapeXml(src) + '</code></pre>' +
      (caption ? '<figcaption class="okd-caption">' + escapeXml(caption) + '</figcaption>' : '');
    var renderHost = this.querySelector('.okd-render');
    var self = this;
    this._src = src;
    // Best-effort source cleanup. The most common reason Mermaid
    // explodes ("Syntax error in text") is that HTML entities leaked
    // into the source during a markdown→DOM round-trip (`&lt;` instead
    // of `<`, `&amp;` instead of `&`). Decode them before parsing; if
    // Mermaid still can't make sense of the result, our catch handler
    // shows the source and the error rather than the framework's bomb.
    //
    // A curly quote is NOT one of those. It is an ordinary character to
    // Mermaid's lexer, so `A["the “quoted” label"]` parses and draws —
    // and this pass used to rewrite it to `A["the "quoted" label"]`,
    // whose straight quotes close the string one word in. Measured on
    // one diagram carrying six labels: every label was lost and the
    // whole figure became a `Parse error on line 2` card, on a page
    // whose author had done nothing but write typographic prose inside
    // a node. The conversion could only ever turn a label Mermaid
    // accepts into one it does not — curly quotes used AS delimiters
    // (`A[“label”]`) already parse, as the label's own text.
    var cleanSrc = src
      .replace(/&lt;/g,   '<')
      .replace(/&gt;/g,   '>')
      .replace(/&quot;/g, '"')
      .replace(/&#39;/g,  "'")
      .replace(/&amp;/g,  '&')   // &amp; last — otherwise we'd double-decode
      .replace(/ /g,         ' ');  // non-breaking space → regular space
    self._src = cleanSrc;
    // Parse first, so a syntax error reaches the catch below as the
    // parser's message and render() only sees valid source.
    self._draw(renderHost, { parse: true })
      .then(function () {
        self._rendered = true;
        self._attachToolbar();
      })
      .catch(function (err) {
        // Stable id so the warning panel can jump-link back here.
        if (!self.id) self.id = 'okd-error-' + Math.random().toString(36).slice(2, 9);
        var raw = String((err && err.message) || err);
        // Replace our own render surface with the source-as-fallback
        // card. The framework's "bomb" SVG is suppressed entirely; the
        // reader sees the diagram source (still useful — Mermaid
        // syntax reads like a structured outline) plus the specific
        // parse error so they can fix it. Best-effort beats "Syntax
        // error in text" with a giant bomb every time.
        renderHost.classList.add('okd-error');
        renderHost.innerHTML =
          '<div class="okd-error-card" role="alert">' +
            '<div class="okd-error-head">' +
              '<strong>Diagram source (failed to render)</strong>' +
              '<span class="okd-error-msg">' + escapeXml((raw.split('\n')[0] || 'parse error').slice(0, 200)) + '</span>' +
            '</div>' +
            '<pre class="okd-error-source"><code class="language-mermaid">' + escapeXml(cleanSrc) + '</code></pre>' +
            '<details class="okd-error-detail">' +
              '<summary>Full parse error</summary>' +
              '<pre>' + escapeXml(raw) + '</pre>' +
            '</details>' +
          '</div>';
        self._attachToolbar();
        var firstLine = raw.split('\n')[0].trim();
        var label = (caption || 'Diagram') + ' — ' + (firstLine || 'parse error');
        window.dispatchEvent(new CustomEvent('oku:warnings', {
          detail: [{
            code: 'mermaid-render-failed',
            msg: label,
            level: 'warn',
            target: '#' + self.id
          }]
        }));
      });
  }
  /* The one hand-off to Mermaid, first render and theme re-render.
     The layout wait sits after the script load, right before the
     render: a frame hidden during the load was measured blind, and
     Mermaid 12 returns that drawing without throwing. A blind one is
     drawn again, three tries at most. CLAUDE.md, "A diagram is drawn
     in a document that has a layout". */
  _draw(renderHost, opts) {
    var self = this;
    function attempt(n) {
      return __mermaidLoader.load()
        .then(function (mermaid) { return __okuLaidOut().then(function () { return mermaid; }); })
        .then(function (mermaid) {
          if (opts.reset) __mermaidLoader.reset();
          var id = 'okd-' + Math.random().toString(36).slice(2, 9);
          var text = __okuResolveCssVars(self._src);
          var parsed = opts.parse && typeof mermaid.parse === 'function'
            ? mermaid.parse(text, { suppressErrors: false })
            : Promise.resolve();
          return parsed
            .then(function () { return mermaid.render(id, text); })
            .then(function (out) {
              var svg = self._place(renderHost, out.svg, id);
              if (svg && n < 3 && __okuDrewBlind(svg)) return attempt(n + 1);
              return svg;
            });
        });
    }
    return attempt(1);
  }
  _place(renderHost, markup, id) {
    var self = this;
    renderHost.innerHTML = markup;
    __okuNamespaceSvgIds(renderHost.querySelector('svg'), id);
    // Strip Mermaid's intrinsic width/height + inline style so
    // CSS width:100% / height:auto can fit the SVG to the
    // container instead of clipping when the column is narrower
    // than Mermaid's natural render size.
    var svg = renderHost.querySelector('svg');
    if (svg) {
      // Pin width/height to the viewBox dimensions instead of
      // letting CSS auto-size the SVG. Auto-size lets the SVG
      // scale UP to fill its container, which enlarges every
      // foreignObject-rendered text label proportionally — a
      // 13px label inside a tall mermaid state diagram could
      // become ~26px once the SVG was stretched 2× to fit the
      // column. CSS max-width:100% still scales DOWN large
      // diagrams; tall narrow ones now render at their authored
      // size so labels stay readable instead of cartoonish.
      var vb = (svg.getAttribute('viewBox') || '').split(/\s+/).map(parseFloat);
      // Responsive fit: the diagram ALWAYS fits the column width —
      // never clipped, never horizontally scrolled. It renders at
      // most at its authored size (no cartoonish up-scaling) and
      // scales DOWN to the column when the column is narrower.
      // Reading detail on a wide diagram is the lightbox's job
      // (fullscreen zoom/pan), not an inline horizontal scrollbar.
      // The previous 90%-min-width "legibility floor" is what made
      // wide flowcharts overflow and read as clipped/trimmed.
      svg.removeAttribute('width');
      svg.removeAttribute('height');
      svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
      svg.style.removeProperty('min-width');
      svg.style.width = '100%';
      svg.style.height = 'auto';
      if (vb.length === 4 && vb[2] > 0) {
        svg.style.maxWidth = Math.round(vb[2]) + 'px';
      }
      // Mermaid sometimes lays content OUTSIDE the viewBox it
      // computes (edge labels, wide nodes, the last rank of a
      // tall flowchart). The container clips that overspill, so
      // the diagram reads as trimmed — the symptom the
      // `overflow: hidden` comment in chrome.css describes.
      // Refit the viewBox to the union of mermaid's box and the
      // real content bbox so nothing can fall outside it; the
      // SVG then scales to fit instead of being cut.
      try {
        var contentBox = svg.getBBox();
        if (contentBox && isFinite(contentBox.width) && contentBox.width > 0 &&
            isFinite(contentBox.height) && contentBox.height > 0) {
          var pad = 8;
          var x0 = contentBox.x - pad, y0 = contentBox.y - pad;
          var x1 = contentBox.x + contentBox.width + pad;
          var y1 = contentBox.y + contentBox.height + pad;
          if (vb.length === 4 && isFinite(vb[0]) && isFinite(vb[1]) &&
              vb[2] > 0 && vb[3] > 0) {
            x0 = Math.min(x0, vb[0]); y0 = Math.min(y0, vb[1]);
            x1 = Math.max(x1, vb[0] + vb[2]); y1 = Math.max(y1, vb[1] + vb[3]);
          }
          svg.setAttribute('viewBox', x0 + ' ' + y0 + ' ' + (x1 - x0) + ' ' + (y1 - y0));
          svg.style.maxWidth = Math.round(x1 - x0) + 'px';
        }
      } catch (err) {
        /* getBBox throws when the host is display:none — keep
           mermaid's own viewBox in that case. */
      }
      self._snapEdgeEndpoints(svg);
      self._wireNeighborHighlight(svg);
      self._wireNodeTooltips(svg);
      self._nameForAssistiveTech(svg);
    }
    return svg;
  }
  /* Give the rendered diagram a name, and stop it handing out anonymous
     tab stops.

     Three things were wrong at once on every diagram, and each is
     invisible unless you go looking with a keyboard or a screen reader:

     - `.okd-render` still said `aria-label="Diagram loading"` after the
       render finished. The label is set before mermaid runs and nothing
       ever replaced it, so the diagram announced itself as loading for
       the rest of the session.
     - the `<svg>` carries `role="graphics-document document"` and no
       accessible name at all — while the caption naming it sits
       directly underneath.
     - mermaid puts `tabindex="0"` on its node groups. Ten per diagram
       here, sixty on this page, every one of them an unnamed stop. A
       node that is reachable and anonymous is the combination worse
       than either alone; the kit gives those groups no keyboard
       behaviour, so the tab stop buys the reader nothing. */
  _nameForAssistiveTech(svg) {
    var name = (this.getAttribute('caption') || '').trim() ||
               (this.getAttribute('title') || '').trim();
    var host = this.querySelector(':scope > .okd-render');
    if (host) {
      if (name) host.setAttribute('aria-label', name);
      else host.removeAttribute('aria-label');
    }
    if (!svg) return;
    if (name && !svg.getAttribute('aria-label')) svg.setAttribute('aria-label', name);
    svg.querySelectorAll('[tabindex="0"]').forEach(function (n) {
      // Anything the kit made interactive keeps its stop; only the
      // groups mermaid marked on its own lose one.
      if (n.tagName.toLowerCase() === 'a' || n.hasAttribute('data-oku-interactive')) return;
      n.removeAttribute('tabindex');
    });
  }
  _attachToolbar() {
    var self = this;
    var caption = this.getAttribute('caption') || 'diagram';
    __okuVisualTools.makeToolbar(this, [
      {
        title: 'Toggle source / render',
        icon: ICON_BRACES,
        run: function (btn) {
          var showSource = !self.classList.contains('okd-source-mode');
          self.classList.toggle('okd-source-mode', showSource);
          var src = self.querySelector(':scope > .okd-source');
          var ren = self.querySelector(':scope > .okd-render');
          if (src) src.hidden = !showSource;
          if (ren) ren.hidden = showSource;
          btn.setAttribute('aria-pressed', showSource ? 'true' : 'false');
          btn.title = showSource ? 'Show rendered diagram' : 'Show diagram source';
        }
      },
      {
        title: 'Copy diagram source',
        icon: ICON_CLIPBOARD,
        run: function (btn) {
          __okuVisualTools.copyText(btn, self._src || '', ICON_CLIPBOARD);
        }
      },
      {
        title: 'Download as PNG',
        icon: ICON_CAMERA,
        run: function (btn) {
          var svg = self.querySelector('.okd-render svg');
          __okuVisualTools.svgToPng(svg, caption || 'diagram')
            .then(function () { __okuVisualTools.flash(btn, 'ok', ICON_CAMERA); })
            .catch(function () { __okuVisualTools.flash(btn, 'fail', ICON_CAMERA); });
        }
      },
      { separator: true },
      {
        title: 'Expand to fullscreen',
        icon: ICON_EXPAND,
        run: function () {
          if (!self.querySelector('.okd-render svg') || !window.__okuLightbox) return;
          // Move the LIVE host into the lightbox (same pattern as
          // charts) — a cloned svg loses node-hover highlighting and
          // node tooltips, and okd-* CSS stops matching without the
          // oku-diagram ancestor. A placeholder keeps the inline slot;
          // onClose returns the host to its origin.
          var placeholder = document.createComment('okd-fullscreen-placeholder');
          self.parentNode.insertBefore(placeholder, self);
          self.classList.add('okd-fullscreen');
          // The inline max-width the render pass pins (the diagram's
          // authored width, so it never up-scales in the column) is an
          // INLINE style — it beats the stylesheet's `max-width: none`
          // for the lightbox and would cap fullscreen at the inline
          // size. Lift it for the duration and restore on close.
          var fsSvg = self.querySelector('.okd-render svg');
          var savedMaxWidth = fsSvg ? fsSvg.style.maxWidth : '';
          if (fsSvg) fsSvg.style.maxWidth = 'none';
          __okuLightbox.open(self, {
            title: caption || 'Diagram',
            onClose: function () {
              self.classList.remove('okd-fullscreen');
              if (fsSvg) fsSvg.style.maxWidth = savedMaxWidth;
              if (placeholder.parentNode) {
                placeholder.parentNode.insertBefore(self, placeholder);
                placeholder.parentNode.removeChild(placeholder);
              }
            }
          });
        }
      }
    ]);
  }
  /* Guarantee that every edge touches what it connects.
   *
   * Mermaid routes an edge, then trims it at the boundary of its source
   * and target. When the endpoint is a SUBGRAPH rather than a node, the
   * trim has been observed to stop short — the reader sees a line
   * floating in space beside the cluster it is supposed to leave. It is
   * environment-dependent: the same source, kit build, mermaid version
   * and page render with the edge attached in headless chromium at
   * several widths, fonts and font sizes, over both http and file://,
   * and detached in the reporter's Chrome. The upstream cause is not
   * characterised, so this is a REPAIR of the symptom, not a fix of the
   * cause — if the cause is found, delete this and its test.
   *
   * It is a no-op on a correctly routed diagram: an attached endpoint
   * is already inside (or within SNAP_MIN of) its shape, so nothing is
   * rewritten and `data-okd-snapped` never appears. Only a gap in
   * (SNAP_MIN, SNAP_MAX] is bridged, by extending the path backwards
   * along its own start tangent (forwards along its end tangent) until
   * it reaches the shape it was leaving. A larger gap is left alone —
   * it is not a trim artefact, and a long invented segment would be
   * worse than the gap.
   */
  _snapEdgeEndpoints(svg) {
    var SNAP_MIN = 3;     // px on screen — below this it already touches
    var SNAP_MAX = 200;   // px on screen — beyond this, don't invent geometry
    var STEP = 2;
    var paths = svg.querySelectorAll('.edgePaths path');
    if (!paths.length) return;
    var shapes = [];
    svg.querySelectorAll('g.node, g.cluster').forEach(function (g) {
      var r = g.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) shapes.push(r);
    });
    if (!shapes.length) return;
    function inAnyShape(x, y, pad) {
      pad = pad || 0;
      for (var i = 0; i < shapes.length; i++) {
        var r = shapes[i];
        if (x >= r.left - pad && x <= r.right + pad &&
            y >= r.top - pad && y <= r.bottom + pad) return true;
      }
      return false;
    }
    var repaired = 0;
    paths.forEach(function (path) {
      var len;
      try { len = path.getTotalLength(); } catch (e) { return; }
      if (!isFinite(len) || len < 4) return;
      var ctm = path.getScreenCTM();
      if (!ctm) return;
      var inv = ctm.inverse();
      var probe = Math.min(6, len / 4);
      function toScreen(pt) {
        var q = svg.createSVGPoint(); q.x = pt.x; q.y = pt.y;
        return q.matrixTransform(ctm);
      }
      function toLocal(sx, sy) {
        var q = svg.createSVGPoint(); q.x = sx; q.y = sy;
        return q.matrixTransform(inv);
      }
      // Walk outward from `tip` along the outward tangent; return the
      // first screen point that lands inside a shape, or null.
      function reach(tip, inward) {
        var dx = tip.x - inward.x, dy = tip.y - inward.y;
        var mag = Math.hypot(dx, dy);
        if (!mag) return null;
        dx /= mag; dy /= mag;
        // Already touching? Test the tip against the boxes INFLATED by
        // SNAP_MIN — a correctly trimmed tip sits exactly on a boundary,
        // so probing outward from it always lands outside and would read
        // as detached.
        if (inAnyShape(tip.x, tip.y, SNAP_MIN)) return null;
        for (var t = SNAP_MIN; t <= SNAP_MAX; t += STEP) {
          var x = tip.x + dx * t, y = tip.y + dy * t;
          if (inAnyShape(x, y)) return { x: x, y: y };
        }
        return null;
      }
      var d = path.getAttribute('d');
      if (!d) return;
      var changed = false;
      var head = reach(toScreen(path.getPointAtLength(0)),
                       toScreen(path.getPointAtLength(probe)));
      if (head) {
        var h = toLocal(head.x, head.y);
        var start = path.getPointAtLength(0);
        d = 'M' + h.x + ',' + h.y + 'L' + start.x + ',' + start.y + d;
        changed = true;
      }
      // Only the START. The far end is deliberately short of its target
      // by the length of the arrowhead — mermaid trims it so the
      // marker-end, not the stroke, lands on the boundary. Extending it
      // would push every arrowhead inside its node.
      if (changed) { path.setAttribute('d', d); repaired++; }
    });
    if (repaired) svg.setAttribute('data-okd-snapped', String(repaired));
  }
  _wireNeighborHighlight(svg) {
    // Mermaid names a node in its id only (`<svg id>-flowchart-A-0`;
    // `state-`, `classId-` likewise) and a flowchart edge in data-id
    // (`L_<from>_<to>_<n>`). The node gets data-id="<NodeId>" back,
    // as 10.x wrote it, and an edge's ends are the split of its
    // data-id whose two halves are both nodes (ids may hold `_`).
    // Build an adjacency map once per render, then on node hover/focus
    // mark the node, its incident edges, and its neighbor nodes with
    // data-okd-active="1". CSS dims the rest. Free fallback for
    // diagram types without that shape (sequence, gantt, journey):
    // nodes still get the single-node hover lift via the existing CSS,
    // since this code only runs when nodes have data-id.
    var named = new RegExp('^' + svg.id + '-(?:flowchart|state|classId)-(.+)-\\d+$');
    svg.querySelectorAll('g.node:not([data-id])').forEach(function (n) {
      var m = named.exec(n.id);
      if (m) n.setAttribute('data-id', m[1]);
    });
    var nodes = Array.from(svg.querySelectorAll('.node[data-id], g.node[data-id]'));
    if (!nodes.length) return;
    var edgesByEndpoint = {}; // 'NodeId' → [edgeEl, neighborNodeId][]
    var nodeById = {};
    nodes.forEach(function (n) {
      var id = n.getAttribute('data-id');
      nodeById[id] = n;
    });
    // Mermaid emits one <g class="edgeLabel"> per edge, in the same
    // order as the edge paths, empty for unlabelled edges. There is no
    // id to join on, so pair them by index — and only when the counts
    // agree, so a diagram type that breaks the correspondence just
    // keeps its labels unmarked instead of highlighting the wrong one.
    var pathList  = Array.prototype.slice.call(svg.querySelectorAll('.edgePaths path'));
    var labelList = Array.prototype.slice.call(svg.querySelectorAll('.edgeLabels > g'));
    if (pathList.length === labelList.length) {
      pathList.forEach(function (p, i) { p.__okdLabel = labelList[i]; });
    }
    var edges = svg.querySelectorAll('.flowchart-link, path.edge-thickness-normal');
    edges.forEach(function (e) {
      var ends = (/^L_(.+)_\d+$/.exec(e.getAttribute('data-id') || '') || [])[1] || '';
      var src = '', tgt = '';
      for (var i = ends.indexOf('_'); i > 0 && !src; i = ends.indexOf('_', i + 1)) {
        if (nodeById[ends.slice(0, i)] && nodeById[ends.slice(i + 1)]) {
          src = ends.slice(0, i); tgt = ends.slice(i + 1);
        }
      }
      if (!src) return;
      (edgesByEndpoint[src] = edgesByEndpoint[src] || []).push([e, tgt]);
      (edgesByEndpoint[tgt] = edgesByEndpoint[tgt] || []).push([e, src]);
      // Also mark the edge's start/end labels (mermaid renders these as
      // separate <g class="edgeLabel">) when present — they share the
      // edge's class list via mermaid's "edgeLabels" group, but the
      // group's bbox is far from the edge so we don't auto-link them.
    });
    function setActive(id) {
      svg.querySelectorAll('[data-okd-active]').forEach(function (el) { el.removeAttribute('data-okd-active'); });
      svg.removeAttribute('data-okd-has-active');
      if (!id) return;
      svg.setAttribute('data-okd-has-active', '1');
      var node = nodeById[id];
      if (node) node.setAttribute('data-okd-active', '1');
      (edgesByEndpoint[id] || []).forEach(function (pair) {
        pair[0].setAttribute('data-okd-active', '1');
        // The active edge's own label stays lit — dimming it with the
        // rest hid the one word explaining the relation being hovered.
        if (pair[0].__okdLabel) pair[0].__okdLabel.setAttribute('data-okd-active', '1');
        if (nodeById[pair[1]]) nodeById[pair[1]].setAttribute('data-okd-active', '1');
      });
    }
    nodes.forEach(function (n) {
      var id = n.getAttribute('data-id');
      n.addEventListener('mouseenter', function () { setActive(id); });
      n.addEventListener('mouseleave', function () { setActive(null); });
      n.addEventListener('focus', function () { setActive(id); });
      n.addEventListener('blur', function () { setActive(null); });
      // Keyboard reachability — nodes already get cursor:pointer from CSS.
      if (!n.hasAttribute('tabindex')) n.setAttribute('tabindex', '0');
    });
  }
  /* Author-defined tooltips for mermaid nodes. Mermaid's `click`
     syntax accepts an optional trailing string:
       click NodeId href "/url" "tooltip text"
       click NodeId callback "tooltip text"
     Mermaid renders the tooltip text as the node's `title` attribute,
     which the browser shows as a native tooltip — slow (~500ms),
     small, and stylistically unmatched to the rest of the kit.

     Replace the native popup with the kit's `.okc-tooltip` styling
     so hover surfaces the author's text immediately, in the same
     visual language as chart/table tooltips. mermaid's existing
     `<a xlink:href="">` wrapping for navigation is left untouched —
     click still navigates exactly as authored. */
  _wireNodeTooltips(svg) {
    var host = this;
    // Reuse a single .okc-tooltip per diagram host.
    var tip = host.querySelector(':scope > .okc-tooltip');
    if (!tip) {
      tip = document.createElement('div');
      tip.className = 'okc-tooltip';
      tip.setAttribute('role', 'tooltip');
      tip.setAttribute('aria-hidden', 'true');
      host.appendChild(tip);
    }
    // mermaid puts the title on the inner <g class="node ...">, AND
    // on the wrapping <a> for clickable nodes. Walk both so we catch
    // every annotated node regardless of `click` shape.
    var candidates = svg.querySelectorAll('[title]');
    candidates.forEach(function (el) {
      var raw = el.getAttribute('title');
      if (!raw) return;
      // Stash the original and clear the attribute so the browser
      // doesn't paint its own slow native tooltip in addition to ours.
      el.dataset.okdTooltip = raw;
      el.removeAttribute('title');
      el.addEventListener('mouseenter', function () {
        var html = '<div class="okc-tt-label">' + escapeXml(raw) + '</div>';
        // Walk parents looking for an <a> with xlink:href or href.
        // The xlink:href attribute uses a namespace so attribute
        // selectors with backslash escapes are unreliable across
        // browsers — walk explicitly instead.
        var p = el;
        var url = null;
        while (p && p !== svg) {
          if (p.tagName && p.tagName.toLowerCase() === 'a') {
            url = p.getAttribute('xlink:href') || p.getAttribute('href');
            if (url) break;
          }
          p = p.parentElement;
        }
        if (url) {
          html += '<div class="okc-tt-coords">→ ' + escapeXml(url) + '</div>';
        }
        tip.innerHTML = html;
        tip.setAttribute('aria-hidden', 'false');
        var aRect = el.getBoundingClientRect();
        __okuPlaceTooltipAt(tip, aRect.left + aRect.width / 2, aRect.top - 8);
        tip.__okuAnchor = el;
        tip.__okuAnchorOffset = 8;
        tip.classList.add('visible');
      });
      el.addEventListener('mouseleave', function () {
        tip.classList.remove('visible');
        tip.setAttribute('aria-hidden', 'true');
        tip.__okuAnchor = null;
      });
      el.addEventListener('focus', function () { el.dispatchEvent(new Event('mouseenter')); });
      el.addEventListener('blur', function () { el.dispatchEvent(new Event('mouseleave')); });
    });
  }
  rerender() {
    if (!this._src) return;
    var renderHost = this.querySelector('.okd-render');
    var self = this;
    // The first render's path: placing raw output lost the fit and name.
    this._draw(renderHost, { reset: true }).then(function () {
      self._attachToolbar();
    }).catch(function (e) {
      /* A diagram that fails to re-render keeps the OUTGOING theme's
         palette while every other figure has switched, and says nothing
         — the exact failure announceTheme() exists to prevent. The
         initial render surfaces its errors; this path did not. The
         diagram itself is left standing (renderHost is only written on
         success), so the reader keeps a readable, mis-tinted figure and
         the warning indicator tells them why. */
      window.dispatchEvent(new CustomEvent('oku:warnings', {
        detail: [{
          code: 'diagram-rerender-failed',
          msg: 'A diagram kept the previous theme\'s colours: ' + (e && e.message ? e.message : e),
          level: 'warn'
        }]
      }));
    });
  }
}
__okuDefine('oku-diagram', OkuDiagram);

// Re-render every diagram on theme toggle so colors track the theme.
window.addEventListener('oku:theme-changed', function () {
  document.querySelectorAll('oku-diagram').forEach(function (d) {
    if (typeof d.rerender === 'function') d.rerender();
  });
});

/* ============ <oku-annotated-code> — MkDocs-Material-style annotations ============ *
 * Code block with numbered `(1)`, `(2)` markers that map to a side panel
 * of annotations. Hovering a marker brightens its annotation and vice
 * versa. Sources:
 *   - <script type="text/x-code"> code body (preserves whitespace, no escaping)
 *   - <script type="application/json"> [{ id: 1, content: "..." }, ...]
 *     OR a child <ol class="okc-anno-source"> with one <li> per annotation
 *       (li index = id, content = li.innerHTML).
 * Renders into:
 *   <pre><code class="language-{lang}">...with .okc-anno-marker chips...</code></pre>
 *   <ol class="okc-anno-list">...<li class="okc-anno-item">...</li></ol>
 * Prism highlights the code first; the marker replacement walks the
 * highlighted text-nodes so `(1)` chips survive syntax coloring.
 * --------------------------------------------------------------------- */
/* The host's own text, minus the nodes that carry the ANNOTATIONS.
 * Only reached when the author wrote no <script type="text/x-code"> —
 * the markdown fence always emits one, an HTML island often does not.
 * Plain `textContent` does not skip <script>, so the annotation payload
 * was appended to the program and rendered twice: once as code, once in
 * the side panel. A page carrying several annotated blocks grew by the
 * full length of its own commentary. */
function _annoHostCode(host) {
  var parts = [];
  Array.prototype.forEach.call(host.childNodes, function (n) {
    if (n.nodeType === 1
        && (n.tagName === 'SCRIPT' || n.matches('ol.okc-anno-source, ol.okc-anno-list'))) return;
    parts.push(n.textContent);
  });
  return parts.join('').replace(/^\n/, '').replace(/\s+$/, '');
}

class OkuAnnotatedCode extends HTMLElement {
  connectedCallback() {
    // Same re-init guard as OkuChart / OkuDiagram: the init below wipes
    // innerHTML, which consumes the <script> source. A reparent would
    // otherwise re-run it against an empty host and blank the block.
    if (this._initialized) return;
    this._initialized = true;
    var srcNode = this.querySelector('script[type="text/x-code"]');
    var jsonNode = this.querySelector('script[type="application/json"]');
    var code = srcNode ? srcNode.textContent.replace(/^\n/, '') : _annoHostCode(this);
    var annos = [];
    if (jsonNode) {
      try {
        annos = JSON.parse(jsonNode.textContent || '[]');
      } catch (e) {
        // Every chip disappears and the code block still renders looking
        // complete, so nothing on the page says the annotations were
        // lost rather than never written.
        annos = [];
        window.dispatchEvent(new CustomEvent('oku:warnings', {
          detail: [{
            code: 'annotations-unparseable',
            msg: 'An annotated code block lost its annotations — not valid JSON: ' + (e.message || e),
            level: 'error'
          }]
        }));
      }
    } else {
      var ol = this.querySelector('ol.okc-anno-source, ol.okc-anno-list');
      if (ol) {
        annos = Array.prototype.map.call(ol.querySelectorAll(':scope > li'), function (li, i) {
          return { id: i + 1, content: li.innerHTML };
        });
      }
    }
    var lang = this.getAttribute('language') || this.getAttribute('lang') || '';

    this.innerHTML = '';
    this.classList.add('okc-anno-wrap');
    // The program, kept out of the DOM the decoration goes into. The
    // shared copy button reads this instead of `code.textContent`,
    // which by then also holds the chips and the tooltip prose.
    this.setAttribute('data-oku-copy-source', '');
    this._okuCopyText = code;

    var pre = document.createElement('pre');
    var codeEl = document.createElement('code');
    if (lang) codeEl.className = 'language-' + lang;
    codeEl.textContent = code;
    pre.appendChild(codeEl);
    this.appendChild(pre);

    if (annos.length) {
      var list = document.createElement('ol');
      list.className = 'okc-anno-list';
      annos.forEach(function (a) {
        var li = document.createElement('li');
        li.className = 'okc-anno-item';
        li.setAttribute('data-anno-id', String(a.id));
        li.setAttribute('tabindex', '0');
        var num = document.createElement('span');
        num.className = 'okc-anno-num';
        num.textContent = String(a.id);
        var body = document.createElement('div');
        body.className = 'okc-anno-body';
        body.innerHTML = a.content || '';
        li.appendChild(num);
        li.appendChild(body);
        list.appendChild(li);
      });
      this.appendChild(list);
    }

    var self = this;
    var validIds = annos.reduce(function (acc, a) { acc[String(a.id)] = true; return acc; }, {});

    // Parse `lines: "1-3,5"` into a sorted unique array of 1-based line
    // numbers. Empty / malformed input → [].
    function parseLineSpec(spec) {
      if (!spec) return [];
      var seen = {};
      var out = [];
      String(spec).split(',').forEach(function (part) {
        part = part.trim();
        if (!part) return;
        var dash = part.indexOf('-');
        if (dash !== -1) {
          var lo = parseInt(part.slice(0, dash), 10);
          var hi = parseInt(part.slice(dash + 1), 10);
          if (lo > 0 && hi >= lo) {
            for (var i = lo; i <= hi; i++) {
              if (!seen[i]) { seen[i] = true; out.push(i); }
            }
          }
        } else {
          var n = parseInt(part, 10);
          if (n > 0 && !seen[n]) { seen[n] = true; out.push(n); }
        }
      });
      return out.sort(function (a, b) { return a - b; });
    }

    // Per-annotation: { lines: [1-based ints], match: [strings] }.
    // Captures structured target info the markers carry as data attrs.
    var annoTargets = {};
    annos.forEach(function (a) {
      var lines = parseLineSpec(a.lines);
      var match = [];
      if (typeof a.match === 'string' && a.match) match = [a.match];
      else if (Array.isArray(a.match)) match = a.match.filter(function (s) { return typeof s === 'string' && s; });
      annoTargets[String(a.id)] = { lines: lines, match: match };
    });

    /* Replace every `(N)` naming a real annotation with its chip.
     *
     * Matched against the block's FLATTENED text and spliced with a
     * Range, because after highlighting a marker rarely lives in one
     * text node. Prism tokenises `(`, `1` and `)` into three separate
     * token elements whenever the marker sits in live code — a
     * per-text-node regex cannot see across them and silently matched
     * nothing, leaving `(1)` in the program as literal text with no
     * chip anywhere. It worked only where the author had put the marker
     * inside a comment, which is one token and therefore one text node:
     * the JavaScript sample in reference.md is written that way, which
     * is why the defect never showed up on this repo's own pages. */
    function injectMarkers() {
      var c = self.querySelector('pre code');
      if (!c) return;
      var placedIds = {};

      var nodes = [];
      var text = '';
      var walker = document.createTreeWalker(c, NodeFilter.SHOW_TEXT, null);
      var n;
      while ((n = walker.nextNode())) {
        // Tooltips are parented inside the code element by design.
        // Their prose is commentary, not program text — scanning it
        // would let an annotation body place a chip for itself.
        if (n.parentElement && n.parentElement.closest('.okc-anno-tip')) continue;
        nodes.push({ node: n, start: text.length, len: n.nodeValue.length });
        text += n.nodeValue;
      }

      var hits = [];
      var pattern = /\((\d+)\)/g;
      var m;
      while ((m = pattern.exec(text)) !== null) {
        if (validIds[m[1]]) hits.push({ id: m[1], start: m.index, end: m.index + m[0].length });
      }

      function locate(offset) {
        for (var i = 0; i < nodes.length; i++) {
          if (offset <= nodes[i].start + nodes[i].len) {
            return { node: nodes[i].node, offset: offset - nodes[i].start };
          }
        }
        return null;
      }

      // Last match first: splicing an earlier one would move every
      // offset after it.
      for (var k = hits.length - 1; k >= 0; k--) {
        var from = locate(hits[k].start);
        var to = locate(hits[k].end);
        if (!from || !to) continue;
        var range = document.createRange();
        range.setStart(from.node, from.offset);
        range.setEnd(to.node, to.offset);
        range.deleteContents();
        range.insertNode(makeMarker(hits[k].id));
        placedIds[hits[k].id] = true;
      }

      // For annotations declaring `lines` but NOT placed inline by an
      // (N) marker in the source, auto-place the chip at the start of
      // the first target line. Lets authors keep the source clean and
      // declare targets externally.
      annos.forEach(function (a) {
        var id = String(a.id);
        if (placedIds[id]) return;
        var targets = annoTargets[id];
        if (!targets || !targets.lines.length) return;
        var firstLine = targets.lines[0];
        var lineEl = c.querySelector(':scope > .okt-code-line[data-line="' + firstLine + '"]');
        if (!lineEl) return;
        var content = lineEl.querySelector(':scope > .okt-code-content');
        if (!content) return;
        content.insertBefore(makeMarker(id), content.firstChild);
        placedIds[id] = true;
      });

      // Pure-substring annotations (no inline (N), no lines) used to
      // render the substring underline with NO numeric chip — readers
      // couldn't tell which annotation a highlight belonged to. Now we
      // auto-place the chip immediately before the FIRST substring
      // match. The chip sits in flow, so it reads like
      // "<num>highlighted-substring".
      annos.forEach(function (a) {
        var id = String(a.id);
        if (placedIds[id]) return;
        var targets = annoTargets[id];
        if (!targets || !targets.match.length) return;
        var firstMatch = self.querySelector('pre code .okc-anno-substr[data-anno-id="' + id + '"]');
        if (!firstMatch) return;
        var marker = makeMarker(id);
        marker.classList.add('okc-anno-marker-substr');
        firstMatch.parentNode.insertBefore(marker, firstMatch);
        placedIds[id] = true;
      });

      bindSync();
    }

    function makeMarker(id) {
      var btn = document.createElement('button');
      btn.className = 'okc-anno-marker';
      btn.type = 'button';
      btn.setAttribute('data-anno-id', id);
      btn.setAttribute('aria-label', 'Annotation ' + id);
      btn.textContent = id;
      return btn;
    }

    // Wrap every occurrence of a `match` substring inside the
    // wrapped code lines in <mark class=okc-anno-substr
    // data-anno-id=N>. Works even when Prism has split the needle
    // across token spans (e.g. ${name} becomes
    // <span class=interpolation-punct>${</span><span ...>name</span><span ...>}</span>).
    // Strategy: per line, build a flat character map [char, textNode,
    // offset]; locate every needle occurrence in the joined text;
    // for each character range, split the involved text nodes and
    // re-parent the slices under a single <mark>. Idempotent — slices
    // already inside an existing .okc-anno-substr are skipped.
    function injectSubstringMarks() {
      var c = self.querySelector('pre code');
      if (!c) return;
      var lineEls = c.querySelectorAll(':scope > .okt-code-line');
      // Fall back to whole-block when lines aren't wrapped yet.
      var scopes = lineEls.length ? lineEls : [c];
      annos.forEach(function (a) {
        var id = String(a.id);
        var matches = (annoTargets[id] && annoTargets[id].match) || [];
        if (!matches.length) return;
        matches.forEach(function (needle) {
          if (!needle) return;
          scopes.forEach(function (scope) {
            markNeedleInScope(scope, needle, id);
          });
        });
      });
    }

    function markNeedleInScope(scope, needle, id) {
      // Build [char -> textNode] map, skipping nodes already inside
      // .okc-anno-substr (idempotency) and inside marker buttons.
      var nodes = [];
      var walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT, null);
      var n;
      while ((n = walker.nextNode())) {
        if (n.parentElement && n.parentElement.closest('.okc-anno-substr,.okc-anno-marker')) continue;
        nodes.push(n);
      }
      if (!nodes.length) return;
      var map = [];
      var joined = '';
      nodes.forEach(function (node) {
        for (var i = 0; i < node.nodeValue.length; i++) {
          map.push({ node: node, offset: i });
        }
        joined += node.nodeValue;
      });
      // Find every needle occurrence in the joined string.
      var ranges = [];
      var pos = 0;
      while (true) {
        var idx = joined.indexOf(needle, pos);
        if (idx === -1) break;
        ranges.push({ start: idx, end: idx + needle.length });
        pos = idx + needle.length;
      }
      if (!ranges.length) return;
      // Collect every (node, offset) the ranges hit. Group by node so
      // we can do ONE replaceChild per text node — multiple matches
      // inside the same text node (e.g. "ACID is great because ACID")
      // would previously break the second pass because the first pass
      // had detached the original node. Single per-node pass fixes it.
      var perNode = {};
      ranges.forEach(function (rng) {
        for (var i = rng.start; i < rng.end; i++) {
          var e = map[i];
          if (!e) continue;
          var key = nodeKey(e.node);
          if (!perNode[key]) perNode[key] = { node: e.node, hits: new Set() };
          perNode[key].hits.add(e.offset);
        }
      });
      Object.keys(perNode).forEach(function (k) {
        var rec = perNode[k];
        replaceNodeWithSegments(rec.node, rec.hits, id);
      });
    }

    function replaceNodeWithSegments(node, hits, id) {
      // hits is a Set<int> of character offsets to wrap inside this
      // text node's content. Build a fragment of alternating
      // text-node + <mark> elements covering [0, length) in order.
      var text = node.nodeValue;
      var frag = document.createDocumentFragment();
      var i = 0;
      while (i < text.length) {
        if (hits.has(i)) {
          // Extend the matched run while consecutive offsets are hits.
          var j = i;
          while (j < text.length && hits.has(j)) j++;
          var mark = document.createElement('mark');
          mark.className = 'okc-anno-substr';
          mark.setAttribute('data-anno-id', id);
          mark.textContent = text.slice(i, j);
          frag.appendChild(mark);
          i = j;
        } else {
          // Plain text up to the next hit (or end).
          var k = i;
          while (k < text.length && !hits.has(k)) k++;
          frag.appendChild(document.createTextNode(text.slice(i, k)));
          i = k;
        }
      }
      if (node.parentNode) node.parentNode.replaceChild(frag, node);
    }

    function nodeKey(node) {
      // Stable identifier so the perNode bucket groups by reference.
      if (!node.__hdcAnnoKey) node.__hdcAnnoKey = '_n' + (Math.random().toString(36).slice(2));
      return node.__hdcAnnoKey;
    }

    function bindSync() {
      function setHover(id, on) {
        // Toggle .hovered on the marker, the side-panel item, and any
        // .okc-anno-substr matches.
        self.querySelectorAll('[data-anno-id="' + id + '"]').forEach(function (el) {
          el.classList.toggle('hovered', on);
        });
        // Toggle .okt-anno-target on every line the annotation points
        // at. Falls back to the line carrying the marker when no
        // explicit `lines` was authored.
        var targets = annoTargets[id];
        var lines = (targets && targets.lines.length) ? targets.lines.slice() : [];
        if (!lines.length) {
          var markerEl = self.querySelector('.okc-anno-marker[data-anno-id="' + id + '"]');
          var lineEl = markerEl && markerEl.closest('.okt-code-line');
          if (lineEl) {
            var ln = parseInt(lineEl.getAttribute('data-line'), 10);
            if (ln) lines.push(ln);
          }
        }
        lines.forEach(function (n) {
          var lineEl = self.querySelector('pre code > .okt-code-line[data-line="' + n + '"]');
          if (lineEl) lineEl.classList.toggle('okt-anno-target', on);
        });
        // Tooltip positioning. The tip is position:fixed (escapes any
        // ancestor clipping context), pointing at the centre-top of
        // the highlighted block. Always renders ABOVE the block so
        // scroll never clips it; if there isn't room above (block is
        // near the viewport top) we flip below and clamp.
        // Substring chips live inline (not in the gutter slot) and
        // get their tip as a sibling — handle both cases.
        var slotMarker = self.querySelector('.okc-anno-line-marker .okc-anno-marker[data-anno-id="' + id + '"]');
        var substrChip = self.querySelector('.okc-anno-marker.okc-anno-marker-substr[data-anno-id="' + id + '"]');
        var anchorMarker = slotMarker || substrChip;
        var tip = anchorMarker && (function () {
          // Tip is always the immediate next-sibling .okc-anno-tip
          // OR a child of the slot — search both.
          var next = anchorMarker.nextElementSibling;
          if (next && next.classList.contains('okc-anno-tip')) return next;
          var parent = anchorMarker.parentElement;
          return parent && parent.querySelector(':scope > .okc-anno-tip');
        })();
        if (tip) {
          if (on) {
            var anchorRect;
            if (lines.length) {
              var firstLineEl = self.querySelector('pre code > .okt-code-line[data-line="' + lines[0] + '"]');
              var lastLineEl  = self.querySelector('pre code > .okt-code-line[data-line="' + lines[lines.length - 1] + '"]');
              if (firstLineEl && lastLineEl) {
                var a = firstLineEl.getBoundingClientRect();
                var b = lastLineEl.getBoundingClientRect();
                anchorRect = { top: a.top, bottom: b.bottom, left: a.left, right: a.right };
              }
            }
            if (!anchorRect) {
              // Substring annotations: anchor on the first matched
              // <mark>, or fall back to the marker itself.
              var firstMark = self.querySelector('.okc-anno-substr[data-anno-id="' + id + '"]');
              var base = firstMark || anchorMarker;
              anchorRect = base.getBoundingClientRect();
            }
            var anchorMidX = (anchorRect.left + anchorRect.right) / 2;
            // Render once to measure; reset transform / margin so
            // we can take a fresh box, then re-apply the flip rule.
            tip.style.display = 'block';
            __okuSetFixedPos(tip, anchorMidX, anchorRect.top - 10);
            tip.style.transform = 'translate(-50%, -100%)';
            var tipBox = tip.getBoundingClientRect();
            // If the tooltip would render above the viewport top,
            // flip below the anchor block instead.
            if (tipBox.top < 8) {
              __okuSetFixedPos(tip, null, anchorRect.bottom + 10);
              tip.style.transform = 'translate(-50%, 0)';
            }
          } else {
            tip.style.display = '';
            tip.style.left = '';
            tip.style.top = '';
            tip.style.transform = '';
          }
        }
      }
      self.querySelectorAll('.okc-anno-marker, .okc-anno-item').forEach(function (el) {
        var id = el.getAttribute('data-anno-id');
        if (el.dataset.hdcAnnoBound === '1') return;
        el.dataset.hdcAnnoBound = '1';
        el.addEventListener('mouseenter', function () { setHover(id, true); });
        el.addEventListener('mouseleave', function () { setHover(id, false); });
        el.addEventListener('focus',      function () { setHover(id, true); });
        el.addEventListener('blur',       function () { setHover(id, false); });
        el.addEventListener('click', function () {
          var partner = el.classList.contains('okc-anno-marker')
            ? self.querySelector('.okc-anno-item[data-anno-id="' + id + '"]')
            : self.querySelector('.okc-anno-marker[data-anno-id="' + id + '"]');
          if (partner) partner.scrollIntoView({ behavior: __okuScrollBehavior(), block: 'nearest' });
        });
      });
    }

    /* Build the per-line annotation slot: each .okt-code-line gets an
       extra cell that lives in its OWN grid column (not overlapping
       line numbers). Empty by default; populated by moveMarkersToSlots
       when an annotation marker for this line exists. */
    function prepareLineSlots() {
      var c = self.querySelector('pre code');
      if (!c) return;
      if (!c.querySelector(':scope > .okt-code-line')) {
        _hdtWrapCodeLines(c);
      }
      var lines = c.querySelectorAll(':scope > .okt-code-line');
      lines.forEach(function (line) {
        if (line.querySelector(':scope > .okc-anno-line-marker')) return;
        var slot = document.createElement('span');
        slot.className = 'okc-anno-line-marker';
        slot.setAttribute('aria-hidden', 'true');
        // Insert BEFORE the code-content cell so the annotation column
        // sits adjacent to the code (right of the line number + fold).
        // Final grid order: [num] [fold] [anno] [content]. The CSS
        // override (below) widens .okt-code-line's grid-template-columns
        // to a 4-column layout matching that DOM order.
        var content = line.querySelector(':scope > .okt-code-content');
        if (content) {
          line.insertBefore(slot, content);
        } else {
          line.appendChild(slot);
        }
      });
      self.classList.add('okc-anno-gutter-on');
    }

    /* After markers are injected inline (within the now per-line spans),
       MOVE each marker into its line's annotation slot AND attach a
       hover-tooltip carrying the annotation body so the reader can
       preview the explanation without scanning the list below. */
    function moveMarkersToSlots() {
      var inline = self.querySelectorAll('pre code .okc-anno-marker');
      Array.prototype.forEach.call(inline, function (btn) {
        // Substring-anchored chips stay inline next to their match.
        // Only the line-anchored chips move into the gutter slot.
        if (btn.classList.contains('okc-anno-marker-substr')) return;
        var line = btn.closest('.okt-code-line');
        if (!line) return;
        var slot = line.querySelector(':scope > .okc-anno-line-marker');
        if (!slot) return;
        if (btn.parentElement !== slot) slot.appendChild(btn);
        // Tooltip carrying the annotation body. Pull from the matching
        // list item's body so authored HTML survives.
        if (!slot.querySelector(':scope > .okc-anno-tip')) {
          var id = btn.getAttribute('data-anno-id');
          var match = self.querySelector('.okc-anno-item[data-anno-id="' + id + '"] .okc-anno-body');
          if (match) {
            var tip = document.createElement('span');
            tip.className = 'okc-anno-tip';
            tip.setAttribute('role', 'tooltip');
            tip.innerHTML = match.innerHTML;
            slot.appendChild(tip);
          }
        }
      });
      // Substring-anchored chips need their own tooltip — but it must
      // be the only tip per annotation id (otherwise the same body
      // shows twice). Attach to the chip itself, sibling-style.
      self.querySelectorAll('pre code .okc-anno-marker.okc-anno-marker-substr').forEach(function (btn) {
        if (btn.nextElementSibling && btn.nextElementSibling.classList.contains('okc-anno-tip')) return;
        var id = btn.getAttribute('data-anno-id');
        var match = self.querySelector('.okc-anno-item[data-anno-id="' + id + '"] .okc-anno-body');
        if (!match) return;
        var tip = document.createElement('span');
        tip.className = 'okc-anno-tip';
        tip.setAttribute('role', 'tooltip');
        tip.innerHTML = match.innerHTML;
        btn.parentNode.insertBefore(tip, btn.nextSibling);
      });
    }

    /* Order matters: WRAP lines first, THEN inject markers + move into
       slots. The previous order (inject → wrap → move) lost button
       handlers because _hdtWrapCodeLines clones-then-clears the code's
       children; the new buttons in the wrapped lines would be cloneless
       copies with no listeners. */
    function buildMarkers() {
      prepareLineSlots();
      injectSubstringMarks(); // wrap `match` occurrences BEFORE injecting (N) markers
      injectMarkers();        // walks text nodes inside per-line spans
      moveMarkersToSlots();
      /* From here the code element holds things that are not code: the
       * chips, and the tooltips carrying the annotation bodies. Prism
       * re-highlights by reading textContent and rewriting innerHTML,
       * so a later pass over this block would bake the commentary into
       * the program and wipe the chips. The flag is what the
       * before-sanity-check hook in __prismLoader reads to leave the
       * block alone — see there for why that is the only safe point. */
      self._okuMarkersBuilt = true;
    }
    // highlightOnce, never highlightAll: the markers below go INSIDE the
    // code element, and the autoloader's second pass would read them as
    // program text. See __prismLoader.highlightOnce. No setTimeout — the
    // `complete` hooks run synchronously inside highlightAllUnder, so by
    // the time this resolves the block is final.
    if (lang && typeof __prismLoader !== 'undefined') {
      __prismLoader.highlightOnce(this, lang).then(buildMarkers);
    } else {
      buildMarkers();
    }
  }
}
__okuDefine('oku-annotated-code', OkuAnnotatedCode);

/* ============ <oku-snippet> — editable HTML/CSS/JS playground ============ */
class OkuSnippet extends HTMLElement {
  connectedCallback() {
    // Same re-init guard as OkuChart / OkuDiagram: the innerHTML write
    // below consumes the <script> source, so a reparent would re-run
    // init against an empty host and blank the playground.
    if (this._initialized) return;
    this._initialized = true;
    var srcNode = this.querySelector('script[type="text/plain"]');
    var source = srcNode ? srcNode.textContent : '';
    // Trim a single leading newline if present (common in JSON-encoded multi-line strings)
    source = source.replace(/^\n/, '');
    var label = this.getAttribute('label') || 'Editable code · live preview';
    var language = this.getAttribute('language') || 'html-css-js';
    // Prism token: html-css-js → markup (handles <style>/<script> embedded).
    var prismLang = language === 'html-css-js' ? 'markup' : language;

    this.classList.add('okt-snippet-wrap');
    this.innerHTML =
      '<div class="okt-snippet-header">' +
        '<span class="okt-snippet-label">' + escapeXml(label) + '</span>' +
        '<button type="button" class="okt-snippet-reset" aria-label="Reset to original">Reset</button>' +
      '</div>' +
      '<div class="okt-snippet-body">' +
        '<div class="okt-snippet-editor-wrap">' +
          '<pre class="okt-snippet-editor-shadow" aria-hidden="true"><code class="language-' + prismLang + '"></code></pre>' +
          '<textarea class="okt-snippet-editor" spellcheck="false" autocomplete="off" autocorrect="off" autocapitalize="off" aria-label="Code"></textarea>' +
        '</div>' +
        '<iframe class="okt-snippet-preview" sandbox="allow-scripts" aria-label="Preview"></iframe>' +
      '</div>';
    var editor = this.querySelector('.okt-snippet-editor');
    var shadow = this.querySelector('.okt-snippet-editor-shadow');
    var shadowCode = shadow.querySelector('code');
    var preview = this.querySelector('.okt-snippet-preview');
    var reset = this.querySelector('.okt-snippet-reset');
    var original = source;
    editor.value = source;

    function syncShadow() {
      // Trailing newline + space so the cursor at the end of the last
      // line has something to align over (otherwise Prism collapses).
      var t = editor.value;
      if (t.endsWith('\n')) t += ' ';
      shadowCode.textContent = t;
      if (typeof __prismLoader !== 'undefined') {
        __prismLoader.load().then(function () {
          if (window.Prism && typeof window.Prism.highlightElement === 'function') {
            window.Prism.highlightElement(shadowCode);
          }
        });
      }
    }
    function syncScroll() {
      shadow.scrollTop = editor.scrollTop;
      shadow.scrollLeft = editor.scrollLeft;
    }

    var t = null;
    function render() {
      preview.srcdoc = editor.value;
    }
    editor.addEventListener('input', function () {
      syncShadow();
      syncScroll();
      if (t) clearTimeout(t);
      t = setTimeout(render, 220);
    });
    editor.addEventListener('scroll', syncScroll);
    // Resizing the textarea changes the wrap height; re-sync padding.
    if (window.ResizeObserver) {
      new ResizeObserver(syncScroll).observe(editor);
    }
    reset.addEventListener('click', function () {
      editor.value = original;
      syncShadow();
      syncScroll();
      render();
    });
    syncShadow();
    render();
  }
}
__okuDefine('oku-snippet', OkuSnippet);

/* ============ <page-nav> Custom Element ============ *
 * Loads site-manifest.json from the docs root and renders a collapsible
 * tree of pages. Active page highlighted from location.pathname. The
 * panel lives in the Contents drawer, which the top-left button opens
 * via body.drawer-open.
 *
 * If a <page-toc> sibling exists in the same .layout, page-nav adopts
 * it as its own child so both panels become one stacked flex column.
 * That keeps the drawer a single scroll context, avoids the row-span
 * ordering gymnastics, and lets the whole sidebar share
 * one scroll context.
 * ----------------------------------------------------------------- */
class PageNav extends HTMLElement {
  connectedCallback() {
    // aria-controls on the Contents button points here.
    if (!this.id) this.id = 'oku-page-nav';
    this.setAttribute('aria-label', this.getAttribute('aria-label') || 'Contents');
    // DOM shape:
    //   .page-nav-scroll   ← flex-1, scrolls; holds the site-tree panel
    //                        AND the adopted page-toc (appended by
    //                        adopt() below).
    //   .page-nav-footer   ← flex-shrink:0, pinned at the literal
    //                        bottom edge of the sidebar; never scrolls
    //                        and never sits between tree and TOC.
    // The footer says which build of oku the reader is looking at,
    // quietly enough not to compete with content. The kit STAMP leads
    // because the version alone cannot answer the question a reader of
    // an ARTIFACT actually has: `v0.6.5` is the same string for months,
    // while `2026-08-11-r33` carries its own date, so "how far behind
    // is this file" is legible without knowing the current one.
    // `.page-nav-freshness` is filled once the manifest arrives, and
    // the version with it — see _renderBuild.
    // The filter sits in the row the Contents button already occupies,
    // which the panel's top padding reserves for it — so it costs the
    // lists no height. Its words are set with data-oku-t / exact-match
    // keys because on a served page this runs before the string table
    // has arrived, and localize() comes back for them.
    this.innerHTML =
      '<div class="page-nav-filter" role="search">' +
        '<svg class="page-nav-filter-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.5" y2="16.5"/></svg>' +
        '<input type="search" class="page-nav-filter-input" autocomplete="off" spellcheck="false"' +
        ' placeholder="' + escapeHTML(okuT('Filter…')) + '" aria-label="' + escapeHTML(okuT('Filter the contents')) + '">' +
      '</div>' +
      '<div class="page-nav-scroll">' +
        '<div class="page-nav-panel">' +
          '<div class="page-nav-label"><span data-oku-t="menu:Documents">' + escapeHTML(menuWord('Documents')) + '</span>' +
          '<span class="page-nav-count"></span></div>' +
          '<ol class="page-nav-tree"><li class="page-nav-loading">Loading…</li></ol>' +
          '<p class="page-nav-none" data-oku-t="menu:No match" hidden>' + escapeHTML(menuWord('No match')) + '</p>' +
        '</div>' +
      '</div>' +
      '<div class="page-nav-footer">' +
        '<div class="page-nav-build">' +
          'oku<span class="page-nav-version"></span>' +
          ' · <span class="page-nav-stamp">kit ' + escapeHTML(__okuKitBuild) + '</span>' +
        '</div>' +
        '<div class="page-nav-freshness"></div>' +
      '</div>';
    var self = this;
    // Adopt the page-toc into the sidebar so both panels share a single
    // column without DOM gymnastics. Deferred so the page-toc can finish
    // its own connectedCallback (renders its inner DOM).
    //
    // Prefer a page-toc inside the same .layout (the documented authoring
    // shape), but fall back to a document-level search so the kit stays
    // robust when an author drops page-toc outside .layout (e.g. as a
    // direct body child) — without this fallback that page-toc would
    // render at the page bottom, breaking the single-left-sidebar rule.
    var layout = this.closest('.layout');
    var adopt = function () {
      var siblingToc = null;
      if (layout) {
        siblingToc = layout.querySelector(':scope > page-toc, :scope > nav.toc');
      }
      if (!siblingToc) {
        siblingToc = document.querySelector('page-toc, nav.toc');
      }
      // Adopt INTO the scroll wrapper so the site-tree panel and the
      // TOC share one scroll context, with the footer fixed below.
      // If the wrapper isn't there for any reason (custom shape), the
      // page-nav element itself is the next-best parent.
      var scrollHost = self.querySelector(':scope > .page-nav-scroll') || self;
      if (siblingToc && siblingToc.parentElement !== scrollHost) {
        scrollHost.appendChild(siblingToc);
      }
    };
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', adopt);
    } else {
      Promise.resolve().then(adopt);
    }
    this._wireFilter();
    // Defer until the document is fully parsed so we can reliably detect
    // the standalone-build inline page-data script (which sits at the
    // end of body, after <page-nav>).
    function start() {
      if (document.getElementById('__oku_page__')) {
        self.classList.add('page-nav-standalone');
        /* "Standalone" describes how the file carries the kit, not how
         * many files the build wrote. `oku build` emits one
         * self-contained HTML PER PAGE, side by side in
         * dist/standalone/, and the manifest inlined here lists exactly
         * those files — so a reader who opens one does have a tree to
         * navigate, and every row points at a sibling in the same
         * directory. This branch used to drop the tree on the reasoning
         * that a single file has no site, which is true only of a
         * one-page build; for every tree the reader lost the navigation
         * the served modes give them, with the data to build it sitting
         * inlined in the same file.
         *
         * The language switch already treated a variant as "the file
         * next to this one" and was right to. The tree is the same
         * relation, one row wider.
         *
         * Two cases still remove the panel: a build of one page (a tree
         * of one is noise), and a file whose own path is not in the
         * manifest — without the suffix match there is no root for the
         * rows to hang from, and a guessed one produces links that 404.
         * A file forwarded ALONE out of a multi-page build keeps its
         * rows and they will not resolve; that is the same bet the
         * language switch makes, and the alternative costs every reader
         * of a whole tree their navigation. */
        var inlineManifest = window.__okuManifest;
        var here = __okuLangSwitch.locate(inlineManifest);
        var pageCount = inlineManifest && Array.isArray(inlineManifest.pages)
          ? inlineManifest.pages.length : 0;
        var showTree = !!here && pageCount > 1;
        if (!showTree) {
          // The ELEMENT stays — it has adopted page-toc, and removing it
          // would take the on-page contents down with it.
          var panel = self.querySelector(':scope > .page-nav-scroll > .page-nav-panel');
          if (panel) panel.remove();
        }
        __okuLangSwitch.build(inlineManifest);
        __okuI18n.load().then(function () {
          if (showTree) {
            self._renderTree(inlineManifest, { base: here.prefix + '/', current: here.path });
          }
          // The build block rides along either way: a standalone file is
          // exactly the artifact that travels away from its source and
          // goes stale without anything saying so.
          self._renderBuild(inlineManifest);
          __okuI18n.localize(document);
        });
        return;
      }
      loadManifest()
        .then(function (manifest) {
          // The file viewer reads `root_abs` off it (served only), and
          // redraws a path it drew before this arrived.
          window.__okuSiteManifest = manifest;
          window.dispatchEvent(new CustomEvent('oku:manifest'));
          // The switch first: it is what stamps `data-lang` on <html>,
          // and both the string table and _renderTree read that.
          __okuLangSwitch.build(manifest);
          __okuI18n.load().then(function () {
            self._renderTree(manifest);
            self._renderBuild(manifest);
            __okuI18n.localize(document);
          });
        })
        .catch(function () {
          // No manifest: degrade silently. The sidebar prints an inline
          // hint about running `oku serve` so the user knows how
          // to enable full site navigation. A floating warning banner
          // was noisy for IDE-served previews where this is expected.
          self._renderTree(null);
        });
    }

    /* Site tree discovery — three stages, in order of authority.
       1) GET docs/site-manifest.json. `oku serve` synthesises this
          in memory on each request (no file written to source); a built
          dist/site/ has the real file next to the pages. No-op on any
          static server that doesn't expose it (404 → next stage).
       2) Subdir walker. For each subdir already known from the inline
          seed (plus the docs root itself, in case the server returned a
          listing there), fetch the HTML directory listing the server
          serves for a dir URL — Python http.server, nginx autoindex,
          most static servers — parse the anchors, fetch each *.json,
          keep the ones with kind="page". Picks up pages added under
          existing subdirs without re-init.
       3) Inline window.__okuManifest. Last-resort seed for setups
          that do neither — file://, IntelliJ built-in webserver, the
          standalone single-file build. `oku init` refreshes the
          inline at the moment a new top-level page joins the tree. */
    function loadManifest() {
      var fileProto = (window.location && window.location.protocol === 'file:');
      var inline = window.__okuManifest;
      if (fileProto) {
        return inline
          ? Promise.resolve(inline)
          : Promise.reject(new Error('file:// — no manifest reachable'));
      }
      return fetchManifestOverHttp()
        .catch(function () { return discoverManifestByWalking(__okuDocsRoot, inline); })
        .catch(function (err) {
          if (inline) return inline;
          throw err;
        });
    }

    function fetchManifestOverHttp() {
      /* Synthesised per-request by `oku serve` (in memory; nothing
         lands in docs/), and a real file in built dist/site/. Treat any
         non-2xx as "not provided by this server" and fall through to
         the walker. */
      var wa = (window.__okuWithAuth || function (u) { return u; });
      return fetch(wa(__okuDocsRoot + 'site-manifest.json'), { cache: 'no-cache' })
        .then(function (r) {
          if (r.ok) return r.json();
          throw new Error('manifest http ' + r.status);
        });
    }

    function discoverManifestByWalking(rootUrl, seed) {
      /* Build the manifest from a hybrid source: the inline seed gives
         us top-level pages (which can't be enumerated over HTTP because
         servers serve index.html for the docs/ URL), then each subdir
         already known from the seed — plus subdirs discovered by walking
         the root in case the server *did* return a listing — is fetched
         fresh so newly-added pages appear without re-init. SKIP mirrors
         SKIP_DIRS in src/html_doc/cli.py; META lists .json filenames
         that aren't pages. */
      var wa = (window.__okuWithAuth || function (u) { return u; });
      var SKIP = {
        '_oku': 1, 'kit': 1, 'dist': 1, 'build': 1, 'node_modules': 1,
        '.git': 1, '.idea': 1, '.venv': 1, 'venv': 1,
        '__pycache__': 1, '.pytest_cache': 1, '.ruff_cache': 1,
        '.mypy_cache': 1, 'templates': 1, '_internal': 1
      };
      var META = /^(site-manifest|kit|package|tsconfig)\.json$/i;
      var pages = [];
      var visited = {};
      var known = {};

      // Seed: every page the inline manifest reported. Subsequent walks
      // skip these (de-dup by HTML path) and only push new pages.
      if (seed && Array.isArray(seed.pages)) {
        seed.pages.forEach(function (p) {
          if (!p || !p.path || known[p.path]) return;
          pages.push(p);
          known[p.path] = true;
        });
      }

      function listDir(absoluteUrl) {
        return fetch(wa(absoluteUrl), {
          cache: 'no-cache',
          headers: { 'Accept': 'text/html' }
        }).then(function (r) {
          if (!r.ok) return [];
          var ctype = (r.headers.get('Content-Type') || '').toLowerCase();
          if (ctype.indexOf('text/html') === -1 &&
              ctype.indexOf('application/xhtml') === -1) {
            return [];
          }
          return r.text().then(function (html) {
            var doc = new DOMParser().parseFromString(html, 'text/html');
            // A directory listing has plain anchors to siblings; our own
            // index.html loads the kit via _oku/. When we hit index.html
            // (server preferred it over the directory listing), there's
            // nothing to enumerate — return [] and rely on the seed for
            // this level.
            if (doc.querySelector('script[src*="/_oku/"], link[href*="/_oku/"], page-chrome')) {
              return [];
            }
            var out = [];
            var anchors = doc.querySelectorAll('a[href]');
            for (var i = 0; i < anchors.length; i++) {
              var h = anchors[i].getAttribute('href');
              if (!h) continue;
              h = h.split('?')[0].split('#')[0];
              if (!h || h === '../' || h === '/') continue;
              if (h.indexOf('://') !== -1) continue;  // off-host link
              if (h.charAt(0) === '/') continue;       // server-absolute
              out.push(h);
            }
            return out;
          });
        }).catch(function () { return []; });
      }

      function fetchPage(absoluteUrl, relPath) {
        var navPath = relPath.replace(/\.json$/i, '.html');
        if (known[navPath]) return Promise.resolve();
        known[navPath] = true;  // claim early so a parallel walk doesn't dup
        return fetch(wa(absoluteUrl), { cache: 'no-cache' })
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (data) {
            if (!data || typeof data !== 'object' || data.kind !== 'page') return;
            var slash = navPath.lastIndexOf('/');
            var parent = slash >= 0 ? navPath.slice(0, slash) : null;
            var meta = data.meta || {};
            var entry = {
              path: navPath,
              source: relPath,
              title: data.title || navPath,
              parent: parent
            };
            if (meta.order != null) entry.order = meta.order;
            if (meta.summary != null) entry.summary = meta.summary;
            pages.push(entry);
          })
          .catch(function () { /* unreadable .json — not a page */ });
      }

      function walk(absoluteUrl, relPrefix, depth) {
        // Cap recursion at 8 levels. A docs/ tree that goes deeper is
        // either a misconfiguration or a tree we shouldn't be walking.
        if (depth > 8) return Promise.resolve();
        if (visited[absoluteUrl]) return Promise.resolve();
        visited[absoluteUrl] = true;
        return listDir(absoluteUrl).then(function (hrefs) {
          var pending = [];
          for (var i = 0; i < hrefs.length; i++) {
            var href = hrefs[i];
            if (href.charAt(href.length - 1) === '/') {
              var name = href.slice(0, -1);
              if (SKIP[name]) continue;
              pending.push(walk(absoluteUrl + href, relPrefix + href, depth + 1));
            } else if (/\.json$/i.test(href) && !META.test(href)) {
              pending.push(fetchPage(absoluteUrl + href, relPrefix + href));
            }
          }
          return Promise.all(pending);
        });
      }

      // Walk the docs root (no-op when the server returns our index.html
      // there — see listDir above) and every subdir referenced by the
      // seed. The latter is what makes adding a page under plans/ etc.
      // visible on refresh without any kit-side state.
      var starts = [walk(rootUrl, '', 0)];
      var seenSubdir = {};
      if (seed && Array.isArray(seed.pages)) {
        seed.pages.forEach(function (p) {
          if (!p.parent || seenSubdir[p.parent] || SKIP[p.parent]) return;
          seenSubdir[p.parent] = true;
          starts.push(walk(rootUrl + p.parent + '/', p.parent + '/', 1));
        });
      }

      return Promise.all(starts).then(function () {
        if (!pages.length) throw new Error('walk: no pages discovered under ' + rootUrl);
        pages.sort(function (a, b) {
          return a.path < b.path ? -1 : a.path > b.path ? 1 : 0;
        });
        return { schema_version: 1, root: '.', pages: pages };
      });
    }
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', start);
    } else {
      start();
    }
  }

  /* How old this artifact is, in days. Days is the granularity the
   * question has: nobody rebuilds a document to catch an hour. */
  _buildAge(iso) {
    var built = Date.parse(iso || '');
    if (!built) return null;
    var days = Math.floor((Date.now() - built) / 86400000);
    if (days < 0) return null;                       // clock skew; say nothing
    if (days < 1) return okuT('built today');
    if (days === 1) return okuT('built yesterday');
    return okuT('built {0} days ago', days);
  }

  /* The footer's second line: how old this artifact is, and the one
   * command that replaces it.
   *
   * Why a COMMAND and not a rebuild button. A page cannot rebuild
   * itself — opened from a file:// URL or off a static host it has no
   * channel to a shell, and there is no daemon to ask. The one surface
   * with a live server is `oku serve`, where `_oku` symlinks to the
   * installed kit, so a served page is never the stale one. A rebuild
   * button would work only where it is not needed. The click copies
   * the command instead AND reveals it, so a browser that refuses the
   * clipboard still leaves something to select by hand.
   *
   * The command carries its own `cd` because an artifact says nothing
   * about where its source sits, and the reader is by definition
   * somewhere else.
   *
   * What this cannot do: say how far behind the installed kit the page
   * is. Learning that means asking the network, and a document that
   * calls home when a teammate opens it is a worse defect than the one
   * it would report. The age is the part a page can answer on its own,
   * and the stamp beside it carries its own date; `oku build` prints
   * the version-against-version line, at the moment it holds both.
   */
  _renderBuild(manifest) {
    var host = this.querySelector('.page-nav-freshness');
    if (!host) return;
    host.innerHTML = '';
    var build = (manifest && manifest.build) || null;

    // The package version, from the tool that ran the build. Written in
    // late and left blank when absent, rather than defaulted to a
    // constant in this file — a wrong version number sitting inside the
    // control for spotting version drift is worse than no number, and a
    // hand-kept constant is how the last one went wrong.
    var ver = this.querySelector('.page-nav-version');
    if (ver && build && build.oku) ver.textContent = ' v' + build.oku;

    var age = this._buildAge(manifest && manifest.generated_at);
    if (!age && !build) return;                      // nothing to say; stay empty

    var line = document.createElement('div');
    line.className = 'page-nav-freshline';
    if (age) {
      var when = document.createElement('span');
      when.className = 'page-nav-age';
      when.textContent = age;
      line.appendChild(when);
    }
    host.appendChild(line);

    // The running kit against the kit the pages were built with. A
    // standalone file inlines both, so they agree by construction; they
    // part company when a dist/site tree has had its shared `_oku/`
    // replaced without the pages being rebuilt, or the reverse. That is
    // a half-updated tree, and it is the one drift a page CAN prove.
    if (build && build.kit && build.kit !== __okuKitBuild) {
      var drift = document.createElement('div');
      drift.className = 'page-nav-drift';
      drift.textContent = okuT('Pages built with {0}; kit running is {1}.', build.kit, __okuKitBuild);
      host.appendChild(drift);
    }

    if (!build || !build.cmd) return;
    var label = okuT('Rebuild');
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'page-nav-rebuild';
    btn.textContent = label;
    btn.title = okuT('Copy the command that rebuilds this document');
    btn.setAttribute('aria-expanded', 'false');
    var cmd = document.createElement('code');
    cmd.className = 'page-nav-cmd';
    cmd.textContent = build.cmd;
    cmd.hidden = true;
    btn.setAttribute('aria-controls', cmd.id = 'oku-rebuild-cmd');
    line.appendChild(btn);
    host.appendChild(cmd);
    btn.addEventListener('click', function () {
      // Reveal first, unconditionally: it is the half that cannot fail,
      // and it is what the reader falls back to when the copy does.
      cmd.hidden = false;
      btn.setAttribute('aria-expanded', 'true');
      __okuClipboardWrite(build.cmd).then(function () {
        // Restore to the captured label, never to whatever the button
        // reads now — a second click during the flash would otherwise
        // make "Copied" permanent.
        btn.textContent = okuT('Copied');
        setTimeout(function () { btn.textContent = label; }, 1500);
      }, function () { /* revealed above; selecting it by hand is the fallback */ });
    });
  }

  /* `opts` is passed only by the standalone build, where neither default
   * holds: `__okuDocsRoot` falls back to the page's OWN directory (right
   * for a page at the tree root, wrong by one level for every page in a
   * subfolder), and the current page is identified by a path relative to
   * that same root. Both come from the manifest suffix match instead —
   * `opts.base` is the tree root every row hangs from, `opts.current` is
   * this file's manifest path. */
  _renderTree(manifest, opts) {
    var base = (opts && opts.base) || __okuDocsRoot;
    var currentPath = opts && opts.current;
    var tree = this.querySelector('.page-nav-tree');
    if (!tree) return;
    tree.innerHTML = '';
    if (manifest) this._renderHome(manifest, base, currentPath || window.__okuCurrentPage || __okuPagePathFromLocation());
    if (!manifest) {
      // No manifest available — typical when the page is opened directly
      // (IDE-served, file://). Tell the reader how to enable the full
      // site tree without making it look like an error.
      tree.innerHTML = '<li class="page-nav-empty">' + okuT('Run {0} for full site navigation.', '<code>oku serve</code>') + '</li>';
      return;
    }
    if (!Array.isArray(manifest.pages)) {
      tree.innerHTML = '<li class="page-nav-empty">' + okuT('site-manifest.json is malformed (no {0} array). Run {1}.', '<code>pages</code>', '<code>oku build</code>') + '</li>';
      window.dispatchEvent(new CustomEvent('oku:warnings', {
        detail: [{ code: 'manifest-malformed', msg: 'site-manifest.json missing pages[]', level: 'warn' }]
      }));
      return;
    }
    if (manifest.schema_version && manifest.schema_version > 1) {
      window.dispatchEvent(new CustomEvent('oku:warnings', {
        detail: [{ code: 'manifest-schema-future', msg: 'site-manifest.schema_version=' + manifest.schema_version + ' newer than this kit (1)', level: 'warn' }]
      }));
    }

    /* Show every row in the language the reader is reading, and point it
     * at that language's file. A translation is not a second entry in
     * the tree, so the ROW has to carry the counterpart — otherwise the
     * drawer on a Turkish page lists English titles linking to English
     * pages, and switching language leaves the navigation behind.
     *
     * `data-lang` is set by the language switch from the page it found
     * itself on. No entry for that language means this page has no
     * translation, and the row keeps its own title. */
    var readerLang = document.documentElement.getAttribute('data-lang');
    var pages = manifest.pages.map(function (p) {
      if (!readerLang || !p.variants || !p.variants[readerLang]) return p;
      var row = Object.assign({}, p);
      row.path = p.variants[readerLang];
      if (p.titles && p.titles[readerLang]) row.title = p.titles[readerLang];
      if (p.summaries && p.summaries[readerLang]) row.summary = p.summaries[readerLang];
      return row;
    });
    pages.sort(function (a, b) {
      var oa = a.order !== undefined ? a.order : 1000;
      var ob = b.order !== undefined ? b.order : 1000;
      if (oa !== ob) return oa - ob;
      return (a.title || a.path).localeCompare(b.title || b.path);
    });

    // Group by parent folder, build a folder→pages map.
    var byParent = {};
    pages.forEach(function (p) {
      var key = p.parent || '';
      if (!byParent[key]) byParent[key] = [];
      byParent[key].push(p);
    });

    // Path-based router: the URL pathname names the current page and
    // serve/build synthesize a real stub for every page, so tree links
    // carry real hrefs — middle-click / copy-link / refresh all land on
    // the right URL. The click interceptor upgrades plain left-clicks
    // to pushState navigation so the SPA feel is kept.
    function currentPage() {
      return currentPath || window.__okuCurrentPage || __okuPagePathFromLocation();
    }
    function isActive(page) {
      return currentPage() === page.path;
    }

    function renderLevel(parentKey, depth) {
      var ol = document.createElement('ol');
      ol.className = 'page-nav-level depth-' + depth;
      var items = byParent[parentKey] || [];
      items.forEach(function (page) {
        var li = document.createElement('li');
        li.className = 'page-nav-item';
        var anchor = document.createElement('a');
        anchor.href = base + page.path;
        var label = document.createElement('span');
        label.className = 'page-nav-title';
        label.textContent = page.title || page.path;
        anchor.appendChild(label);
        // The file's own name under its title. Two pages with near-same
        // titles are told apart by the name the author gave the FILE,
        // which is also what they would search their editor for.
        var src = page.source || page.path;
        var file = document.createElement('span');
        file.className = 'page-nav-file';
        file.textContent = String(src).slice(String(src).lastIndexOf('/') + 1);
        anchor.appendChild(file);
        if (page.summary) anchor.title = page.summary;
        if (isActive(page)) {
          li.classList.add('active');
          anchor.setAttribute('aria-current', 'page');
        }
        li.appendChild(anchor);
        // Children are pages whose parent is the path-without-extension OR a folder ancestor.
        // We treat sub-folders: build a key based on this page's folder if any pages declare it.
        var childFolder = page.path.replace(/\.[^/]+$/, '');
        if (byParent[childFolder] && byParent[childFolder].length) {
          li.appendChild(renderLevel(childFolder, depth + 1));
        }
        ol.appendChild(li);
      });
      // Folders that have no own page but have children
      Object.keys(byParent).forEach(function (folder) {
        if (folder === parentKey || folder === '' || folder.indexOf(parentKey === '' ? '' : parentKey + '/') !== 0) return;
        // Direct child folder of parentKey
        var rest = parentKey === '' ? folder : folder.slice(parentKey.length + 1);
        if (rest.indexOf('/') !== -1) return; // not a direct child
        // Skip if already rendered as a page above. A level with no pages
        // of its own is normal — the standard layout puts every page under
        // docs/, so the ROOT level holds folders only. Indexing that
        // missing bucket used to throw, the throw was swallowed by
        // loadManifest's .catch, and the sidebar claimed there was no
        // manifest at all ("Run oku serve for full site navigation") on a
        // site whose manifest had loaded fine.
        if ((byParent[parentKey] || []).some(function (p) { return p.path.replace(/\.[^/]+$/, '') === folder; })) return;
        var li = document.createElement('li');
        li.className = 'page-nav-item folder';
        var label = document.createElement('div');
        label.className = 'page-nav-folder';
        label.textContent = rest;
        li.appendChild(label);
        li.appendChild(renderLevel(folder, depth + 1));
        ol.appendChild(li);
      });
      return ol;
    }

    var root = renderLevel('', 0);
    tree.appendChild(root);
    var self = this;
    requestAnimationFrame(function () { self._revealActiveRow(); });
    var input = this.querySelector('.page-nav-filter-input');
    if (input && input.value) this._applyFilter(input.value);
  }

  /* The label over the rows leads to the tree's front door, when it has
     one (`home`, from the manifest). A tree with no index.md has a front
     door — the shell `oku init` writes, listing every page — and no row
     that reaches it, so a reader who left it had no way back but the
     browser's. The label rather than a row: it is already there, it
     already names the whole tree, and it costs the lists no height. */
  _renderHome(manifest, base, here) {
    var label = this.querySelector('.page-nav-label');
    var word = label && label.querySelector('[data-oku-t="menu:Documents"]');
    if (!word) return;
    var link = label.querySelector('a.page-nav-home');
    if (!manifest.home) {
      if (link) link.replaceWith(word);
      return;
    }
    if (!link) {
      link = document.createElement('a');
      link.className = 'page-nav-home';
      link.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9v11h14V9"/></svg>';
      word.replaceWith(link);
      link.appendChild(word);
    }
    link.href = base + manifest.home;
    link.title = menuWord('Front page');
    if (here === manifest.home) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }

  /* The tree scrolls on its own now, so the page being read can sit
     below its fold. Scroll the TREE to it, never the document. */
  _revealActiveRow() {
    var panel = this.querySelector('.page-nav-panel');
    var row = this.querySelector('.page-nav-tree li.active > a');
    if (!panel || !row) return;
    var r = row.getBoundingClientRect();
    var p = panel.getBoundingClientRect();
    if (r.top >= p.top + 8 && r.bottom <= p.bottom - 8) return;
    // Client px into the scroll of a panel the text scale zooms.
    panel.scrollTop += ((r.top - p.top) - (p.height - r.height) / 2) / __okuZoomOf(panel);
  }

  _wireFilter() {
    var self = this;
    var input = this.querySelector('.page-nav-filter-input');
    if (!input) return;
    var run = function () { self._applyFilter(input.value); };
    input.addEventListener('input', run);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && input.value) {
        // The first Escape clears; the next one is the drawer's.
        e.stopPropagation();
        input.value = '';
        run();
      } else if (e.key === 'ArrowDown') {
        var first = self._visibleLinks()[0];
        if (first) { e.preventDefault(); first.focus(); }
      } else if (e.key === 'Enter' && input.value.trim()) {
        var hit = self._visibleLinks()[0];
        if (hit) { e.preventDefault(); hit.click(); }
      }
    });
    // Up and Down walk the visible links, filtered or not, and Up from
    // the first one returns to the filter. A list the keyboard can
    // reach one Tab at a time is a list nobody walks with it.
    this.addEventListener('keydown', function (e) {
      if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
      var a = e.target.closest && e.target.closest('a');
      if (!a || !self.contains(a)) return;
      var links = self._visibleLinks();
      var i = links.indexOf(a);
      if (i < 0) return;
      e.preventDefault();
      var next = links[i + (e.key === 'ArrowDown' ? 1 : -1)];
      if (next) next.focus();
      else if (e.key === 'ArrowUp') input.focus();
    });
    // The TOC is rebuilt on every render; a filter in effect applies again.
    window.addEventListener('oku:rendered', function () {
      if (input.value) requestAnimationFrame(run);
    });
  }

  _visibleLinks() {
    return Array.prototype.filter.call(
      this.querySelectorAll('.page-nav-tree a, .toc-list a'),
      function (a) { return a.getClientRects().length > 0; }
    );
  }

  /* Narrow both lists to what matches, keeping each hit's ancestors as
     context so a match never floats free of where it lives, and mark
     the matched letters. Counts are bare numerals: the page may be in
     any language. */
  _applyFilter(query) {
    var q = String(query || '').trim();
    var on = q.length > 0;
    this.classList.toggle('is-filtering', on);
    var F = __okuFuzzy;
    var lift = function (li, stop) {
      for (var p = li.parentElement; p && p !== stop; p = p.parentElement) {
        if (p.tagName === 'LI') p.classList.add('okt-filter-path');
      }
    };

    var tree = this.querySelector('.page-nav-tree');
    var treeHits = 0, treeAll = 0;
    if (tree) {
      tree.querySelectorAll('li').forEach(function (li) { li.classList.remove('okt-filter-hit', 'okt-filter-path'); });
      tree.querySelectorAll('a').forEach(function (a) {
        var title = a.querySelector('.page-nav-title');
        var file = a.querySelector('.page-nav-file');
        F.unmark(title); F.unmark(file);
        treeAll++;
        if (!on) return;
        var m = F.matchFields([title ? title.textContent : a.textContent, file ? file.textContent : ''], q);
        if (!m) return;
        treeHits++;
        if (title) F.mark(title, m[0]);
        if (file) F.mark(file, m[1]);
        var li = a.closest('li');
        li.classList.add('okt-filter-hit');
        lift(li, tree);
      });
    }

    var toc = this.querySelector('.toc-list');
    var tocHits = 0, tocAll = 0;
    if (toc) {
      toc.querySelectorAll('li').forEach(function (li) { li.classList.remove('okt-filter-hit', 'okt-filter-path'); });
      toc.querySelectorAll('a').forEach(function (a) {
        F.unmark(a);
        tocAll++;
        if (!on) return;
        var m = F.matchFields([a.textContent], q);
        if (!m) return;
        tocHits++;
        F.mark(a, m[0]);
        var li = a.closest('li');
        li.classList.add('okt-filter-hit');
        lift(li, toc);
      });
    }

    var say = function (el, hits, all) { if (el) el.textContent = on ? hits + '/' + all : ''; };
    say(this.querySelector('.page-nav-label .page-nav-count'), treeHits, treeAll);
    var head = this.querySelector('page-toc .toc-header');
    if (head) {
      var c = head.querySelector('.page-nav-count');
      if (!c) { c = document.createElement('span'); c.className = 'page-nav-count'; head.appendChild(c); }
      say(c, tocHits, tocAll);
    }
    var none = this.querySelector('.page-nav-none');
    if (none) none.hidden = !(on && treeHits === 0 && tocHits === 0);
  }
}
__okuDefine('page-nav', PageNav);

/* ============ Forward-compat warning indicator ============ *
 * One indicator regardless of error count. Sits in the top-right
 * system cluster. Click reveals a panel listing entries with code +
 * message. Per-session dismiss; reappears on next load if errors
 * persist.
 * ----------------------------------------------------------------- */
var __okuWarnings = (function () {
  var list = [];
  var dismissed = false;
  var btn = null;
  var panel = null;

  function ensureBtn() {
    if (btn) return btn;
    btn = document.createElement('button');
    btn.className = 'ctrl-btn warning-indicator';
    btn.type = 'button';
    btn.setAttribute('aria-label', 'View warnings');
    btn.title = 'View warnings';
    btn.style.display = 'none';
    btn.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>';
    okuChromeCluster().appendChild(btn);
    btn.addEventListener('click', function () {
      if (panel && panel.parentNode) {
        panel.parentNode.removeChild(panel);
        panel = null;
      } else {
        renderPanel();
      }
    });
    return btn;
  }

  function renderPanel() {
    panel = document.createElement('div');
    panel.className = 'warning-panel';
    var html = '<header><strong>' + list.length + ' warning' + (list.length === 1 ? '' : 's') + '</strong>' +
               '<button type="button" class="warning-panel-dismiss" aria-label="Dismiss for this session">Dismiss</button></header>';
    html += '<ul>';
    list.forEach(function (w) {
      var levelClass = (w.level === 'error') ? 'level-error' : 'level-warn';
      html += '<li class="' + levelClass + '"><code>' + (w.code || 'warn') + '</code> ' + escapeHTML(w.msg || '');
      if (w.target) {
        // Selector-based jump: scrolls + briefly highlights the offending
        // element so the reader can find the source of the warning
        // without scanning the whole page.
        html += ' <a class="warning-panel-jump" href="' + escapeHTML(w.target) + '">' + okuT('Jump to it') + '</a>';
      }
      html += '</li>';
    });
    html += '</ul>';
    panel.innerHTML = html;
    document.body.appendChild(panel);
    panel.querySelector('.warning-panel-dismiss').addEventListener('click', function () {
      dismissed = true;
      hide();
      if (panel && panel.parentNode) { panel.parentNode.removeChild(panel); panel = null; }
    });
    panel.querySelectorAll('.warning-panel-jump').forEach(function (a) {
      a.addEventListener('click', function (ev) {
        ev.preventDefault();
        var sel = a.getAttribute('href') || '';
        var el = null;
        try { el = sel ? document.querySelector(sel) : null; } catch (e) { el = null; }
        if (!el) return;
        el.scrollIntoView({ behavior: __okuScrollBehavior(), block: 'center' });
        // Brief flash so the eye locks onto the right element even
        // when several are visible after the scroll settles.
        el.classList.add('oku-flash');
        setTimeout(function () { el.classList.remove('oku-flash'); }, 1800);
      });
    });
  }

  function refresh() {
    if (dismissed || list.length === 0) {
      hide();
      return;
    }
    ensureBtn();
    btn.style.display = 'flex';
    btn.setAttribute('data-count', String(list.length));
  }

  function hide() {
    if (btn) btn.style.display = 'none';
    if (panel && panel.parentNode) { panel.parentNode.removeChild(panel); panel = null; }
  }

  function push(entries) {
    entries.forEach(function (w) { list.push(w); });
    refresh();
  }

  function clear() {
    // Reset the page-scoped store. Used when another page is rendered
    // in place, so a stale warning from the previous page (e.g. a mermaid parse error in
    // build-architecture) doesn't follow the reader to an unrelated
    // page. Per-session dismiss is also reset — the next page gets a
    // fresh chance to surface its own issues.
    list.length = 0;
    dismissed = false;
    hide();
  }

  /* The standard error channels, filtered down to what the reader can
     act on.

     This panel's promise is that something is wrong with THIS
     DOCUMENT — a diagram that did not parse, an image that is not
     there, a chart with a backwards range. Two classes of window error
     are not that, and both were badging delivered documents:

     A ResizeObserver notice is not a failure. When a callback resizes
     something the delivery pass has already visited, the spec defers
     the remaining observations to the next frame and fires this to say
     so; nothing threw and the layout settles. Chrome words it `loop
     completed with undelivered notifications`, other engines `loop
     limit exceeded`.

     An error with no filename AND no error object is the cross-origin
     sanitised form: the browser refuses to say what threw, or where.
     Over file:// that covers the kit's own vendored bundles, and
     everywhere it covers a script a browser extension injected into
     the page — which is the one a reader meets most, on a document
     with nothing wrong with it. The kit cannot attribute it, so it
     cannot ask the reader to do anything about it.

     Neither is dropped. Both go to the console once per distinct
     message, because a silent drop is how the next real defect goes
     unreported, and because the author chasing one is already there. */
  // Null-prototype: a message that happens to read `constructor` is
  // a message, not a method.
  var _quieted = Object.create(null);
  function unattributable(e) {
    if (/^ResizeObserver loop/.test(e.message || '')) {
      return 'a ResizeObserver delivery notice: the browser settles it on the next frame, nothing failed';
    }
    if (!e.filename && !e.error) {
      return 'an error inside a script this page may not read — another origin, so a browser extension, '
        + 'or over file:// one of the kit\'s own vendored bundles';
    }
    return null;
  }
  window.addEventListener('error', function (e) {
    var why = unattributable(e);
    if (why) {
      var msg = e.message || 'unknown';
      if (!_quieted[msg]) {
        _quieted[msg] = true;
        if (window.console && console.warn) console.warn('[oku] not shown to the reader — ' + msg + ' (' + why + ')');
      }
      return;
    }
    push([{ code: 'window-error', msg: (e.message || 'unknown') + ' @ ' + (e.filename || '?') + ':' + (e.lineno || 0), level: 'error' }]);
  });
  window.addEventListener('unhandledrejection', function (e) {
    push([{ code: 'unhandled-rejection', msg: String((e && e.reason && e.reason.message) || e.reason || 'unknown'), level: 'error' }]);
  });

  return { push: push, clear: clear };
})();

window.addEventListener('oku:warnings', function (e) {
  if (e && e.detail) __okuWarnings.push(e.detail);
});

// Warnings belong to the page, and the page changes in
// __okuFetchAndRender, which clears them. Not on `hashchange`: under path
// routing that fires for every contents row and every #anchor link,
// which emptied the list of a page that still had the defect, while a
// move to another page (pushState, no hashchange) kept the old page's.

/* ============ Pagefind search ============ *
 * Search button in the top-right system cluster opens a modal with
 * an input + result list. Pagefind is loaded lazily on first invoke;
 * if the bundle is absent (e.g., dev mode without a build) the modal
 * shows a graceful message.
 * ----------------------------------------------------------------- */
var __okuSearch = (function () {
  var pagefindPromise = null;
  var modal = null;
  var btn = null;

  function loadPagefind() {
    if (pagefindPromise) return pagefindPromise;
    // A standalone build is ONE self-contained file; a Pagefind index is
    // a directory of sidecar shards, so it can never be there. Probing
    // for it anyway costs two failed module imports on every page —
    // logged as console errors, and as scary-looking CORS failures when
    // the file is opened over file:// — before the in-page fallback
    // takes over and searches the page correctly. Skip straight to the
    // fallback instead.
    if (__okuStandalone()) {
      pagefindPromise = Promise.reject(new Error('standalone build — no site index'));
      // Nothing awaits this rejection before runSearch() catches it.
      pagefindPromise.catch(function () {});
      return pagefindPromise;
    }
    // Resolve pagefind relative to the kit. _oku/../pagefind covers both
    // the standalone-build layout (where pagefind sits next to the HTML)
    // and a custom override.
    // ES dynamic import needs a relative-resolved URL ('./...') or absolute.
    // Pagefind index lives at the docs root (next to kit.json + site-manifest.json).
    var candidates = [
      __okuDocsRoot + 'pagefind/pagefind.js',
      __okuKitBase + 'pagefind/pagefind.js'
    ];
    pagefindPromise = candidates.reduce(function (acc, abs) {
      return acc.catch(function () {
        return import(/* @vite-ignore */ abs).then(function (mod) {
          if (mod && mod.search) return mod;
          throw new Error('pagefind module shape unexpected');
        });
      });
    }, Promise.reject(new Error('init')));
    return pagefindPromise;
  }

  function ensureModal() {
    if (modal) return modal;
    modal = document.createElement('div');
    modal.className = 'search-modal';
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-modal', 'true');
    modal.setAttribute('aria-label', 'Search');
    modal.innerHTML =
      '<div class="search-backdrop"></div>' +
      '<div class="search-panel">' +
        '<header class="search-header">' +
          '<input type="search" class="search-input" placeholder="Search the site…" aria-label="Search query" autocomplete="off">' +
          '<button type="button" class="search-close" aria-label="Close">Esc</button>' +
        '</header>' +
        '<div class="search-status"></div>' +
        '<ul class="search-results"></ul>' +
      '</div>';
    document.body.appendChild(modal);
    var input = modal.querySelector('.search-input');
    var status = modal.querySelector('.search-status');
    var resultsEl = modal.querySelector('.search-results');

    var t = null;
    input.addEventListener('input', function () {
      if (t) clearTimeout(t);
      var query = input.value.trim();
      if (!query) {
        resultsEl.innerHTML = '';
        status.textContent = '';
        return;
      }
      t = setTimeout(function () { runSearch(query, status, resultsEl); }, 180);
    });
    modal.querySelector('.search-backdrop').addEventListener('click', hide);
    modal.querySelector('.search-close').addEventListener('click', hide);
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && modal.classList.contains('open')) hide();
    });

    // Focus trap — keep Tab / Shift-Tab inside the panel while the modal
    // is open. Keyboard-only and screen-reader users otherwise tab into
    // the document behind the backdrop.
    modal.addEventListener('keydown', function (e) {
      if (e.key !== 'Tab' || !modal.classList.contains('open')) return;
      var focusables = modal.querySelectorAll(
        'input, button, a[href], [tabindex]:not([tabindex="-1"])'
      );
      if (focusables.length === 0) return;
      var first = focusables[0];
      var last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    });

    return modal;
  }

  /* In-page fallback search: when the Pagefind index is missing (IDE-
     served dev pages, no `oku build` has run yet), scan the
     current page's headings + paragraph text for the query. Returns a
     small list of section-anchored matches so the reader can at least
     navigate the page they're on, instead of getting a dead-end "index
     not found" toast. */
  function _inPageSearch(query) {
    // Folded on both sides (see __okuFuzzy): lowercasing missed `İzmir`
    // for `izmir` and `IRMAK` for `ırmak`. The fold is one character in,
    // one out, so an index into the folded body is an index into the body.
    var q = __okuFuzzy.fold(String(query || '').trim());
    if (!q) return [];
    var main = document.querySelector('#main-content') || document.body;
    var sections = main.querySelectorAll('section[id], h2[id], h3[id]');
    var hits = [];
    var seen = new Set();
    sections.forEach(function (sec) {
      var id = sec.id;
      if (!id || seen.has(id)) return;
      var heading = sec.tagName.toLowerCase().startsWith('h')
        ? sec
        : sec.querySelector(':scope > h2, :scope > h3');
      if (!heading) return;
      // Clone and strip, the way the TOC and the rail already do.
      // buildTOC appends `<a class="permalink">#</a>` to every heading,
      // so reading textContent straight off it titled every result
      // "Prose primitives#" — and made a query of "#" report one match
      // per heading on the page.
      var headingText = _okuHeadingText(heading);
      // Walk the section's text and look for matches.
      var scopeEl = sec.tagName.toLowerCase().startsWith('h')
        ? (function () {
            // Headings without a section wrapper — collect following
            // siblings until the next heading.
            var parts = [];
            var n = sec.nextElementSibling;
            while (n && !/^H[1-6]$/.test(n.tagName)) {
              parts.push(n.textContent || '');
              n = n.nextElementSibling;
            }
            return parts.join(' ');
          })()
        : (sec.textContent || '');
      var body = scopeEl.replace(/\s+/g, ' ').trim();
      var pos = __okuFuzzy.fold(body).indexOf(q);
      var headingMatch = __okuFuzzy.fold(headingText).indexOf(q) >= 0;
      if (pos < 0 && !headingMatch) return;
      seen.add(id);
      var excerpt = body;
      if (pos >= 0) {
        var hitAt = pos;
        var hitEnd = pos + q.length;
        var start = Math.max(0, hitAt - 40);
        var end = Math.min(body.length, hitEnd + 80);
        var lead = start > 0 ? '… ' : '';
        excerpt = lead + body.slice(start, end) + (end < body.length ? ' …' : '');
        // Where the match sits in the excerpt is arithmetic, not a
        // second search: the second `indexOf` was a second chance to
        // land on the wrong character, and it found nothing at all
        // whenever the first one had already drifted.
        var markFrom = lead.length + (hitAt - start);
        var markTo = lead.length + (hitEnd - start);
        excerpt =
          escapeHTML(excerpt.slice(0, markFrom)) +
          '<mark>' + escapeHTML(excerpt.slice(markFrom, markTo)) + '</mark>' +
          escapeHTML(excerpt.slice(markTo));
      } else {
        excerpt = escapeHTML(excerpt.slice(0, 120) + (body.length > 120 ? ' …' : ''));
      }
      hits.push({
        url: '#' + id,
        title: headingText || id,
        excerpt: excerpt,
      });
    });
    return hits.slice(0, 20);
  }

  function _renderHits(hits, resultsEl) {
    resultsEl.innerHTML = '';
    hits.forEach(function (d) {
      var li = document.createElement('li');
      li.className = 'search-result';
      var url = escapeHTML(d.url || '');
      var title = escapeHTML(d.title || (d.url || ''));
      var excerpt = d.excerpt || '';
      li.innerHTML =
        '<a href="' + url + '">' +
          '<div class="search-result-title">' + title + '</div>' +
          '<div class="search-result-excerpt">' + excerpt + '</div>' +
        '</a>';
      resultsEl.appendChild(li);
    });
  }

  function runSearch(query, status, resultsEl) {
    status.textContent = 'Searching…';
    resultsEl.innerHTML = '';
    loadPagefind()
      .then(function (pagefind) {
        return pagefind.search(query);
      })
      .then(function (search) {
        if (!search.results.length) {
          // Pagefind ran but found nothing. Fall back to in-page so
          // the reader at least sees same-page matches.
          var localHits = _inPageSearch(query);
          if (localHits.length) {
            status.textContent = 'On this page: ' + localHits.length + ' match' + (localHits.length === 1 ? '' : 'es');
            _renderHits(localHits, resultsEl);
            return;
          }
          status.textContent = 'No results.';
          return;
        }
        status.textContent = search.results.length + ' result' + (search.results.length === 1 ? '' : 's');
        // Resolve top 10 results' data
        return Promise.all(search.results.slice(0, 10).map(function (r) { return r.data(); }))
          .then(function (datas) {
            var hits = datas.map(function (d) {
              return {
                url: d.url || '',
                title: (d.meta && d.meta.title) ? d.meta.title : (d.url || ''),
                excerpt: d.excerpt || '',
              };
            });
            _renderHits(hits, resultsEl);
          });
      })
      .catch(function (err) {
        // Pagefind index missing (IDE-served, no build yet). Don't
        // dead-end the user — fall back to in-page search so they can
        // at least navigate the current document.
        // A standalone build is one self-contained file, so page-scoped
        // search is the CORRECT behaviour there, not a degraded mode —
        // saying "site index unavailable" reads as a fault the reader
        // should go fix.
        var solo = __okuStandalone();
        var localHits = _inPageSearch(query);
        if (localHits.length) {
          status.innerHTML = 'On this page: <strong>' + localHits.length +
            '</strong> match' + (localHits.length === 1 ? '' : 'es') +
            ' &middot; <em>' + (solo ? 'this file only' : 'site index unavailable') + '</em>';
          _renderHits(localHits, resultsEl);
          return;
        }
        var msg = String((err && err.message) || err);
        if (solo) {
          status.innerHTML = 'No matches in this file. ' +
            'Open the <code>dist/site/</code> build for full-site search.';
        } else if (/pagefind|404|Not Found|fetch|standalone/i.test(msg)) {
          status.innerHTML = 'Site index unavailable and no matches on this page. ' +
            okuT('Run {0} + view from {1} for full-site search.', '<code>oku build</code>', '<code>dist/site/</code>');
        } else {
          status.textContent = 'Search error: ' + msg;
        }
      });
  }

  var _focusBeforeOpen = null;
  function show() {
    _focusBeforeOpen = document.activeElement;
    var m = ensureModal();
    m.classList.add('open');
    var input = m.querySelector('.search-input');
    setTimeout(function () { input.focus(); }, 20);
  }
  function hide() {
    if (modal) modal.classList.remove('open');
    if (_focusBeforeOpen && typeof _focusBeforeOpen.focus === 'function') {
      _focusBeforeOpen.focus();
      _focusBeforeOpen = null;
    }
  }

  function addButton() {
    if (btn) return;
    btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'ctrl-btn search-toggle';
    btn.setAttribute('aria-label', 'Search (Cmd/Ctrl+K)');
    btn.title = 'Search (⌘K)';
    btn.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.5" y2="16.5"/></svg>';
    okuChromeCluster().appendChild(btn);
    btn.addEventListener('click', show);
  }

  document.addEventListener('keydown', function (e) {
    var k = (e.key || '').toLowerCase();
    if ((e.metaKey || e.ctrlKey) && k === 'k') {
      e.preventDefault();
      show();
    }
  });

  return { addButton: addButton, show: show };
})();

document.addEventListener('DOMContentLoaded', function () { __okuSearch.addButton(); });

/* ============ Rebuild TOC after JSON renderer completes ============ */
window.addEventListener('oku:rendered', function () {
  var tocList = document.querySelector('page-toc .toc-list');
  if (tocList) buildTOC(tocList);
  initReadingAids();
  __okuPostRenderLanguagePillSmartHide();
  // initReadingAids is what creates the per-block chrome, so this is the
  // first moment those strings exist to be translated — but the table
  // itself is FETCHED unless a standalone build inlined it, so this has
  // to wait on the promise rather than run beside it.
  __okuI18n.load().then(function () {
    __okuI18n.localize(document);
  });
});

/* Smart-hide for the .okt-code-lang language pills.
   Sweep every visible language pill on the page. If they all show
   the same language, the pills are redundant chrome — the reader
   already knows what they're looking at. Tag the document with
   `data-okt-single-lang` so the CSS rule dims the pills to
   opacity 0.18 (still hover-revealable).
   Multi-language pages keep the pills visible at full opacity so
   the dialect markers actually help the reader disambiguate.

   Pills are stamped after Prism's `complete` event or the fallback
   timer, on no schedule this function can name: measured with Prism
   from the CDN, 5.5 s after render, and 6.3 s with the network gone.
   Sweeps at fixed times after render (0, 200 and 600 ms) all ran
   before the first pill, so a single-language page never dimmed. The
   stamp asks for a sweep instead, coalesced to one per frame.
   Idempotent — the attribute is set or cleared from what is there. */
function __okuPostRenderLanguagePillSmartHide() {
  var pills = document.querySelectorAll('.okt-code-lang');
  var langs = new Set();
  pills.forEach(function (p) {
    var t = (p.getAttribute('data-language') || '').trim().toLowerCase();
    if (t) langs.add(t);
  });
  document.documentElement.toggleAttribute('data-okt-single-lang', pills.length >= 2 && langs.size === 1);
}
function __okuQueueLanguagePillSweep() {
  if (__okuQueueLanguagePillSweep.queued) return;
  __okuQueueLanguagePillSweep.queued = true;
  requestAnimationFrame(function () {
    __okuQueueLanguagePillSweep.queued = false;
    __okuPostRenderLanguagePillSmartHide();
  });
}

/* The foot of the file: everything a connectedCallback can reach is
   initialised now. See __okuDefine. */
(function () {
  var pending = __okuPendingDefines;
  __okuPendingDefines = null;
  pending.forEach(function (d) {
    if (!customElements.get(d[0])) customElements.define(d[0], d[1]);
  });
})();

/* A page that writes its own HTML has no renderer, so nothing says its
   content is in place, and every pass that waits for `oku:rendered` —
   the reading aids that wire tables and code, the contents list, the
   rail, the string table — never ran on it. Standalone the kit runs
   before the body is parsed, so not even an element upgrade saw the
   content. Such a page announces itself once the document is parsed:
   DOMContentLoaded, because a served renderer.js is a deferred script
   that has not run yet when this line does. */
(function () {
  function announce() {
    if (window.OkuRenderer || window.__okuRendered) return;
    window.__okuRendered = true;
    window.dispatchEvent(new CustomEvent('oku:rendered'));
  }
  if (document.readyState === 'complete') announce();
  else document.addEventListener('DOMContentLoaded', announce);
})();
