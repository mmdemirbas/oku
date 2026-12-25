"""Pages of shipped chart examples, as shipped and grown four times, served for a browser test.

The figure sweep (`tools/figure_sweep/`) grows every list in an example
four times (`many`) and lengthens its strings (`manywordy`). Its own
`variants()` is imported rather than copied, so a test and the tool
cannot disagree about what "four times the data" means.
"""

from __future__ import annotations

import http.server
import importlib.util
import json
import sys
import threading
from contextlib import contextmanager
from pathlib import Path

from oku import cli
from oku_tests._examples import examples

from ._wait import page_quiet

ROOT = Path(__file__).resolve().parents[3]
KIT = ROOT / "kit"
CHARTS = examples()["charts"]


def load_tool(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_sweep = load_tool("_figure_sweep_build", ROOT / "tools" / "figure_sweep" / "build.py")


def variant(payload: dict, name: str) -> dict:
    return _sweep.variants(payload)[name]


def _page(title: str, figures: dict[str, dict]) -> str:
    # Each figure in its own section, id `c-<name>`, so a measurement can
    # be scoped to one figure on a shared page.
    body = "\n\n".join(
        f"## {name} {{#c-{name}}}\n\n```oku-chart\n{json.dumps(payload)}\n```"
        for name, payload in figures.items()
    )
    return f"---\ntitle: {title}\nsummary: Dense figures.\n---\n\n{body}\n"


@contextmanager
def serve(directory: Path, pages: dict[str, dict[str, dict]]):
    """Write one page per entry of `pages` ({page: {figure: payload}}) and serve them."""
    (directory / "_oku").symlink_to(KIT, target_is_directory=True)
    (directory / "kit.json").write_text(json.dumps({"name": "probe", "accent": "teal"}), encoding="utf-8")
    for name, figures in pages.items():
        (directory / f"{name}.md").write_text(_page(name, figures), encoding="utf-8")
        (directory / f"{name}.html").write_text(
            cli._stub_for(name, inline_manifest={"schema_version": 1, "root": ".", "pages": []}),
            encoding="utf-8",
        )
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cli._make_serve_handler(directory))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()


def open_page(browser, url: str, width: int):
    pg = browser.new_page(viewport={"width": width, "height": 900})
    pg.goto(url)
    pg.wait_for_function("() => window.__okuRendered === true", timeout=60000)
    pg.evaluate("() => document.fonts.ready")
    page_quiet(pg)
    return pg
