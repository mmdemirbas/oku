"""Every Mermaid diagram type the kit colours reads in both themes.

The kit hands Mermaid `theme: 'base'` and a palette resolved from its
tokens. Mermaid derives every per-type variable it is not given — by
hue rotation from `primaryColor` and a fixed darken — and the kit used
to give it only the flowchart/sequence/state set plus six `cScale`
entries whose labels were `--text`. Measured before the fix, in the
browser: mindmap and timeline section labels at 1.1-1.6:1 in dark and
2.1-3.2:1 in light, pie slices one to three at 1.04-1.18:1 against the
page, sections seven and up near-black under a black label in dark.

`mermaidPalette()` in chrome.js now sets every variable these types
read, from the two ramps: `--series-N-soft` plates under `--text`, and
`--series-N` marks. This file measures what the browser paints — the
label against every shape composited under it, and each line or mark
against the page — for every type, in both themes.
"""

from __future__ import annotations

import pytest

from ._paint import LABELS, STROKES
from ._wait import diagram_drawn, until

MINDMAP = "mindmap\n  root((Kit))\n" + "".join(f"    Dal {i}\n      Yaprak {i}\n" for i in range(1, 13))
TIMELINE = "timeline\n  title Dönemler\n" + "".join(
    f"  section Dönem {i}\n    {2010 + i} : Olay {i}\n" for i in range(1, 13)
)
SOURCES = {
    "mindmap": MINDMAP,
    "timeline": TIMELINE,
    "timeline-plain": "timeline\n  title Tarihçe\n  2024 : başlangıç\n  2025 : büyüme\n  2026 : olgunluk\n",
    "pie": "pie title Pay\n" + "".join(f'  "Dilim {i}" : {20 - i}\n' for i in range(1, 13)),
    "journey": (
        "journey\n  title Gün\n  section Sabah\n    Kahve: 5: Ben\n    Yol: 2: Ben\n"
        "  section Öğle\n    Yemek: 4: Ben, Ekip\n  section Akşam\n    Spor: 3: Ben\n"
    ),
    # gitGraph's lexer refuses a non-ASCII letter in a branch name (measured:
    # "unexpected character ->ş<-"), so these names are ASCII.
    "gitgraph": (
        "gitGraph\n  commit\n  branch gelistirme\n  commit\n  branch ozellik\n  commit\n"
        '  checkout main\n  commit\n  merge gelistirme\n  commit tag: "v1"\n'
    ),
    "quadrant": (
        "quadrantChart\n  title Öncelik\n  x-axis Düşük --> Yüksek\n  y-axis Az --> Çok\n"
        "  quadrant-1 Planla\n  quadrant-2 Yap\n  quadrant-3 Bırak\n  quadrant-4 Devret\n"
        "  Bir: [0.2, 0.8]\n  İki: [0.7, 0.7]\n  Üç: [0.3, 0.2]\n  Dört: [0.8, 0.3]\n"
    ),
    "xychart": (
        # xychart's lexer refuses an unquoted non-ASCII word (measured:
        # "Lexical error on line 2" for `title Satış`); quoted, it draws.
        'xychart-beta\n  title "Satış"\n  x-axis ["oca", "şub", "mar", "nis"]\n  y-axis "Adet" 0 --> 100\n'
        "  bar [30, 60, 45, 80]\n  line [20, 50, 40, 70]\n"
    ),
    "kanban": (
        "kanban\n  yapılacak[Yapılacak]\n    a[Tasarım]\n    b[Sınama]\n"
        "  sürüyor[Sürüyor]\n    c[Kodlama]\n  bitti[Bitti]\n    d[Kurulum]\n"
    ),
    "treemap": (
        'treemap-beta\n"Ürün"\n    "Web": 30\n    "Mobil": 20\n"Hizmet"\n    "Destek": 25\n    "Eğitim": 10\n'
    ),
    "gantt": (
        "gantt\n  dateFormat YYYY-MM-DD\n  excludes weekends\n  section Hazırlık\n    Tasarım :done, a, 2026-01-01, 5d\n"
        "    Kodlama :active, b, after a, 5d\n  section Sınama\n    Yük testi ortamının kurulması :c, after b, 2d\n"
        "  section Kurulum\n    Yayın :crit, d, after c, 3d\n"
    ),
    "packet": 'packet-beta\n  0-15: "Kaynak bağlantı noktası"\n  16-31: "Hedef bağlantı noktası"\n',
    # Mermaid's own defaults for a tree are black names and black lines, on
    # a dark page black on black.
    "tree": ('treeView-beta\n    "proje"\n        "kaynak"\n            "ana.py"\n        "belgeler"\n'),
    # Mermaid's venn colours are its own, made for a white page.
    "venn": (
        'venn-beta\n  title "Beceriler"\n  set A["Çizim"]\n  set B["Yazım"]\n  set C["Ölçüm"]\n  union A,B["Belge"]\n'
    ),
    # C4 writes every element's words in white, inline and !important:
    # the kit can only choose the fills. Relationship and boundary words
    # are literal #444444 / black attributes.
    "c4": (
        'C4Context\n  title Sistem\n  Person(a, "Okur", "belge okur")\n'
        '  Enterprise_Boundary(eb, "Kurum") {\n'
        '    System(b, "Kit", "sayfa çizer")\n    SystemDb(d, "Dizin", "arama")\n  }\n'
        '  System_Ext(c, "CDN", "dağıtır")\n  Person_Ext(p, "Yazar", "yazar")\n'
        '  Rel(a, b, "kullanır")\n  Rel(b, c, "yükler", "HTTPS")\n'
    ),
    "radar": (
        'radar-beta\n  axis a["Hız"], b["Bellek"], c["Boyut"], d["Bakım"]\n'
        '  curve x["Bir"]{4, 3, 2, 5}\n  curve y["İki"]{2, 5, 4, 3}\n  max 5\n'
    ),
}

# Lines and marks that carry the figure, and must be visible on the page.
MARKS = {
    "mindmap": ("path[class*='section-edge-']", "stroke"),
    "pie": ("path.pieCircle", "fill"),
    # gitGraph's lexer refuses a non-ASCII letter in a branch name (measured:
    # "unexpected character ->ş<-"), so these names are ASCII.
    # A merge commit's inner dot sits on its own outer ring, not the page.
    "gitgraph": ("circle[class*='commit']:not(.commit-merge):not(.commit-reverse)", "fill"),
    "xychart": (".plot rect, .plot path", "fill"),
    "radar": ("[class*='radarCurve-']", "stroke"),
    "tree": (".treeView-node-line", "stroke"),
    "venn": (".venn-circle path", "stroke"),
}

MOUNT = """([id, src]) => {
  const el = document.createElement('oku-diagram');
  el.id = id;
  const s = document.createElement('script');
  s.type = 'text/x-mermaid';
  s.textContent = src;
  el.appendChild(s);
  document.querySelector('main').appendChild(el);
}"""


def _drawn(page, sel):
    """Rendered, not merely holding an svg: the toolbar's icons are svgs
    and arrive before Mermaid has drawn anything."""
    diagram_drawn(page, sel)
    until(
        page,
        f"() => {{ const d = document.querySelector('{sel}'); return d._rendered === true || !!d.querySelector('.okd-error-card'); }}",
        what=f"{sel} rendered",
    )


@pytest.fixture(scope="module", params=["light", "dark"])
def drawn(request, browser, site_url):
    """One page per theme, every type mounted on it: ten diagrams for
    two loads, rather than twenty loads."""
    theme = request.param
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.add_init_script(f"try {{ localStorage.setItem('theme-pref', '{theme}'); }} catch (e) {{}}")
    page = ctx.new_page()
    page.goto(f"{site_url}/docs/index.html")
    page.wait_for_selector("main section")
    assert page.evaluate("() => document.documentElement.getAttribute('data-theme')") == theme
    for kind, src in SOURCES.items():
        page.evaluate(MOUNT, [f"pal-{kind}", src])
    for kind in SOURCES:
        _drawn(page, f"#pal-{kind}")
    yield theme, page
    ctx.close()


def _root(page, kind):
    handle = page.locator(f"#pal-{kind}").element_handle()
    error = page.evaluate("(el) => el.querySelector('.okd-error-card')?.textContent || ''", handle)
    assert not error, f"{kind} did not draw: {error[:300]}"
    return handle


@pytest.mark.parametrize("kind", list(SOURCES))
def test_every_label_clears_four_and_a_half_on_what_is_under_it(drawn, kind):
    theme, page = drawn
    labels = page.evaluate(LABELS, _root(page, kind))
    assert labels, f"{kind}: no label was measured, so nothing was asserted"
    worst = sorted(labels, key=lambda r: r["ratio"])[:4]
    assert worst[0]["ratio"] >= 4.5, f"{kind} in {theme}: {worst}"


@pytest.mark.parametrize("kind", list(MARKS))
def test_every_line_and_mark_is_visible_on_the_page(drawn, kind):
    theme, page = drawn
    sel, prop = MARKS[kind]
    marks = page.evaluate(STROKES, [_root(page, kind), sel, prop])
    assert marks, f"{kind}: no {sel} was measured"
    worst = sorted(marks, key=lambda r: r["ratio"])[:4]
    assert worst[0]["ratio"] >= 3.0, f"{kind} in {theme}: {worst}"


EDGE_LABELS = {
    "flowchart": "flowchart LR\n  A[Bir] -->|içerir| B[İki]\n  B -- tutar --> C[Üç]\n",
    "er": "erDiagram\n  MÜŞTERİ ||--o{ SİPARİŞ : verir\n  SİPARİŞ ||--|{ KALEM : içerir\n",
}

PLATE = """(root) => {
  const svg = [...root.querySelectorAll('svg')].sort((a, b) => b.getBoundingClientRect().width - a.getBoundingClientRect().width)[0];
  const host = getComputedStyle(root).backgroundColor;
  return [...svg.querySelectorAll('.edgeLabel')].filter((l) => l.textContent.trim()).map((l) => {
    // the label's plate: the opaque background of its HTML, or the rect
    // Mermaid draws under it, whichever is there
    let plate = null;
    for (const n of l.querySelectorAll('*')) {
      const c = getComputedStyle(n).backgroundColor;
      if (c && !/rgba\\(0, 0, 0, 0\\)|transparent/.test(c)) { plate = { colour: c, opacity: 1 }; break; }
    }
    const box = root.querySelector('.relationshipLabelBox');
    if (box && !plate) plate = { colour: getComputedStyle(box).fill, opacity: parseFloat(getComputedStyle(box).opacity) };
    return { text: l.textContent.trim(), plate, host };
  });
}"""


@pytest.mark.parametrize("kind", list(EDGE_LABELS))
def test_an_edge_label_sits_on_an_opaque_plate_in_the_diagrams_colour(drawn, kind):
    """Mermaid gives an HTML edge label half its background colour and
    an ER label box 0.7 opacity, so the line runs through the words —
    reported from the kit's own diagrams page (`contains`, `holds`)."""
    from ._colour import parse_rgb

    theme, page = drawn
    page.evaluate(MOUNT, [f"edge-{kind}", EDGE_LABELS[kind]])
    _drawn(page, f"#edge-{kind}")
    labels = page.evaluate(PLATE, page.locator(f"#edge-{kind}").element_handle())
    assert labels, f"{kind}: no edge label to measure"
    for lab in labels:
        assert lab["plate"], f"{kind} in {theme}: {lab['text']!r} has no plate"
        r, g, b, a = parse_rgb(lab["plate"]["colour"])
        assert a * lab["plate"]["opacity"] >= 0.99, (
            f"{kind} in {theme}: {lab['text']!r} plate is see-through: {lab}"
        )
        assert (r, g, b) == parse_rgb(lab["host"])[:3], (
            f"{kind} in {theme}: plate {lab['plate']} on host {lab['host']}"
        )
