"""Diagram text cannot change how Mermaid trusts it, and a failed render
leaves nothing behind.

Diagram source is not always the reader's own: agents write it, and a
board renders any Markdown file through the kit. The kit says
`securityLevel: 'strict'` instead of leaving it to Mermaid's default, and
a `%%{init}%%` in the text cannot lift it: asked for `sandbox`, a render
that obeyed would return an `<iframe>` instead of an `<svg>`.

`suppressErrorRendering: true` is the other half. Without it a render that
throws (Mermaid 12.4.1, `flowchart LR\\n  A -->`) leaves its scratch
`<div id="d<id>">` and the error drawing on `<body>`: measured, two
elements per failure, outside any diagram host. The kit used to sweep for
them on a timer; with the setting Mermaid removes them itself.
"""

from __future__ import annotations

from ._wait import until

PROBE = """async () => {
  await __mermaidLoader.load();
  __mermaidLoader.reset();
  const out = {};
  const r = await mermaid.render('okd-sec1',
    '%%{init: {"securityLevel": "sandbox"}}%%\\nflowchart LR\\n  A --> B');
  out.svg = r.svg.startsWith('<svg');
  out.threw = false;
  try { await mermaid.render('okd-sec2', 'flowchart LR\\n  A -->'); } catch (e) { out.threw = true; }
  out.leftover = document.querySelectorAll('#dokd-sec2, #okd-sec2, #dokd-sec1, #okd-sec1').length;
  return out;
}"""


def test_diagram_text_cannot_lift_the_security_level_and_failures_leave_nothing(page, site_url):
    page.goto(f"{site_url}/docs/index.html")
    until(page, "() => window.__okuRendered === true", what="the page rendered")
    got = page.evaluate(PROBE)
    assert got == {"svg": True, "threw": True, "leftover": 0}, got
