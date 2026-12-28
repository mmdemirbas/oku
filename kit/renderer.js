/* oku · renderer.js (v2)
 *
 * Walks the compact v2 page tree { k:'page', t, m, b } and emits DOM into
 * the host element. Strings inside b[] are parsed as GFM markdown; objects
 * are typed primitives. Sections are implicit from heading levels inside
 * markdown.
 *
 * Entry: OkuRenderer.renderFromUrl(url, host?)
 * Schema: ../schema/page.schema.json
 */

(function () {
  'use strict';

  /* ================================================================ *
   * v1 → v2 shim
   * Older pages authored against the v1 schema ({kind:"page", title,
   * accent, meta, blocks: [{kind:"section",…}, {kind:"paragraph",…}, …]})
   * load through this converter so they keep rendering. New pages skip
   * it. The same transformation logic lives in `oku migrate` for the
   * persistent disk-side update.
   * ================================================================ */

  function richToMd(rich) {
    if (rich == null) return '';
    if (typeof rich === 'string') return rich;
    if (!Array.isArray(rich)) return '';
    return rich.map(seg => {
      if (typeof seg === 'string') return seg;
      if (!seg || !seg.kind) return '';
      switch (seg.kind) {
        case 'em':       return '*' + (seg.text || '') + '*';
        case 'strong':   return '**' + (seg.text || '') + '**';
        case 'code':     return '`' + (seg.text || '') + '`';
        case 'link':     return '[' + (seg.text || seg.href || '') + '](' + (seg.href || '') + ')';
        case 'glossary-term': return '[' + (seg.text || seg.term || '') + '](#g/' + (seg.term || '') + ')';
        case 'ext-ref':  return '[' + (seg.text || seg.name || '') + '](#x/' + (seg.name || '') + ')';
        case 'html':     return seg.text || '';
        default:         return '';
      }
    }).join('');
  }

  function richToBlockquoteBody(rich) {
    return richToMd(rich).split('\n').map(l => '> ' + l).join('\n');
  }

  function convertV1Block(b) {
    if (!b || !b.kind) return null;
    switch (b.kind) {
      case 'paragraph': return richToMd(b.content);
      case 'heading': {
        const lvl = '#'.repeat(Math.max(3, Math.min(6, b.level || 3)));
        return lvl + ' ' + (b.title || '') + (b.id ? ' {#' + b.id + '}' : '');
      }
      case 'list': {
        const items = (b.items || []).map((it, i) => {
          const marker = b.style === 'numbered' ? (i + 1) + '.' : '-';
          return marker + ' ' + richToMd(it);
        });
        return items.join('\n');
      }
      case 'callout': {
        const type = (b.type || 'note').toUpperCase();
        const titleSuffix = b.title ? ' ' + b.title : '';
        const body = b.content !== undefined ? '\n' + richToBlockquoteBody(b.content) : '';
        return '> [!' + type + ']' + titleSuffix + body;
      }
      case 'tldr': {
        let body = '';
        if (b.summary) body += '\n> ' + richToMd(b.summary);
        if (Array.isArray(b.bullets) && b.bullets.length) {
          body += '\n>';
          for (const bl of b.bullets) body += '\n> - ' + richToMd(bl);
        }
        const tt = b.title ? ' ' + b.title : '';
        return '> [!TLDR]' + tt + body;
      }
      case 'info-tip': {
        // Collapsible disclosure: <details class="info-tip"><summary>.
        // The summary is the visible cue; the body stays hidden until
        // the reader expands it (real "think first, then reveal" for
        // self-check boxes). Content blocks are carried through verbatim
        // so nested lists / tables render correctly inside the details.
        return {
          k: 'info-tip',
          summary: b.summary || '',
          // A v1 body may be one string rather than a block list.
          content: typeof b.content === 'string' ? [{ kind: 'paragraph', content: b.content }]
            : Array.isArray(b.content) ? b.content : [],
          open: !!b.open
        };
      }
      case 'insight':
        return { k: 'insight', b: richToMd(b.content) };
      case 'code':
        return '```' + (b.language || '') + '\n' + (b.source || '') + '\n```';
      case 'diagram': {
        const o = { k: 'diagram', src: b.source || '' };
        if (b.caption) o.caption = b.caption;
        return o;
      }
      case 'image': {
        const o = { k: 'image', src: b.src || '' };
        if (b.alt) o.alt = b.alt;
        if (b.caption) o.caption = b.caption;
        if (b.width != null) o.width = b.width;
        return o;
      }
      case 'svg': {
        const o = { k: 'svg', src: b.source || '' };
        if (b.caption) o.caption = b.caption;
        if (b.label) o.label = b.label;
        return o;
      }
      case 'live-snippet': {
        const o = { k: 'live-snippet', src: b.source || '' };
        if (b.language) o.lang = b.language;
        if (b.label) o.label = b.label;
        return o;
      }
      case 'annotated-code': {
        const o = { k: 'annotated-code', src: b.source || '' };
        if (b.language) o.lang = b.language;
        if (b.annotations) o.annotations = b.annotations;
        return o;
      }
      case 'table': {
        const o = { k: 'table' };
        if (b.view) o.view = b.view;
        if (b.headers) o.headers = b.headers.map(convertV1TableHeader);
        if (b.rows) o.rows = b.rows.map(convertV1TableRow);
        if (b.groups) o.groups = b.groups.map(g => ({
          t: g.title ? richToMd(g.title) : '',
          rows: (g.rows || []).map(convertV1TableRow)
        }));
        return o;
      }
      case 'kpi-grid':
        return { k: 'kpi-grid', tiles: (b.tiles || []) };
      case 'step-flow':
        return {
          k: 'step-flow',
          steps: (b.steps || []).map(s => {
            const o = { t: s.title || '' };
            if (s.content !== undefined) o.b = richToMd(s.content);
            if (s.meta) o.meta = s.meta;
            if (s.href) o.href = s.href;
            return o;
          })
        };
      case 'compare-grid':
        return {
          k: 'compare-grid',
          cards: (b.cards || []).map(c => {
            const o = { t: c.title || '' };
            const parts = [];
            if (c.content !== undefined) parts.push(richToMd(c.content));
            if (Array.isArray(c.items) && c.items.length) {
              parts.push(c.items.map(it => '- ' + richToMd(it)).join('\n'));
            }
            if (Array.isArray(c.blocks) && c.blocks.length) {
              for (const sub of c.blocks) {
                const conv = convertV1Block(sub);
                if (typeof conv === 'string') parts.push(conv);
              }
            }
            o.b = parts.join('\n\n');
            if (c.verdict) o.verdict = c.verdict;
            if (c.accent) o.accent = c.accent;
            if (c.href) o.href = c.href;
            return o;
          })
        };
      case 'chart': {
        const o = Object.assign({}, b);
        delete o.kind; o.k = 'chart';
        return o;
      }
      case 'chart-grid': {
        const o = Object.assign({}, b);
        delete o.kind; o.k = 'chart-grid';
        return o;
      }
      case 'example': {
        const o = { k: 'example' };
        if (b.title) o.t = b.title;
        if (b.code) o.code = { k: 'code', src: b.code.source || '', lang: b.code.language };
        if (b.output) {
          const conv = convertV1Block(b.output);
          o.output = conv;
        }
        return o;
      }
      default:
        return null;
    }
  }

  function convertV1TableHeader(h) {
    if (h && typeof h === 'object' && !Array.isArray(h) && h.label !== undefined) {
      const o = Object.assign({}, h);
      o.label = richToMd(h.label);
      return o;
    }
    return richToMd(h);
  }

  function convertV1TableRow(r) {
    if (Array.isArray(r)) return r.map(convertV1TableCell);
    if (r && typeof r === 'object' && r.cells) {
      const o = Object.assign({}, r);
      o.cells = r.cells.map(convertV1TableCell);
      return o;
    }
    return r;
  }

  function convertV1TableCell(c) {
    if (Array.isArray(c) && c.length && c.every((n) => typeof n === 'number')) return c;   // a line cell
    if (c && typeof c === 'object' && !Array.isArray(c) && Array.isArray(c.values)) {
      const o = Object.assign({}, c);
      if (c.value !== undefined) o.value = richToMd(c.value);
      return o;
    }
    return richToMd(c);
  }

  function convertV1ToV2(page) {
    const out = { k: 'page' };
    if (page.title) out.t = page.title;
    const meta = Object.assign({}, page.meta || {});
    if (page.accent && !meta.accent) meta.accent = page.accent;
    if (Object.keys(meta).length) out.m = meta;
    const b = [];
    let buf = '';
    const flush = () => {
      const s = buf.replace(/\n+$/, '').replace(/^\n+/, '');
      if (s) b.push(s);
      buf = '';
    };
    const appendMd = (md) => {
      if (!md) return;
      if (buf) buf += '\n\n';
      buf += md;
    };
    for (const top of (page.blocks || [])) {
      if (top && top.kind === 'section') {
        flush();
        let head = '## ' + (top.title || '');
        if (top.id) head += ' {#' + top.id + '}';
        appendMd(head);
        if (top.lead) appendMd(richToMd(top.lead));
        for (const sub of (top.blocks || [])) {
          const conv = convertV1Block(sub);
          if (typeof conv === 'string') appendMd(conv);
          else if (conv) { flush(); b.push(conv); }
        }
      } else {
        const conv = convertV1Block(top);
        if (typeof conv === 'string') appendMd(conv);
        else if (conv) { flush(); b.push(conv); }
      }
    }
    flush();
    out.b = b;
    return out;
  }

  /* ================================================================ *
   * Inline markdown parser
   * Handles *em*, **strong**, `code`, [text](href). The href prefixes
   * `#g/` and `#x/` rewrite into <glossary-term> and <ext-ref> elements
   * so glossary / ext-ref tooltips keep working from markdown.
   * ================================================================ */

  // Named character references worth decoding. GFM decodes the full HTML5
  // set; a fixed map covers what documentation actually uses and cannot be
  // tricked into parsing markup the way an innerHTML round-trip can.
  const ENTITIES = {
    amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ',
    ndash: '–', mdash: '—', hellip: '…', laquo: '«',
    raquo: '»', ldquo: '“', rdquo: '”', lsquo: '‘',
    rsquo: '’', bull: '•', middot: '·', deg: '°',
    plusmn: '±', times: '×', divide: '÷', minus: '−',
    copy: '©', reg: '®', trade: '™', para: '¶',
    sect: '§', dagger: '†', permil: '‰', euro: '€',
    pound: '£', yen: '¥', cent: '¢', larr: '←',
    rarr: '→', uarr: '↑', darr: '↓', harr: '↔',
    lArr: '⇐', rArr: '⇒', hArr: '⇔', ne: '≠',
    le: '≤', ge: '≥', asymp: '≈', infin: '∞',
    sum: '∑', prod: '∏', radic: '√', check: '✓',
    cross: '✗', star: '★', hearts: '♥', ensp: ' ',
    emsp: ' ', thinsp: ' ', shy: '­', alpha: 'α',
    beta: 'β', gamma: 'γ', delta: 'δ', lambda: 'λ',
    mu: 'μ', pi: 'π', sigma: 'σ', tau: 'τ',
    phi: 'φ', omega: 'ω', Delta: 'Δ', Omega: 'Ω',
    Sigma: 'Σ'
  };
  const ENTITY_RE = /&(#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[a-zA-Z][a-zA-Z0-9]{1,31});/g;

  function decodeEntities(s) {
    if (s.indexOf('&') < 0) return s;
    return s.replace(ENTITY_RE, function (whole, body) {
      if (body.charAt(0) === '#') {
        const cp = body.charAt(1) === 'x' || body.charAt(1) === 'X'
          ? parseInt(body.slice(2), 16)
          : parseInt(body.slice(1), 10);
        if (!isFinite(cp) || cp <= 0 || cp > 0x10ffff) return whole;
        try { return String.fromCodePoint(cp); } catch (e) { return whole; }
      }
      return Object.prototype.hasOwnProperty.call(ENTITIES, body) ? ENTITIES[body] : whole;
    });
  }

  // A destination is safe when it cannot execute script on activation.
  // Returns the original href, or null when the URL must not be used —
  // callers then fall back to plain text (links) or to the alt text
  // (images). data: is allowed for images only, and only image/*.
  function safeUrl(href, forImage) {
    const probe = String(href).replace(/[\u0000-\u0020]/g, '').toLowerCase();
    if (/^(javascript|vbscript|file):/.test(probe)) return null;
    if (probe.indexOf('data:') === 0 && !(forImage && probe.indexOf('data:image/') === 0)) return null;
    return href;
  }

  // Where a link the author wrote actually goes, or null when it must not
  // be a link. A relative `foo.md(#frag)` names a page's SOURCE, and both
  // built trees hold the rendered page, so it becomes `.html`; absolute
  // URLs, fragment-only and root-absolute hrefs pass through. Every link
  // the renderer draws comes through here — a prose link, a step-flow or
  // compare-grid card, a table row — because a payload href set raw was a
  // dead link in both trees while the same target in prose worked.
  //
  // Not in a file shown over the page (renderMarkdownInto `viewed`): its
  // `.md` link is relative to THAT file, and only the click can tell a page
  // of this tree from a file, by the file's place (chrome.js). Made `.html`
  // here, it went to a page beside the page being read, or to nothing.
  let __viewedDocument = false;
  function linkHref(href) {
    const md = !__viewedDocument && String(href).match(/^(?!\w+:|\/\/|#|\/)(.+?)\.md(#[^\s]*)?$/i);
    return safeUrl(md ? md[1] + '.html' + (md[2] || '') : href, false);
  }

  function textNode(s) {
    return document.createTextNode(decodeEntities(s));
  }

  /* Sums of decimal values carry binary float error: 26.9 + 10.4 + 9.2 +
     9.0 + 6.6 + 0.2 prints as 62.300000000000004, and a page that shows
     that has told the reader its arithmetic cannot be trusted — in a
     tooltip, right next to the number the reader came for. Rounding at
     the sixth decimal removes the error without inventing precision: any
     value an author actually wrote survives it unchanged. */
  function numText(n) {
    const v = typeof n === 'number' ? n : parseFloat(n);
    if (!isFinite(v)) return String(n);
    return String(parseFloat(v.toFixed(6)));
  }

  /* ================================================================ *
   * Link-reference definitions and footnotes
   * Both are page-scoped, not string-scoped: md_to_v2_page splits a
   * page into several b[] strings at every typed fence, so a definition
   * can easily land in a different string than its reference. render()
   * collects them across the whole page before emitting anything.
   * ================================================================ */

  const LINK_DEF_RE = /^ {0,3}\[([^\]^][^\]]*)\]:\s*(\S+)(?:\s+"([^"]*)")?\s*$/;
  const FOOTNOTE_DEF_RE = /^ {0,3}\[\^([^\]]+)\]:\s*(.*)$/;

  let __linkDefs = new Map();
  let __footnoteDefs = new Map();
  let __footnoteUses = [];
  // The page's cited sources: id → entry from its ```oku-references
  // fences, and the ids in order of first citation. Page-scoped like a
  // footnote, for the same reason: a citation may come before the list.
  let __refDefs = new Map();
  let __refUses = [];
  let __refDrawn = new Set();

  function resetDefinitions() {
    __linkDefs = new Map();
    __footnoteDefs = new Map();
    __footnoteUses = [];
    __refDefs = new Map();
    __refUses = [];
    __refDrawn = new Set();
  }

  // Pull definition lines out of one markdown string and return what is
  // left. A footnote body continues onto following indented lines.
  // `keptAt`, when given, receives the original index of every line kept,
  // so a line number counted in the result can be turned back into one in
  // the source — the definitions removed here would otherwise shift every
  // line after them.
  function extractDefinitions(src, keptAt) {
    const lines = String(src || '').split('\n');
    const kept = [];
    const keep = (k) => { kept.push(lines[k]); if (keptAt) keptAt.push(k); };
    let inFence = null;
    for (let i = 0; i < lines.length; i++) {
      const fence = lines[i].match(/^(`{3,}|~{3,})/);
      if (fence) {
        if (inFence && lines[i].charAt(0) === inFence.charAt(0) && fence[1].length >= inFence.length) inFence = null;
        else if (!inFence) inFence = fence[1];
        keep(i);
        continue;
      }
      if (inFence) { keep(i); continue; }
      const fn = lines[i].match(FOOTNOTE_DEF_RE);
      if (fn) {
        const body = [fn[2]];
        while (i + 1 < lines.length && /^\s{2,}\S/.test(lines[i + 1])) {
          body.push(lines[i + 1].trim());
          i++;
        }
        __footnoteDefs.set(fn[1], body.join('\n').trim());
        continue;
      }
      const ld = lines[i].match(LINK_DEF_RE);
      if (ld) {
        __linkDefs.set(ld[1].toLowerCase(), { href: ld[2], title: ld[3] || '' });
        continue;
      }
      keep(i);
    }
    return kept.join('\n');
  }

  // Reference number for a footnote id, assigned in order of first use.
  function footnoteNumber(id) {
    const at = __footnoteUses.indexOf(id);
    if (at >= 0) return at + 1;
    __footnoteUses.push(id);
    return __footnoteUses.length;
  }

  function renderFootnoteRef(id) {
    if (!__footnoteDefs.has(id)) return null;
    const n = footnoteNumber(id);
    const sup = document.createElement('sup');
    sup.className = 'okt-fn-ref';
    sup.id = uniqueAnchorId('fnref-' + n);
    const a = document.createElement('a');
    a.setAttribute('href', '#fn-' + n);
    a.textContent = String(n);
    sup.appendChild(a);
    return sup;
  }

  /* Collected references. A source is an entry in an ```oku-references
     fence — the same fields an ext-ref entry carries (name, link, author,
     published, summary, type) plus the `id` a citation names. `[@id]` in
     a sentence cites it, `[@a; @b]` cites two; each draws as "[N]",
     numbered in order of first citation, and links to its line in the
     list the fence draws. A citation naming nothing the page defines
     stays literal text, as an undefined footnote does; `oku check`
     reports it (`citation-dangling`). The key alphabet is ASCII and is
     `_CITE_KEY` in cli.py too: the check and the page must agree about
     what is a citation. */
  const CITE_KEY = '[A-Za-z0-9_][A-Za-z0-9_:.#&+/-]*';
  const CITE_RE = new RegExp('^@' + CITE_KEY + '(?:\\s*;\\s*@' + CITE_KEY + ')*$');

  // Entries from one typed `references` block, first definition winning.
  function collectReferenceBlock(block) {
    if (!block || block.k !== 'references' || !Array.isArray(block.items)) return;
    block.items.forEach(function (it) {
      if (it && typeof it.id === 'string' && !__refDefs.has(it.id)) __refDefs.set(it.id, it);
    });
  }
  // And from a markdown string, where a JSON page or a viewed file keeps
  // the fence unlifted until the walk reaches it.
  // Top-level fences only, by the parser's own rule: a fence of N marks
  // closes at N or more of the same mark, so a sample of this fence
  // inside a ````markdown block is a sample and defines nothing.
  function collectReferenceFences(src) {
    const lines = String(src || '').split('\n');
    for (let i = 0; i < lines.length; i++) {
      const open = lines[i].match(/^(`{3,}|~{3,})\s*([\w-]*)/);
      if (!open) continue;
      const closeRe = new RegExp('^' + (open[1].charAt(0) === '~' ? '~' : '`') + '{' + open[1].length + ',}\\s*$');
      const body = [];
      let j = i + 1;
      while (j < lines.length && !closeRe.test(lines[j])) body.push(lines[j++]);
      if (open[2] === 'oku-references') {
        try { const payload = JSON.parse(body.join('\n')); payload.k = 'references'; collectReferenceBlock(payload); } catch (e) { /* the check reports it */ }
      }
      i = j;
    }
  }

  function referenceNumber(id) {
    const at = __refUses.indexOf(id);
    if (at >= 0) return at + 1;
    __refUses.push(id);
    return __refUses.length;
  }

  // `[@a; @b]` → "[1, 2]", each number a link to its line in the list.
  function renderCitation(body) {
    const ids = body.split(';').map((x) => x.trim().slice(1));
    const span = document.createElement('span');
    span.className = 'okt-cite-ref';
    span.appendChild(document.createTextNode('['));
    ids.forEach(function (id, i) {
      if (i) span.appendChild(document.createTextNode(', '));
      const n = referenceNumber(id);
      const a = document.createElement('a');
      a.className = 'okt-cite-num';
      a.setAttribute('href', '#ref-' + n);
      a.id = uniqueAnchorId('cite-' + n);
      a.setAttribute('data-oku-ref', id);
      a.textContent = String(n);
      span.appendChild(a);
    });
    span.appendChild(document.createTextNode(']'));
    return span;
  }

  // One source's line: author, date, the title (a link when it has one),
  // the summary. Every field is the author's text, set as text.
  function renderReferenceItem(it) {
    const li = document.createElement('li');
    li.setAttribute('data-oku-ref', it.id);
    // Kept on the node for the hover card a citation shows (chrome.js),
    // which builds the ext-ref citation card from the same fields.
    li._okuEntry = it;
    const parts = [];
    if (it.author) parts.push(['okt-ref-author', String(it.author)]);
    if (it.published) parts.push(['okt-ref-date', String(it.published)]);
    parts.forEach(function (pt) {
      const sp = document.createElement('span');
      sp.className = pt[0];
      sp.textContent = pt[1];
      li.appendChild(sp);
      li.appendChild(document.createTextNode('. '));
    });
    const url = it.link ? safeUrl(String(it.link)) : null;
    const title = document.createElement(url ? 'a' : 'span');
    title.className = 'okt-ref-title';
    title.textContent = String(it.name || it.id);
    if (url) {
      title.setAttribute('href', url);
      if (/^https?:/i.test(url)) { title.setAttribute('target', '_blank'); title.setAttribute('rel', 'noopener'); }
    }
    li.appendChild(title);
    if (it.summary) {
      li.appendChild(document.createTextNode('. '));
      const sm = document.createElement('span');
      sm.className = 'okt-ref-summary';
      sm.textContent = String(it.summary);
      li.appendChild(sm);
    }
    return li;
  }

  /* The list is drawn where the fence stands, in the fence's order, and
     put in citation order once the page is built — a citation may come
     after the list. A cited source takes its number (`value`, so the
     list and the "[N]" agree whatever else the fence holds), its anchor
     and a way back to where it was first cited; a source nobody cites
     stays listed after them, numbered on from there, and `oku check`
     reports it (`reference-unused`). */
  function finishReferences(root) {
    // One count over every list: two lists each holding a source nobody
    // cites both numbered it on from the last cited one.
    let next = __refUses.length;
    root.querySelectorAll('ol.okt-references').forEach(function (ol) {
      const items = Array.prototype.slice.call(ol.children);
      const num = (li) => { const at = __refUses.indexOf(li.getAttribute('data-oku-ref')); return at < 0 ? Infinity : at + 1; };
      // Every line's "[N]" is an element, not a marker: WebKit draws no
      // `content` on ::marker, so the list read "1." beside citations
      // reading "[1]". `value` keeps the list's own count right for a
      // reader that announces it.
      items.slice().sort((a, b) => num(a) - num(b) || items.indexOf(a) - items.indexOf(b)).forEach(function (li) {
        ol.appendChild(li);
        const cited = num(li) !== Infinity;
        const n = cited ? num(li) : ++next;
        li.value = n;
        const mark = document.createElement('span');
        mark.className = 'okt-ref-num';
        mark.textContent = '[' + n + ']';
        li.insertBefore(mark, li.firstChild);
        if (!cited) return;
        li.id = 'ref-' + n;
        const back = document.createElement('a');
        back.className = 'okt-fn-back';
        back.setAttribute('href', '#cite-' + n);
        back.setAttribute('aria-label', 'Back to reference');
        back.textContent = '↩';
        li.appendChild(document.createTextNode(' '));
        li.appendChild(back);
      });
    });
  }

  // The "Footnotes" block, emitted once at the end of a page that used
  // at least one. Only referenced notes appear, in reference order.
  function renderFootnoteSection() {
    if (!__footnoteUses.length) return null;
    const section = document.createElement('section');
    section.id = uniqueAnchorId('footnotes');
    section.className = 'okt-footnotes';
    const h2 = document.createElement('h2');
    h2.setAttribute('data-oku-t', 'Footnotes');
    h2.textContent = (typeof okuT === 'function') ? okuT('Footnotes') : 'Footnotes';
    section.appendChild(h2);
    const ol = document.createElement('ol');
    __footnoteUses.forEach(function (id, idx) {
      const li = document.createElement('li');
      li.id = 'fn-' + (idx + 1);
      const blocks = parseMarkdown(__footnoteDefs.get(id) || '', { noIslands: true });
      if (blocks.length === 1 && blocks[0].k === 'paragraph') parseInline(blocks[0].text, li);
      else emitMarkdown(li, blocks, null);
      const back = document.createElement('a');
      back.className = 'okt-fn-back';
      back.setAttribute('href', '#fnref-' + (idx + 1));
      back.setAttribute('aria-label', 'Back to reference');
      back.textContent = '↩';
      li.appendChild(document.createTextNode(' '));
      li.appendChild(back);
      ol.appendChild(li);
    });
    section.appendChild(ol);
    return section;
  }

  /* One list decides what "inline HTML" means, because the island rule
     and the inline renderer are two halves of the same question. A tag
     here never opens an HTML island — a paragraph that happens to start
     with `<kbd>` stays prose — AND parseInline renders it where it
     stands.

     They used to be two lists that overlapped. `a`, `code`, `em` and
     `strong` were declared inline by the island rule and rendered by
     neither, so a paragraph carrying one was prose that typed its own
     tags out: a delivered page showed `<code>ilimler→ilimleri</code>`
     as visible angle brackets, and `oku check --strict` was clean on
     it. `b` and `i` were in neither list, which made the same tag mean
     two things — an island at the start of a paragraph, literal text
     one word later. `test_authority_agreement` now holds this list
     against the pattern built from it and against cli.py's copy. */
  const INLINE_HTML_TAGS = ['a', 'abbr', 'b', 'br', 'cite', 'code', 'del',
    'em', 'i', 'ins', 'kbd', 'mark', 'q', 's', 'samp', 'small', 'span',
    'strong', 'sub', 'sup', 'u', 'var'];

  /* The paired tags, longest first. `br` is void and keeps its own
     alternation branch. Longest-first is not decoration: alternation is
     first-match-wins, and `s|samp` would try `s` against `<samp>` and
     survive only on backtracking. Sorting removes the doubt. */
  const INLINE_HTML_PAIRED = INLINE_HTML_TAGS
    .filter(function (t) { return t !== 'br'; })
    .sort(function (a, b) { return b.length - a.length || (a < b ? -1 : 1); });

  /* A formula inside a sentence: `$$…$$` (group 23, display) or `$…$`
     (group 24, inline). Money is the hazard, so the rule is pandoc's: a
     non-space after the opening `$`, a non-space before the closing one
     and no digit straight after it, and `\$` is a dollar sign (the
     escape group takes `$` for that). `$5 and $10` and `$10-$20` stay
     prose, and so do `$` before punctuation and `${`; a formula never
     holds a backtick, so a later code span keeps its own `$`. Spliced in last, so a code span, a link or an escape that
     starts at the same place still wins. `INLINE_MATH_SOURCE` in
     src/oku/tex.py is the same pattern, and test_math.py holds the two
     together: the check and the page must agree about which `$` opened
     a formula. */
  const INLINE_MATH_SOURCE = /\$\$((?:[^$\\`]|\\[\s\S])+?)\$\$|\$(?![{,.;:!?)\]}])((?:[^\s$\\`]|\\[\s\S])(?:(?:[^$\\`]|\\[\s\S])*?(?:[^\s$\\`]|\\[\s\S]))?)\$(?![0-9])/.source;

  /* Written as a literal with `__TAGS__` standing in for the tag
     alternation — `__TAGS__` is ordinary regex text, so the literal
     still parses and stays readable, and the one place the tag set
     enters the pattern is a substitution rather than a copy. Compiled
     per parseInline call (as the literal was), because parseInline
     recurses and `lastIndex` is per-object state. */
  const INLINE_RE_SOURCE = /\\([\\`*_{}[\]()#+\-.!|~<>&"'$])|(`+)([\s\S]+?)\2(?!`)|!\[((?:[^\[\]]|\[[^\[\]]*\])*?)\]\((#[gx]\/[^)\n]+?|[^)\s]+?)(?:\s+"[^"]*")?\)|\*\*([\s\S]+?)\*\*|__([\s\S]+?)__|~~([\s\S]+?)~~|\*([^*\s][^*]*?)\*|_([^_\s][^_]*?)_|\[((?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])*?)\]\((#[gx]\/[^)\n]+?|[^)\s]+?)(?:\s+"([^"]*)")?\)|<((?:https?|mailto):[^>\s]+|[A-Za-z0-9.!#$%&'*+\/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*)>|<(__TAGS__)(\s+[^<>]*)?>([\s\S]*?)<\/\15\s*>|<br\s*\/?>|\[\^([^\]]+?)\]|\[([^\]]+?)\]\[([^\]]*?)\]|\[([^\]^][^\]]*?)\]|((?:https?:\/\/|www\.)[^\s<]+|(?:mailto:)?[A-Za-z0-9._+-]+@[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+)|__MATH__/
    .source.replace('__TAGS__', INLINE_HTML_PAIRED.join('|'))
    // A function, not the string: the pattern is full of `$$`, which a
    // replacement string reads as one literal `$`.
    .replace('__MATH__', function () { return INLINE_MATH_SOURCE; });

  /* An allow-listed inline tag is REBUILT, never passed through: the
     element is created by name, its body parsed as markdown (which is
     what CommonMark does between raw tags, so `<b>*a*</b>` composes),
     and of the attributes only `title` survives — plus `href` on an
     `<a>`, which goes through renderLink and therefore through the same
     sanitiser and the same `#g/` / `#x/` / `#f/` handling every
     markdown link gets. Everything else is dropped, so a `style` or an
     `onclick` an author pasted in from somewhere cannot reach the page.
     An `<a>` with no destination is not a link and keeps its words. */
  function inlineHtmlElement(tag, attrs, body) {
    const name = tag.toLowerCase();
    const title = attrValue(attrs, 'title');
    if (name === 'a') {
      const href = attrValue(attrs, 'href');
      if (href !== null) return renderLink(body, href, title === null ? undefined : title);
    }
    const e = document.createElement(name);
    if (title !== null) e.title = title;
    parseInline(body, e);
    return e;
  }

  function attrValue(attrs, name) {
    const m = new RegExp('\\b' + name + '\\s*=\\s*("([^"]*)"|\'([^\']*)\')', 'i').exec(attrs || '');
    if (!m) return null;
    return decodeEntities(m[2] !== undefined ? m[2] : m[3]);
  }

  function parseInline(text, host) {
    // One regex pass so positions are tracked; alternation order IS the
    // precedence. Escape first (it must win over every construct it
    // protects), then code (literal body — the rule that protects it),
    // then image / emphasis / strike / link / autolink, and finally the
    // inline HTML tags, spliced in from INLINE_HTML_TAGS so the set that
    // renders and the set that never opens an island cannot drift. A tag
    // outside that list stays literal text.
    //
    // Emphasis and link bodies are parsed RECURSIVELY, so `**[a](b)**`,
    // `[**a**](b)`, `**`code`**` and `**bold with *em* inside**` all
    // compose. Strong therefore admits `*`/`_` in its body; em still
    // refuses them, which is what stops `*a **b** c*` from crossing.
    //
    // Link destinations forbid whitespace, as GFM does — EXCEPT the kit's
    // own `#g/` / `#x/` prefixes, whose ids are human-readable registry
    // keys with spaces in them ("Iceberg paper", "Time travel"). That
    // branch is tried first; everything else keeps the strict form.
    //
    // A link's words may hold brackets as long as they balance, two
    // levels deep — `[AJSLP 2025 **[özet]**](url)` is one link, as it is
    // in CommonMark. A label that refused `]` left that whole construct
    // on the page as typed — on two delivered research pages, 172 of 220
    // links.
    //
    // Groups: 1 escape · 2,3 code (fence run + body) · 4,5 image ·
    // 6,7 strong · 8 strike · 9,10 em · 11,12,13 link · 14 autolink ·
    // 15,16,17 inline HTML · 18 footnote ref · 19,20 reference link ·
    // 21 shortcut reference · 22 bare URL or email address (GFM's
    // extended autolinks) · 23 display formula · 24 inline formula. Group 14 takes CommonMark's `<a@b.c>` too.
    // A code span opens with N backticks and
    // closes on the next run of exactly N — the CommonMark rule that
    // lets ``a `b` c`` hold a backtick.
    // The three reference forms sit last: they are the loosest patterns
    // and only fire when the page actually defines that label.
    const re = new RegExp(INLINE_RE_SOURCE, 'g');
    let pos = 0;
    let m;
    while ((m = re.exec(text)) !== null) {
      // `_` never opens or closes emphasis inside a word — snake_case_name
      // and a__b are identifiers, not markup (CommonMark's intraword rule).
      // Rejecting has to leave the run unconsumed: keep `pos` where it is
      // and restart one character in, so the text still lands verbatim.
      if ((m[7] !== undefined || m[10] !== undefined) && !underscoreRunIsFree(text, m.index, m[0].length)) {
        re.lastIndex = m.index + 1;
        continue;
      }
      // A reference form declines the match when the page never defined
      // that label — GFM leaves it as literal text. Declining has to
      // happen here, before any text is emitted, for the same reason.
      if (m[18] !== undefined && !__footnoteDefs.has(m[18])) {
        re.lastIndex = m.index + 1;
        continue;
      }
      // `[@id]` is a citation where the page defines every id it names,
      // and a shortcut reference never: its label cannot start with `@`
      // and also be a source. A citation to nothing declines below and
      // stays literal text.
      const cite = m[21] !== undefined && CITE_RE.test(m[21])
        && m[21].split(';').every((x) => __refDefs.has(x.trim().slice(1)));
      if (cite) {
        if (m.index > pos) host.appendChild(textNode(text.slice(pos, m.index)));
        host.appendChild(renderCitation(m[21]));
        pos = m.index + m[0].length;
        continue;
      }
      if ((m[19] !== undefined || m[21] !== undefined)
          && !__linkDefs.has((m[19] !== undefined ? (m[20] || m[19]) : m[21]).toLowerCase())) {
        re.lastIndex = m.index + 1;
        continue;
      }
      // A bare URL is a link only where GFM says one starts — at the
      // start, after whitespace or after `*` `_` `~` `(` — and never inside
      // the words of another link. Declining skips the whole run, so the
      // address stays one piece of text rather than being re-scanned.
      let bare = null;
      const isUrl = m[22] !== undefined && /^(?:https?:\/\/|www\.)/i.test(m[22]);
      if (m[22] !== undefined) {
        bare = __inLinkLabel ? null
             : isUrl ? bareUrl(text, m.index, m[22]) : bareEmail(text, m.index, m[22]);
        if (bare === null) {
          re.lastIndex = m.index + m[0].length;
          continue;
        }
      }
      if (m.index > pos) host.appendChild(textNode(text.slice(pos, m.index)));
      if (bare !== null) {
        const href = !isUrl ? (/^mailto:/i.test(bare) ? bare : 'mailto:' + bare)
                   : /^www\./i.test(bare) ? 'http://' + bare : bare;
        host.appendChild(renderLink(bare, href));
        pos = m.index + bare.length;
        re.lastIndex = pos;
        continue;
      }
      if (m[1] !== undefined) {
        host.appendChild(document.createTextNode(m[1]));
      } else if (m[3] !== undefined) {
        const e = document.createElement('code');
        // CommonMark strips one space at each end when both are there —
        // that is what lets `` `x` `` carry a leading backtick.
        e.textContent = /^ [\s\S]* $/.test(m[3]) && /[^ ]/.test(m[3]) ? m[3].slice(1, -1) : m[3];
        host.appendChild(e);
      } else if (m[4] !== undefined) {
        host.appendChild(renderImage(m[4], m[5], (/\s"([^"]*)"\)$/.exec(m[0]) || [])[1]));
      } else if (m[6] !== undefined || m[7] !== undefined) {
        const e = document.createElement('strong'); parseInline(m[6] !== undefined ? m[6] : m[7], e); host.appendChild(e);
      } else if (m[8] !== undefined) {
        const e = document.createElement('del'); parseInline(m[8], e); host.appendChild(e);
      } else if (m[9] !== undefined || m[10] !== undefined) {
        const e = document.createElement('em'); parseInline(m[9] !== undefined ? m[9] : m[10], e); host.appendChild(e);
      } else if (m[11] !== undefined && m[12] !== undefined) {
        host.appendChild(renderLink(m[11], m[12], m[13]));
      } else if (m[14] !== undefined) {
        host.appendChild(renderLink(m[14], /^(?:https?|mailto):/i.test(m[14]) ? m[14] : 'mailto:' + m[14]));
      } else if (m[15] !== undefined) {
        host.appendChild(inlineHtmlElement(m[15], m[16], m[17]));
      } else if (m[18] !== undefined) {
        host.appendChild(renderFootnoteRef(m[18]));
      } else if (m[23] !== undefined || m[24] !== undefined) {
        host.appendChild(mathElement(m[23] !== undefined ? m[23] : m[24], m[23] !== undefined));
      } else if (m[19] !== undefined || m[21] !== undefined) {
        // [text][label] · [label][] · [label] — all resolve against the
        // page's link-reference definitions.
        const def = __linkDefs.get((m[19] !== undefined ? (m[20] || m[19]) : m[21]).toLowerCase());
        host.appendChild(renderLink(m[19] !== undefined ? m[19] : m[21], def.href, def.title));
      } else {
        host.appendChild(document.createElement('br'));
      }
      pos = m.index + m[0].length;
    }
    if (pos < text.length) host.appendChild(textNode(text.slice(pos)));
  }

  /* GFM's extended autolink, cut to what the spec counts as the link.
     The run before the cut is `[^\s<]+`, which takes the sentence's own
     punctuation with it: a trailing `.` `,` `:` `!` `?` `*` `_` `~` `'`
     `"` belongs to the prose, a closing `)` belongs to the URL only when
     the URL opened one (`(see https://a.b/c)` vs a Wikipedia path), and
     an entity-shaped tail (`&amp;`) is left alone. The host needs a dot,
     and its last two labels no underscore — `http://localhost` stays
     text, as it does on GitHub. null means "not a link here". */
  function bareUrl(text, index, run) {
    const before = index > 0 ? text.charAt(index - 1) : '';
    if (before && !/[\s*_~(]/.test(before)) return null;
    let url = run;
    for (;;) {
      const prev = url;
      url = url.replace(/[?!.,:*_~'"]+$/, '');
      url = url.replace(/&[A-Za-z0-9]+;$/, '');
      while (url.endsWith(')')) {
        const open = (url.match(/\(/g) || []).length;
        const close = (url.match(/\)/g) || []).length;
        if (close <= open) break;
        url = url.slice(0, -1);
      }
      if (url === prev) break;
    }
    const host = url.replace(/^(?:https?:\/\/)?/i, '').split(/[\/?#:]/)[0];
    const labels = host.split('.');
    if (labels.length < 2 || labels.some(function (l) { return !/^[\w-]+$/.test(l); })) return null;
    if (labels.slice(-2).some(function (l) { return l.indexOf('_') !== -1; })) return null;
    if (/^www\./i.test(url) ? host.length <= 4 : !/^https?:\/\/./i.test(url)) return null;
    return url;
  }

  /* GFM's extended email autolink: a local part of letters, digits and
     `.` `-` `_` `+`, an `@`, then dot-separated labels of letters,
     digits, `-` and `_`, at least one dot — so `kisi@localhost` stays
     text. The pattern already leaves a sentence's full stop out. A
     domain ending in `-` or `_` is not an address and nothing is linked,
     as the spec says; and a local part glued to a letter the pattern
     cannot take (`çağrı.ad@x.org` would link `.ad@x.org`) is half a
     word, so that is declined too rather than linking the half. */
  function bareEmail(text, index, run) {
    if (/[-_]$/.test(run)) return null;
    const before = index > 0 ? text.charAt(index - 1) : '';
    if (before && /[\p{L}\p{N}]/u.test(before)) return null;
    return run;
  }

  // True when neither end of an underscore run touches a word character.
  // `snake_case`, `a__b` and `__init__`'s inner underscores all fail this;
  // a run that stands between spaces or punctuation passes.
  function underscoreRunIsFree(text, index, length) {
    const before = index > 0 ? text.charAt(index - 1) : '';
    const after = index + length < text.length ? text.charAt(index + length) : '';
    return !/[\w]/.test(before) && !/[\w]/.test(after);
  }

  /* An `oku-*` fence that did not lift is a documentation SAMPLE of a
     kit primitive, and its body is the JSON that primitive takes. Left
     as `language-oku-chart`, Prism's autoloader goes looking for a
     grammar that will never exist — a 404 in the reader's console on
     every page that documents the kit, and no highlighting either.
     JSON is both what the body is and a grammar that exists. */
  function codeLanguage(lang) {
    return /^oku-/.test(lang) ? 'json' : lang;
  }

  /* What a code fence's info string says after the language:
     ```python title="src/app.py" {3-5}
     and, on a diff, lang=python. Mirrors `fence_info` in cli.py. */
  function fenceInfo(info) {
    const out = { title: '', lang: '', marks: '' };
    const rest = String(info || '').replace(/(^|\s)(title|lang)=(?:"([^"]*)"|'([^']*)'|([^\s{}"']+))/g, (all, gap, key, a, b, c) => {
      out[key] = (a || b || c || '').trim();
      return gap;
    });
    const marks = /\{([\d\s,-]+)\}/.exec(rest);
    if (marks) out.marks = marks[1].replace(/\s+/g, '');
    return out;
  }

  /* A code block. The file's name, the marked lines and "this is a diff"
     ride on the <pre>: chrome.js draws them once the lines exist, and the
     text stays the author's own, so a copy re-rendered from the source
     holds the patch as written. */
  function codePre(spec) {
    const pre = document.createElement('pre');
    const code = document.createElement('code');
    if (spec.lang) code.className = 'language-' + codeLanguage(spec.lang);
    code.textContent = spec.src || '';
    pre.appendChild(code);
    if (spec.title) pre.setAttribute('data-oku-file', spec.title);
    if (spec.marks) pre.setAttribute('data-oku-marks', spec.marks);
    if (spec.diff) pre.setAttribute('data-oku-diff', '');
    return pre;
  }

  /* A formula, inline or display. The TeX stays the element's text until
     KaTeX arrives (chrome.js loads it only on a page that has one), so a
     page with no script, or offline with no vendored copy, still shows
     the formula as written rather than nothing. */
  function mathElement(tex, display) {
    const e = document.createElement('oku-math');
    if (display) e.setAttribute('display', '');
    e.textContent = tex;
    return e;
  }

  function renderImage(alt, src, title) {
    const url = safeUrl(src, true);
    if (url === null) return textNode(alt);
    const img = document.createElement('img');
    img.setAttribute('src', url);
    img.setAttribute('alt', alt);
    if (title) img.title = title;
    img.className = 'okt-inline-img';
    img.loading = 'lazy';
    return img;
  }

  /* A link's words are parsed as markdown, so `[**a**](b)` keeps its
     markup — and so a bare URL among them would become an <a> inside the
     <a>. The counter is how parseInline knows it is inside a label: an
     element under construction is not attached to its link yet, so
     `closest('a')` cannot answer. */
  let __inLinkLabel = 0;
  function parseLabel(label, host) {
    __inLinkLabel++;
    try { parseInline(label, host); } finally { __inLinkLabel--; }
  }

  function renderLink(label, href, title) {
    // A link with no words of its own. To an anchor on this page it is a
    // cross-reference, and resolveXrefs gives it its words once the page
    // is built; anywhere else it shows its destination, which is better
    // than a link nobody can see.
    if (label === '' && href.charAt(0) === '#' && !/^#[gxf]\//.test(href)) {
      const a = document.createElement('a');
      a.className = 'okt-xref';
      a.setAttribute('href', href);
      let id = href.slice(1);
      try { id = decodeURIComponent(id); } catch (e) { /* keep as written */ }
      a.setAttribute('data-oku-xref', id);
      a.textContent = href;
      return a;
    }
    if (label === '') label = href;
    // Kit-extension prefixes: #g/term-id  → <glossary-term>
    //                        #x/source-id → <ext-ref>
    // Labels go through parseInline so `[**a**](b)` keeps its markup;
    // the term / name attribute carries the id either way.
    if (href.startsWith('#g/')) {
      const e = document.createElement('glossary-term');
      e.setAttribute('term', href.slice(3));
      parseLabel(label, e);
      return e;
    }
    if (href.startsWith('#x/')) {
      const e = document.createElement('ext-ref');
      e.setAttribute('name', href.slice(3));
      parseLabel(label, e);
      return e;
    }
    // `#f/` names a FILE rather than a registry entry, and the path is
    // the id: the build resolved that exact string and keyed the
    // payload by it, so anything normalised here would miss.
    if (href.startsWith('#f/')) {
      const e = document.createElement('oku-filepath');
      e.setAttribute('path', href.slice(3));
      parseLabel(label, e);
      return e;
    }
    // A destination that would execute script on click is not a link.
    // Dropping the href (rather than the text) keeps the label readable.
    const url = linkHref(href);
    if (url === null) {
      const span = document.createElement('span');
      parseLabel(label, span);
      return span;
    }
    const a = document.createElement('a');
    parseLabel(label, a);
    a.setAttribute('href', url);
    if (title) a.setAttribute('title', title);
    if (/^https?:/i.test(url)) {
      a.setAttribute('target', '_blank');
      a.setAttribute('rel', 'noopener');
    }
    return a;
  }

  /* ================================================================ *
   * Block markdown parser
   * Splits the source into block-level nodes. Each node has a kind and
   * payload; the caller walks them and emits DOM. Headings are returned
   * as their own nodes so the outer walker can use h2 to open sections.
   * ================================================================ */

  // Thematic break: three or more of the same marker, spaces allowed
  // between them, nothing else on the line.
  const HR_RE = /^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/;

  /* A heading's id. Mirrors `_md_slug` in src/oku/cli.py exactly, and
     `test_heading_slug.py` holds them against each other — `oku check`
     validates a page's `#fragment` links against ITS answer while this
     is what the reader lands on, so a disagreement is a link the check
     calls fine and the reader finds broken.

     Unicode classes rather than `a-z0-9`: a Turkish `## Özet` used to
     become `zet`, and a Chinese heading became the empty string and fell
     back to a positional `sec-3` that moves when a section is inserted
     above it. Composed first, then marks dropped: NFC makes the same title give
     the same id whichever form it was typed in, and dropping what
     survives turns a lowercased `İ` — `i` plus a combining dot — into
     the plain `i` a Turkish author would type into a link. An empty
     result is the caller's to name; here a positional id, which cannot
     collide. */
  function slugify(text) {
    return String(text).toLowerCase().normalize('NFC')
      .replace(/[^\p{L}\p{N}\s_-]+/gu, '')
      .trim()
      .replace(/\s+/g, '-')
      .replace(/-+/g, '-')
      .replace(/^-+|-+$/g, '');
  }

  // Fence tags that lift to typed blocks — mirrors _FENCE_KINDS in
  // src/oku/cli.py so a fence renders identically whether the page
  // arrived as .md (lifted at build time) or as a fence inside a v2
  // markdown string (lifted here).
  const STORY_FIELDS = ['forecast_from', 'highlight', 'annotate'];
  const FENCE_KINDS = ['chart', 'chart-grid', 'table', 'kpi-grid', 'step-flow',
    'timeline', 'compare-grid', 'insight', 'example', 'live-snippet', 'annotated-code', 'diagram', 'info-tip',
    'copy', 'references'];
    // No 'tldr': `> [!TLDR]` is the one way to write one — see chrome/renderer admonition handling.

  function liftTypedFence(lang, src) {
    if (lang === 'mermaid') return { k: 'diagram', src: src };
    if (lang === 'math') return { k: 'math', tex: src };
    if (!lang.startsWith('oku-')) return null;
    const kind = lang.slice(4);
    if (FENCE_KINDS.indexOf(kind) < 0) return null;
    let payload;
    try { payload = JSON.parse(src); } catch (e) { return null; }
    if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return null;
    payload.k = kind;
    return payload;
  }

  // Which tags are inline is decided once, beside parseInline — the
  // renderer that draws them and the island rule that lets them stay
  // prose have to agree, and a second copy here is how they stopped.

  // The active renderer's typed-block dispatch; set per render() pass so
  // emitMarkdown can hand lifted fence nodes to the same renderers that
  // handle typed b[] objects.
  let __renderTypedBlock = null;

  // Anchor ids handed out during the current render pass. Two headings
  // with the same title slugify identically; a duplicate id makes
  // getElementById (deep links, the TOC, scroll-spy) reach the first one
  // forever, so later collisions get a numeric suffix — the convention
  // GitHub and every other renderer uses.
  let __anchorIds = new Set();

  function resetAnchorIds() { __anchorIds = new Set(); __figureCount = { figure: 0, table: 0, equation: 0 }; }

  /* Figures and tables are numbered per page, in document order, each
     on its own count. A block takes a number when it has a caption or an
     `id`: the caption makes it a figure the text talks about, the id
     makes it one the text points at, and a reference needs a number to
     say. Numbered here, while the page is built, so both delivery modes
     and an editor's preview give the same number from the same walk.

     A display formula is numbered on a third count, and only when it has
     an id (```math {#eq-x}): a formula carries no caption, and a number
     nobody refers to is noise beside every formula on the page. */
  let __figureCount = { figure: 0, table: 0, equation: 0 };
  const FIGURE_KINDS = { diagram: 'figure', image: 'figure', svg: 'figure', chart: 'figure', 'chart-grid': 'figure', table: 'table', math: 'equation' };

  /* "Figure 3" / "Table 2", in the page's language. `Figure` and `Table`
     are words an author writes, so the keys are namespaced (`menu:`) and
     the element carries its template for the localize pass, which runs
     after a served page's string table arrives. */
  function figureWord(kind, n) {
    if (kind === 'equation') return '(' + n + ')';
    return typeof okuFigureWord === 'function'
      ? okuFigureWord(kind, n)
      : (kind === 'table' ? 'Table ' : 'Figure ') + n;
  }
  function figureLabel(kind, n) {
    const s = document.createElement('span');
    s.className = 'okt-fignum';
    s.setAttribute('data-oku-t', kind === 'table' ? 'menu:Table {0}' : 'menu:Figure {0}');
    s.setAttribute('data-oku-t0', String(n));
    s.textContent = figureWord(kind, n);
    return s;
  }
  function prependFigureLabel(cap, kind, n, hasCaption) {
    const first = cap.firstChild;
    cap.insertBefore(figureLabel(kind, n), first);
    if (hasCaption) {
      const sep = document.createElement('span');
      sep.className = 'okt-fignum-sep';
      sep.textContent = '. ';
      cap.insertBefore(sep, first);
    }
  }

  /* Give a rendered figure-like block its number, its caption line and
     its anchor. A diagram draws its own caption (the element rewrites
     itself), so it is handed the number as attributes; an image or svg
     is already a <figure>; a table, chart or chart grid is wrapped in
     one — a table's caption above it, as tables are read, a figure's
     below. */
  function numberFigure(block, el) {
    const kind = FIGURE_KINDS[block.k];
    if (!kind || !el) return el;
    const caption = typeof block.caption === 'string' && block.caption.trim() ? block.caption : '';
    const id = typeof block.id === 'string' && block.id.trim() ? block.id.trim() : '';
    if (!caption && !id) return el;
    if (kind === 'equation' && !id) return el;
    const n = ++__figureCount[kind];
    let host = el;
    if (kind === 'equation') {
      // The number sits at the formula's right, outside it: KaTeX
      // rewrites the <oku-math> it draws into, and "(3)" is not TeX.
      const eq = document.createElement('div');
      eq.className = 'okt-equation';
      eq.appendChild(el);
      const num = document.createElement('span');
      num.className = 'okt-eqnum';
      num.textContent = figureWord(kind, n);
      eq.appendChild(num);
      host = eq;
    } else if (block.k === 'image' || block.k === 'svg') {
      let cap = el.querySelector(':scope > figcaption');
      if (!cap) { cap = document.createElement('figcaption'); el.appendChild(cap); }
      prependFigureLabel(cap, kind, n, !!caption);
    } else if (block.k !== 'diagram') {
      const fig = document.createElement('figure');
      fig.className = 'okt-figure okt-numbered';
      const cap = document.createElement('figcaption');
      cap.className = 'okt-numcap';
      if (caption) parseInline(caption, cap);
      prependFigureLabel(cap, kind, n, !!caption);
      if (kind === 'table') { fig.appendChild(cap); fig.appendChild(el); }
      else { fig.appendChild(el); fig.appendChild(cap); }
      host = fig;
    }
    host.setAttribute('data-oku-num', String(n));
    host.setAttribute('data-oku-numkind', kind);
    if (id) host.id = uniqueAnchorId(id);
    return host;
  }

  /* `[](#id)` — a link with no words of its own — says what it points
     at: "Figure 3" for a numbered figure, the title for a section. Run
     once the whole page is built, because a reference may come before
     the figure it names. A target that is not on the page keeps the
     `#id` as its words, so a dangling reference is visible rather than
     an empty link; `oku check` reports it as `xref-dangling`. */
  function resolveXrefs(root) {
    root.querySelectorAll('a.okt-xref').forEach(function (a) {
      const id = a.getAttribute('data-oku-xref') || '';
      let t = null;
      try { t = root.querySelector('#' + CSS.escape(id)); } catch (e) { t = null; }
      // An h3 gets its id from chrome.js after the build, by the same
      // slug rule, so it is found here by its words.
      if (!t) {
        t = Array.prototype.find.call(root.querySelectorAll('h3:not([id]), h4:not([id])'),
          function (h) { return slugify(h.textContent) === id; }) || null;
      }
      if (t && t.hasAttribute('data-oku-num')) {
        const kind = t.getAttribute('data-oku-numkind');
        const n = t.getAttribute('data-oku-num');
        a.textContent = figureWord(kind, n);
        if (kind === 'equation') return;
        a.setAttribute('data-oku-t', kind === 'table' ? 'menu:Table {0}' : 'menu:Figure {0}');
        a.setAttribute('data-oku-t0', n);
        return;
      }
      const h = t && (/^H[1-6]$/.test(t.tagName) ? t : t.querySelector(':scope > h2, :scope > h3'));
      if (h && h.textContent.trim()) {
        a.textContent = h.textContent.trim();
        return;
      }
      a.classList.add('okt-xref-missing');
    });
  }

  function uniqueAnchorId(id) {
    if (!__anchorIds.has(id)) { __anchorIds.add(id); return id; }
    let n = 2;
    while (__anchorIds.has(id + '-' + n)) n++;
    const out = id + '-' + n;
    __anchorIds.add(out);
    return out;
  }

  const TABLE_PLAIN_RE = /^<!--\s*oku-table:\s*plain\s*-->\s*$/;
  // A pipe table opens at line `n`: a row, and the row of dashes under it.
  function isTableAt(lines, n) {
    return n + 1 < lines.length && lines[n].indexOf('|') >= 0 &&
      /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*$/.test(lines[n + 1]);
  }

  // opts.noIslands — do not treat a block-level HTML tag as an island.
  // List-item content is dedented before it is re-parsed, so a line that
  // reads `<chart> renders …` is NOT at column 0 in the source and must
  // stay prose; only a page-level string can open an island.
  function parseMarkdown(src, opts) {
    const noIslands = !!(opts && opts.noIslands);
    const lines = String(src || '').split('\n');
    const out = [];
    // Every top-level node carries the line it starts on, counted in
    // `src`, so a page can map what is on screen back to its source.
    let start = 0;
    let plainAt = -1;
    const put = (node) => { node.line = start; out.push(node); };
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      // Blank line — skip.
      if (!line.trim()) { i++; continue; }
      start = i;
      // `<!-- oku-table: plain -->` above a pipe table: draw it as it is
      // written. Pipe tables have no place for an option, and a comment is
      // one GitHub does not show. Mirrors `_TABLE_MARKER_RE` in cli.py.
      if (TABLE_PLAIN_RE.test(line)) {
        let j = i + 1;
        while (j < lines.length && !lines[j].trim()) j++;
        if (isTableAt(lines, j)) { plainAt = j; i = j; continue; }
      }
      // Thematic break — any of `---`, `***`, `___`, with optional inner
      // spaces (`- - -`). Only `---` used to qualify, so a `***` rule
      // rendered as a paragraph of asterisks.
      if (HR_RE.test(line)) { put({ k: 'hr' }); i++; continue; }
      // Fenced code block. Variable-length: a fence of N backticks (or
      // tildes) closes only at a line of N or more of the SAME character.
      // Lets authors nest a 3-tick fenced sample inside a 4-tick outer
      // fence — the CommonMark-compliant way to show markdown code
      // samples that contain code fences.
      // A first word that ends in `=` is a key (```title="x.txt"), not a language.
      const fence = line.match(/^(`{3,}|~{3,})\s*((?:[\w-]+(?![\w=-]))?)([^\n]*)$/);
      if (fence) {
        const openLen = fence[1].length;
        const fenceChar = fence[1].charAt(0);
        const lang = fence[2] || '';
        const body = [];
        i++;
        const closeRe = new RegExp('^' + (fenceChar === '~' ? '~' : '`') + '{' + openLen + ',}\\s*$');
        while (i < lines.length && !closeRe.test(lines[i])) {
          body.push(lines[i]);
          i++;
        }
        i++; // skip closing fence
        const fsrc = body.join('\n');
        const typed = liftTypedFence(lang, fsrc);
        // ```math {#eq-x}: the rest of the info string names the
        // equation. Mirrors `_FENCE_INFO_ID_RE` in cli.py.
        if (typed && typed.k === 'math') {
          const eqId = (fence[3] || '').match(/\{#([^\s{}]+)\}/);
          if (eqId) typed.id = eqId[1];
        }
        if (typed) {
          // Italic-caption convention, for every figure that takes a
          // caption, as for an image (imageFigure). One in the payload
          // wins. Mirrors `_CAPTIONED_FENCES` in cli.py.
          if (['diagram', 'chart', 'chart-grid', 'table'].includes(typed.k) && typed.caption === undefined) {
            let j = i;
            while (j < lines.length && !lines[j].trim()) j++;
            const cap = j < lines.length && lines[j].match(CAPTION_RE);
            if (cap && (j + 1 >= lines.length || !lines[j + 1].trim())) {
              typed.caption = cap[1].trim();
              if (cap[2] && !typed.id) typed.id = cap[2];
              i = j + 1;
            }
          }
          put({ k: 'typed', block: typed });
        } else {
          put({ k: 'code', lang: lang, src: fsrc, info: fence[3] || '' });
        }
        continue;
      }
      // Raw HTML island — a block-level tag at column 0 passes through
      // untouched (full capability: custom elements, <script>, <style>).
      // script/style/pre/textarea consume to their closing tag; anything
      // else to the next blank line — CommonMark type-1/6 semantics.
      const island = noIslands ? null : isIslandStart(line);
      if (island) {
        const tag = island;
        const buf = [];
        if (tag === 'script' || tag === 'style' || tag === 'pre' || tag === 'textarea') {
          const closeRe = new RegExp('</' + tag + '\\s*>', 'i');
          while (i < lines.length) {
            buf.push(lines[i]);
            if (closeRe.test(lines[i])) { i++; break; }
            i++;
          }
        } else {
          while (i < lines.length && lines[i].trim()) {
            buf.push(lines[i]);
            i++;
          }
        }
        put({ k: 'html', src: buf.join('\n') });
        continue;
      }
      // Definition list — a term line whose next line is `: definition`.
      if (line.trim() && !isBlockStart(line, noIslands) && i + 1 < lines.length && /^:\s+\S/.test(lines[i + 1])) {
        const pairs = [];
        while (i < lines.length && lines[i].trim() && !/^:\s/.test(lines[i])
               && i + 1 < lines.length && /^:\s+\S/.test(lines[i + 1])) {
          const term = lines[i].trim();
          i++;
          const defs = [];
          while (i < lines.length && /^:\s+\S/.test(lines[i])) {
            defs.push(lines[i].replace(/^:\s+/, ''));
            i++;
          }
          pairs.push({ term: term, defs: defs });
        }
        put({ k: 'dl', pairs: pairs });
        continue;
      }
      // Heading. A closing sequence of #s is decoration, not title text.
      // `\w` is ASCII here, so `{#a-özet}` used to miss the optional
      // group and render as literal text inside the heading — which is
      // exactly what an author pinning an id on a translated page writes.
      const head = line.match(/^(#{1,6})\s+(.+?)(?:\s+\{#([\p{L}\p{N}\p{M}_-]+)\})?\s*$/u);
      if (head) {
        const level = head[1].length;
        const title = head[2].replace(/\s+#+\s*$/, '');
        const id = head[3] || slugify(title);
        put({ k: 'heading', level: level, title: title, id: id });
        i++;
        continue;
      }
      // Blockquote — gather all consecutive `> ` lines, then check for admonition.
      if (/^>\s?/.test(line)) {
        const block = [];
        while (i < lines.length && /^>\s?/.test(lines[i])) {
          block.push(lines[i].replace(/^>\s?/, ''));
          i++;
        }
        // Admonition extension: first non-empty line is `[!TYPE]` or `[!TYPE] Title`.
        const adm = block[0] && block[0].match(/^\[!([A-Z]+)\](?:\s+(.+))?$/);
        if (adm) {
          put({ k: 'admonition', type: adm[1].toLowerCase(), title: adm[2] || '', body: block.slice(1).join('\n') });
        } else {
          put({ k: 'quote', body: block.join('\n') });
        }
        continue;
      }
      // Pipe table — header row, separator row, data rows.
      if (isTableAt(lines, i)) {
        const plain = plainAt === i;
        const hdr = splitTableRow(line);
        const align = splitTableRow(lines[i + 1]).map(function (spec) {
          const left = spec.charAt(0) === ':';
          const right = spec.charAt(spec.length - 1) === ':';
          return left && right ? 'center' : right ? 'right' : left ? 'left' : '';
        });
        i += 2; // skip header + separator
        const rows = [];
        while (i < lines.length && lines[i].indexOf('|') >= 0 && lines[i].trim()) {
          // GFM: a row is padded with empty cells / truncated to the
          // header width, so the body can never out-column the head.
          const cells = splitTableRow(lines[i]);
          while (cells.length < hdr.length) cells.push('');
          rows.push(cells.slice(0, hdr.length));
          i++;
        }
        put({ k: 'table', headers: hdr, rows: rows, align: align, plain: plain });
        continue;
      }
      // List — bullet (- / *) or numbered (1. / 1)).
      if (/^(\s*)([-*]|\d+[.)])\s+/.test(line)) {
        const consumed = parseList(lines, i);
        put(consumed.node);
        i = consumed.next;
        continue;
      }
      // Images on consecutive lines: side by side, or a before/after pair.
      const run = imageRun(lines, i, noIslands);
      if (run) { put({ k: 'images', items: run.items, caption: run.caption, id: run.id }); i = run.next; continue; }
      // An image alone on its line, with an italic line under it (a blank
      // line between them or not): a figure and its caption.
      const fig = imageFigure(lines, i);
      if (fig) { put({ k: 'figure', image: line.trim(), caption: fig.caption, id: fig.id }); i = fig.next; continue; }
      // Paragraph — gather until blank line or block-start.
      const para = [line];
      i++;
      while (i < lines.length && lines[i].trim() && !isBlockStart(lines[i], noIslands) && !(i + 1 < lines.length && /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*$/.test(lines[i + 1]))) {
        para.push(lines[i]);
        i++;
      }
      put({ k: 'paragraph', text: joinParagraph(para) });
    }
    return out;
  }

  /* `*Caption*`, optionally `*Caption* {#id}`; the id is what a `[](#id)`
     names. Mirrors `_MD_FENCE_CAPTION_RE` in cli.py. */
  const CAPTION_RE = /^\*([^*].*?)\*\s*(?:\{#([^\s{}]+)\})?\s*$/;

  /* The caption under an image that has its line to itself: `![…](…)`, or
     that inside a link. Null where the image is part of a sentence or the
     line under it is prose. Mirrors `_md_image_captions` in cli.py. */
  const IMAGE_LINE_RE = (function () {
    const alt = '\\[(?:\\\\.|\\[[^\\[\\]]*\\]|[^\\[\\]\\\\])*\\]';
    const to = '\\((?:[^()]|\\([^()]*\\))*\\)';
    const image = '!' + alt + to;
    return new RegExp('^ {0,3}(?:' + image + '|\\[' + image + '\\]' + to + ')\\s*$');
  })();
  function imageFigure(lines, i) {
    if (!IMAGE_LINE_RE.test(lines[i])) return null;
    let j = i + 1;
    while (j < lines.length && !lines[j].trim()) j++;
    const cap = j < lines.length && lines[j].match(CAPTION_RE);
    if (!cap || (j + 1 < lines.length && lines[j + 1].trim())) return null;
    return { caption: cap[1].trim(), id: cap[2] || '', next: j + 1 };
  }

  /* Two or more images on consecutive lines and nothing else in the
     paragraph; the group may have an italic caption line under it, as one
     image may. Null, and the paragraph it always was, where a line is an
     image inside a link (a row of badges), ends in a hard break (the author
     stacked them) or is followed by words. Mirrors `_md_image_runs` in
     cli.py. */
  function imageRun(lines, i, noIslands) {
    let j = i;
    while (j < lines.length && /^ {0,3}!/.test(lines[j]) && IMAGE_LINE_RE.test(lines[j])) j++;
    if (j - i < 2 || lines.slice(i, j - 1).some((l) => /\s{2,}$/.test(l))) return null;
    let k = j;
    while (k < lines.length && !lines[k].trim()) k++;
    const cap = k < lines.length && lines[k].match(CAPTION_RE);
    const items = lines.slice(i, j).map((l) => l.trim());
    if (cap && (k + 1 >= lines.length || !lines[k + 1].trim())) {
      return { items: items, caption: cap[1].trim(), id: cap[2] || '', next: k + 1 };
    }
    if (k === j && j < lines.length && !isBlockStart(lines[j], noIslands)) return null;
    return { items: items, caption: '', id: '', next: j };
  }

  /* `Before | The square was a car park`: a label and what it says. A
     single bar is a label only for the words below, since alt text may hold
     a bar of its own; any other label says it is one with a double bar,
     `2019 || The square`. Mirrors `_image_label` in cli.py. */
  const PAIR_WORDS = [['before', 'after'], ['önce', 'sonra'], ['öncesi', 'sonrası'], ['old', 'new'], ['eski', 'yeni']];
  const pairWord = (label) => label.normalize('NFC').toLowerCase().replace(/\u0307/g, '');
  function imageLabel(alt) {
    const m = /^\s*([^|]*[^|\s])\s*(\|\|?)(?!\|)\s*([\s\S]*)$/.exec(alt);
    if (!m) return null;
    const known = PAIR_WORDS.some((p) => p.indexOf(pairWord(m[1])) >= 0);
    return m[2] === '||' || known ? { label: m[1], text: m[3].trim(), own: m[2] === '||' } : null;
  }
  function isPair(a, b) {
    if (!a || !b) return false;
    if (a.own && b.own) return true;
    const said = [pairWord(a.label), pairWord(b.label)];
    return PAIR_WORDS.some((p) => p.indexOf(said[0]) >= 0 && p.indexOf(said[1]) >= 0 && said[0] !== said[1]);
  }

  // The caption's words with its markdown gone, for `alt`.
  function plainWords(md) {
    const host = document.createElement('span');
    parseInline(md, host);
    return host.textContent;
  }

  function imagesFigure(node) {
    const imgs = node.items.map((line) => {
      const host = document.createElement('span');
      parseInline(line, host);
      return host.querySelector('img');
    });
    // An address the kit refuses leaves its words, as in a paragraph.
    if (imgs.some((img) => !img)) return null;
    const said = imgs.map((img) => imageLabel(img.alt));
    const pair = imgs.length === 2 && isPair(said[0], said[1]);
    const fig = document.createElement('figure');
    fig.className = 'okt-figure ' + (pair ? 'okt-ba' : 'okt-images');
    const row = fig.appendChild(document.createElement('div'));
    row.className = pair ? 'okt-ba-frame' : 'okt-images-row';
    const caps = pair ? document.createElement('div') : null;
    imgs.forEach((img, n) => {
      const own = said[n];
      const words = img.title || (own ? own.text : img.alt);
      if (own) img.alt = own.label + (own.text ? ': ' + plainWords(own.text) : '');
      else if (!img.title) img.alt = plainWords(img.alt);
      img.removeAttribute('title');
      const cap = document.createElement(pair ? 'span' : 'figcaption');
      if (own) {
        const b = cap.appendChild(document.createElement('b'));
        b.textContent = own.label + (words ? '.' : '');
        if (words) cap.appendChild(document.createTextNode(' '));
      }
      parseInline(words, cap);
      if (pair) {
        img.setAttribute('data-label', own.label);
        row.appendChild(img);
        caps.appendChild(cap);
        return;
      }
      const one = row.appendChild(document.createElement('figure'));
      one.className = 'okt-image';
      one.appendChild(img);
      if (cap.textContent.trim()) one.appendChild(cap);
    });
    if (pair) {
      caps.className = 'okt-ba-caps';
      fig.appendChild(caps);
      if (!said[0].text && !said[1].text) caps.classList.add('okt-ba-bare');
    } else {
      row.setAttribute('data-cols', String(imgs.length === 4 ? 2 : Math.min(imgs.length, 3)));
    }
    if (node.caption) parseInline(node.caption, fig.appendChild(document.createElement('figcaption')));
    return numberFigure({ k: 'image', caption: node.caption, id: node.id }, fig);
  }

  // Collapse a paragraph's lines into one inline string. A line ending in
  // two or more spaces, or in a single backslash, is GFM's hard break and
  // survives as <br>; every other newline is a soft break, i.e. a space.
  function joinParagraph(lines) {
    let out = '';
    for (let k = 0; k < lines.length; k++) {
      const last = k === lines.length - 1;
      let line = lines[k];
      let hard = false;
      if (!last && /\s{2,}$/.test(line)) { hard = true; }
      else if (!last && /(^|[^\\])\\$/.test(line)) { hard = true; line = line.slice(0, -1); }
      out += line.replace(/\s+$/, '');
      if (!last) out += hard ? '<br>' : ' ';
    }
    return out.replace(/[^\S\n]+/g, ' ').trim();
  }

  // A block-level HTML tag at column 0 opens an island; inline-level
  // tags don't. Returns the lowercase tag name, or null.
  function isIslandStart(line) {
    const m = line.match(/^<\/?([a-zA-Z][\w-]*)(?:[\s/>]|$)/);
    if (!m) return null;
    const tag = m[1].toLowerCase();
    return INLINE_HTML_TAGS.indexOf(tag) < 0 ? tag : null;
  }

  // Elements that never take a closing tag, so a line holding one is a
  // complete island and leaves nothing open.
  const VOID_HTML_TAGS = [
    'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
    'link', 'meta', 'param', 'source', 'track', 'wbr',
  ];

  // Cut an island's source at every tag that closes an element some
  // EARLIER island opened, and report which of its own elements it
  // leaves open. Everything a `<` could mean that is not a tag —
  // comments, and the body of a raw-text element, where `a < b` is
  // arithmetic — is blanked first, at its own length so the offsets
  // still index into the original string.
  function islandPieces(src) {
    const blank = (m) => ' '.repeat(m.length);
    const scan = src
      .replace(/<!--[\s\S]*?-->/g, blank)
      .replace(/<(script|style|textarea)\b[^>]*>[\s\S]*?<\/\1\s*>/gi, blank);
    const re = /<(\/?)([a-zA-Z][\w-]*)([^>]*)>/g;
    const stack = [];
    const pieces = [];
    let start = 0;
    let m;
    while ((m = re.exec(scan)) !== null) {
      const tag = m[2].toLowerCase();
      if (VOID_HTML_TAGS.indexOf(tag) >= 0) continue;
      if (m[1]) {
        const at = stack.lastIndexOf(tag);
        if (at >= 0) { stack.length = at; continue; }
        pieces.push(src.slice(start, m.index));
        start = m.index + m[0].length;
      } else if (!/\/\s*$/.test(m[3])) {
        stack.push(tag);
      }
    }
    pieces.push(src.slice(start));
    return { pieces: pieces, opens: stack };
  }


  /* ================================================================ *
   * Word-level diff, for a copy region that says what it replaces
   *
   * Two rendered regions, marked in place: `<del>` on words the new
   * text drops, `<ins>` on words it adds. The reader sees the EDIT,
   * not two paragraphs to compare by eye.
   *
   * The marks never reach the clipboard — every copy re-renders from
   * the source markdown into a detached host, so there is no marked-up
   * DOM to strip. That is the same reason it does not read the visible
   * region: line-number gutters, fold markers and the kit's own copy
   * button all live in there.
   * ================================================================ */

  // Words, and where each one sits. Punctuation is its own token, so
  // `affected.` → `affected` + `.` and a full stop turning into a comma
  // does not repaint the word in front of it.
  const COPY_WORD_RE = /[\p{L}\p{N}_'’]+|\S/gu;

  function copyWordSpans(root) {
    const out = [];
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walk.nextNode())) {
      // A `pre` is left alone deliberately. Prism rewrites a block from
      // its own text and would wipe the marks, and the line-wrap pass
      // rebuilds the same innerHTML — so a diffed code block is a diff
      // that disappears on the next pass. Inline `<code>` is untouched
      // by both and IS diffed, which is where the config keys live.
      if (n.parentElement && n.parentElement.closest('pre, script, style')) continue;
      COPY_WORD_RE.lastIndex = 0;
      let m;
      while ((m = COPY_WORD_RE.exec(n.nodeValue)) !== null) {
        out.push({ node: n, start: m.index, end: m.index + m[0].length, w: m[0] });
      }
    }
    return out;
  }

  // Indices into A that the edit removes, and into B that it adds.
  function copyWordDiff(A, B) {
    const n = A.length, m = B.length;
    let p = 0;
    while (p < n && p < m && A[p] === B[p]) p++;
    let s = 0;
    while (s < n - p && s < m - p && A[n - 1 - s] === B[m - 1 - s]) s++;
    const a = A.slice(p, n - s), b = B.slice(p, m - s);
    const range = (len, base) => Array.from({ length: len }, (_, i) => base + i);
    if (!a.length && !b.length) return [[], []];
    if (!a.length) return [[], range(b.length, p)];
    if (!b.length) return [range(a.length, p), []];
    // An LCS table is O(a·b) cells. Past this the pair is not a pointed
    // edit any more, and marking the whole middle says so honestly —
    // better than a page that stalls while it computes a wall of green.
    if (a.length * b.length > 400000) return [range(a.length, p), range(b.length, p)];

    const L = [];
    for (let i = 0; i <= a.length; i++) L.push(new Uint32Array(b.length + 1));
    for (let i = a.length - 1; i >= 0; i--) {
      for (let j = b.length - 1; j >= 0; j--) {
        L[i][j] = a[i] === b[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
      }
    }
    const del = [], ins = [];
    let i = 0, j = 0;
    while (i < a.length && j < b.length) {
      if (a[i] === b[j]) { i++; j++; }
      else if (L[i + 1][j] >= L[i][j + 1]) { del.push(p + i); i++; }
      else { ins.push(p + j); j++; }
    }
    while (i < a.length) { del.push(p + i); i++; }
    while (j < b.length) { ins.push(p + j); j++; }
    return [del, ins];
  }

  function markCopyWords(spans, indices, tag, cls) {
    if (!indices.length) return;
    // Contiguous words in one text node become ONE mark, so the spaces
    // between them are tinted too and a three-word change reads as one
    // change rather than three.
    const pieces = [];
    let run = null;
    for (const i of indices) {
      const sp = spans[i];
      if (!sp) continue;
      if (run && run.node === sp.node && run.last === i - 1) {
        run.end = sp.end;
        run.last = i;
      } else {
        run = { node: sp.node, start: sp.start, end: sp.end, last: i };
        pieces.push(run);
      }
    }
    // Last piece first: splitText only disturbs text AFTER the offset,
    // so every earlier piece's offsets are still the ones measured.
    pieces.reverse();
    for (const pc of pieces) {
      const tail = pc.node.splitText(pc.start);
      tail.splitText(pc.end - pc.start);
      const el = document.createElement(tag);
      el.className = cls;
      tail.parentNode.replaceChild(el, tail);
      el.appendChild(tail);
    }
  }

  function diffCopyRegions(oldBody, newBody) {
    const A = copyWordSpans(oldBody), B = copyWordSpans(newBody);
    const [del, ins] = copyWordDiff(A.map((s) => s.w), B.map((s) => s.w));
    markCopyWords(A, del, 'del', 'okt-copy-del');
    markCopyWords(B, ins, 'ins', 'okt-copy-ins');
    return del.length + ins.length;
  }

  function isBlockStart(line, noIslands) {
    return /^#{1,6}\s/.test(line)
      || /^>\s?/.test(line)
      || /^(```|~~~)/.test(line)
      || HR_RE.test(line)
      || /^(\s*)([-*]|\d+[.)])\s+/.test(line)
      || /^:\s+\S/.test(line)
      || (!noIslands && isIslandStart(line) !== null);
  }

  function splitTableRow(line) {
    // Trim leading/trailing pipes, then split on |. Two things escape the
    // split: a backslash-escaped pipe (`\|`, GFM's documented way to put
    // a pipe in a cell) and a pipe inside a `code` span.
    let s = line.trim();
    if (s.startsWith('|')) s = s.slice(1);
    if (s.endsWith('|')) s = s.slice(0, -1);
    const cells = [];
    let cur = '';
    let inCode = false;
    for (let k = 0; k < s.length; k++) {
      const c = s.charAt(k);
      if (c === '\\' && k + 1 < s.length && s.charAt(k + 1) === '|') { cur += '|'; k++; }
      else if (c === '`') { inCode = !inCode; cur += c; }
      else if (c === '|' && !inCode) { cells.push(cur.trim()); cur = ''; }
      else cur += c;
    }
    cells.push(cur.trim());
    return cells;
  }

  const LIST_ITEM_RE = /^(\s*)([-*]|\d+[.)])(\s+)(.*)$/;

  function parseList(lines, start) {
    // Walks lines starting at `start`. Returns { node, next }.
    // Supports bullet (- / *) and ordered (1. / 1)) at any indent depth.
    //
    // An item owns every following line that is indented past the marker,
    // blank lines included — that is what makes a second paragraph, a
    // fenced code block or a nested list part of the item instead of
    // ending the list. Each item is kept as raw (dedented) lines and
    // parsed as its own little markdown document at render time.
    const items = [];
    let i = start;
    const first = lines[start].match(LIST_ITEM_RE);
    const baseIndent = first[1].length;
    const ordered = /\d/.test(first[2]);
    const startNum = ordered ? parseInt(first[2], 10) : 1;
    // Switching marker family ends the list, as GFM specifies — an `-`
    // item after a `1.` item starts a new <ul> instead of joining the
    // <ol> (which silently renumbered it).
    const sameFamily = (marker) => /\d/.test(marker) === ordered;
    while (i < lines.length) {
      const m = lines[i].match(LIST_ITEM_RE);
      if (m && m[1].length === baseIndent && !sameFamily(m[2])) break;
      if (m && m[1].length === baseIndent) {
        const contentIndent = m[1].length + m[2].length + m[3].length;
        const itemLines = [m[4]];
        i++;
        while (i < lines.length) {
          if (!lines[i].trim()) {
            // A blank line continues the item only if indented content
            // follows it; otherwise it ends the item (and maybe the list).
            let j = i;
            while (j < lines.length && !lines[j].trim()) j++;
            const indent = j < lines.length ? lines[j].match(/^(\s*)/)[1].length : 0;
            if (j < lines.length && indent >= contentIndent) {
              for (let k = i; k < j; k++) itemLines.push('');
              i = j;
              continue;
            }
            break;
          }
          const indent = lines[i].match(/^(\s*)/)[1].length;
          if (indent >= contentIndent) {
            itemLines.push(lines[i].slice(contentIndent));
            i++;
            continue;
          }
          // A less-indented list marker belongs to this list (or an outer
          // one); anything else at column <= base ends the item.
          if (LIST_ITEM_RE.test(lines[i]) && indent > baseIndent) {
            itemLines.push(lines[i].slice(Math.min(indent, contentIndent)));
            i++;
            continue;
          }
          break;
        }
        while (itemLines.length && !itemLines[itemLines.length - 1].trim()) itemLines.pop();
        items.push(itemLines);
      } else if (!lines[i].trim()) {
        // Blank between items — the list continues if another item follows.
        let j = i;
        while (j < lines.length && !lines[j].trim()) j++;
        const next = j < lines.length ? lines[j].match(LIST_ITEM_RE) : null;
        if (next && next[1].length === baseIndent && sameFamily(next[2])) { i = j; continue; }
        break;
      } else {
        break;
      }
    }
    return { node: { k: 'list', ordered: ordered, start: startNum, items: items }, next: i };
  }

  /* ================================================================ *
   * Markdown → DOM
   * Emits block-level DOM into the given host. Returns nothing; caller
   * handles section-opening when heading nodes appear.
   * ================================================================ */

  function emitMarkdown(host, blocks, openSection, carry) {
    // An island that opens more tags than it closes stays OPEN. A blank
    // line ends the html *block* — that is CommonMark, and it is what
    // lets an author write markdown inside a `<div>` — but it does not
    // close the element, so what follows belongs inside it. Rendering
    // each block as its own fragment auto-closed the element instead,
    // and the rest of the island landed on the page as a sibling: an
    // 82-line island rendered with 403 characters in it, everything
    // else outside, and `oku check --strict` clean. `stillOpen` is what
    // has not been closed yet; `into()` is where the next block goes.
    //
    // `carry` is that stack handed in from OUTSIDE, and it exists for
    // one shape: a typed fence inside an island. The converter lifts
    // such a fence to its own `b[]` entry — which is right, because that
    // is what gets it validated, drawn by a typed renderer and marked on
    // the rail — but it also cuts the markdown around it in two, and
    // this function used to start each half with an empty stack. So the
    // `<details>` closed at the end of the first half, the fence and
    // everything after it rendered as siblings of it, and the author's
    // disclosure held one paragraph instead of the figure they put in
    // it. Nothing said so: the DOM was valid and the page looked
    // plausible. The page walk owns one stack and hands it to every
    // half; a nested call (a blockquote, a TL;DR, a list item) passes
    // nothing and gets its own, because it is rendering a sub-document
    // into a host of its own.
    const stillOpen = carry || [];
    const into = () => (stillOpen.length ? stillOpen[stillOpen.length - 1] : host);
    for (const node of blocks) {
      switch (node.k) {
        case 'heading': {
          if (node.level === 2 && openSection) {
            openSection(node);
            break;
          }
          const h = document.createElement('h' + Math.min(6, Math.max(1, node.level)));
          if (node.id) h.id = uniqueAnchorId(node.id);
          parseInline(node.title, h);
          into().appendChild(h);
          break;
        }
        case 'paragraph': {
          const p = document.createElement('p');
          parseInline(node.text, p);
          into().appendChild(p);
          break;
        }
        case 'figure': {
          const fig = document.createElement('figure');
          fig.className = 'okt-figure';
          parseInline(node.image, fig);
          // An address the kit refuses leaves its alt text: no picture,
          // so no figure to number.
          if (!fig.querySelector('img')) {
            for (const text of [node.image, node.caption]) {
              const p = document.createElement('p');
              parseInline(text, p);
              into().appendChild(p);
            }
            break;
          }
          const cap = document.createElement('figcaption');
          parseInline(node.caption, cap);
          fig.appendChild(cap);
          into().appendChild(numberFigure({ k: 'image', caption: node.caption, id: node.id }, fig));
          break;
        }
        case 'images': {
          const fig = imagesFigure(node);
          if (fig) { into().appendChild(fig); break; }
          for (const text of [node.items.join(' '), node.caption].filter(Boolean)) {
            const p = document.createElement('p');
            parseInline(text, p);
            into().appendChild(p);
          }
          break;
        }
        case 'code': {
          const said = fenceInfo(node.info);
          // A diff that names its file or its language is drawn as that
          // code with the change marked on it; a bare one is a patch.
          const diff = node.lang === 'diff' && !!(said.lang || said.title);
          into().appendChild(codePre({
            lang: diff ? said.lang : node.lang, src: node.src, title: said.title, marks: said.marks, diff: diff,
          }));
          break;
        }
        case 'hr': {
          into().appendChild(document.createElement('hr'));
          break;
        }
        case 'quote': {
          const bq = document.createElement('blockquote');
          // A last line that opens with a dash says who is quoted, and is
          // drawn on its own line as it was written. Where the line over it
          // opens with one too, the quote is dialogue and stays as it is.
          const said = node.body.replace(/\s+$/, '').split('\n');
          const by = said.length > 1 && /^\s*(?:[\u2014\u2013\u2015]|--)\s+\S/;
          const signed = by && by.test(said[said.length - 1]) && !by.test(said.slice(0, -1).filter((l) => l.trim()).pop() || '-- x');
          emitMarkdown(bq, parseMarkdown(signed ? said.slice(0, -1).join('\n') : node.body), null);
          if (signed) {
            const who = document.createElement('footer');
            who.className = 'okt-quote-by';
            parseInline(said[said.length - 1].trim(), who);
            bq.appendChild(who);
          }
          into().appendChild(bq);
          break;
        }
        case 'admonition': {
          into().appendChild(renderAdmonition(node));
          break;
        }
        case 'list': {
          into().appendChild(renderList(node));
          break;
        }
        case 'table': {
          into().appendChild(renderMarkdownTable(node));
          break;
        }
        case 'html': {
          // Raw HTML island. createContextualFragment (unlike
          // innerHTML) yields <script> elements that execute on
          // insertion — islands are full-capability by design.
          const island = islandPieces(node.src);
          for (let p = 0; p < island.pieces.length; p++) {
            // Between two pieces sat a tag closing an element an
            // earlier island opened — pop one level and carry on.
            if (p > 0 && stillOpen.length) stillOpen.pop();
            const piece = island.pieces[p];
            if (!piece.trim()) continue;
            into().appendChild(document.createRange().createContextualFragment(piece));
          }
          // The fragment auto-closed whatever this island left open, so
          // walk back down into those elements: the following blocks
          // are written inside them until their own tags arrive.
          let cursor = into();
          for (const tag of island.opens) {
            const el = cursor.lastElementChild;
            if (!el || el.tagName.toLowerCase() !== tag) break;
            stillOpen.push(el);
            cursor = el;
          }
          break;
        }
        case 'dl': {
          const dl = document.createElement('dl');
          dl.className = 'md-dl';
          for (const pair of node.pairs) {
            const dt = document.createElement('dt');
            parseInline(pair.term, dt);
            dl.appendChild(dt);
            for (const d of pair.defs) {
              const dd = document.createElement('dd');
              parseInline(d, dd);
              dl.appendChild(dd);
            }
          }
          into().appendChild(dl);
          break;
        }
        case 'typed': {
          if (__renderTypedBlock) {
            const el = __renderTypedBlock(node.block);
            if (el) into().appendChild(el);
          }
          break;
        }
      }
    }
  }

  // Map admonition types to kit callout classes. Standard GFM types
  // (note, tip, important, warning, caution) map directly; TLDR is the
  // one kit extension and gets its own special layout. The extra kit
  // types (danger/info/success/neutral/warn) have their own .callout.*
  // CSS + icon already; without this map they silently fell back to
  // 'note' (e.g. a [!DANGER] critical warning rendered neutral-indigo
  // instead of red).
  const ADM_CLASS = {
    note: 'note',
    tip: 'tip',
    important: 'important',
    warning: 'warning',
    caution: 'caution',
    danger: 'danger',
    info: 'info',
    success: 'success',
    neutral: 'neutral',
    warn: 'warn',
    tldr: 'tldr'
  };

  function renderAdmonition(node) {
    const type = ADM_CLASS[node.type] || 'note';
    if (type === 'tldr') {
      // TLDR keeps the legacy .tldr layout — h2 + summary + bullets.
      const section = document.createElement('section');
      section.id = uniqueAnchorId('tldr');
      const tldr = document.createElement('div');
      tldr.className = 'tldr';
      const lab = document.createElement('span');
      lab.className = 'tldr-label';
      lab.textContent = 'TL;DR';
      tldr.appendChild(lab);
      const h2 = document.createElement('h2');
      h2.textContent = node.title || 'TL;DR';
      // An untitled `> [!TLDR]` used to print the words twice — once in
      // the pill, once here — and that is exactly what the starter
      // template emits, so it was the default state of the block that
      // opens most pages. The heading still has to EXIST: buildTOC()
      // skips any section without an h2, and the search index reads the
      // section heading. So when it would only repeat the pill, keep it
      // for the outline and take it out of the visual flow.
      if (!node.title || node.title.trim().toLowerCase() === 'tl;dr') {
        h2.className = 'okt-sr-only';
      }
      tldr.appendChild(h2);
      // Body is a markdown sub-document — first paragraph becomes the
      // summary line; any list becomes the bullet block.
      const sub = parseMarkdown(node.body);
      let summarised = false;
      for (const s of sub) {
        if (s.k === 'paragraph' && !summarised) {
          const p = document.createElement('p');
          p.className = 'one-line';
          parseInline(s.text, p);
          tldr.appendChild(p);
          summarised = true;
        } else if (s.k === 'list') {
          tldr.appendChild(renderList(s));
        } else {
          emitMarkdown(tldr, [s], null);
        }
      }
      section.appendChild(tldr);
      return section;
    }
    const c = document.createElement('div');
    c.className = 'callout ' + type;
    c.setAttribute('data-callout-symbol', type);
    if (node.title) {
      // NOT a heading. `##` opens a section, so a callout sits under an
      // h2 and an h4 here skipped a level — six such breaks on
      // docs/architecture.html, four of them callouts. h3 is not the fix
      // either: buildTOC collects every h3 in a section, so promoting
      // these would put callout titles in the on-page contents.
      //
      // A callout is an aside with a name, not a section of the
      // document. So it becomes a labelled region: the title names the
      // region for assistive tech through aria-labelledby, and the
      // reader's heading-navigation list stays the document's own
      // outline.
      const h = document.createElement('p');
      h.className = 'callout-title';
      h.id = uniqueAnchorId('callout-title');
      h.textContent = node.title;
      c.setAttribute('role', 'note');
      c.setAttribute('aria-labelledby', h.id);
      c.appendChild(h);
    }
    const sub = parseMarkdown(node.body);
    emitMarkdown(c, sub, null);
    return c;
  }

  function renderList(node) {
    const tag = node.ordered ? 'ol' : 'ul';
    const list = document.createElement(tag);
    if (node.ordered && node.start && node.start !== 1) list.start = node.start;
    for (const item of node.items) {
      const li = document.createElement('li');
      const lines = item.slice();
      // GFM task-list item: leading [ ] / [x] becomes a checkbox.
      const task = (lines[0] || '').match(/^\[([ xX])\]\s+/);
      if (task) {
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.disabled = true;
        cb.checked = task[1] !== ' ';
        li.className = 'task-item';
        li.appendChild(cb);
        li.appendChild(document.createTextNode(' '));
        lines[0] = lines[0].slice(task[0].length);
      }
      // Tight item (no blank line inside it): the leading prose goes
      // straight into the <li>, so `- a` stays `<li>a</li>` and a nested
      // list hangs off the same item without a <p> wrapper. A loose item
      // — second paragraph, fence, table — renders as its own markdown
      // sub-document, paragraphs included.
      const blocks = parseMarkdown(lines.join('\n'), { noIslands: true });
      const tight = lines.every(function (l) { return l.trim() !== ''; });
      if (tight && blocks.length && blocks[0].k === 'paragraph') {
        parseInline(blocks[0].text, li);
        emitMarkdown(li, blocks.slice(1), null);
      } else {
        emitMarkdown(li, blocks, null);
      }
      list.appendChild(li);
    }
    return list;
  }

  function renderMarkdownTable(node) {
    const table = document.createElement('table');
    const align = node.align || [];
    const thead = document.createElement('thead');
    const htr = document.createElement('tr');
    node.headers.forEach(function (h, col) {
      const th = document.createElement('th');
      parseInline(h, th);
      if (align[col]) th.style.textAlign = align[col];
      htr.appendChild(th);
    });
    thead.appendChild(htr);
    table.appendChild(thead);
    const tbody = document.createElement('tbody');
    for (const row of node.rows) {
      const tr = document.createElement('tr');
      row.forEach(function (cell, col) {
        const td = document.createElement('td');
        parseInline(cell, td);
        if (align[col]) td.style.textAlign = align[col];
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    typeColumns(table, { align: align, plain: node.plain });
    return table;
  }

  /* chrome.js reads the finished rows and draws what each column holds:
     numbers on the right, dots, bars, lines. */
  function typeColumns(table, opts) {
    if (typeof __okuTypeColumns === 'function') __okuTypeColumns(table, opts);
  }

  /* Derive a whole accent family — soft and strong surfaces, light and
     dark — from one authored colour. Used by `_applyAccent` for any
     accent that is not one of the three hand-tuned named palettes.

     Same hue throughout, by construction: `ui-aesthetics` calls a
     surface and its accent from different hue families "two unrelated
     light sources on one object", and that is exactly what a page got
     when only --accent moved.

     The lightness targets are read off the named palettes rather than
     invented — indigo's strong sits ~9 points below its accent, its
     soft near L 94, and its dark-theme accent up near L 79. */
  /* A CSS colour of any spelling, as `#rrggbb`, or null when the
     browser does not recognise it. Assigning an invalid value to a
     style property is ignored, which is the validity test; the computed
     value is what carries the resolved channels, and reading it needs
     the element in the document. */
  function resolveCssColour(value) {
    if (typeof document === 'undefined' || !document.body) return null;
    const probe = document.createElement('span');
    probe.style.color = String(value == null ? '' : value);
    if (!probe.style.color) return null;
    probe.style.display = 'none';
    document.body.appendChild(probe);
    const computed = getComputedStyle(probe).color;
    probe.remove();
    const m = /^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)/.exec(computed || '');
    if (!m) return null;
    const hex = (n) => Math.max(0, Math.min(255, Math.round(parseFloat(n)))).toString(16).padStart(2, '0');
    return '#' + hex(m[1]) + hex(m[2]) + hex(m[3]);
  }

  function deriveAccent(color) {
    const hex = String(color).trim().replace(/^#/, '');
    const full = hex.length === 3 ? hex.split('').map(function (c) { return c + c; }).join('') : hex;
    if (!/^[0-9a-fA-F]{6}$/.test(full)) return null;
    const r = parseInt(full.slice(0, 2), 16) / 255;
    const g = parseInt(full.slice(2, 4), 16) / 255;
    const b = parseInt(full.slice(4, 6), 16) / 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b);
    const l = (max + min) / 2;
    const d = max - min;
    let h = 0;
    let s = 0;
    if (d !== 0) {
      s = d / (1 - Math.abs(2 * l - 1));
      if (max === r) h = 60 * (((g - b) / d) % 6);
      else if (max === g) h = 60 * ((b - r) / d + 2);
      else h = 60 * ((r - g) / d + 4);
      if (h < 0) h += 360;
    }
    const H = Math.round(h);
    const S = Math.round(s * 100);
    const L = Math.round(l * 100);
    const hsl = function (sat, lig) {
      return 'hsl(' + H + ' ' + Math.max(0, Math.min(100, Math.round(sat))) + '% ' +
        Math.max(0, Math.min(100, Math.round(lig))) + '%)';
    };
    return {
      light: {
        // The authored colour is used verbatim — an author who wrote a
        // hex expects to see that hex.
        accent: '#' + full,
        soft: hsl(Math.min(S, 90), 93),
        strong: hsl(S, Math.max(22, Math.min(45, L - 10))),
      },
      dark: {
        // A dark theme inverts the roles: the accent has to be light
        // enough to read on a near-black surface, and "soft" becomes a
        // deep tint rather than a pale one.
        accent: hsl(Math.min(S, 80), 72),
        soft: hsl(Math.min(S, 60), 14),
        strong: hsl(Math.min(S, 85), 82),
      },
    };
  }

  /* ================================================================ *
   * Units: what update() keeps
   * ================================================================ */

  /* A carried file the build wrote beside the site instead of inside the
   * page (cli.py `externalize_carried`) is named by `sidecar`, a URL
   * relative to the page JSON. Resolved here, once, against the URL the
   * JSON came from: an image needs only an address, so its `url` is set
   * and every place that draws one works unchanged; a text gets
   * `sidecarUrl`, and __okuFileStore.load fetches it when a reader opens
   * the chip. An `_file_assets` value that is not a data: URI is such a
   * URL too. Idempotent: an absolute URL resolves to itself, so a page
   * handed to update() twice is unchanged. A page built with the bytes
   * inline has no `sidecar` and passes through untouched. */
  function hydrateCarried(meta, base) {
    const resolve = (u) => { try { return new URL(u, base).href; } catch (e) { return null; } };
    [meta._files, meta._files_more].forEach((refs) => {
      if (!refs || typeof refs !== 'object') return;
      Object.keys(refs).forEach((k) => {
        const r = refs[k];
        if (!r || typeof r.sidecar !== 'string') return;
        r.sidecarUrl = resolve(r.sidecar);
        if (r.text == null && r.url == null && (r.kind === 'image' || r.kind === 'video' || r.kind === 'audio')) {
          r.url = r.sidecarUrl;
        }
      });
    });
    const assets = meta._file_assets;
    if (assets && typeof assets === 'object') {
      Object.keys(assets).forEach((k) => {
        const v = assets[k];
        if (typeof v === 'string' && !/^data:/i.test(v)) assets[k] = resolve(v) || v;
      });
    }
  }

  /* A unit is one block-level child of the page: a direct child of main
   * that is not a section, or a direct child of a section. update() keeps
   * the live node of every unit whose markup has not changed, so what a
   * reader has done to it survives an edit elsewhere — an open <details>,
   * a table's filter and view, a pinned chart reading, a diagram already
   * drawn. Each unit's signature is its markup as BUILT, read before it is
   * connected: once in the document, enhancement rewrites it (Prism, the
   * table wiring, a chart drawing its SVG), and a signature read then
   * would never match a freshly built one. */
  let mountedUnits = [];
  // The <html data-oku-lazy-figures> the document loaded with, read on
  // the first render; undefined until then (see _begin).
  let initialLazyFigures;

  function unitsOf(root) {
    const out = [];
    for (const el of root.children) {
      if (el.tagName === 'SECTION') {
        for (const child of el.children) out.push(child);
      } else {
        out.push(el);
      }
    }
    return out;
  }

  /* A unit's identity across visits, for "since you last read" in
   * chrome.js: a hash of the words it was BUILT with, whitespace
   * collapsed. Read here, detached, for the reason a signature is: once
   * connected, a chart draws axis labels sized to the screen and a table
   * gains its toolbar, so the same source would give another text on a
   * phone. The words the kit adds are left out — anything carrying
   * `data-oku-t` ("Figure 3", a cross-reference's number, "Footnotes"),
   * which is in English or the page's language depending on whether the
   * string table had arrived — so a block is the same block while its
   * author's text is the same, on any rebuild, in either tree. A unit
   * with no words of its own has no identity and is never marked.
   *
   * A number the page counts is the kit's word too: a source cited, a
   * footnote or an equation added near the top renumbers every later
   * one, and each block holding a later number read as changed. */
  const COUNTED = '[data-oku-t], .okt-cite-ref, .okt-ref-num, .okt-fn-ref, .okt-eqnum, .okt-xref';
  function unitDigest(node) {
    if (node.nodeType !== 1 || node.hasAttribute('data-oku-t')) return null;
    let text = '';
    const walk = document.createTreeWalker(node, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
      acceptNode(n) {
        if (n.nodeType === 1) return n.matches(COUNTED) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_SKIP;
        return NodeFilter.FILTER_ACCEPT;
      },
    });
    while (walk.nextNode()) text += walk.currentNode.nodeValue + ' ';
    // What a number stood for is the author's, so naming another source
    // or another figure is a change.
    node.querySelectorAll('.okt-cite-num, .okt-xref').forEach((a) => {
      text += ' @' + (a.getAttribute('data-oku-ref') || a.getAttribute('data-oku-xref'));
    });
    text = text.replace(/\s+/g, ' ').trim();
    if (!text) return null;
    // cyrb53 (public domain): 53 bits, 9-11 base-36 characters.
    let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
    for (let i = 0; i < text.length; i++) {
      const c = text.charCodeAt(i);
      h1 = Math.imul(h1 ^ c, 2654435761);
      h2 = Math.imul(h2 ^ c, 1597334677);
    }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(36);
  }

  /* The node that holds `node`'s place in the page now. Enhancement may
   * have wrapped it (a table goes inside .okt-table-wrap), so climb to the
   * node whose parent is main or one of main's sections. Null when it has
   * left the page — removed, or moved into the lightbox. */
  function slotOf(node, main) {
    if (!node || !main.contains(node) || node === main) return null;
    let n = node;
    for (;;) {
      const parent = n.parentNode;
      if (!parent) return null;
      if (parent === main) return n.tagName === 'SECTION' ? null : n;
      if (parent.tagName === 'SECTION' && parent.parentNode === main) return n;
      n = parent;
    }
  }

  /* A diagram being edited is drawn anew, and the step its reader stood on
   * is handed to the new one: an author fixing the third sentence is
   * looking at the third step. The same diagram is the one whose source or
   * whose steps did not change. */
  function keepDiagramSteps(live, next) {
    const kept = new Set(next.map((u) => u.node));
    const old = Array.from(live.querySelectorAll('oku-diagram')).filter((d) => {
      if (!d._steps || !d._steps.step()) return false;
      const unit = slotOf(d, live);
      return !kept.has(unit) && !kept.has(d);
    });
    if (!old.length) return;
    next.forEach((u) => {
      const drawn = u.node.matches('oku-diagram') ? [u.node] : Array.from(u.node.querySelectorAll('oku-diagram'));
      drawn.filter((d) => !d._made).forEach((d) => {
        const src = d.querySelector(':scope > script[type="text/x-mermaid"]');
        const list = d.querySelector(':scope > ol.okd-steps-list');
        if (!src || !list) return;
        const i = old.findIndex((o) => o._made.src === src.textContent.trim() || o._made.steps === list.innerHTML);
        if (i >= 0) d._startStep = old.splice(i, 1)[0]._steps.step();
      });
    });
  }

  /* Where the reader is: the first units at the top of the viewport, with
   * their offsets, so the same unit can be put back at the same offset
   * once the page around it has changed. Several, because the one at the
   * top may be the one being edited and so not survive. */
  function readerPlace(main) {
    const candidates = [];
    const seen = new Set();
    for (const unit of mountedUnits) {
      const slot = slotOf(unit.node, main);
      if (!slot || seen.has(slot)) continue;
      seen.add(slot);
      const r = slot.getBoundingClientRect();
      if (r.bottom <= 0) continue;
      candidates.push({ node: slot, top: r.top });
      if (candidates.length >= 8 || r.top > window.innerHeight) break;
    }
    return { y: window.scrollY, candidates: candidates };
  }

  /* `instant`: the kit sets scroll-behavior: smooth on <html>, and a
   * smooth correction animates the page on every edit. */
  function restorePlace(place) {
    for (const c of place.candidates) {
      if (!c.node.isConnected) continue;
      const delta = c.node.getBoundingClientRect().top - c.top;
      if (Math.abs(delta) >= 0.5) window.scrollTo({ top: window.scrollY + delta, behavior: 'instant' });
      return;
    }
    if (window.scrollY !== place.y) window.scrollTo({ top: place.y, behavior: 'instant' });
  }

  /* The units that know their source line, in page order, each with the
   * node holding its place now. */
  function lineUnits() {
    const main = document.querySelector('main#main-content') || document.querySelector('main');
    const out = [];
    if (!main) return out;
    for (const unit of mountedUnits) {
      if (typeof unit.line !== 'number') continue;
      const slot = slotOf(unit.node, main);
      if (slot) out.push({ line: unit.line, top: slot.getBoundingClientRect().top });
    }
    return out;
  }

  /* ================================================================ *
   * Public API
   * ================================================================ */

  class OkuRenderer {
    constructor(opts) {
      opts = opts || {};
      this.host = opts.host || null;
      this.lang = opts.lang || document.documentElement.lang || 'en';
      this.warnings = [];
    }

    async renderFromUrl(url, host) {
      let page;
      const wa = window.__okuWithAuth || ((u) => u);
      // A file:// origin is opaque, so fetch() is blocked cross-origin
      // no matter what sits next to the file. Calling it anyway only
      // buys a browser-level console error before the same fallback
      // runs, so decide up front.
      if (window.location.protocol === 'file:') {
        if (this._renderManifestIndex(url, host)) return;
        this._fail(
          'page-source-unreachable',
          'Opened over file:// with no inlined page. A browser cannot read ' + url +
          ' from a file:// origin — use the dist/standalone/ build, which carries its page inside the HTML.'
        );
        return;
      }
      // Same reasoning as the file:// branch, one step earlier: when the
      // manifest already SAYS this page has no source of its own, the
      // fetch is known to 404 and buys nothing but a red line on the
      // console of every reader who opens the front door of the site.
      // The entry stub is the one page in a tree with `source: null`,
      // and it is also the one page that carries the manifest inline, so
      // the answer is on hand before the request is made.
      if (this._hasNoPageSource(url) && this._renderManifestIndex(url, host)) return;
      // Where the page JSON is: a carried file written beside the site
      // (`sidecar`) is named relative to it, and in-site navigation can
      // change the document's URL before the page lands.
      try { this._sourceUrl = new URL(url, window.location.href).href; } catch (e) { this._sourceUrl = null; }
      try {
        const res = await fetch(wa(url), { cache: 'no-cache' });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        page = await res.json();
      } catch (e) {
        if (this._renderManifestIndex(url, host)) return;
        this._fail('page-fetch-failed', 'Could not load ' + url + ': ' + e.message);
        return;
      }
      this.render(page, host);
    }

    /* The entry stub `oku init` writes has no page source of its own —
     * it exists to be the door into the tree, and carries the site
     * manifest inline for the drawer. Rendering nothing there left the
     * front door of every docs tree blank (plus a fetch error in the
     * console), and the reader had to guess that the Contents button
     * held the actual site. Render the manifest as the page instead.
     *
     * Scoped to the index: on any other page a missing JSON is a real
     * failure and must keep reporting as one. Returns true if it
     * rendered. */
    /* Does the manifest name this page as having no source? Matched by
     * SUFFIX for the same reason the language switch is — a manifest
     * path is relative to the root it was built from, and that root is a
     * different thing in each mode. Absent manifest, absent entry or an
     * entry with a source: answer no and let the fetch decide. */
    _hasNoPageSource(url) {
      const m = okuManifest();
      const pages = (m && Array.isArray(m.pages)) ? m.pages : [];
      if (!pages.length) return false;  // nothing known — let the fetch decide
      const here = String(url || '').replace(/\.json$/, '.html');
      for (const p of pages) {
        if (!p || !p.path) continue;
        const tail = '/' + String(p.path).replace(/\.json$/, '.html');
        if (here === p.path || here.endsWith(tail)) return !p.source;
      }
      // Listed nowhere. A manifest lists every page the build wrote a
      // source for, so a page missing from a manifest that has entries
      // has no source — the entry stub of a tree whose author never
      // wrote an index.md is exactly this, and it is the case the
      // caller has already narrowed to index.json.
      return true;
    }

    /* The front door is drawn in the tree's language, under the tree's
     * name. It used to take its title from the shell's title element,
     * which `oku init` writes in English, and head its list with an
     * English word, so a Turkish tree opened on two English words. The
     * manifest says the language, name and description
     * (`_front_door` in cli.py); the language goes on <html> FIRST,
     * because the string table the kit loads is chosen from it, and the
     * page is drawn once that table is in hand. With no name the title is
     * the word the site tree's own label uses. Returns true if it will
     * render — the drawing itself may wait one table fetch. */
    _renderManifestIndex(url, host) {
      if (!/(^|\/)index\.json$/.test(String(url || ''))) return false;
      const m = okuManifest();
      const pages = (m && Array.isArray(m.pages)) ? m.pages : [];
      const rows = pages.filter((p) => p && p.path && !/(^|\/)index\.html$/.test(p.path));
      if (!rows.length) return false;
      // Summaries are author prose — keep them out of block position so
      // a stray character can't start a markdown construct.
      const esc = (s) => String(s).replace(/[\[\]]/g, '').replace(/\s+/g, ' ').trim();
      const body = rows.map((p) => {
        const title = esc(p.title || p.path);
        const summary = p.summary ? ' — ' + esc(p.summary) : '';
        return '- [' + title + '](' + p.path + ')' + summary;
      }).join('\n');
      const lang = typeof m.lang === 'string' ? m.lang : '';
      if (lang) document.documentElement.lang = lang;
      const draw = () => {
        const word = typeof menuWord === 'function' ? menuWord('Documents') : 'Documents';
        const meta = {};
        if (lang) meta.lang = lang;
        if (typeof m.description === 'string' && m.description) meta.summary = m.description;
        this.render({ k: 'page', t: (typeof m.name === 'string' && m.name) || word, m: meta, b: [body + '\n'] }, host);
      };
      const i18n = window.__okuI18n;
      if (i18n && typeof i18n.load === 'function') i18n.load().then(draw, draw);
      else draw();
      return true;
    }

    render(page, host) {
      page = this._begin(page, host);
      if (!page) return;
      const built = this._build(page);
      const lines = this._unitLines;
      // An editor's preview re-renders on every edit and has no "last
      // visit", so the digests are not computed there.
      const digest = window.__okuHost ? () => null : unitDigest;
      mountedUnits = unitsOf(built).map((node) => ({ node: node, sig: node.outerHTML, line: lines.get(node), hash: digest(node) }));
      this.host.replaceChildren(...built.childNodes);
      this._announce(page);
    }

    /* Re-render the page on screen with a new version of itself, keeping
     * the live node of every block whose markup did not change and the
     * reader's place on the page. For an editor's preview, which hands
     * the page over on every edit: a reload would close every open
     * <details>, forget every table's filter and redraw every diagram.
     *
     * Same contract as render() otherwise — title, language, accent and
     * the carried files are the new page's, and `oku:rendered` fires, so
     * the contents, the rail and the reading aids rebuild. Falls back to
     * render() when nothing has been rendered yet. Returns how many units
     * were kept and how many built, or null for a page it refused (the
     * page on screen is then left as it was, and the warning says why). */
    update(page, host) {
      const live = host || this.host || document.querySelector('main#main-content') || document.querySelector('main') || document.body;
      if (!mountedUnits.length || !live.firstElementChild) {
        this.render(page, live);
        return { kept: 0, built: mountedUnits.length };
      }
      const place = readerPlace(live);
      page = this._begin(page, live);
      if (!page) return null;
      const built = this._build(page);

      const pool = new Map();
      const used = new Set();
      for (const unit of mountedUnits) {
        const slot = slotOf(unit.node, live);
        if (!slot || used.has(slot)) continue;
        used.add(slot);
        if (!pool.has(unit.sig)) pool.set(unit.sig, []);
        pool.get(unit.sig).push(slot);
      }
      const next = [];
      let kept = 0;
      for (const node of unitsOf(built)) {
        const sig = node.outerHTML;
        // From the new build: a kept unit may have moved in the source.
        const line = this._unitLines.get(node);
        const same = pool.get(sig);
        const old = same && same.shift();
        if (old) {
          node.replaceWith(old);
          next.push({ node: old, sig: sig, line: line });
          kept++;
        } else {
          next.push({ node: node, sig: sig, line: line });
        }
      }
      keepDiagramSteps(live, next);
      mountedUnits = next;
      live.replaceChildren(...built.childNodes);
      restorePlace(place);
      this._announce(page);
      return { kept: kept, built: next.length - kept };
    }

    /* Everything render() and update() set before the walk. Returns the
     * page to walk, or null after recording why it cannot be. */
    _begin(page, host) {
      this.host = host || this.host || document.querySelector('main#main-content') || document.querySelector('main') || document.body;
      this.warnings = [];
      __renderTypedBlock = (block) => this._renderTyped(block);
      resetAnchorIds();
      resetDefinitions();

      // v1 → v2 shim. Older pages still on disk (or in other projects
      // sharing this kit) keep rendering — no migrate run required.
      if (page && page.kind === 'page' && !page.k) {
        page = convertV1ToV2(page);
      }

      if (!page || page.k !== 'page') {
        this._fail('schema-mismatch', 'Page root is not { k: "page" }', page);
        return null;
      }

      const meta = page.m || {};
      // The file previews this page carries, keyed by the path as
      // authored. Set before the body is walked: <oku-filepath> reads
      // it in connectedCallback, which fires the moment the element is
      // appended.
      // Set unconditionally: a page reached by in-site navigation must
      // not inherit the previous page's files.
      hydrateCarried(meta, this._sourceUrl || window.location.href);
      window.__okuFiles = meta._files || {};
      // What those files reference in turn, keyed by place in the
      // project, and this page's own place — see __okuFileStore.
      window.__okuFilesMore = meta._files_more || {};
      // And the images those markdown files show, keyed by place too.
      window.__okuFileAssets = meta._file_assets || {};
      // And the rows their tables and charts name by `src`.
      window.__okuFileData = meta._file_data || {};
      window.__okuPageRel = meta._rel || null;
      if (page.t) document.title = page.t;
      if (meta.lang) {
        document.documentElement.lang = meta.lang;
        this.lang = meta.lang;
      }
      // The build stamped the first page's style on <html>; a page drawn in
      // place of it brings its own. With neither a style nor a manifest to
      // ask, what is stamped stands.
      const tree = okuManifest();
      if (window.__okuStyle && (meta.style || tree)) window.__okuStyle.setPage(meta.style, tree && tree.style);
      // Whether figures wait for the reader (__okuFigures), from the
      // page — front matter, else kit.json, resolved by the build. Before
      // the walk, because a figure asks the moment it is connected. A
      // page that says nothing gets what the document had when it
      // loaded, so a page reached in place does not keep its
      // predecessor's choice.
      const root = document.documentElement;
      if (initialLazyFigures === undefined) initialLazyFigures = root.getAttribute('data-oku-lazy-figures');
      const lazyWord = meta.lazy_figures === true ? 'true' : meta.lazy_figures === false ? 'false' : initialLazyFigures;
      if (lazyWord === null) root.removeAttribute('data-oku-lazy-figures');
      else root.setAttribute('data-oku-lazy-figures', lazyWord);
      if (meta.accent) this._applyAccent(meta.accent);
      return page;
    }

    /* The page, built into a detached <main>. Detached so that nothing is
     * connected — and no custom element starts drawing — before every
     * unit's signature has been read (see unitsOf). */
    _build(page) {
      const main = document.createElement('main');
      main.appendChild(this._renderCover(page));

      // The source line each unit starts on, when the page says where its
      // blocks are (`m._lines`, one 1-based line per entry of `b[]`, which
      // `oku preview` writes for an editor). Kept beside the DOM rather
      // than in it: an attribute would put the line in every unit's
      // signature, and one line typed above would make update() rebuild
      // the whole page below it.
      const lineOf = Array.isArray((page.m || {})._lines) ? page.m._lines : null;
      const unitLines = new Map();
      this._unitLines = unitLines;
      const tagNew = (host, before, line) => {
        if (line == null) return;
        for (let el = before ? before.nextElementSibling : host.firstElementChild; el; el = el.nextElementSibling) {
          if (!unitLines.has(el)) unitLines.set(el, line);
        }
      };

      let currentSection = null;
      const openSection = (heading, line) => {
        const section = document.createElement('section');
        if (heading.id) section.id = uniqueAnchorId(heading.id);
        const h2 = document.createElement('h2');
        h2.textContent = heading.title;
        section.appendChild(h2);
        if (line != null) unitLines.set(h2, line);
        main.appendChild(section);
        currentSection = section;
      };
      const target = () => currentSection || main;

      // Definitions are page-scoped: collect (and strip) them from every
      // string first, so a reference resolves against a definition that
      // lives in a later block.
      const blocks = (page.b || []).map(function (b, index) {
        if (typeof b !== 'string') { collectReferenceBlock(b); return { typed: b, index: index }; }
        collectReferenceFences(b);
        const keptAt = [];
        return { text: extractDefinitions(b, keptAt), keptAt: keptAt, index: index };
      });

      // One island stack for the whole walk, so an island that is still
      // open when a block ends keeps taking what follows — including a
      // typed block, which is the case that was silently wrong. `into()`
      // is the open island or, when nothing is open, the current
      // section. A section boundary clears it: `##` ends the run of
      // blocks the renderer emits in one pass, which is also where
      // `oku check` reports an island that never closed, and the two
      // have to draw the line in the same place.
      const openIsland = [];
      const into = () => (openIsland.length ? openIsland[openIsland.length - 1] : target());

      for (const block of blocks) {
        const base = lineOf && typeof lineOf[block.index] === 'number' ? lineOf[block.index] : null;
        if (block.text !== undefined) {
          const parsed = parseMarkdown(block.text);
          const lineFor = (node) => (base == null || node.line == null
            ? null
            : base + (block.keptAt[node.line] != null ? block.keptAt[node.line] : node.line));
          // Walk node-by-node so h2 can open a section mid-string, and emit
          // one node at a time so what each one drew can be given its line.
          let buffer = [];
          const flush = () => {
            for (const node of buffer) {
              const host = target();
              const before = host.lastElementChild;
              emitMarkdown(host, [node], null, openIsland);
              tagNew(host, before, lineFor(node));
            }
            buffer = [];
          };
          for (const node of parsed) {
            if (node.k === 'heading' && node.level === 2) {
              flush();
              openIsland.length = 0;
              openSection(node, lineFor(node));
            } else {
              buffer.push(node);
            }
          }
          flush();
        } else if (block.typed && typeof block.typed === 'object') {
          const el = this._renderTyped(block.typed);
          if (el) {
            into().appendChild(el);
            if (!openIsland.length && base != null) unitLines.set(el, base);
          }
        }
      }

      finishReferences(main);
      const notes = renderFootnoteSection();
      if (notes) main.appendChild(notes);
      resolveXrefs(main);
      this._markChanges(page, unitLines);
      return main;
    }

    /* Change marks. A page built with `oku build --changes-since <rev>`
     * carries `m._changes.ranges`, the source lines that differ from that
     * revision (compared block by block with whitespace normalised, so a
     * reflowed paragraph is not a change), and `m._lines`, where each of
     * its blocks starts. A unit's identity is the span of source lines it
     * was built from — from its own first line to the line before the
     * next unit's — which is the same on every build of the same file,
     * and a unit whose span holds a changed line is marked. Nothing here
     * runs on a page built without the flag. */
    _markChanges(page, unitLines) {
      const ch = (page.m || {})._changes;
      if (!ch || !Array.isArray(ch.ranges) || !ch.ranges.length || !unitLines.size) return;
      const starts = Array.from(new Set(unitLines.values())).sort((a, b) => a - b);
      unitLines.forEach((line, el) => {
        const next = starts.find((x) => x > line);
        const end = next === undefined ? Infinity : next - 1;
        if (ch.ranges.some((r) => Array.isArray(r) && r[0] <= end && r[1] >= line)) {
          el.setAttribute('data-oku-changed', '');
        }
      });
    }

    _announce(page) {
      if (this.warnings.length) {
        window.dispatchEvent(new CustomEvent('oku:warnings', { detail: this.warnings }));
      }
      // An event is only observable by a listener that was already
      // attached. Anything arriving after the walk — a late subsystem, a
      // test, a consumer script — has no way to ask whether rendering
      // happened, so it waits a fixed number of milliseconds instead and
      // becomes load-dependent. The flag makes the state readable at any
      // time; the event still fires for anyone who wants the moment.
      window.__okuRendered = true;
      // `units`: each block on the page with its digest (unitDigest), for
      // the "since you last read" marks. update() carries none.
      const units = mountedUnits.filter((u) => u.hash).map((u) => ({ node: u.node, hash: u.hash }));
      window.dispatchEvent(new CustomEvent('oku:rendered', { detail: { page: page, units: units } }));
    }

    /* -------------------------------------------------------------- *
     * Cover
     * -------------------------------------------------------------- */

    _renderCover(page) {
      const cover = document.createElement('header');
      cover.className = 'cover';
      const meta = page.m || {};
      if (meta.eyebrow) {
        const eb = document.createElement('div');
        eb.className = 'eyebrow';
        eb.textContent = meta.eyebrow;
        cover.appendChild(eb);
      }
      const h1 = document.createElement('h1');
      h1.textContent = page.t || '';
      cover.appendChild(h1);
      // `summary` is the one line the author always writes — it feeds the
      // nav, the page list and the search result. Authors were also
      // copying it verbatim into `subtitle` to fill the cover (three of
      // this repo's own pages carried the identical sentence in both
      // fields). Falling back removes the duplicate field without
      // removing the cover line it was there to produce.
      const subtitle = meta.subtitle || meta.summary;
      if (subtitle) {
        const sub = document.createElement('p');
        sub.className = 'subtitle';
        sub.textContent = subtitle;
        cover.appendChild(sub);
      }
      const metaParts = [];
      if (meta.date) metaParts.push(meta.date);
      if (meta.audience) metaParts.push(meta.audience);
      if (meta.read_time) metaParts.push(meta.read_time);
      if (metaParts.length) {
        const m = document.createElement('div');
        m.className = 'meta';
        m.textContent = metaParts.join(' · ');
        cover.appendChild(m);
      }
      // Two hand-maintained dates that are usually the same one. When
      // they agree, `date` has already said it — printing "Last updated"
      // underneath in a second style says nothing and looks like drift.
      if (meta.updated && meta.updated !== meta.date) {
        const u = document.createElement('div');
        u.className = 'meta meta-updated';
        // Composed, so it cannot be matched as a whole string later —
        // it carries its template for the localize pass to rebuild.
        u.setAttribute('data-oku-t', 'Last updated {0}');
        u.setAttribute('data-oku-t0', meta.updated);
        u.textContent = (typeof okuT === 'function')
          ? okuT('Last updated {0}', meta.updated)
          : 'Last updated ' + meta.updated;
        cover.appendChild(u);
      }
      const facts = factsList(coverFacts(meta.facts));
      if (facts) cover.appendChild(facts);
      // A title on its own does not need a 156px tinted panel to sit in.
      if (cover.children.length === 1) cover.classList.add('cover-bare');
      return cover;
    }

    /* -------------------------------------------------------------- *
     * Typed primitives
     * -------------------------------------------------------------- */

    _renderTyped(block) {
      if (!block || !block.k) return this._unknown(block);
      const carried = viewedData(block);
      if (carried && carried.fill) {
        // The rule carry_data_files applies: what the author wrote wins.
        Object.keys(carried.fill).forEach((key) => {
          if (key === 'headers' && Array.isArray(block.headers)) return;
          if (block[key] === undefined) block[key] = carried.fill[key];
        });
      } else if (carried) {
        const why = DATA_NOT_CARRIED[carried.error] || 'the page that opened this file did not carry it';
        this._warn('data-not-carried', '"' + block.src + '" could not be read: ' + why + '.', block);
        const card = document.createElement('div');
        card.className = 'okd-error-card okt-block-error';
        const head = document.createElement('div');
        head.className = 'okd-error-head';
        const code = document.createElement('code');
        code.textContent = block.src;
        head.appendChild(code);
        head.appendChild(document.createTextNode(' ' + viewedWord('could not be read.')));
        const msg = document.createElement('div');
        msg.className = 'okd-error-msg';
        // Built when a reader opens the file, after the localize pass, so
        // each kit word is looked up here rather than left to that pass.
        msg.textContent = viewedWord('The rows this block names are in a file the page did not carry: {0}.', viewedWord(why))
          + ' ' + viewedWord('`oku check` on the file says more.');
        card.appendChild(head);
        card.appendChild(msg);
        return card;
      }
      // Contract check BEFORE rendering. Without it a payload the
      // renderer cannot read degrades instead of failing: a step flow
      // written with `title`/`detail` drew four cards containing the
      // numerals 1-4 and nothing else, and a KPI grid written with
      // `value`/`note` printed the literal string "undefined" into a
      // delivered document. Both passed a "did it draw anything" test.
      // The contract mirrors the schema's `required` lists, and
      // test_renderer_contract.py fails if the two drift.
      const missing = this._contractViolation(block);
      if (missing) {
        this._warn('block-contract', 'Block "' + block.k + '" is missing ' + missing, block);
        return this._blockError(block, missing);
      }
      let el;
      switch (block.k) {
        case 'diagram':        el = this._renderDiagram(block); break;
        case 'math':           el = this._renderMath(block); break;
        case 'code':           el = this._renderCode(block); break;
        case 'annotated-code': el = this._renderAnnotatedCode(block); break;
        case 'live-snippet':   el = this._renderLiveSnippet(block); break;
        case 'table':          el = this._renderTable(block); break;
        case 'kpi-grid':       el = this._renderKpiGrid(block); break;
        case 'step-flow':      el = this._renderStepFlow(block); break;
        case 'timeline':       el = this._renderTimeline(block); break;
        case 'compare-grid':   el = this._renderCompareGrid(block); break;
        case 'chart':          el = this._renderChart(block); break;
        case 'chart-grid':     el = this._renderChartGrid(block); break;
        case 'example':        el = this._renderExample(block); break;
        case 'insight':        el = this._renderInsight(block); break;
        case 'copy':           el = this._renderCopy(block); break;
        case 'info-tip':       el = this._renderInfoTip(block); break;
        case 'references':     el = this._renderReferences(block); break;
        case 'image':          el = this._renderImage(block); break;
        case 'svg':            el = this._renderSvg(block); break;
        default:               el = this._unknown(block); break;
      }
      // A KNOWN kind carrying a payload the renderer cannot read used
      // to produce an element with nothing in it — a band of white
      // space in a published document, with no console warning and no
      // clue in the page about which block it was. Three blocks on one
      // real page failed this way (a table written with `columns` +
      // keyed rows, a step flow written with `title`/`detail`) and the
      // page shipped. An empty typed block is always a defect: every
      // primitive here exists to draw something.
      if (el && !this._hasVisibleContent(el)) {
        this._warn('empty-block', 'Block "' + block.k + '" rendered nothing — check its payload against the schema.', block);
        return this._blockError(block);
      }
      return numberFigure(block, el);
    }

    /* Which fields a typed block must carry for its renderer to have
       anything to read. Mirrors the `required` arrays in
       kit/schema/page.schema.json — kept as a literal here because the
       renderer must not depend on fetching the schema at runtime, and
       kept honest by a test that compares the two files.
       `items` names an array property and what each element needs. */
    _contractViolation(block) {
      const C = OkuRenderer.BLOCK_CONTRACT[block.k];
      if (!C) return null;
      for (const key of (C.required || [])) {
        if (block[key] === undefined || block[key] === null) return '`' + key + '`';
      }
      for (const [field, keys] of Object.entries(C.items || {})) {
        const arr = block[field];
        if (!Array.isArray(arr)) continue;
        for (const item of arr) {
          if (!item || typeof item !== 'object') continue;
          for (const key of keys) {
            if (item[key] === undefined || item[key] === null) {
              return '`' + key + '` on an entry of `' + field + '`';
            }
          }
        }
      }
      return null;
    }

    /* Cheap "did this draw anything" test: any text, or any element
       that paints on its own (svg / img / canvas / a custom element
       that fills itself in later). Deliberately generous — the point is
       to catch a block that produced NOTHING, not to police sparse
       ones. */
    _hasVisibleContent(el) {
      if (!el) return false;
      if ((el.textContent || '').trim()) return true;
      return !!el.querySelector('svg, img, canvas, oku-chart, oku-diagram, oku-snippet, oku-annotated-code, input, td, th, li');
    }

    /* The same in-page error card a broken diagram gets. An author sees
       the problem where the block should have been, which is the only
       place they are looking. */
    _blockError(block, missing) {
      const card = document.createElement('div');
      card.className = 'okd-error-card okt-block-error';
      const head = document.createElement('div');
      head.className = 'okd-error-head';
      const kind = document.createElement('strong');
      kind.textContent = String(block.k);   // textContent, not innerHTML: `k` is authored input
      head.appendChild(kind);
      head.appendChild(document.createTextNode(missing ? ' is missing a required field' : ' rendered nothing'));
      card.appendChild(head);
      const msg = document.createElement('div');
      msg.className = 'okd-error-msg';
      const keys = Object.keys(block).filter(k => k !== 'k');
      msg.textContent =
        (missing ? 'Needs ' + missing + '. ' : '') +
        'The payload carries ' + (keys.length ? keys.map(k => '`' + k + '`').join(', ') : 'no fields') +
        '. Run `oku check` — the schema names the fields this block needs.';
      card.appendChild(msg);
      return card;
    }

    _renderInfoTip(block) {
      const det = document.createElement('details');
      det.className = 'info-tip';
      if (block.open) det.setAttribute('open', '');
      const sum = document.createElement('summary');
      parseInline(block.summary || '', sum);
      det.appendChild(sum);
      for (const sub of (block.content || [])) {
        // Three shapes reach here and only one of them is v1. The
        // markdown pipeline emits bare strings for prose and `k`-keyed
        // objects for typed blocks, and `convertV1Block` returns null
        // for both — so converting every item unconditionally discarded
        // everything an author could write in markdown and left a
        // <details> holding only its <summary>. Convert what is v1;
        // pass the rest through.
        const item = (sub && typeof sub === 'object' && sub.kind && !sub.k)
          ? convertV1Block(sub)
          : sub;
        if (item == null) continue;
        if (typeof item === 'string') {
          emitMarkdown(det, parseMarkdown(item), null);
        } else if (typeof item === 'object') {
          const el = this._renderTyped(item);
          if (el) det.appendChild(el);
        }
      }
      // The generic empty-block guard cannot see this one: a disclosure
      // that dropped its whole body still paints its summary, so
      // `_hasVisibleContent` passes and the page ships a box that opens
      // onto nothing. Content that was given and did not arrive is the
      // same defect as a block that drew nothing, and gets the same card.
      if ((block.content || []).length && det.childElementCount < 2) {
        this._warn('empty-block', 'Block "info-tip" dropped its content — nothing rendered inside the disclosure.', block);
        return this._blockError(block);
      }
      return det;
    }

    _renderImage(block) {
      const fig = document.createElement('figure');
      fig.className = 'okt-figure';
      const img = document.createElement('img');
      img.src = block.src || '';
      img.alt = block.alt || '';
      img.loading = 'lazy';
      if (block.width != null) {
        img.style.maxWidth = typeof block.width === 'number' ? block.width + 'px' : String(block.width);
      }
      fig.appendChild(img);
      if (block.caption) {
        const cap = document.createElement('figcaption');
        parseInline(block.caption, cap);
        fig.appendChild(cap);
      }
      return fig;
    }

    _renderSvg(block) {
      const fig = document.createElement('figure');
      fig.className = 'okt-figure okt-svg';
      const holder = document.createElement('div');
      holder.className = 'okt-svg-holder';
      if (block.label) {
        holder.setAttribute('role', 'img');
        holder.setAttribute('aria-label', block.label);
      }
      // Author-trusted inline SVG (same trust model as diagram / HTML
      // islands). Scripts stripped defensively — illustrations never need them.
      holder.innerHTML = String(block.src || '').replace(/<script[\s\S]*?<\/script\s*>/gi, '');
      fig.appendChild(holder);
      if (block.caption) {
        const cap = document.createElement('figcaption');
        parseInline(block.caption, cap);
        fig.appendChild(cap);
      }
      return fig;
    }

    _renderReferences(block) {
      const ol = document.createElement('ol');
      ol.className = 'okt-references';
      (block.items || []).forEach((it) => {
        // A second entry under one id is the first one's; the check says so.
        if (!it || typeof it.id !== 'string' || __refDrawn.has(it.id)) return;
        __refDrawn.add(it.id);
        ol.appendChild(renderReferenceItem(it));
      });
      return ol;
    }

    _renderMath(block) {
      return mathElement(String(block.tex || ''), true);
    }

    _renderDiagram(block) {
      const el = document.createElement('oku-diagram');
      if (block.caption) el.setAttribute('caption', block.caption);
      const src = document.createElement('script');
      src.type = 'text/x-mermaid';
      src.textContent = block.src || '';
      el.appendChild(src);
      // A list, so the sentences read in order wherever the diagram does
      // not draw; the element makes its step buttons of it.
      if (Array.isArray(block.steps) && block.steps.length) {
        const ol = document.createElement('ol');
        ol.className = 'okd-steps-list';
        block.steps.forEach((step) => {
          if (!step || typeof step !== 'object') return;
          const li = document.createElement('li');
          li.setAttribute('data-path', JSON.stringify(Array.isArray(step.path) ? step.path : []));
          parseInline(String(step.text || ''), li);
          ol.appendChild(li);
        });
        el.appendChild(ol);
      }
      return el;
    }

    _renderCode(block) {
      return codePre(block);
    }

    _renderAnnotatedCode(block) {
      const el = document.createElement('oku-annotated-code');
      if (block.lang) el.setAttribute('language', block.lang);
      if (block.title) el.setAttribute('file', block.title);
      if (block.marks) el.setAttribute('marks', block.marks);
      if (block.diff) el.setAttribute('diff', '');
      if (block.notes === 'under') el.setAttribute('notes', 'under');
      const src = document.createElement('script');
      src.setAttribute('type', 'text/x-code');
      src.textContent = block.src || '';
      el.appendChild(src);
      if (Array.isArray(block.annotations) && block.annotations.length) {
        const data = document.createElement('script');
        data.setAttribute('type', 'application/json');
        data.textContent = JSON.stringify(block.annotations);
        el.appendChild(data);
      }
      return el;
    }

    _renderLiveSnippet(block) {
      const el = document.createElement('oku-snippet');
      if (block.label) el.setAttribute('label', block.label);
      el.setAttribute('language', block.lang || 'html-css-js');
      const src = document.createElement('script');
      src.type = 'text/plain';
      src.textContent = block.src || '';
      el.appendChild(src);
      return el;
    }

    _renderKpiGrid(block) {
      // Optional per-tile icon turns a wall of numbers into a scannable
      // spec sheet — the eye jumps straight to the right metric instead of
      // reading every label. Curated semantic set (24x24, stroke); an
      // unknown or absent name simply renders no icon (back-compatible).
      const ICONS = {
        weight: '<path d="M8 8a4 4 0 0 1 8 0"/><path d="M5 8h14l-1.3 11.1a1 1 0 0 1-1 .9H7.3a1 1 0 0 1-1-.9z"/>',
        wind: '<path d="M3 8h10a2.5 2.5 0 1 0-2.5-2.5"/><path d="M3 12h15a2.5 2.5 0 1 1-2.5 2.5"/><path d="M3 16h7a2 2 0 1 1-2 2"/>',
        range: '<path d="M4.5 9a8 8 0 0 1 15 0"/><path d="M7.5 11a4.5 4.5 0 0 1 9 0"/><circle cx="12" cy="13" r="1.6" fill="currentColor" stroke="none"/><path d="M12 14.5V20"/>',
        globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
        clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7.5V12l3.5 2"/>',
        light: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
        camera: '<circle cx="12" cy="12" r="9"/><path d="M14.3 9.6 21 9"/><path d="M16.3 14.4 19.5 18"/><path d="M9.7 14.4 6.5 21"/><path d="M9.7 9.6 3 9"/><path d="M14.3 9.6 7.7 14.4"/>',
        resolution: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/>',
        sensor: '<rect x="7" y="7" width="10" height="10" rx="1.5"/><path d="M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4"/>',
        film: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>',
        iso: '<path d="M4 18a8 8 0 1 1 16 0"/><path d="M12 18l4.5-5"/><circle cx="12" cy="18" r="1.6" fill="currentColor" stroke="none"/>',
        contrast: '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 0 0 18z" fill="currentColor" stroke="none"/>',
        data: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
        battery: '<rect x="2" y="7" width="17" height="10" rx="2"/><path d="M22 10.5v3"/><path d="M5.5 10.5v3M9 10.5v3M12.5 10.5v3"/>',
        audio: '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16 9a3 3 0 0 1 0 6"/><path d="M18.5 7a6 6 0 0 1 0 10"/>',
        list: '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 5.2 5.2 6.4 7.4 4.2M4 11.2l1.2 1.2L7.4 10.2M4 17.2l1.2 1.2L7.4 16.2"/>',
        chart: '<path d="M3 21h18"/><path d="M6 21V11M11 21V5M16 21v-7"/>',
        users: '<circle cx="9" cy="8" r="3.2"/><path d="M3.5 20a5.5 5.5 0 0 1 11 0"/><path d="M16 5.5a3.2 3.2 0 0 1 0 6M17.5 20a5.5 5.5 0 0 0-3-4.9"/>',
        percent: '<path d="M19 5 5 19"/><circle cx="7.5" cy="7.5" r="2.3"/><circle cx="16.5" cy="16.5" r="2.3"/>',
        eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="3"/>',
        file: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>'
      };
      const grid = document.createElement('div');
      grid.className = 'kpi-grid';
      for (const tile of (block.tiles || [])) {
        const k = document.createElement('div');
        k.className = 'kpi';
        const inner = tile.icon && ICONS[tile.icon];
        if (inner) {
          const ico = document.createElement('div');
          ico.className = 'kpi-icon';
          ico.innerHTML = '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + inner + '</svg>';
          k.appendChild(ico);
        }
        const num = document.createElement('div');
        num.className = 'num';
        num.textContent = String(tile.num);
        k.appendChild(num);
        const lab = document.createElement('div');
        lab.className = 'label';
        lab.textContent = tile.label || '';
        k.appendChild(lab);
        grid.appendChild(k);
      }
      return grid;
    }

    _renderStepFlow(block) {
      const wrap = document.createElement('div');
      // ordered (default): numbered single-column flow. ordered:false: an
      // unordered 2-up grid of link cards (navigation / parallel options)
      // with no step numerals — a numeral here reads as a sequence the
      // items don't have.
      const ordered = block.ordered !== false;
      wrap.className = 'step-cards' + (ordered ? '' : ' step-cards-grid');
      (block.steps || []).forEach((s, i) => {
        const href = s.href ? linkHref(s.href) : null;
        const card = document.createElement(href ? 'a' : 'div');
        card.className = 'step-card' + (href ? ' step-card-link' : '');
        if (href) {
          card.setAttribute('href', href);
          if (/^https?:/i.test(href)) {
            card.setAttribute('target', '_blank');
            card.setAttribute('rel', 'noopener');
          }
        }
        if (ordered) {
          const num = document.createElement('span');
          num.className = 'step-num';
          num.textContent = String(i + 1);
          card.appendChild(num);
        }
        const body = document.createElement('div');
        const h = document.createElement('p');
        h.className = 'okt-card-title';
        h.textContent = s.t || '';
        body.appendChild(h);
        if (s.meta) {
          const m = document.createElement('div');
          m.className = 'step-meta';
          m.textContent = s.meta;
          body.appendChild(m);
        }
        if (s.b !== undefined && s.b !== '') {
          const sub = parseMarkdown(s.b);
          emitMarkdown(body, sub, null);
        }
        card.appendChild(body);
        wrap.appendChild(card);
      });
      return wrap;
    }

    /* An ordered sequence where each entry carries a state. The rail is
       drawn by CSS (one ::before on the list, one per item), so the DOM
       here is just the reading order — nothing to keep in sync, and the
       page can be read with the stylesheet off. */
    _renderTimeline(block) {
      const STATUSES = ['note', 'done', 'open', 'dropped'];
      const list = document.createElement('ol');
      list.className = 'okt-timeline';
      (block.events || []).forEach((e) => {
        const item = document.createElement('li');
        const status = STATUSES.indexOf(e.status) === -1 ? 'note' : e.status;
        item.className = 'okt-tl-item okt-tl-' + status;
        const head = document.createElement('div');
        head.className = 'okt-tl-head';
        if (e.label) {
          const chip = document.createElement('span');
          chip.className = 'okt-tl-chip';
          chip.textContent = e.label;
          head.appendChild(chip);
        }
        const title = document.createElement('span');
        title.className = 'okt-tl-title';
        parseInline(e.t || '', title);
        head.appendChild(title);
        item.appendChild(head);
        if (e.b !== undefined && e.b !== '') {
          const body = document.createElement('div');
          body.className = 'okt-tl-body';
          emitMarkdown(body, parseMarkdown(e.b), null);
          item.appendChild(body);
        }
        list.appendChild(item);
      });
      return list;
    }

    _renderCompareGrid(block) {
      // Verdict icon makes each card scannable at a glance (traffic-light
      // read) instead of a uniform pile of text. good/bad get check/cross,
      // warn/caution an alert triangle; neutral gets a quiet judgment-free
      // ring (used for informational peer cards like "ISO" / "GNSS" where a
      // warning glyph would be a false alarm). Coloured by verdict in CSS.
      const ICONS = {
        good: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
        bad: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>',
        warn: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4M12 17h.01"/></svg>',
        accent: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>',
        neutral: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/></svg>'
      };
      const iconFor = (k) => {
        if (k === 'good' || k === 'success' || k === 'in') return ICONS.good;
        if (k === 'bad' || k === 'danger' || k === 'fail') return ICONS.bad;
        if (k === 'warn' || k === 'caution' || k === 'warning') return ICONS.warn;
        if (k === 'accent' || k === 'note' || k === 'info' || k === 'tip') return ICONS.accent;
        return ICONS.neutral;
      };
      const grid = document.createElement('div');
      grid.className = 'compare-grid';
      // Opt-in: a card linking to a figure on this page shows that
      // figure's silhouette. chrome.js does the cloning on oku:rendered,
      // when every figure it might copy has been drawn.
      if (block.preview) grid.setAttribute('data-oku-preview', '1');
      for (const c of (block.cards || [])) {
        const href = c.href ? linkHref(c.href) : null;
        const card = document.createElement(href ? 'a' : 'div');
        const styleKey = c.accent || c.verdict || 'neutral';
        card.className = 'compare-card ' + styleKey + (href ? ' compare-card-link' : '');
        if (href) card.setAttribute('href', href);
        if (c.t) {
          const head = document.createElement('div');
          head.className = 'compare-card-head';
          const ico = document.createElement('span');
          ico.className = 'compare-card-icon';
          ico.innerHTML = iconFor(styleKey);
          const h = document.createElement('p');
          h.className = 'okt-card-title';
          h.textContent = c.t;
          head.appendChild(ico);
          head.appendChild(h);
          card.appendChild(head);
        }
        if (c.b) {
          const sub = parseMarkdown(c.b);
          emitMarkdown(card, sub, null);
        }
        grid.appendChild(card);
      }
      return grid;
    }

/* A region the reader is meant to take away.
     *
     * With `before` it reads as a replacement, and the two regions have
     * different jobs — which is why their controls differ. You copy the
     * OLD text to find it, and search takes plain text, so that region
     * has exactly one button. You copy the NEW text to paste it, so the
     * format choice lives there and only there.
     *
     * The three formats all come from `b`, the markdown source, which
     * travels in a `<script type="text/x-md">` beside the rendering.
     * chrome.js re-renders it at click time; see wireCopyRegions. */
    _renderCopy(block) {
      const FORMATS = ['rich', 'markdown', 'plain'];
      const LABEL = { rich: 'Rich', markdown: 'Markdown', plain: 'Plain' };
      const FULL = {
        rich: 'Copy as rich text',
        markdown: 'Copy as Markdown',
        plain: 'Copy as plain text',
      };
      const wrap = document.createElement('div');
      wrap.className = 'okt-copy';

      const wanted = Array.isArray(block.formats) && block.formats.length ? block.formats : FORMATS;
      // Canonical order, whatever order the author listed them in: the
      // buttons sit in the same places on every region of every page.
      const offered = FORMATS.filter((f) => wanted.indexOf(f) >= 0);

      if (block.t) {
        const head = document.createElement('div');
        head.className = 'okt-copy-head';
        parseInline(block.t, head);
        wrap.appendChild(head);
      }

      const hasBefore = typeof block.before === 'string' && block.before.trim() !== '';

      const region = (variant, src, role, formats) => {
        const sec = document.createElement('div');
        sec.className = 'okt-copy-region okt-copy-' + variant;

        const bar = document.createElement('div');
        bar.className = 'okt-copy-bar';
        if (role) {
          const lb = document.createElement('span');
          lb.className = 'okt-copy-role';
          lb.textContent = role;
          bar.appendChild(lb);
        }
        const actions = document.createElement('span');
        actions.className = 'okt-copy-actions';
        for (const f of formats) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'okt-copy-btn';
          btn.setAttribute('data-copy-format', f);
          btn.title = FULL[f];
          btn.setAttribute('aria-label', FULL[f]);
          // The label is its own element because the string table only
          // rewrites a LEAF, and chrome.js prepends the icon into this
          // button — after which the button has an element child and
          // its text would stop being translated on a translated page.
          const lab = document.createElement('span');
          lab.className = 'okt-copy-label';
          // One button means the format is not a choice, so naming it
          // on the face of the button is chrome with nothing to say.
          lab.textContent = formats.length > 1 ? LABEL[f] : 'Copy';
          btn.appendChild(lab);
          actions.appendChild(btn);
        }
        bar.appendChild(actions);
        sec.appendChild(bar);

        const body = document.createElement('div');
        body.className = 'okt-copy-body';
        // The content is quoted verbatim, so the kit's own string table
        // must not rewrite a paragraph that happens to read `Copy`.
        body.setAttribute('data-oku-verbatim', '');
        emitMarkdown(body, parseMarkdown(src), null);
        sec.appendChild(body);

        const holder = document.createElement('script');
        holder.type = 'text/x-md';
        holder.textContent = src;
        sec.appendChild(holder);
        return { sec: sec, body: body };
      };

      let oldRegion = null;
      if (hasBefore) {
        // Plain text only, always: this region exists to be found, and
        // Cmd+F does not take rich text.
        oldRegion = region('was', block.before, 'Replace', ['plain']);
        wrap.appendChild(oldRegion.sec);
      }
      const newRegion = region('now', block.b || '', hasBefore ? 'With' : '', offered);
      wrap.appendChild(newRegion.sec);

      if (hasBefore && block.diff !== false) {
        diffCopyRegions(oldRegion.body, newRegion.body);
        wrap.classList.add('okt-copy-diffed');
      }
      return wrap;
    }

    _renderInsight(block) {
      const ins = document.createElement('aside');
      ins.className = 'insight';
      if (block.b) {
        const sub = parseMarkdown(block.b);
        emitMarkdown(ins, sub, null);
      }
      return ins;
    }

    _renderExample(block) {
      const wrap = document.createElement('div');
      wrap.className = 'example-pair';
      if (block.t) {
        const t = document.createElement('div');
        t.className = 'example-title';
        t.textContent = block.t;
        wrap.appendChild(t);
      }
      const codeCol = document.createElement('div');
      codeCol.className = 'example-code';
      // `data-oku-t` is what puts a kit-composed word inside the
      // localize walk when its element carries none of the kit's class
      // prefixes — this pair sat outside it, so a Turkish reference page
      // headed all 84 of its example columns in English with the table
      // holding both words the whole time.
      const codeLbl = document.createElement('div');
      codeLbl.className = 'example-col-label';
      codeLbl.setAttribute('data-oku-t', 'Code');
      codeLbl.textContent = 'Code';
      codeCol.appendChild(codeLbl);
      if (block.code) codeCol.appendChild(this._renderCode(block.code));
      const outputCol = document.createElement('div');
      outputCol.className = 'example-output';
      const outputLbl = document.createElement('div');
      outputLbl.className = 'example-col-label';
      outputLbl.setAttribute('data-oku-t', 'Output');
      outputLbl.textContent = 'Output';
      outputCol.appendChild(outputLbl);
      if (typeof block.output === 'string') {
        const sub = parseMarkdown(block.output);
        emitMarkdown(outputCol, sub, null);
      } else if (block.output) {
        const outputEl = this._renderTyped(block.output);
        if (outputEl) outputCol.appendChild(outputEl);
      }
      // Output first: the pair is one column, and the rendered block is
      // what the reader came to see, so it leads and its source follows.
      wrap.appendChild(outputCol);
      wrap.appendChild(codeCol);
      return wrap;
    }

    /* -------------------------------------------------------------- *
     * Table (typed, sortable/filterable form)
     * -------------------------------------------------------------- */

    _renderTable(block) {
      const table = document.createElement('table');
      if (block.view) table.setAttribute('data-default-view', block.view);
      const headers = block.headers || [];
      const headerField = (key) => headers.map(h =>
        h && typeof h === 'object' && !Array.isArray(h) ? h[key] : undefined
      );
      const wrapColumn = headerField('wrap').map(w => w === true);
      const alignColumn = headerField('align');
      // Per-column value→verdict map. A matching cell renders as a coloured
      // status pill; its td.textContent stays the bare value so sort /
      // filter / group / board all read it unchanged.
      const statusColumn = headers.map(h =>
        (h && typeof h === 'object' && !Array.isArray(h) && h.status && typeof h.status === 'object')
          ? h.status : null
      );
      const STATUS_VERDICT = {
        good: 'good', success: 'good', ok: 'good', pass: 'good',
        warn: 'warn', warning: 'warn', caution: 'warn',
        bad: 'bad', danger: 'bad', fail: 'bad', error: 'bad',
        info: 'info', accent: 'info', tip: 'info',
        neutral: 'neutral',
      };
      if (headers.length) {
        const thead = document.createElement('thead');
        const tr = document.createElement('tr');
        for (const h of headers) {
          const th = document.createElement('th');
          if (h && typeof h === 'object' && !Array.isArray(h)) {
            if (h.filter === 'chips') {
              th.setAttribute('data-filter', 'chips');
              if (Array.isArray(h.values)) th.setAttribute('data-values', h.values.join('|'));
            }
            if (Array.isArray(h.boardOrder) && h.boardOrder.length) {
              th.setAttribute('data-board-order', h.boardOrder.join('|'));
            }
            if (h.wrap === true) th.setAttribute('data-wrap', '1');
            if (h.align) th.style.textAlign = h.align;
            parseInline(h.label || '', th);
          } else {
            parseInline(String(h == null ? '' : h), th);
          }
          tr.appendChild(th);
        }
        thead.appendChild(tr);
        table.appendChild(thead);
      }
      const tbody = document.createElement('tbody');
      const cellCount = headers.length || 1;

      const renderCell = (cell, colIdx) => {
        const td = document.createElement('td');
        if (wrapColumn[colIdx]) td.setAttribute('data-wrap', '1');
        const statusMap = statusColumn[colIdx];
        if (cell && typeof cell === 'object' && !Array.isArray(cell) && Array.isArray(cell.values)) {
          td.setAttribute('data-values', cell.values.join('|'));
          parseInline(cell.value != null ? cell.value : cell.values.join(', '), td);
        } else if (statusMap && typeof cell === 'string' &&
                   Object.prototype.hasOwnProperty.call(statusMap, cell.trim())) {
          const verdict = STATUS_VERDICT[String(statusMap[cell.trim()]).toLowerCase()] || 'neutral';
          const chip = document.createElement('span');
          chip.className = 'okt-status okt-status-' + verdict;
          chip.textContent = cell;          // textContent === value: sort/filter unaffected
          td.appendChild(chip);
        } else if (Array.isArray(cell)) {
          td.textContent = cell.map(numText).join(' ');
        } else {
          // A number is its own text, as `_stringify_table_numbers` has it.
          parseInline(typeof cell === 'string' ? cell : typeof cell === 'number' ? String(cell) : '', td);
        }
        if (alignColumn[colIdx]) td.style.textAlign = alignColumn[colIdx];
        return td;
      };

      const renderRow = (row) => {
        const tr = document.createElement('tr');
        // Through linkHref like every other link: the click listener
        // holds the value in a closure, out of reach of any later pass.
        const rowHref = row && typeof row === 'object' && !Array.isArray(row) && row.href ? linkHref(row.href) : null;
        if (rowHref) {
          tr.setAttribute('data-href', rowHref);
          tr.style.cursor = 'pointer';
          tr.addEventListener('click', () => { window.location.href = rowHref; });
        }
        const cells = (row && row.cells) || row;
        for (let ci = 0; ci < cells.length; ci++) {
          tr.appendChild(renderCell(cells[ci], ci));
        }
        tbody.appendChild(tr);
      };

      const renderGroupHeader = (title) => {
        const tr = document.createElement('tr');
        tr.className = 'group';
        const th = document.createElement('th');
        th.colSpan = cellCount;
        parseInline(title || '', th);
        tr.appendChild(th);
        tbody.appendChild(tr);
      };

      if (Array.isArray(block.groups) && block.groups.length) {
        for (const g of block.groups) {
          if (g.t) renderGroupHeader(g.t);
          for (const row of (g.rows || [])) renderRow(row);
        }
      } else {
        for (const row of (block.rows || [])) renderRow(row);
      }
      table.appendChild(tbody);
      typeColumns(table, { show: headerField('show'), align: alignColumn, plain: block.types === false });
      return table;
    }

    /* -------------------------------------------------------------- *
     * Chart family — unchanged dispatch, key renames only
     * -------------------------------------------------------------- */

    _normaliseChartData(block) {
      if (!block || !Array.isArray(block.data) || !block.data.length) return block;
      const enc = block.encoding || {};
      const xField     = enc.x     || 'x';
      const yField     = enc.y     || 'y';
      const colorField = enc.color || null;
      const sizeField  = enc.size  || null;
      const labelField = enc.label || null;
      const cartesian = /^(plot|scatter|line|area|bubble|quadrant)$/i.test(String(block.type || ''));
      if (!cartesian) return block;
      const series = new Map();
      block.data.forEach((rec) => {
        const seriesKey = colorField ? String(rec[colorField] ?? '') : '__default';
        if (!series.has(seriesKey)) {
          // No colour: the ramp separates them. A status colour here said
          // "good" and "at risk" about the second and third category.
          series.set(seriesKey, { label: colorField ? seriesKey : (block.title || ''), data: [] });
        }
        // A date stays as written: chrome.js reads it as a time.
        const xv = rec[xField];
        const point = { x: typeof xv === 'string' && /^\d{4}-\d{2}(-|$)/.test(xv.trim()) ? xv : +xv, y: +rec[yField] };
        if (sizeField  && rec[sizeField]  != null) point.size  = +rec[sizeField];
        if (labelField && rec[labelField] != null) point.label = String(rec[labelField]);
        if (rec.lo != null && rec.hi != null) { point.lo = +rec.lo; point.hi = +rec.hi; }
        series.get(seriesKey).data.push(point);
      });
      const out = Object.assign({}, block);
      out.series = Array.from(series.values());
      delete out.data;
      delete out.encoding;
      return out;
    }

    _normaliseChartType(block) {
      block = this._normaliseChartData(block);
      const out = Object.assign({}, block || {});
      const t = String(out.type || 'scatter').toLowerCase();
      if (t === 'plot') {
        const marks = Array.isArray(out.marks) && out.marks.length ? out.marks : ['dots'];
        out.marks = marks;
        if (marks.includes('area'))      out.type = 'area';
        else if (marks.includes('line')) out.type = 'line';
        else                              out.type = 'scatter';
      } else if (t === 'arc') {
        const mode = out.mode || 'donut';
        out.mode = mode;
        out.type = mode === 'pie' ? 'pie' : 'donut';
      } else if (t === 'bar') {
        const mode = out.mode || 'single';
        out.mode = mode;
        if (mode === 'stacked') out.type = 'stacked-bar';
        else if (mode === 'grouped') out.type = 'grouped-bar';
        else out.type = 'bar';
      } else {
        if (t === 'scatter') out.marks = Array.isArray(out.marks) ? out.marks : ['dots'];
        else if (t === 'line') out.marks = Array.isArray(out.marks) ? out.marks : ['line'];
        else if (t === 'area') out.marks = Array.isArray(out.marks) ? out.marks : ['line', 'area'];
        else if (t === 'pie') out.mode = out.mode || 'pie';
        else if (t === 'donut') out.mode = out.mode || 'donut';
        else if (t === 'stacked-bar') out.mode = out.mode || 'stacked';
        else if (t === 'grouped-bar') out.mode = out.mode || 'grouped';
      }
      return out;
    }

    _renderChart(block) {
      /* A chart with nothing to plot draws its frame and its axes, so
         the generic empty-block guard passes it: `_hasVisibleContent`
         finds an `<svg>` and a wall of tick labels. What the reader
         gets is a titled box with no marks in it, which reads as a
         rendering failure and is really a payload with no data.

         The same one rule `check_pages` applies — a chart with no
         populated collection anywhere cannot draw, whatever its type,
         and scalars alone are never enough because even a gauge carries
         `zones`. It is repeated here rather than left to the check
         because the check runs at build time and this runs wherever a
         page is opened: a JSON page edited by hand, a tree built by an
         older tool, a `.md` opened in the viewer.

         BEFORE `_normaliseChartType`, which is the part that has to be
         written down: normalising a `line` fills in `marks: ['line']`,
         and a populated array is exactly what this looks for — so run
         after it and every empty Cartesian chart reads as having data.
         The check sees the authored block, so this does too. Held
         against the CLI rule by test_chart_no_data_runtime.py, which
         puts the same payloads through both. */
      const populated = Object.keys(block || {}).some((key) => {
        if (key === 'k' || key === 'type') return false;
        const v = block[key];
        if (Array.isArray(v)) return v.length > 0;
        return !!v && typeof v === 'object' && Object.keys(v).length > 0;
      });
      if (!populated) {
        this._warn(
          'chart-no-data',
          'chart with type:' + ((block && block.type) || 'scatter') +
            ' carries no data — every collection in it is empty or absent, so it renders as an empty box.',
          block
        );
        return this._blockError(block);
      }
      block = this._normaliseChartType(block);
      const type = block.type || 'scatter';
      if (type === 'bar') return this._renderBars(block);
      if (type === 'stacked-bar' || type === 'grouped-bar') {
        return this._renderMultiBars(block, type);
      }
      const el = document.createElement('oku-chart');
      el.setAttribute('type', type);
      if (Array.isArray(block.marks)) el.setAttribute('marks', block.marks.join(','));
      if (block.mode) el.setAttribute('mode', String(block.mode));
      if (block.arc && (block.arc.start !== undefined || block.arc.end !== undefined)) {
        const s = block.arc.start !== undefined ? block.arc.start : 0;
        const e = block.arc.end   !== undefined ? block.arc.end   : 360;
        el.setAttribute('arc-start', String(s));
        el.setAttribute('arc-end',   String(e));
      }
      if (block.inner_radius !== undefined) el.setAttribute('inner-radius', String(block.inner_radius));
      if (block.title) el.setAttribute('title', block.title);
      if (block.x_label) el.setAttribute('x-label', block.x_label);
      if (block.y_label) el.setAttribute('y-label', block.y_label);
      if (block.curve) el.setAttribute('curve', String(block.curve));
      if (block.y_scale) el.setAttribute('y-scale', String(block.y_scale));
      this._chartStory(el, block);
      this._chartLine('subtitle', block, el);
      this._chartLine('source', block, el);
      const data = document.createElement('script');
      data.type = 'application/json';
      data.textContent = JSON.stringify(block.series || []);
      el.appendChild(data);
      if (type === 'quadrant' && block.quadrants) {
        const q = document.createElement('script');
        q.type = 'application/json';
        q.setAttribute('data-extras', 'quadrants');
        q.textContent = JSON.stringify(block.quadrants);
        el.appendChild(q);
      }
      if ((type === 'donut' || type === 'pie') && Array.isArray(block.slices)) {
        const d = document.createElement('script');
        d.type = 'application/json';
        d.setAttribute('data-extras', 'slices');
        d.textContent = JSON.stringify(block.slices);
        el.appendChild(d);
      }
      const extraMap = {
        heatmap: { cells: block.cells, row_labels: block.row_labels, col_labels: block.col_labels, scale: block.scale, domain: block.domain },
        sparkline: { values: block.values, variant: block.variant, end_label: block.end_label },
        waffle: { segments: block.segments, total: block.total, grid_rows: block.grid_rows, grid_cols: block.grid_cols },
        gauge: { value: block.value, min: block.min, max: block.max, target: block.target, label: block.label, zones: block.zones },
        radar: { axes: block.axes },
        'box-plot': { boxes: block.boxes },
        bullet: { tracks: block.tracks },
        slope: { items: block.items, from_label: block.from_label, to_label: block.to_label },
        histogram: { bins: block.bins },
        'calendar-heatmap': { date_values: block.date_values, year: block.year, scale: block.scale, domain: block.domain },
        treemap: { tree: block.tree },
        ridgeline: { distributions: block.distributions },
        funnel: { stages: block.stages },
        sankey: { nodes: block.nodes, links: block.links },
        network: { nodes: block.nodes, links: block.links },
        'scatter-matrix': { variables: block.variables, records: block.records },
        'parallel-coordinates': { variables: block.variables, records: block.records },
        chord: { groups: block.groups, matrix: block.matrix },
        geo: { regions: block.regions },
        'dot-plot':   { rows: block.rows, min: block.min, max: block.max },
        density:      { values: block.values, min: block.min, max: block.max, bandwidth: block.bandwidth, sample_count: block.sample_count, color: block.color },
        candlestick:  { entries: block.entries },
        sunburst:     { tree: block.tree },
        marimekko:    { categories: block.categories, series: block.series },
        stream:       { categories: block.categories, series: block.series },
        violin:       { distributions: block.distributions },
        beeswarm:     { values: block.values, min: block.min, max: block.max, color: block.color, dot_radius: block.dot_radius },
        waterfall:    { steps: block.steps },
        lollipop:     { rows: block.rows, min: block.min, max: block.max },
        dumbbell:     { rows: block.rows, from_label: block.from_label, to_label: block.to_label, from_color: block.from_color, to_color: block.to_color },
        'polar-area': { sectors: block.sectors },
        gantt:        { tasks: block.tasks, tick_format: block.tick_format },
        bump:         { categories: block.categories, series: block.series },
        'population-pyramid': { categories: block.categories, left: block.left, right: block.right },
        'tile-map':   { regions: block.regions },
        horizon:      { categories: block.categories, series: block.series, bands: block.bands },
        hexbin:       { points: block.points, radius: block.radius, scale: block.scale },
        'arc-diagram': { nodes: block.nodes, links: block.links },
        'range-bar':  { ranges: block.ranges },
        pareto:       { rows: block.rows }
      };
      if (extraMap[type]) {
        const x = document.createElement('script');
        x.type = 'application/json';
        x.setAttribute('data-extras', type);
        x.textContent = JSON.stringify(extraMap[type]);
        el.appendChild(x);
      }
      return el;
    }

    /* A line under the title and a line under the figure. The source is
       inline markdown, because where a number comes from is often a link;
       the word before it is the kit's. */
    _chartLine(field, block, host) {
      if (!block[field]) return;
      const p = document.createElement('p');
      p.className = 'okc-' + field;
      if (field === 'source') {
        const word = document.createElement('span');
        word.setAttribute('data-oku-t', 'reading:Source:');
        word.textContent = typeof readingWord === 'function' ? readingWord('Source:') : 'Source:';
        p.appendChild(word);
        p.appendChild(document.createTextNode(' '));
        const body = document.createElement('span');
        body.setAttribute('data-oku-verbatim', '');
        parseInline(String(block.source), body);
        p.appendChild(body);
      } else p.textContent = block[field];
      host.appendChild(p);
    }
    /* What the author says about a figure rather than in its data. One
       script on the host, read by chrome.js (`okuChartData`). */
    _chartStory(host, block, max) {
      const story = {};
      STORY_FIELDS.forEach((f) => { if (block[f] !== undefined) story[f] = block[f]; });
      if (!Object.keys(story).length) return;
      if (max !== undefined) story.max = max;
      const x = document.createElement('script');
      x.type = 'application/json';
      x.setAttribute('data-extras', 'story');
      x.textContent = JSON.stringify(story);
      host.appendChild(x);
    }

    _renderMultiBars(block, mode) {
      const categories = block.categories || [];
      const series = block.series || [];
      const wrap = document.createElement('div');
      wrap.className = 'bar-chart bar-chart-multi bar-chart-' + mode + (block.orientation === 'vertical' ? ' bar-chart-vertical' : '');
      wrap.setAttribute('role', 'img');
      wrap.setAttribute('aria-label', (block.title ? block.title + ' — ' : '') + mode + ' with ' + categories.length + ' categories');
      if (block.title) {
        const h = document.createElement('p');
        h.className = 'bar-chart-title';
        h.textContent = block.title;
        wrap.appendChild(h);
      }
      this._chartLine('subtitle', block, wrap);
      this._chartStory(wrap, block, this._barMax(block, mode));
      const TOKEN_COLORS = ['accent', 'warn', 'danger', 'success', 'muted'];
      function resolveSeriesColor(s, idx) {
        if (s && TOKEN_COLORS.indexOf(s.color) >= 0) return { className: s.color, inlineBackground: null };
        if (s && s.color) return { className: '', inlineBackground: s.color };
        const slot = (idx % 10) + 1;
        return { className: '', inlineBackground: 'var(--series-' + slot + ')' };
      }
      wrap.style.setProperty('--bars', String(categories.length || 1));
      if (series.some(s => s.label)) {
        const legend = document.createElement('div');
        legend.className = 'bar-chart-legend';
        series.forEach((s, si) => {
          if (!s.label) return;
          const colorInfo = resolveSeriesColor(s, si);
          const chip = document.createElement('button');
          chip.type = 'button';
          chip.className = 'bar-chart-legend-chip ' + (colorInfo.className || '');
          chip.setAttribute('data-series-idx', String(si));
          chip.setAttribute('aria-pressed', 'false');
          chip.setAttribute('aria-label',
            (typeof okuT === 'function' ? okuT('Toggle {0} series', s.label) : 'Toggle ' + s.label + ' series'));
          const sw = document.createElement('span');
          sw.className = 'bar-chart-legend-swatch';
          if (colorInfo.inlineBackground) sw.style.background = colorInfo.inlineBackground;
          chip.appendChild(sw);
          chip.appendChild(document.createTextNode(s.label));
          legend.appendChild(chip);
        });
        wrap.appendChild(legend);
      }
      let scaleMax = this._barMax(block, mode);
      if (scaleMax <= 0) scaleMax = 1;
      const rowTotals = categories.map((_, ci) => {
        let t = 0;
        for (const s of series) t += (s.values && s.values[ci]) || 0;
        return t;
      });
      categories.forEach((cat, ci) => {
        const row = document.createElement('div');
        row.className = 'bar-row';
        const lab = document.createElement('span');
        lab.className = 'bar-label';
        lab.textContent = cat;
        row.appendChild(lab);
        const track = document.createElement('div');
        track.className = 'bar-track';
        const rowTotal = rowTotals[ci];
        series.forEach((s, si) => {
          const v = (s.values && s.values[ci]) || 0;
          const colorInfo = resolveSeriesColor(s, si);
          const fill = document.createElement('div');
          fill.className = 'bar-fill ' + (colorInfo.className || '');
          if (colorInfo.inlineBackground) fill.style.background = colorInfo.inlineBackground;
          fill.setAttribute('data-series', String(si));
          fill.setAttribute('data-value', numText(v));
          const pct = Math.max(0, Math.min(100, (v / scaleMax) * 100));
          fill.style.setProperty('--bar-pct', String(pct));
          fill.style.width = pct + '%';
          // A share of the row is a share of a whole only where the bars
          // stack into one. Grouped bars are separate measurements, and
          // their sum is a number nobody can use.
          const share = rowTotal > 0 ? v / rowTotal : 0;
          fill.setAttribute('data-hover-payload', JSON.stringify(mode === 'stacked-bar' ? {
            series: s.label || '',
            label: cat,
            kv: [
              { kit: 'value', v: numText(v) },
              { kit: 'share', v: Math.round(share * 100) + '%' }
            ],
            footerKit: ['in {0} = {1}', cat, numText(rowTotal)]
          } : {
            series: s.label || '',
            label: cat,
            kv: [{ kit: 'value', v: numText(v) }]
          }));
          if (s.label) fill.title = s.label + ': ' + numText(v);
          track.appendChild(fill);
        });
        row.appendChild(track);
        const val = document.createElement('span');
        val.className = 'bar-value';
        val.textContent = mode === 'stacked-bar' ? numText(rowTotal)
          : series.map(s => numText((s.values && s.values[ci]) || 0)).join(' · ');
        row.style.setProperty('--bar-pct', String(Math.max(0, Math.min(100, rowTotal / scaleMax * 100))));
        row.appendChild(val);
        wrap.appendChild(row);
      });
      this._barValues(wrap, mode === 'stacked-bar' ? rowTotals : [].concat(...series.map(s => s.values || [])), scaleMax,
        mode === 'grouped-bar', categories.length * series.length);
      this._chartLine('source', block, wrap);
      return wrap;
    }

    /* The number a full-length bar stands for: the author's `max`, or the
       longest bar there is. */
    _barMax(block, type) {
      if (block.max !== undefined) return block.max;
      // A target over every bar is still on the scale.
      const noted = [].concat(...(Array.isArray(block.annotate) ? block.annotate : []).map(n => (n ? n.y : null))).filter(v => typeof v === 'number');
      if (type === 'bar') return Math.max.apply(null, (block.rows || []).map(r => r.value || 0).concat([1], noted));
      const series = block.series || [];
      if (type === 'grouped-bar') return series.reduce((m, s) => (s.values || []).reduce((n, v) => (v > n ? v : n), m), Math.max(1, ...noted));
      return (block.categories || []).reduce((m, _, ci) =>
        Math.max(m, series.reduce((sum, s) => sum + ((s.values && s.values[ci]) || 0), 0)), Math.max(0, ...noted));
    }

    /* Room for the values and, for grouped columns too many to number,
       the gridlines a reader measures them against. A value longer than a
       number (a display string with words in it) keeps to the same place
       and simply takes more of the row. */
    _barValues(wrap, values, max, each, marks) {
      const words = values.map(v => (typeof v === 'string' ? v : numText(+v || 0)));
      const longest = words.reduce((m, w) => Math.max(m, w.length), 1);
      wrap.style.setProperty('--val-room', 'min(' + (longest * 0.62 + 1).toFixed(1) + 'em, 45%)');
      if (!each) return;
      if (!wrap.classList.contains('bar-chart-vertical') || marks <= 9) { wrap.classList.add('bar-values-each'); return; }
      wrap.classList.add('bar-has-scale');
      const raw = max / 4, mag = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / mag;
      const step = (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * mag;
      wrap.style.setProperty('--bar-step', String(step / max * 100));
      const track = wrap.querySelector('.bar-track');
      if (!track) return;
      const scale = document.createElement('div');
      scale.className = 'bar-scale';
      scale.setAttribute('aria-hidden', 'true');
      for (let v = 0; v <= max * 1.0001; v += step) {
        const tick = document.createElement('span');
        tick.style.setProperty('--at', String(v / max * 100));
        tick.textContent = numText(v);
        scale.appendChild(tick);
      }
      track.appendChild(scale);
    }

    _renderBars(block) {
      const rows = block.rows || [];
      const max = this._barMax(block, 'bar');
      const wrap = document.createElement('div');
      wrap.className = 'bar-chart' + (block.orientation === 'vertical' ? ' bar-chart-vertical' : '');
      wrap.setAttribute('role', 'img');
      wrap.setAttribute('aria-label', (block.title ? block.title + ' — ' : '') + 'Bar chart with ' + rows.length + ' rows');
      if (block.title) {
        const h = document.createElement('p');
        h.className = 'bar-chart-title';
        h.textContent = block.title;
        wrap.appendChild(h);
      }
      this._chartLine('subtitle', block, wrap);
      this._chartStory(wrap, block, this._barMax(block, 'bar'));
      wrap.style.setProperty('--bars', String(rows.length || 1));
      const total = rows.reduce((s, r) => s + (+r.value || 0), 0);
      // What the total is a total OF. Row values may be written for
      // display ("26.9 GB"), and a bare "of 62.3" beside them reads as a
      // different quantity. The unit is only appended when every row
      // agrees on it — "6.6 GB of compressed pages" disagrees, and
      // guessing there would be worse than staying silent.
      const units = rows.map(r => (r.display === undefined ? '' :
        String(r.display).replace(/^\s*[-+]?[\d.,\s]+/, '').trim()));
      const unit = units.every(u => u && u === units[0]) ? ' ' + units[0] : '';
      for (const r of rows) {
        const row = document.createElement('div');
        row.className = 'bar-row';
        const lab = document.createElement('span');
        lab.className = 'bar-label';
        lab.textContent = r.label || '';
        const track = document.createElement('div');
        track.className = 'bar-track';
        const fill = document.createElement('div');
        fill.className = 'bar-fill' + (r.color ? ' ' + r.color : '');
        const pct = max > 0 ? Math.max(2, Math.min(100, (r.value / max) * 100)) : 0;
        fill.style.setProperty('--bar-pct', String(pct));
        fill.style.width = pct + '%';
        row.style.setProperty('--bar-pct', String(pct));
        const share = total > 0 ? r.value / total : 0;
        fill.setAttribute('data-hover-payload', JSON.stringify({
          label: r.label || '',
          kv: [
            { kit: 'value', v: r.display !== undefined ? String(r.display) : numText(r.value) },
            { kit: 'share', v: Math.round(share * 100) + '%' }
          ],
          footerKit: ['of {0}', numText(total) + unit]
        }));
        track.appendChild(fill);
        const val = document.createElement('span');
        val.className = 'bar-value';
        val.textContent = r.display !== undefined ? r.display : String(r.value);
        row.appendChild(lab);
        row.appendChild(track);
        row.appendChild(val);
        wrap.appendChild(row);
      }
      this._barValues(wrap, rows.map(r => (r.display !== undefined ? String(r.display) : r.value)), max, false);
      // The unit the numbers are in. `x_label` is declared on `chart` in
      // the schema, which means the validator accepts it on a bar chart
      // and says nothing — and this renderer used to drop it, so the
      // author wrote a unit, `oku check` passed, and the page shipped a
      // column of bare numerals. Accepted-and-silently-discarded is the
      // same defect class as a block that renders nothing; a declared
      // property either draws or fails the check.
      if (block.x_label) {
        const cap = document.createElement('div');
        cap.className = 'bar-chart-unit';
        cap.textContent = block.x_label;
        wrap.appendChild(cap);
      }
      this._chartLine('source', block, wrap);
      return wrap;
    }

    _renderChartGrid(block) {
      const wrap = document.createElement('div');
      wrap.className = 'okt-chart-grid';
      if (block.title) {
        const h = document.createElement('p');
        h.className = 'okt-chart-grid-title';
        h.textContent = block.title;
        wrap.appendChild(h);
      }
      this._chartLine('subtitle', block, wrap);
      const grid = document.createElement('div');
      grid.className = 'okt-chart-grid-cells';
      // `cols` is a MAXIMUM, not a fixed count. Pinned at
      // `repeat(N, minmax(0, 1fr))` it held four columns at 360px too,
      // where each panel's chart measured 13x7 CSS pixels — a figure
      // that is present, valid and unreadable. The track floor makes
      // auto-fit drop to fewer columns when N of them will not fit,
      // and the per-track cap keeps it from exceeding N when they do.
      const cols = +block.cols;
      const GAP = 16;      // matches .okt-chart-grid-cells
      // The narrowest panel that can be read. One with axes and names
      // needs more than a line of a sparkline does: a phone shows those
      // one under the other.
      const FLOOR = (block.child_type || 'sparkline') === 'sparkline' && (block.panels || []).every(p => !p || !p.type || p.type === 'sparkline') ? 150 : 180;
      if (cols && cols > 0) {
        const share = 'calc((100% - ' + (cols - 1) * GAP + 'px) / ' + cols + ')';
        grid.style.gridTemplateColumns =
          'repeat(auto-fit, minmax(min(100%, max(' + FLOOR + 'px, ' + share + ')), 1fr))';
      } else {
        grid.style.gridTemplateColumns = 'repeat(auto-fit, minmax(min(100%, 220px), 1fr))';
      }
      const childType = block.child_type || 'sparkline';
      /* Panels of one type share their value axis, or 93 to 135 looks as
         large as 200 to 470. An <oku-chart> reads the others' payloads from
         the grid (`_pool` in chrome.js); the bars are drawn here, so the
         same is done here: the longest bar in the grid is every panel's
         `max`, except where the author gave a panel its own, which stands
         and does not stretch the others. */
      const shared = block.scales !== 'separate';
      if (!shared) wrap.dataset.scales = 'separate';
      const children = (block.panels || []).filter(p => p && typeof p === 'object').map((panel) => {
        const childBlock = Object.assign({ k: 'chart', type: childType, title: panel.label || '' }, panel);
        delete childBlock.label;
        return childBlock;
      });
      const drawnAs = children.map(c => this._normaliseChartType(c).type);
      const bars = shared ? ['bar', 'stacked-bar', 'grouped-bar'] : [];
      const maxOf = {};
      bars.forEach((t) => {
        const open = children.filter((c, i) => drawnAs[i] === t && c.max === undefined);
        if (open.length) maxOf[t] = Math.max.apply(null, open.map(c => this._barMax(c, t)));
      });
      const cells = children.map((childBlock, i) => {
        const type = drawnAs[i];
        // A number, so a panel with no data is still seen to have none.
        if (maxOf[type] !== undefined && childBlock.max === undefined) childBlock = Object.assign({}, childBlock, { max: maxOf[type] });
        const cell = document.createElement('div');
        cell.className = 'okt-chart-grid-cell';
        const chartEl = this._renderChart(childBlock);
        if (chartEl) cell.appendChild(chartEl);
        grid.appendChild(cell);
        return cell;
      });
      // The numbers beside the bars take the same room in every panel, so
      // the tracks are one length and a bar can be compared across them.
      bars.forEach((t) => {
        const of = cells.filter((c, i) => drawnAs[i] === t).map(c => c.querySelector(':scope > .bar-chart')).filter(Boolean);
        const room = (b) => parseFloat(b.style.getPropertyValue('--val-room').replace(/^\D+/, '')) || 0;
        const widest = of.reduce((m, b) => (!m || room(b) > room(m) ? b : m), null);
        of.forEach(b => b.style.setProperty('--val-room', widest.style.getPropertyValue('--val-room')));
      });
      wrap.appendChild(grid);
      this._chartLine('source', block, wrap);
      return wrap;
    }

    /* -------------------------------------------------------------- *
     * Accent + helpers
     * -------------------------------------------------------------- */

    _applyAccent(accent) {
      /* All seven tokens the schema documents. It used to hold three,
         and the other four fell through to the fallback below — where
         `violet` and `green` got one hue on --accent and indigo on
         --accent-soft, and `rose` and `slate`, which are not CSS named
         colours, put an invalid literal in --accent. `buildConfig` then
         handed that literal to Mermaid, which requires a concrete
         colour: EVERY diagram on the page became an "Unsupported color
         format" card while `oku check --strict` called the page clean.
         Held against the schema by test_authority_agreement.py, and
         against the light and dark backgrounds by
         test_colour_contrast.py. */
      const palettes = {
        teal:   { hue: 6, light: '#0f766e', soft: '#ccfbf1', strong: '#115e59', dark: '#2dd4bf', darkSoft: '#042f2e', darkStrong: '#5eead4' },
        amber:  { hue: 7, light: '#ae5008', soft: '#fef3c7', strong: '#ae5008', dark: '#fbbf24', darkSoft: '#422006', darkStrong: '#fcd34d' },
        indigo: { hue: 4, light: '#4338ca', soft: '#e0e7ff', strong: '#3730a3', dark: '#a5b4fc', darkSoft: '#1e1b4b', darkStrong: '#c7d2fe' },
        rose:   { hue: 5, light: '#be123c', soft: '#ffe4e6', strong: '#9f1239', dark: '#fb7185', darkSoft: '#4c0519', darkStrong: '#fda4af' },
        violet: { light: '#6d28d9', soft: '#ede9fe', strong: '#5b21b6', dark: '#a78bfa', darkSoft: '#2e1065', darkStrong: '#c4b5fd' },
        green:  { hue: 8, light: '#147c3b', soft: '#dcfce7', strong: '#166534', dark: '#4ade80', darkSoft: '#052e16', darkStrong: '#86efac' },
        slate:  { light: '#334155', soft: '#f1f5f9', strong: '#1e293b', dark: '#94a3b8', darkSoft: '#020617', darkStrong: '#cbd5e1' }
      };
      const p = palettes[accent];
      // --hue-1 goes with the accent: the section ramp starts at the page's
      // own colour (see "Which colour speaks where" in chrome.css). The
      // step of the ramp that already was that colour (`hue`) takes the
      // violet the accent displaced, so no two sections in a run of eight
      // look alike.
      const swap = p && p.hue ? ' --hue-' + p.hue + ': var(--important);' : '';
      // The dark half is wrapped in `@media not print` for the same
      // reason the token table in chrome.css is: paper is white, and a
      // page printed while the reader had dark mode on painted its
      // callouts with the dark accent-soft (#042f2e) under the print
      // block's black text — 1.45:1, measured. The accent arrives as a
      // stylesheet rather than inline style, so the media query is all
      // it takes; without the wrapper no CSS rule can reach it.
      const darkRule = (body) => '@media not print { :root[data-theme="dark"] { ' + body + ' } }';
      let style = document.getElementById('oku-accent');
      if (!style) {
        style = document.createElement('style');
        style.id = 'oku-accent';
        document.head.appendChild(style);
      }
      if (p) {
        style.textContent =
          ':root { --accent: ' + p.light + '; --hue-1: ' + p.light + '; --accent-soft: ' + p.soft + '; --accent-strong: ' + p.strong + ';' + swap + ' }' +
          darkRule('--accent: ' + p.dark + '; --hue-1: ' + p.dark + '; --accent-soft: ' + p.darkSoft + '; --accent-strong: ' + p.darkStrong + ';' + swap);
        return;
      }
      // Not one of the seven. A custom colour used to set --accent and
      // stop there, which left --accent-soft and --accent-strong on the
      // indigo defaults: one hue on the borders and another on every
      // tinted surface behind them — an orange callout rule around an
      // indigo body, an indigo icon inside it. It reads as two unrelated
      // light sources on one object, and it went unnoticed because the
      // default accent IS indigo, so the bug is invisible until someone
      // picks a colour. Dark mode was not derived at all.
      //
      // So ask the browser what the value resolves to before anything is
      // written. That answers "is this a colour at all" AND hands back
      // the channels the rest of the family is derived from, so
      // `rebeccapurple` and `hsl(280 60% 40%)` get a matched soft and
      // strong and a dark variant rather than a lone hue.
      const derived = deriveAccent(accent) || deriveAccent(resolveCssColour(accent));
      if (!derived) {
        // The browser does not recognise it. Writing it anyway is what
        // killed every diagram on a page with `accent: rose`, so the
        // page keeps the default accent and says so — a wrong colour is
        // recoverable, a page of error cards is not.
        this._warn(
          'accent-unresolved',
          'accent "' + accent + '" is not one of ' + Object.keys(palettes).join(', ') +
            ' and is not a colour this browser can parse — the page keeps the default accent.',
          { accent: accent }
        );
        return;
      }
      style.textContent =
        ':root { --accent: ' + derived.light.accent +
          '; --hue-1: ' + derived.light.accent +
          '; --accent-soft: ' + derived.light.soft +
          '; --accent-strong: ' + derived.light.strong + '; }' +
        darkRule('--accent: ' + derived.dark.accent +
          '; --hue-1: ' + derived.dark.accent +
          '; --accent-soft: ' + derived.dark.soft +
          '; --accent-strong: ' + derived.dark.strong + ';');
    }

    _unknown(block) {
      this._warn('unknown-block', 'Unknown block.k: ' + (block && block.k), block);
      return null;
    }

    _warn(code, msg, payload) {
      this.warnings.push({ code: code, msg: msg, payload: payload, level: 'warn' });
      console.warn('[oku] ' + code + ': ' + msg, payload);
    }

    _fail(code, msg, payload) {
      this.warnings.push({ code: code, msg: msg, payload: payload, level: 'error' });
      console.error('[oku] ' + code + ': ' + msg, payload);
    }
  }

  /* ================================================================ *
   * Auto-boot
   * ================================================================ */

  /* An editor beside the page: put source line `line` (1-based, may be
   * fractional) at the top of the window, and say which line is there.
   * Between two units the position is interpolated by line, so a long
   * paragraph or code block scrolls through rather than jumping. Both
   * need the page to say where its blocks are (`m._lines`); without it
   * scrollToLine does nothing and returns false, and lineAt returns null. */
  OkuRenderer.scrollToLine = function (line) {
    const units = lineUnits();
    if (!units.length) return false;
    placedAt = performance.now();
    reported = null;
    let k = -1;
    for (let i = 0; i < units.length && units[i].line <= line; i++) k = i;
    let y = 0;
    if (k >= 0) {
      const u = units[k];
      const next = units[k + 1];
      y = u.top;
      if (next && next.line > u.line) {
        y += Math.min(1, (line - u.line) / (next.line - u.line)) * (next.top - u.top);
      }
      y += window.scrollY;
    }
    window.scrollTo({ top: Math.max(0, y), behavior: 'instant' });
    return true;
  };

  OkuRenderer.lineAt = function (clientY) {
    const units = lineUnits();
    if (!units.length) return null;
    let k = -1;
    for (let i = 0; i < units.length && units[i].top <= clientY; i++) k = i;
    if (k < 0) return units[0].line;
    const u = units[k];
    const next = units[k + 1];
    if (!next || next.top <= u.top) return u.line;
    return u.line + Math.min(1, (clientY - u.top) / (next.top - u.top)) * (next.line - u.line);
  };

  /* The way back: the reader scrolling the page hands the host the line
   * now at the top (`__okuHost.pageTop`), so the editor follows. Only the
   * READER's scrolls: reporting one scrollToLine made would move the
   * editor to where the page landed, a fraction off, and the panes would
   * chase each other. A scroll counts while a pointer is held, or within
   * a second of a wheel, key or touch made after the host last placed
   * the page; the page's own scrolls (an update keeping the reader's
   * place, a deep link) never do. */
  let placedAt = 0;
  let actedAt = 0;
  let held = false;
  let reported = null;
  let queued = false;
  const ACTING_MS = 1000;
  const acted = () => { actedAt = performance.now(); };
  for (const type of ['wheel', 'keydown', 'touchstart', 'touchmove']) {
    window.addEventListener(type, acted, { capture: true, passive: true });
  }
  window.addEventListener('pointerdown', () => { held = true; acted(); }, { capture: true, passive: true });
  for (const type of ['pointerup', 'pointercancel']) {
    window.addEventListener(type, () => { held = false; acted(); }, { capture: true, passive: true });
  }
  window.addEventListener('scroll', () => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      const host = window.__okuHost;
      if (!host || typeof host.pageTop !== 'function') return;
      if (actedAt <= placedAt) return;
      if (!held && performance.now() - actedAt > ACTING_MS) return;
      const line = OkuRenderer.lineAt(0);
      if (line == null || line === reported) return;
      reported = line;
      try {
        host.pageTop(line);
      } catch (err) {
        console.error('[oku] the host could not follow line ' + line, err);
      }
    });
  }, { passive: true });

  /* Generated from the `required` arrays in kit/schema/page.schema.json.
     The renderer cannot fetch the schema at runtime (standalone builds
     have no network), so this is a copy — and a copy drifts, which is
     why test_renderer_contract.py regenerates it from the schema and
     fails on any difference. Regenerate rather than hand-edit. */
  OkuRenderer.BLOCK_CONTRACT = {
    'annotated-code': { required: ['src'], items: { annotations: ['id', 'content'] } },
    'chart': { required: ['type'], items: { annotate: ['text'], rows: ['label'], slices: ['label', 'value'], segments: ['label', 'count'], zones: ['from', 'to'], axes: ['label'], boxes: ['label', 'q1', 'median', 'q3', 'min', 'max'], tracks: ['label', 'value', 'max'], items: ['label', 'from', 'to'], bins: ['lo', 'hi', 'count'], distributions: ['label', 'values'], stages: ['label', 'value'], nodes: ['id'], links: ['source', 'target'], variables: ['key'], groups: ['id'], regions: ['id', 'value'], steps: ['label', 'value'], points: ['x', 'y'], ranges: ['label', 'low', 'high'] } },
    'chart-grid': { required: ['panels'] },
    'code': { required: ['src'] },
    'compare-grid': { required: ['cards'], items: { cards: ['t'] } },
    'diagram': { required: ['src'], items: { steps: ['path', 'text'] } },
    'example': { required: ['code', 'output'] },
    'image': { required: ['src'] },
    'info-tip': { required: ['summary', 'content'] },
    'copy': { required: ['b'] },
    'insight': { required: ['b'] },
    'kpi-grid': { required: ['tiles'], items: { tiles: ['num', 'label'] } },
    'live-snippet': { required: ['src'] },
    'math': { required: ['tex'] },
    'references': { required: ['items'], items: { items: ['id', 'name'] } },
    'step-flow': { required: ['steps'], items: { steps: ['t'] } },
    'timeline': { required: ['events'], items: { events: ['t'] } },
    'svg': { required: ['src'] },
    'table': { items: { groups: ['rows'] } },
  };

  OkuRenderer.autoBoot = function (opts) {
    if (OkuRenderer._autoBootRan) return OkuRenderer._autoBootRan;
    const inline = document.getElementById('__oku_page__');
    let result;
    // render() returns nothing, so its return value can't tell us whether
    // the inline path ran — a standalone build would fall through and also
    // fetch <page>.json, which isn't there. Track the outcome explicitly.
    let renderedInline = false;
    if (inline) {
      try {
        const data = JSON.parse(inline.textContent);
        result = new OkuRenderer(opts || {}).render(data);
        renderedInline = true;
      } catch (e) {
        console.error('[oku] inline page parse failed', e);
      }
    }
    if (!renderedInline) {
      const rawHash = (window.location.hash || '').replace(/^#/, '');
      const sep = rawHash.indexOf(':');
      const hashPage = sep >= 0 ? rawHash.slice(0, sep) : rawHash;
      let jsonName;
      let pagePath;
      if (hashPage && hashPage.endsWith('.html')) {
        pagePath = hashPage;
        jsonName = hashPage.replace(/\.html$/, '.json');
      } else {
        const last = window.location.pathname.split('/').pop() || '';
        pagePath = last.endsWith('.html') ? last : 'index.html';
        jsonName = last.replace(/\.html$/, '.json') || 'index.json';
      }
      window.__okuCurrentPage = pagePath;
      result = new OkuRenderer(opts || {}).renderFromUrl(jsonName);
      const trailingAnchor = sep >= 0 ? rawHash.slice(sep + 1) : '';
      if (trailingAnchor && result && typeof result.then === 'function') {
        result.then(function () {
          requestAnimationFrame(function () {
            const el = document.getElementById(trailingAnchor) || document.querySelector('[id="' + trailingAnchor + '"]');
            if (el) el.scrollIntoView();
          });
        });
      }
    }
    // The inline path has no promise to hand back; store a truthy marker so
    // the once-only guard at the top still holds on a second call.
    OkuRenderer._autoBootRan = result === undefined ? true : result;
    return result;
  };

  /* ================================================================ *
   * Fragment rendering — a whole .md FILE into a host element
   *
   * `render()` is a page: it owns document.title, the accent, the cover
   * and the anchor-id namespace. The markdown viewer needs the same
   * typography for a file that is NOT this page, inside a document that
   * is already rendered — so it needs the block pipeline without any of
   * the page-level ownership.
   *
   * Two things make it safe to run a second pass in a live document:
   *
   *   idPrefix — ids are page-global. A viewed file whose heading
   *     slugifies to one the page already used would make
   *     getElementById reach the wrong element for the rest of the
   *     session (the same defect the rail's thumbnail clone rewrites
   *     its ids to avoid). Every emitted id gets the prefix, and every
   *     fragment-internal href is rewritten to match.
   *
   *   base — relative links and images inside the viewed file point at
   *     ITS directory, not at the page's. Resolving them here is what
   *     makes a link in a viewed file mean the same thing it means on
   *     disk.
   *
   * The module-level parser state (anchor ids, link + footnote
   * definitions, the typed-block hook) is saved and restored around the
   * pass. The page has finished rendering by the time a viewer opens,
   * so nothing reads that state in between — but leaving it clobbered
   * would break the next render for a reason nobody would find.
   * ================================================================ */

  // Strip a leading YAML front-matter block. Returns { meta, body },
  // where meta is the raw block text (null when absent) — the viewer
  // shows the source, not a half-implemented YAML parse.
  function splitFrontMatter(src) {
    const text = String(src || '').replace(/^\uFEFF/, '');
    const m = text.match(/^---[ \t]*\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n|$)/);
    if (!m) return { meta: null, body: text };
    return { meta: m[1], body: text.slice(m[0].length) };
  }

  OkuRenderer.splitFrontMatter = splitFrontMatter;

  /* The `facts` of a front-matter block as the build reads them; mirrors
   * `_strip_md_front_matter` and `_facts_block` in cli.py. */
  function factsOfFrontMatter(raw) {
    const lines = String(raw || '').split(/\r?\n/);
    const at = lines.findIndex((l) => /^facts\s*:/.test(l));
    if (at < 0) return null;
    const unquoted = (s) => (/^(["']).*\1$/.test(s) && s.length > 1 ? s.slice(1, -1) : s);
    const first = lines[at].replace(/^facts\s*:\s*/, '').trim();
    const more = [];
    for (let i = at + 1; i < lines.length; i++) {
      if (/^[ \t]+\S/.test(lines[i]) || lines[i].startsWith('- ')) more.push(lines[i].trim());
      else if (lines[i].trim() && !/^\s*#/.test(lines[i])) break;
    }
    if (!first) {
      const rows = more.filter((l) => !l.startsWith('#'));
      if (rows.length && rows.every((l) => l.startsWith('- '))) return rows.map((l) => unquoted(l.slice(2).trim()));
      const pairs = rows.map((l) => /^("[^"]*"|'[^']*'|[^:="'][^:=]*?)\s*:\s+(\S.*)$/.exec(l));
      if (rows.length && pairs.every(Boolean)) {
        return Object.fromEntries(pairs.map((m) => [unquoted(m[1]), unquoted(m[2].trim())]));
      }
    }
    return unquoted([first].concat(more).join(' ').trim());
  }

  /* The key facts of a page as a list to draw, from its `facts` value or
   * from raw front-matter text (`{ raw }`); null when there are none. */
  OkuRenderer.factsList = function (value) {
    return factsList(coverFacts(value && value.raw !== undefined ? factsOfFrontMatter(value.raw) : value));
  };

  /* The manifest a page carries inline, else the one the site tree
   * fetched: a served page's shell carries none, and navigating to the
   * front door from one is the case that needs it. */
  function okuManifest() {
    return window.__okuManifest || window.__okuSiteManifest || null;
  }

  /* Draw the tree's front door when `url` names one — an index the
   * manifest knows has no page of its own — and say whether it did.
   * Navigation inside a served tree asks this before fetching, because
   * the fetch is known to 404. */
  OkuRenderer.renderFrontDoor = function (url, host) {
    const r = new OkuRenderer({});
    return r._hasNoPageSource(url) && r._renderManifestIndex(url, host);
  };

  /* The language a front door at `url` is drawn in, or null when `url`
   * names no front door. Asked before drawing one in place, because a
   * move into another language is a full load (see __okuFetchAndRender). */
  OkuRenderer.frontDoorLanguage = function (url) {
    if (!/(^|\/)index\.json$/.test(String(url || ''))) return null;
    if (!new OkuRenderer({})._hasNoPageSource(url)) return null;
    const m = okuManifest();
    return (m && typeof m.lang === 'string') ? m.lang : '';
  };

  /* ============ Inert rendering: a document is read, not run ============
   *
   * An HTML island is full-capability by design — the author wrote it
   * into their own page, and `oku check` lints it as page content. The
   * markdown viewer renders something else: a file the page merely
   * LINKS to, into the page's own document. `../README.md`, a filepath
   * chip's preview, any .md a reader can reach. Nobody reviewed those
   * as page content, and the reader clicked expecting to read one.
   *
   * Measured before this existed, from a linked file: a `<script>` set
   * a global on the host page, rewrote `document.title`, and wrote the
   * kit's own `oku-theme-mode` key in localStorage — a setting the
   * reader cannot see change and would not think to undo. An
   * `<img onerror>` fired in the same pass.
   *
   * What goes is what could run: a script the browser would execute, an
   * `on*` handler, a URL that executes on activation, and the elements
   * that reach past their own subtree — see REMOVED_TAGS.
   *
   * A `<style>` in a viewed document is SCOPED, not taken. Left alone
   * it restyled the page that opened it — `body { display: none }` in a
   * linked file blanked the reader's own document, and there was no
   * control left to undo it with. Taken away, a file that legitimately
   * styles itself renders wrong. So the sheet is wrapped in one CSS
   * nesting block keyed to the host element, which delegates every hard
   * part — comma lists, `:not()`, `@media`, nested rules — to the
   * browser's own parser instead of a regex. A selector naming `:root`,
   * `html` or `body` becomes a descendant selector that matches
   * nothing, which is the right answer rather than a limitation: those
   * three ARE the page that opened the file.
   *
   * `<link>` goes with the framing elements. A stylesheet fetched from
   * a URL cannot be scoped — a cross-origin sheet has no readable
   * rules — and every other `rel` is a network request made on the
   * reader's behalf by a file they only opened to read.
   *
   * What stays is everything the primitives need — the
   * `text/x-mermaid`, `text/x-code`, `application/json` and
   * `text/plain` holders the typed renderers emit are data, so a viewed
   * file's diagrams, charts and snippets draw exactly as they do in a
   * page. A live snippet still runs its code, in the same
   * `sandbox="allow-scripts"` iframe it uses everywhere else.
   *
   * An author who wants a live island in a document makes that document
   * a page. */
  // An ALLOW-list of the data holders the kit's own renderers emit. It
  // was a deny-list of executable types, and the browser runs more than
  // any such list names: `text/jscript` and `text/x-javascript` both ran
  // in the host page from a viewed file.
  const DATA_HOLDER_TYPE = /^(text\/x-mermaid|text\/x-code|text\/x-md|application\/json|text\/plain)$/i;
  // Framing carries a document of its own, which this pass cannot
  // reach into; `base` and `meta` do not run anything themselves but
  // change how the WHOLE page resolves and navigates, which is the same
  // reach by another route.
  const REMOVED_TAGS = 'iframe,frame,frameset,object,embed,base,meta,link';
  // `data-href` is a row's link, copied into a real href by the table
  // views, so it is a URL like the others.
  const URL_ATTRS = ['href', 'src', 'xlink:href', 'formaction', 'action', 'data-href'];

  function makeInert(root, scopeSel) {
    let removed = 0;
    let scoped = 0;
    root.querySelectorAll('script').forEach((el) => {
      if (!DATA_HOLDER_TYPE.test((el.getAttribute('type') || '').trim())) { el.remove(); removed++; }
    });
    root.querySelectorAll(REMOVED_TAGS).forEach((el) => { el.remove(); removed++; });
    root.querySelectorAll('style').forEach((el) => {
      const css = el.textContent || '';
      if (!css.trim()) return;
      // One nesting block. Not a rule-by-rule rewrite: the CSSOM walk
      // that would need drops whatever it has no branch for, and the
      // thing it would drop first is the nested rule it was written
      // before anyone used.
      //
      // But the text goes through the browser's own parser first and the
      // block wraps what it SERIALISES: wrapping the raw text let a stray
      // `}` close the block early, and every rule after it styled the
      // page that opened the file. Serialised rules are balanced by
      // construction (and `@import` is dropped on the way).
      let balanced;
      try {
        const sheet = new CSSStyleSheet();
        sheet.replaceSync(css);
        balanced = Array.prototype.map.call(sheet.cssRules, (rule) => rule.cssText).join('\n');
      } catch (e) {
        el.remove();
        removed++;
        return;
      }
      el.textContent = scopeSel + ' {\n' + balanced + '\n}';
      scoped++;
    });
    root.querySelectorAll('*').forEach((el) => {
      // Live list — removeAttribute during iteration would skip one.
      for (const name of Array.prototype.map.call(el.attributes, (a) => a.name)) {
        if (/^on/i.test(name)) { el.removeAttribute(name); removed++; continue; }
        if (URL_ATTRS.indexOf(name.toLowerCase()) < 0) continue;
        if (safeUrl(el.getAttribute(name), el.tagName === 'IMG') === null) {
          el.removeAttribute(name);
          removed++;
        }
      }
    });
    return { removed: removed, scoped: scoped };
  }

  // Unique per view, so two open documents cannot style each other.
  let __inertSeq = 0;

  /* A table or chart in a viewed file that names its rows by `src`
     (`{"src":"data/x.csv"}`). A page's own such blocks arrive filled —
     the build reads the file as the page is made — but a viewed file is
     rendered here from its text, and no delivery mode can read a file
     from the browser. The build carries the rows for it
     (`collect_file_data`), and renderMarkdownInto's `data` option hands
     them over; set only for the length of that call. */
  let __dataFor = null;
  // okuT when chrome.js has defined it, else the English template filled in.
  function viewedWord(key, ...args) {
    if (typeof okuT === 'function') return okuT(key, ...args);
    return key.replace(/\{(\d+)\}/g, (m, i) => (args[i] !== undefined ? String(args[i]) : m));
  }
  const DATA_NOT_CARRIED = {
    'data-missing': 'there is no file at that path beside the file that names it',
    'data-outside': 'it is outside the project, so a page does not carry it',
    'data-unreadable': 'it is not a .csv, .tsv or .json file that reads as one',
    'data-over-cap': 'it is over the size a page carries',
    'data-over-budget': 'the page already carries as much data for the files it opens as it may',
  };
  function dataField(block) {
    if (block.k === 'table') return 'rows';
    if (typeof block.src_field === 'string' && block.src_field) return block.src_field;
    return (block.marks !== undefined || block.encoding !== undefined) ? 'data' : 'rows';
  }
  // null when the block needs nothing from here; else what the build
  // carried for it: { fill } or { error }, or { error: null } for nothing.
  function viewedData(block) {
    if (!__dataFor || !block || (block.k !== 'table' && block.k !== 'chart')) return null;
    if (typeof block.src !== 'string' || !block.src.trim() || block[dataField(block)] !== undefined) return null;
    // The variant is _data_variant's in cli.py: which fill of the file.
    const variant = block.k === 'table' ? 'table' : 'chart:' + dataField(block);
    return __dataFor(block, variant) || { error: null };
  }

  /* `facts` as [label, value] pairs. Mirrors `cover_facts` in cli.py,
     whose check names what is left out here. */
  function coverFacts(value) {
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      return Object.keys(value)
        .filter((k) => (typeof value[k] === 'string' || typeof value[k] === 'number') && String(value[k]).trim())
        .map((k) => [k.trim(), String(value[k]).trim()]);
    }
    const listed = Array.isArray(value);
    const out = [];
    for (const piece of listed ? value : String(value == null ? '' : value).split(';')) {
      const text = String(piece).trim();
      let at = text.indexOf('=');
      let past = 1;
      if (at < 0 && listed) { at = text.indexOf(': '); past = 2; }
      const pair = at < 0 ? [] : [text.slice(0, at).trim(), text.slice(at + past).trim()];
      if (pair[0] && pair[1]) out.push(pair);
    }
    return out;
  }

  function factsList(pairs) {
    if (!pairs.length) return null;
    const dl = document.createElement('dl');
    dl.className = 'okt-facts';
    for (const pair of pairs) {
      const row = dl.appendChild(document.createElement('div'));
      row.appendChild(document.createElement('dt')).textContent = pair[0];
      row.appendChild(document.createElement('dd')).textContent = pair[1];
    }
    return dl;
  }

  /* Render markdown source into `host`. opts:
   *   idPrefix — string prepended to every emitted id (required in a
   *              live document; defaults to '' for a bare host)
   *   base     — URL the file was loaded from; relative hrefs and image
   *              srcs resolve against it
   *   asset    — href => URL or null: the bytes the page carries for an
   *              image or medium this file shows; consulted before `base`
   *   inert    — strip everything that would execute before the result
   *              reaches the live document (see makeInert)
   *   viewed   — a file shown over the page, not a page of the tree: its
   *              relative `.md` links stay as written (see linkHref)
   *   data     — (block, variant) => { fill } | { error } | null: the rows the page
   *              carries for a table or chart naming them by `src`
   * Returns the warnings the typed-block renderers raised. */
  OkuRenderer.renderMarkdownInto = function (src, host, opts) {
    opts = opts || {};
    const prefix = opts.idPrefix || '';
    const savedViewed = __viewedDocument;
    __viewedDocument = !!opts.viewed;
    const savedAnchors = __anchorIds;
    const savedLinkDefs = __linkDefs;
    const savedFootnoteDefs = __footnoteDefs;
    const savedFootnoteUses = __footnoteUses;
    const savedRefDefs = __refDefs;
    const savedRefUses = __refUses;
    const savedRefDrawn = __refDrawn;
    const savedDataFor = __dataFor;
    __dataFor = typeof opts.data === 'function' ? opts.data : null;
    const savedTyped = __renderTypedBlock;
    const inner = new OkuRenderer({});

    resetAnchorIds();
    resetDefinitions();
    __renderTypedBlock = (block) => inner._renderTyped(block);

    // Detached until every id is prefixed — an id must never be live in
    // the document under its unprefixed name, not even for a frame.
    const holder = document.createElement('div');
    try {
      const body = extractDefinitions(splitFrontMatter(src).body);
      collectReferenceFences(body);
      const nodes = parseMarkdown(body);
      let section = null;
      const openSection = (heading) => {
        section = document.createElement('section');
        if (heading.id) section.id = uniqueAnchorId(heading.id);
        const h2 = document.createElement('h2');
        h2.textContent = heading.title;
        section.appendChild(h2);
        holder.appendChild(section);
      };
      let buffer = [];
      const flush = () => {
        if (buffer.length) { emitMarkdown(section || holder, buffer, null); buffer = []; }
      };
      for (const node of nodes) {
        if (node.k === 'heading' && node.level === 2) { flush(); openSection(node); }
        else buffer.push(node);
      }
      flush();
      finishReferences(holder);
      const notes = renderFootnoteSection();
      if (notes) holder.appendChild(notes);
      resolveXrefs(holder);
    } finally {
      __viewedDocument = savedViewed;
      __anchorIds = savedAnchors;
      __linkDefs = savedLinkDefs;
      __footnoteDefs = savedFootnoteDefs;
      __footnoteUses = savedFootnoteUses;
      __refDefs = savedRefDefs;
      __refUses = savedRefUses;
      __refDrawn = savedRefDrawn;
      __dataFor = savedDataFor;
      __renderTypedBlock = savedTyped;
    }

    // Before anything else touches the tree. Two reasons, and the
    // second is the one that bites: a removed node needs no id prefix
    // and no rebasing — and `safeUrl` refuses `file:`, so running this
    // after the rebase would strip every link in a viewed document on
    // a standalone page, where `opts.base` IS a file: URL.
    if (opts.inert) {
      const mark = 'oku-inert-' + ++__inertSeq;
      host.setAttribute('data-oku-inert', mark);
      const inert = makeInert(holder, '[data-oku-inert="' + mark + '"]');
      if (inert.removed || inert.scoped) {
        inner.warnings.push({
          code: 'inert-document',
          msg:
            inert.removed +
            ' item(s) that would have run were removed — a linked document is rendered, not executed',
          payload: { removed: inert.removed, scoped: inert.scoped },
          level: 'warn',
        });
      }
    }

    if (prefix) {
      holder.querySelectorAll('[id]').forEach((n) => { n.id = prefix + n.id; });
      holder.querySelectorAll('a[href^="#"]').forEach((a) => {
        a.setAttribute('href', '#' + prefix + a.getAttribute('href').slice(1));
      });
    }
    if (opts.base || opts.asset) {
      const rebase = (v) => {
        // Absolute URLs, protocol-relative, fragments and root-absolute
        // paths already say where they point. Only a genuinely relative
        // path is ambiguous, and it is ambiguous because the reader is
        // looking at the file from somewhere else in the tree.
        if (!opts.base || !v || /^([a-z][a-z0-9+.-]*:|\/\/|#|\/)/i.test(v)) return v;
        try { return new URL(v, opts.base).href; } catch (e) { return v; }
      };
      // What the file SHOWS comes from the bytes the page carries for it
      // first: a viewed file's `base` is often only its path as authored,
      // which no URL can be resolved against, and its images then
      // resolved against the page. The same spellings the build scans.
      const shown = (v) => (opts.asset && v && opts.asset(v)) || rebase(v);
      const put = (el, attr, v) => { if (v !== el.getAttribute(attr)) el.setAttribute(attr, v); };
      holder.querySelectorAll('a[href]').forEach((a) => {
        const v = a.getAttribute('href');
        // As written, for the click to resolve from the file's place; a
        // URL rebased against `base` no longer says what it was relative to.
        if (opts.viewed && /^[^?#]*\.md(#|$)/i.test(v)) return;
        put(a, 'href', rebase(v));
      });
      holder.querySelectorAll('img[src], source[src], video[src], audio[src]').forEach((m) => {
        put(m, 'src', shown(m.getAttribute('src')));
      });
      holder.querySelectorAll('video[poster]').forEach((m) => put(m, 'poster', shown(m.getAttribute('poster'))));
      // srcset as the HTML parser reads it: a URL is a run of non-space
      // characters and commas at its end close the candidate; otherwise
      // its descriptors run to the next comma. A split on every comma
      // cuts a data: URI in two.
      const candidates = (s) => {
        const out = [];
        let i = 0;
        while (i < s.length) {
          while (i < s.length && /[\s,]/.test(s[i])) i++;
          let j = i;
          while (j < s.length && !/\s/.test(s[j])) j++;
          let url = s.slice(i, j);
          let desc = '';
          if (/,$/.test(url)) url = url.replace(/,+$/, '');
          else {
            const k = s.indexOf(',', j) < 0 ? s.length : s.indexOf(',', j);
            desc = s.slice(j, k).trim();
            j = k;
          }
          if (url) out.push(desc ? shown(url) + ' ' + desc : shown(url));
          i = j;
        }
        return out.join(', ');
      };
      holder.querySelectorAll('img[srcset], source[srcset]').forEach((m) => put(m, 'srcset', candidates(m.getAttribute('srcset'))));
    }

    while (holder.firstChild) host.appendChild(holder.firstChild);
    return inner.warnings;
  };

  window.OkuRenderer = OkuRenderer;

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { OkuRenderer.autoBoot(); });
  } else {
    OkuRenderer.autoBoot();
  }
})();
