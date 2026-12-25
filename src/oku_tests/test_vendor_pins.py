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


# ---------- KaTeX ----------
#
# The same rule for the second pinned dependency, with one more file
# kind: the stylesheet names twenty faces beside itself, so the pin is
# per file, and a face the sheet asks for that the pin does not carry
# would be a request that fails offline.


def test_katex_is_one_release_with_every_file_pinned() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", cli._KATEX_VERSION), "a range is not a pin"
    assert cli._KATEX_CDN == f"https://cdn.jsdelivr.net/npm/katex@{cli._KATEX_VERSION}/dist/"
    vendored = {rel for rel, _url in cli._vendor_files() if rel.startswith("katex/")}
    assert vendored == {f"katex/{name}" for name in cli._KATEX_FILES}
    assert all(cli._VENDOR_SRI[rel].startswith("sha384-") for rel in vendored)


def test_the_katex_fallback_is_the_vendored_release_with_its_digests() -> None:
    cdn = re.findall(r"var CDN = '(https://cdn\.jsdelivr\.net/npm/katex@[^']+)'", CHROME)
    assert cdn == [cli._KATEX_CDN], cdn
    assert re.findall(r"var SRI_JS = '([^']+)'", CHROME) == [cli._KATEX_FILES["katex.min.js"]]
    assert re.findall(r"var SRI_CSS = '([^']+)'", CHROME) == [cli._KATEX_FILES["katex.min.css"]]


def test_every_face_the_katex_sheet_names_is_pinned() -> None:
    css = cli.vendor_dir() / "katex" / "katex.min.css"
    if not css.exists() or cli._sri(css.read_bytes()) != cli._KATEX_FILES["katex.min.css"]:
        import pytest

        pytest.skip("no vendored KaTeX sheet of the pinned release")
    named = set(re.findall(r"url\((fonts/[^)]+\.woff2)\)", css.read_text(encoding="utf-8")))
    assert named and named == {n for n in cli._KATEX_FILES if n.startswith("fonts/")}
