"""Print one figure's SVG element classes, fills and opacities. Usage: probe.py <site> <page> <theme> <selector>"""

import asyncio
import json
import pathlib
import sys

from playwright.async_api import async_playwright

HERE = pathlib.Path(__file__).resolve().parents[2] / "tmp" / "figure-sweep"
JS = """(sel) => [...document.querySelectorAll(sel)].slice(0, 40).map((e) => {
  const cs = getComputedStyle(e);
  return [e.tagName, e.getAttribute('class'), e.parentElement.getAttribute('class'), cs.fill, cs.fillOpacity, cs.opacity, cs.stroke, (e.textContent || '').trim().slice(0, 30)].join(' | ');
})"""


async def main() -> None:
    site, name, theme, sel = sys.argv[1:5]
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        await ctx.add_init_script(f"localStorage.setItem('theme-pref', {json.dumps(theme)})")
        pg = await ctx.new_page()
        await pg.goto((HERE / site / "dist" / "standalone" / f"{name}.html").as_uri())
        await pg.wait_for_function(
            "() => { const d = document.querySelector('oku-diagram'); return !d || d._rendered === true; }",
            timeout=30000,
        )
        await pg.wait_for_timeout(500)
        for line in await pg.evaluate(JS, sel):
            print(line)
        await b.close()


asyncio.run(main())
