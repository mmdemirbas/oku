"""The Pages workflow gives the documentation its addresses (`tools/site_addresses.py`)."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("site_addresses", REPO / "tools" / "site_addresses.py")
site_addresses = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(site_addresses)

BASE = "https://tools.example.com/oku/"


def _tree(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")


def test_every_page_is_listed_and_carries_its_canonical_address(tmp_path: Path) -> None:
    page = "<!doctype html><html><head><title>t</title></head></html>"
    landing = '<head><link rel="canonical" href="https://elsewhere.example.com/"></head>'
    stub = '<meta http-equiv="refresh" content="0; url=charts.html">'
    _tree(
        tmp_path,
        {
            "robots.txt": f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n",
            "sitemap.xml": "<urlset/>",
            "index.html": landing,
            "assets/figure.html": page,
            "docs/index.html": page,
            "docs/charts.html": page,
            "docs/old.html": stub,
            "docs/_oku/kit.html": page,
            "docs/pagefind/ui.html": page,
        },
    )

    assert site_addresses.publish(tmp_path) == 3

    listed = re.findall(r"<loc>(.*?)</loc>", (tmp_path / "sitemap.xml").read_text(encoding="utf-8"))
    assert listed == [BASE, BASE + "docs/", BASE + "docs/charts.html"]
    read = lambda name: (tmp_path / name).read_text(encoding="utf-8")  # noqa: E731
    assert f'<link rel="canonical" href="{BASE}docs/charts.html">' in read("docs/charts.html")
    assert f'<link rel="canonical" href="{BASE}docs/">' in read("docs/index.html")
    # A page that names its own canonical keeps it, and a stub is left alone.
    assert read("index.html") == landing
    assert read("docs/old.html") == stub

    site_addresses.publish(tmp_path)
    assert read("docs/charts.html").count('rel="canonical"') == 1


def test_the_workflow_runs_it_after_assembling_the_tree() -> None:
    workflow = (REPO / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    assert workflow.index("cp -R docs/dist/site/. out/docs/") < workflow.index("tools/site_addresses.py out")
