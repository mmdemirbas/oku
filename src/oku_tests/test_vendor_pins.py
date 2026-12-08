"""The vendored Mermaid is one release, named by its bytes.

`_MERMAID_VERSION` was "10", a range: `oku vendor` fetched whatever 10.x
jsDelivr served and never looked at the file again, so a copy vendored
once stayed for good. 10.x bundles a KaTeX with GHSA-238p-pmpm-9mq7, and
moving the pin would not have moved a single installed copy, because the
fetch skipped any file that existed. Measured on this checkout: the
vendored file was 10.9.8 (KaTeX 0.16.45) after the pin said 12.

Now the pin carries the file's SRI digest. The fetch refuses other bytes,
a vendored copy with another digest counts as missing and is replaced,
and chrome.js's CDN fallback asks for the same release with the same
digest as `integrity`.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

from oku import cli

CHROME = (Path(__file__).resolve().parents[2] / "kit" / "chrome.js").read_text(encoding="utf-8")


def test_the_cdn_fallback_is_the_vendored_release_with_its_digest() -> None:
    urls = re.findall(r"https://cdn\.jsdelivr\.net/npm/mermaid@[^'\"]+", CHROME)
    assert urls == [cli._MERMAID_CDN], urls
    digests = re.findall(r"integrity = '([^']+)'", CHROME)
    assert digests == [cli._MERMAID_SRI], digests
    assert re.fullmatch(r"\d+\.\d+\.\d+", cli._MERMAID_VERSION), "a range is not a pin"


def _fake_vendor(tmp_path: Path, monkeypatch, served: bytes) -> Path:
    vendor = tmp_path / "vendor"
    monkeypatch.setattr(cli, "vendor_dir", lambda: vendor)
    monkeypatch.setitem(cli._VENDOR_SRI, "mermaid.min.js", cli._sri(b"// mermaid 12\n"))
    monkeypatch.setattr(cli, "_vendor_files", lambda: [("mermaid.min.js", cli._MERMAID_CDN)])
    monkeypatch.setattr("urllib.request.urlopen", lambda url, timeout=None: io.BytesIO(served))
    return vendor / "mermaid.min.js"


def test_a_copy_of_another_release_is_replaced(tmp_path: Path, monkeypatch) -> None:
    dest = _fake_vendor(tmp_path, monkeypatch, b"// mermaid 12\n")
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"// mermaid 10.9.8\n")
    assert not cli.vendor_is_complete()
    assert cli.fetch_vendor(quiet=True) == (1, 0)
    assert dest.read_bytes() == b"// mermaid 12\n"
    assert cli.vendor_is_complete()
    assert cli.fetch_vendor(quiet=True) == (0, 1)


def test_bytes_that_are_not_the_pinned_release_are_not_written(tmp_path: Path, monkeypatch) -> None:
    dest = _fake_vendor(tmp_path, monkeypatch, b"// something else\n")
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"// mermaid 10.9.8\n")
    assert cli.fetch_vendor(quiet=True) == (0, 0)
    # Neither the refused bytes nor the old release: the page falls back
    # to the pinned CDN copy rather than serving the release the pin left.
    assert not dest.exists()
    assert not cli.vendor_is_complete()
