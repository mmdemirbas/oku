"""Opening both built trees, each over the transport it is delivered on.

`dist/standalone` is a set of self-contained files a reader opens over
file://; `dist/site` is a shared-assets site whose pages fetch, so it is
served over HTTP. A behaviour that holds in one and not the other is the
defect test_delivery_parity exists for, so the newer tests ask both.
"""

from __future__ import annotations

import contextlib
import http.server
import threading
from pathlib import Path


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
