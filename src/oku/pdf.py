"""`oku pdf` — one page, printed to PDF by the Chromium `oku verify` drives.

The page is built the way `oku build` builds a standalone file — the same
converter, the same `build_standalone` — into a directory that lives for
this command only, and printed from there. So the PDF is the delivered
page on paper, not a second rendering path that can drift from it.

Three things decide the shape:

- **Finished, not quiet.** A chart draws when it is connected, a diagram
  behind Mermaid's fetch, a formula behind KaTeX's; a fixed wait prints
  whichever of them happened to be done. The print waits for the kit's
  own signals: `__okuRendered` (the walk), `__okuFigures.renderAll()` and
  `pending() === 0` (figures held back for the reader), `__okuBusy() === 0`
  (draws in flight), every `oku-diagram` drawn or showing its parse error,
  and `document.fonts.ready`. A page that never gets there is an error,
  never a PDF with holes in it.
- **No network.** Every request that is not `file:`/`data:`/`blob:` is
  refused and named. The kit, the vendored mermaid / Prism / KaTeX and
  the typefaces come from the build's `_oku/vendor/` copy beside the
  page, so the fonts embedded in the PDF are the vendored ones, and a
  document printed for someone tells nobody who printed it.
- **Light, A4, the reader's settings gone.** A fresh browser context:
  no stored theme, text scale, width or pinned drawer, and
  `prefers-color-scheme: light`. A filtered table prints every row.
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
from pathlib import Path

from oku import cli

# Paper names as `--format` takes them, and as CSS `@page size` spells them.
PAPER = {"a4": "A4", "letter": "letter"}

# A4 at 96 px/in, so a figure is laid out for the width it is printed at
# rather than scaled down from a desk-width drawing.
_VIEWPORT = {"width": 794, "height": 1123}

_LOCAL_SCHEMES = ("file:", "data:", "blob:", "about:")

_WALKED = "() => window.__okuRendered === true || !window.OkuRenderer"
_DRAW_ALL = "() => { if (window.__okuFigures) window.__okuFigures.renderAll(); }"
_SETTLED = """() =>
  (!window.__okuFigures || window.__okuFigures.pending() === 0) &&
  (!window.__okuBusy || window.__okuBusy() === 0) &&
  [...document.querySelectorAll('oku-diagram')]
    .every((d) => d._rendered || /Parse error/i.test(d.textContent))"""
_UNSETTLED = """() => ({
  pending: window.__okuFigures ? window.__okuFigures.pending() : 0,
  busy: window.__okuBusy ? window.__okuBusy() : 0,
  diagrams: [...document.querySelectorAll('oku-diagram')]
    .filter((d) => !(d._rendered || /Parse error/i.test(d.textContent))).length,
})"""
# Fonts, then two frames: the last layout change (a label refit after a
# face lands) has painted before the page is handed to the printer.
_FONTS_AND_FRAMES = """() => document.fonts.ready.then(() =>
  new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))))"""

_PAGE_OBJECT = re.compile(rb"/Type\s*/Page(?![a-zA-Z])")


class PdfError(Exception):
    """A page `oku pdf` cannot print, in words for the person who asked."""


def count_pages(pdf: bytes) -> int:
    """Pages in a PDF Chromium wrote. Skia writes each page dictionary as a
    plain object (no object streams), so counting `/Type /Page` — and not
    `/Pages` — is the page count."""
    return len(_PAGE_OBJECT.findall(pdf))


def source_for(path: Path) -> Path | None:
    """The markdown a print of `path` is built from, or None when `path` is
    already a built page and is printed as it is.

    A `.md` is itself. An `.html` that still loads the kit by reference is
    the stub `oku init` writes, which has no content of its own, so the
    page beside it is what gets printed. Any other `.html` carries its kit
    inline — a `dist/standalone` file, an `oku preview` page — and is the
    thing to print."""
    suffix = path.suffix.lower()
    if suffix == ".md":
        return path
    if suffix != ".html":
        raise PdfError(f"{path} is not a page: give a .md, or a built .html")
    text = path.read_text(encoding="utf-8", errors="replace")
    if 'src="_oku/renderer.js' not in text:
        return None
    sibling = cli._source_sibling(path)
    if sibling.suffix == ".md" and sibling.is_file():
        return sibling
    raise PdfError(
        f"{path} is the shell of a page and holds no content; give its .md, "
        "or a page `oku build` wrote under dist/standalone/"
    )


def build_page(md: Path, text: str, out_dir: Path) -> Path:
    """Write `md` as a standalone page under `out_dir`, the way `oku build`
    writes `dist/standalone/`, and return the HTML's path."""
    root = cli._preview_tree_root(md)
    page = cli.page_from_markdown(md, text, tree=root)
    rel = md.relative_to(root).with_suffix(".html")
    stub = cli._stub_for(page.get("t") or md.stem, lang=cli._lang_of_page(page))
    # No manifest: the site tree and the language switch are screen
    # chrome, and print hides both.
    cli.build_standalone([(root / rel, stub, page)], out_dir, root)
    return out_dir / rel


def render_pdf(html: Path, out: Path, paper: str = "a4", *, browser=None, timeout_ms: int = 60000) -> dict:  # noqa: ANN001
    """Open `html` in headless Chromium, wait until the kit has drawn all of
    it, and print it to `out`.

    `browser` is a playwright Browser to print in; without one this starts
    the Chromium `oku verify` uses and closes it after. Returns {"pages",
    "theme", "requests", "blocked", "errors"}: the page count, the theme the
    page was painted in, every URL it asked for, the ones refused for
    leaving the machine, and page errors.
    """
    if browser is not None:
        return _print_in(browser, html, out, paper, timeout_ms)

    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        try:
            own = p.chromium.launch()
        except PlaywrightError as err:
            if "Executable doesn't exist" not in str(err):
                raise
            raise PdfError(
                "oku pdf needs the Chromium this playwright pins: run "
                f"`{Path(sys.executable).name} -m playwright install chromium` with the "
                f"python that runs oku ({sys.executable}), or `./ctl deploy` in the oku repository"
            ) from err
        try:
            return _print_in(own, html, out, paper, timeout_ms)
        finally:
            own.close()


def _print_in(browser, html: Path, out: Path, paper: str, timeout_ms: int) -> dict:  # noqa: ANN001
    from playwright.sync_api import Error as PlaywrightError

    requests: list[str] = []
    blocked: list[str] = []
    errors: list[str] = []

    def guard(route) -> None:  # noqa: ANN001 - playwright's Route
        url = route.request.url
        if url.startswith(_LOCAL_SCHEMES):
            route.continue_()
        else:
            blocked.append(url)
            route.abort()

    ctx = browser.new_context(viewport=_VIEWPORT, color_scheme="light", reduced_motion="reduce")
    try:
        # A stored dark theme would win over the colour scheme; a fresh
        # context has none, and this says so rather than relying on it.
        ctx.add_init_script("try { localStorage.setItem('theme-pref', 'light'); } catch (e) {}")
        ctx.route("**/*", guard)
        page = ctx.new_page()
        page.on("request", lambda r: requests.append(r.url))
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        page.emulate_media(media="print")
        page.goto(html.as_uri(), wait_until="load")
        try:
            page.wait_for_function(_WALKED, timeout=timeout_ms)
            page.evaluate(_DRAW_ALL)
            page.wait_for_function(_SETTLED, timeout=timeout_ms)
            page.evaluate(_FONTS_AND_FRAMES)
            # A face landing can refit a label and redraw a chart.
            page.evaluate(_DRAW_ALL)
            page.wait_for_function(_SETTLED, timeout=timeout_ms)
        except PlaywrightError as err:
            left = page.evaluate(_UNSETTLED)
            raise PdfError(
                f"{html.name} never finished drawing (figures waiting {left['pending']}, "
                f"draws in flight {left['busy']}, diagrams undrawn {left['diagrams']}); no PDF written"
            ) from err
        if paper != "a4":
            # chrome.css says A4; one more rule names the other paper, so
            # the margins and the page numbers stay the stylesheet's.
            page.add_style_tag(content=f"@page {{ size: {PAPER[paper]}; }}")
        theme = page.evaluate("() => document.documentElement.getAttribute('data-theme')")
        out.parent.mkdir(parents=True, exist_ok=True)
        data = page.pdf(
            path=str(out), prefer_css_page_size=True, print_background=True, outline=True, tagged=True
        )
    finally:
        ctx.close()
    return {
        "pages": count_pages(data),
        "theme": theme,
        "requests": requests,
        "blocked": blocked,
        "errors": errors,
    }


def _ensure_vendor(md: Path, text: str) -> None:
    """Fetch the vendored dependencies once, as `oku build` does, so the
    page draws its diagrams, code and type from local copies."""
    if not cli.vendor_is_complete():
        print("  fetching mermaid, Prism and the typefaces once so the page prints offline …")
        cli.fetch_vendor(quiet=True)
    page = cli.page_from_markdown(md, text, tree=cli._preview_tree_root(md))
    cli.fetch_prism_langs(cli.page_code_langs(page), quiet=True)
    if not cli.vendor_fonts_present():
        print(
            "  ! the vendored typefaces are missing, so the PDF uses system fonts "
            "(`oku vendor` fetches them; it needs a network once)"
        )


def _default_out(path: Path) -> Path:
    return Path.cwd() / "dist" / "pdf" / f"{path.stem}.pdf"


def cmd_pdf(args: argparse.Namespace) -> int:
    try:
        import playwright.sync_api  # noqa: F401
    except ImportError:
        print(
            "✗ oku pdf needs playwright, which the `oku[verify]` extra carries: "
            "run `./ctl deploy` in the oku repository, which installs it with its browser",
            file=sys.stderr,
        )
        return 2

    path = Path(args.page).expanduser().resolve()
    if not path.is_file():
        print(f"✗ {path} does not exist", file=sys.stderr)
        return 1
    try:
        md = source_for(path)
    except PdfError as err:
        print(f"✗ {err}", file=sys.stderr)
        return 1
    out = Path(args.out).expanduser().resolve() if args.out else _default_out(md or path)

    try:
        if md is None:
            stats = render_pdf(path, out, args.format)
        else:
            text = md.read_text(encoding="utf-8")
            # `oku check` first, as the build runs it: the page inside its
            # tree, so a link to another page's anchor is judged too.
            try:
                report = cli.check_buffer(md, text)
            except cli.PreviewError as err:
                print(f"✗ {err}", file=sys.stderr)
                return 1
            issues = report["issues"]
            for it in issues:
                if it["severity"] in ("error", "warning"):
                    mark = "✗" if it["severity"] == "error" else "!"
                    line = f":{it['line']}" if it.get("line") else ""
                    print(f"  {mark} {md.name}{line} [{it['code']}] {it['message']}")
            errors = [it for it in issues if it["severity"] == "error"]
            if errors:
                print(f"✗ {len(errors)} error(s) from oku check; no PDF written", file=sys.stderr)
                return 1
            _ensure_vendor(md, text)
            # Lives for this command only: the PDF is the artifact.
            with tempfile.TemporaryDirectory(prefix="oku-pdf-") as tmp:
                html = build_page(md, text, Path(tmp))
                stats = render_pdf(html, out, args.format)
    except PdfError as err:
        print(f"✗ {err}", file=sys.stderr)
        return 1

    for url in dict.fromkeys(stats["blocked"]):
        print(f"  ! refused a request to {url} — oku pdf prints from local files only")
    for err in dict.fromkeys(stats["errors"]):
        print(f"  ! page error: {err}")
    print(f"✓ {out} — {stats['pages']} page(s), {PAPER[args.format]}")
    return 0
