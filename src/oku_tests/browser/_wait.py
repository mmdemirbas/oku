"""Wait for the thing you are waiting for.

The browser suite held 205 s of `wait_for_timeout(...)` across 212
calls. A fixed sleep is wrong in both directions at once: it is dead
time on every run where the work finished in 80 ms, and it is a flake
on the one run where the machine was busy — and the flake arrives as a
failure in an assertion that has nothing to do with timing, which is
the expensive part.

Every helper here waits on a CONDITION and raises naming what it was
waiting for. `timeout` is a ceiling, not a duration: a passing run pays
one polling interval, not the ceiling.
"""

from __future__ import annotations

import json

DEFAULT_TIMEOUT = 20000
POLL = 50


def until(page, expression: str, *, timeout: int = DEFAULT_TIMEOUT, what: str = "") -> None:
    """Wait until a JS expression is truthy.

    `expression` is function source — `() => …` — the same shape
    `page.evaluate` takes.
    """
    try:
        page.wait_for_function(expression, timeout=timeout, polling=POLL)
    except Exception as exc:  # noqa: BLE001 - re-raised naming the condition
        raise AssertionError(f"never became true: {what or expression}") from exc


def until_changed(page, expression: str, before, *, timeout: int = DEFAULT_TIMEOUT, what: str = "") -> None:
    """Wait until a JS expression stops returning `before`.

    The shape a re-render needs. A theme flip replaces an SVG whose
    selector is unchanged, so "is it there" answers yes throughout and
    only "is it different" is the question being asked.

    The comparison is baked into the expression rather than passed as
    an argument, because Playwright serialises arguments as data and a
    function cannot travel that way.

    This used to give a second reason — that rebuilding one with `eval`
    inside the page is refused by the CSP a built page carries — and
    that reason was not true. There is no CSP anywhere in the kit or the
    CLI, and measured on a built standalone page opened over `file://`,
    `new Function('return 6*7')()` returns 42 and so does `eval`. The
    first reason is sufficient on its own; a comment asserting a
    mechanism the code does not have is worse than a shorter one.
    """
    until(
        page,
        f"() => {{ const v = ({expression})(); return v !== {json.dumps(before)}; }}",
        timeout=timeout,
        what=what or f"{expression} changed from {before!r}",
    )


def diagram_drawn(page, selector: str = "oku-diagram", *, timeout: int = 30000) -> None:
    """Mermaid is lazy-loaded and renders asynchronously, which is why
    every diagram assertion in the suite sat behind a 4 s sleep.

    A parse error counts as drawn: it is the outcome several of these
    tests are measuring, and waiting the full ceiling for an SVG that
    is never coming turns one assertion failure into a timeout.
    """
    until(
        page,
        f"() => {{ const d = document.querySelector({json.dumps(selector)});"
        " return !!d && (!!d.querySelector('svg') || /Parse error/.test(d.textContent)); }",
        timeout=timeout,
        what=f"{selector} drew an svg (or reported a parse error)",
    )


def highlighted(page, selector: str = "pre code", *, timeout: int = DEFAULT_TIMEOUT) -> None:
    """Prism fetches its grammar and rewrites the block when it
    arrives."""
    until(
        page,
        f"() => {{ const c = document.querySelector({json.dumps(selector)});"
        " return !!c && !!c.querySelector('.token, .okt-code-line'); }",
        timeout=timeout,
        what=f"{selector} was highlighted",
    )


def after_rerender(page, action, *, selector: str = "oku-diagram", timeout: int = 30000):
    """Run `action`, then wait until `selector` holds a NEW rendering.

    The shape every theme-flip assertion needs and none of them had. A
    flip replaces each diagram's `<svg>` — Mermaid re-runs on
    `oku:theme-changed` — so "is there an svg" answers yes throughout,
    and the tests waited out a fixed 1.5–3.2 s instead. That number is
    wrong in both directions: dead time on a run where the redraw landed
    in 200 ms, and a flake on the one run where the machine was busy,
    arriving as a colour assertion that has nothing to do with timing.

    The old nodes are STAMPED before the action rather than compared
    afterwards, because the identity of an element cannot cross into the
    page as an argument and its id is Mermaid's to choose. A stamp also
    makes the two halves impossible to half-use: a wait with no stamp
    would find no unstamped node only until the first render, and would
    then return instantly forever — a silent no-op that looks like a
    fast test.

    Returns whatever `action` returned, so it wraps a call that already
    had a value to give.
    """
    page.evaluate(
        "(sel) => document.querySelectorAll(sel + ' svg').forEach((s) => { s.dataset.okuPrevRender = '1'; })",
        selector,
    )
    result = action()
    until(
        page,
        "() => {"
        f" const hosts = [...document.querySelectorAll({json.dumps(selector)})];"
        " if (!hosts.length) return false;"
        " return hosts.every((h) => {"
        "   const s = h.querySelector('svg:not(.okt-bar *)');"
        "   return (s && !s.dataset.okuPrevRender) || /Parse error/.test(h.textContent); }); }",
        timeout=timeout,
        what=f"every {selector} drew again after the action",
    )
    return result


def settled(sample, *, samples: int = 3, interval: float = 0.15, timeout: float = 20.0, what: str = ""):
    """Wait until a PYTHON-side observation stops changing.

    `stable` polls inside the page, which is right for anything the DOM
    knows about. Network traffic is not one of those: the request list a
    test asserts on is built by Playwright event handlers, in Python, and
    the page cannot see it. Mirroring the count back into the page with
    an `evaluate` from inside a request handler is the other way to do
    this and it is worse — it re-enters the driver during navigation.

    Same contract as `stable`: a passing run pays `samples` intervals,
    not the ceiling.
    """
    import time

    deadline = time.monotonic() + timeout
    last, hits = object(), 0
    while time.monotonic() < deadline:
        now = sample()
        if now == last:
            hits += 1
            if hits >= samples:
                return now
        else:
            last, hits = now, 0
        time.sleep(interval)
    raise AssertionError(f"never settled: {what or 'the sampled value'} (last {last!r})")


def stable(
    page,
    expression: str,
    *,
    arg=None,
    samples: int = 3,
    timeout: int = DEFAULT_TIMEOUT,
    what: str = "",
) -> None:
    """Wait until a JS expression returns the same value `samples`
    polls running.

    For the settles that have no single event to hang off: a CSS
    transition, a scroll coming to rest, a render pass that keeps
    appending. `window.__okuRendered` says the walk finished, and the
    charts, the lightbox and Prism all keep working after it — which is
    why those sleeps were there and why deleting them without a
    replacement would trade dead time for a flake.

    A passing run pays `samples` polling intervals, not the ceiling.
    """
    page.evaluate(
        "() => { window.__okuWaitSig = undefined; window.__okuWaitHits = 0;"
        " window.__okuWaitPolls = 0; window.__okuWaitTrail = []; }"
    )
    call = f"({expression})({json.dumps(arg)})" if arg is not None else f"({expression})()"
    try:
        until(
            page,
            "() => {"
            f" const sig = JSON.stringify({call});"
            " window.__okuWaitPolls++;"
            " if (window.__okuWaitSig === sig) window.__okuWaitHits++;"
            " else { window.__okuWaitSig = sig; window.__okuWaitHits = 0;"
            "        window.__okuWaitTrail.push([Math.round(performance.now()), sig]);"
            "        if (window.__okuWaitTrail.length > 12) window.__okuWaitTrail.shift(); }"
            f" return window.__okuWaitHits >= {samples}; }}",
            timeout=timeout,
            what=what or f"{expression} stopped changing",
        )
    except AssertionError as exc:
        # "Never settled" says nothing about WHY. How many polls ran and
        # what the value did tell a starved page (few polls) from one
        # that kept moving (many changes) from one that oscillated (two
        # values alternating) — the three need three different fixes.
        try:
            seen = page.evaluate("() => ({ polls: window.__okuWaitPolls, trail: window.__okuWaitTrail })")
        except Exception:  # noqa: BLE001 - the page may be gone; the original error stands
            raise exc from None
        raise AssertionError(
            f"{exc} — {seen['polls']} polls, last changes [ms, value]: {seen['trail']}"
        ) from exc


def measured(page, expression: str, arg=None, *, samples: int = 3, timeout: int = DEFAULT_TIMEOUT):
    """Wait until `expression` stops changing, then return its value.

    The shape almost every remaining fixed sleep in this suite had: hover
    something, sleep, read a computed style or a box. What those sleeps
    were waiting for is a CSS transition, and a transition has no event
    worth binding to — but it does have an end, and the end is the value
    the assertion is about to read holding still.

    Watching that value rather than the clock also closes the gap the
    sleeps left open in the other direction: the wait and the assertion
    now share one expression, so a test cannot settle on one thing and
    measure another. A hover that tints a row and moves it would have
    passed a `box_stable` and failed the tint; here there is nothing to
    keep in step.
    """
    stable(page, expression, arg=arg, samples=samples, timeout=timeout, what=f"{expression} settled")
    return page.evaluate(expression, arg) if arg is not None else page.evaluate(expression)


def box_stable(page, *selectors: str, timeout: int = DEFAULT_TIMEOUT) -> None:
    """Every named element's box stopped moving — a transition finished.

    Measuring a box mid-transition reports a real number for a layout
    that does not exist yet, which is how a geometry assertion fails on
    a loaded machine and nowhere else.

    Pass EVERY element the assertion measures. Waiting on one of them
    and asserting about two is the same bug in a new place: pinning the
    drawer at 1600px moves the panel and leaves `main` exactly where it
    was, so a wait on `main` alone returns while the panel is still
    sliding and the test reads its position mid-transition.
    """
    assert selectors, "box_stable needs something to watch"
    stable(
        page,
        f"() => {json.dumps(list(selectors))}.map((sel) => {{"
        " const el = document.querySelector(sel); if (!el) return null;"
        " const r = el.getBoundingClientRect();"
        " return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; })",
        timeout=timeout,
        what=f"{', '.join(selectors)} stopped moving",
    )


def scroll_stable(page, *, timeout: int = DEFAULT_TIMEOUT) -> None:
    """Smooth scrolling came to rest."""
    stable(page, "() => Math.round(window.scrollY)", timeout=timeout, what="the page stopped scrolling")


def page_quiet(page, *, rendered: bool = True, timeout: int = DEFAULT_TIMEOUT) -> None:
    """The render pass stopped adding to the document.

    `window.__okuRendered` marks the end of the renderer's walk, not
    the end of the page: charts size themselves, Prism rewrites blocks
    when a grammar lands, and the rail builds its marks. The height and
    the element count together catch all three.

    The flag is waited on FIRST, and it is not redundant with the poll
    after it. A stability poll answers "nothing changed between two
    samples", which a page that has not started rendering satisfies
    perfectly — so on a loaded machine this returned while the document
    was still the stub. Measured: a full run at load average 145 gave
    `test_heading_outline.py` an outline with zero headings, zero
    callouts and zero titles, which read as three assertion failures
    about the kit's heading levels on a page the kit had not drawn yet.
    Both halves are needed — the flag alone fires before the charts have
    sized — and this is the shape the flag was added for: a waiter that
    cannot observe the event it missed asks the state instead.

    `rendered=False` is for a page that is MEANT not to render — the one
    caller opens a stub whose page source is deliberately unreachable.
    The renderer reports that on the console and returns without setting
    the flag, so there is no "finished unsuccessfully" state to wait for;
    waiting for success on a page under test for its failure would just
    spend the timeout. Passing it is a claim about the fixture, which is
    why it is a keyword and not a default.
    """
    if rendered:
        until(
            page,
            "() => window.__okuRendered === true",
            timeout=timeout,
            what="the renderer finished its walk",
        )
    # The walk also starts work that finishes behind a fetch — a
    # Mermaid draw, Prism's sweep, a KaTeX formula — and the document
    # holds still while it is in flight, which the poll below cannot
    # tell from finished. CI caught a diagram still `Rendering…` in
    # one built tree and drawn in the other. The kit counts that work;
    # a page without the kit has none to count. Asked with or without
    # the renderer: a page that uses the kit for its chrome alone still
    # draws its figures behind a fetch.
    until(
        page,
        "() => typeof window.__okuBusy !== 'function' || window.__okuBusy() === 0",
        timeout=timeout,
        what="the kit finished what the walk started (diagrams, code, math)",
    )
    stable(
        page,
        "() => [document.body.scrollHeight, document.querySelectorAll('*').length]",
        timeout=timeout,
        what="the page stopped changing size",
    )


def frames(page, n: int = 2) -> None:
    """Wait for `n` animation frames.

    For work the kit defers to `requestAnimationFrame` (the rail's swell,
    a write moved out of a ResizeObserver callback, the ink after a theme
    flip) and for a scroll event, which the browser dispatches in the
    frame after the scroll. A frame is the browser's own step, so a
    throttled CPU makes it later and never makes it wrong.
    """
    page.evaluate(
        "(n) => new Promise((done) => { const step = () => (--n <= 0 ? done() : requestAnimationFrame(step));"
        " requestAnimationFrame(step); })",
        n,
    )


def transitions_done(page) -> None:
    """Every finite CSS transition and animation on the page has finished.

    A transition is an `Animation` with a `finished` promise, so a fade
    has an end to wait for. The style is read first, because a transition
    starts at the style change a pending class or attribute write has not
    had yet. Infinite animations (a spinner) are left out, or this would
    never return.
    """
    page.evaluate(
        "async () => { getComputedStyle(document.body).opacity; document.body.getBoundingClientRect();"
        " await Promise.all(document.getAnimations()"
        "   .filter((a) => a.effect && a.effect.getComputedTiming().endTime !== Infinity)"
        "   .map((a) => a.finished.catch(() => null))); }"
    )


# The same two waits for code that runs inside one `evaluate`, spliced in
# at the top of an async function body.
JS_WAITS = (
    "const frames = (n = 2) => new Promise((done) => {"
    " const step = () => (--n <= 0 ? done() : requestAnimationFrame(step)); requestAnimationFrame(step); });"
    " const waitFor = (f, ms = 15000) => new Promise((done, fail) => { const t0 = performance.now();"
    " (function poll() { let v; try { v = f(); } catch (e) { v = null; }"
    " if (v) return done(v); if (performance.now() - t0 > ms) return fail(new Error('timed out waiting for ' + f));"
    " requestAnimationFrame(poll); })(); });"
)
