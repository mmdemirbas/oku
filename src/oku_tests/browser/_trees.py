"""Opening both built trees, each over the transport it is delivered on.

`dist/standalone` is a set of self-contained files a reader opens over
file://; `dist/site` is a shared-assets site whose pages fetch, so it is
served over HTTP. A behaviour that holds in one and not the other is the
defect test_delivery_parity exists for, so the newer tests ask both.
"""

from __future__ import annotations

import argparse
import contextlib
import http.server
import os
import threading
from pathlib import Path

from oku import cli


@contextlib.contextmanager
def tree_url(dist: Path, mode: str):
    """Yield a format string, `url.format(stem)` opening `<stem>.html` of
    the `mode` tree ("standalone" or "site")."""
    tree = dist / mode
    if mode == "standalone":
        yield tree.as_uri() + "/{}.html"
        return
    handler = type(
        "H",
        (http.server.SimpleHTTPRequestHandler,),
        {
            "__init__": lambda s, *a, **k: http.server.SimpleHTTPRequestHandler.__init__(
                s, *a, directory=str(tree), **k
            ),
            "log_message": lambda *a: None,
        },
    )
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/{{}}.html"
    finally:
        httpd.shutdown()
        httpd.server_close()


def built(root: Path, body: str, front: str = "") -> Path:
    """`dist` of a tree of one page, `p`, with `body` under its front matter."""
    (root / "p.md").write_text(f"---\ntitle: T\nlazy_figures: false\n{front}---\n\n{body}", encoding="utf-8")
    cwd = os.getcwd()
    os.chdir(root)
    try:
        assert cli.cmd_init(argparse.Namespace()) in (0, None)
        assert cli.cmd_build(argparse.Namespace(clean=False, allow_errors=False)) == 0
    finally:
        os.chdir(cwd)
    return root / "dist"
