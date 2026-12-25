"""Start a page as a reader who once unpinned the contents.

Direction B pins the contents by default on a screen of 1100px or more
when the reader has never chosen. Tests about what a reader's own
gestures do from the CLOSED state start from a stored '0', which wins
over the default; every gesture they check is unchanged. Written only
when nothing is stored, so a pin a test makes survives its reloads.
"""

from __future__ import annotations


def reader_chose_unpinned(page) -> None:
    page.add_init_script(
        "try { if (localStorage.getItem('oku-drawer-pinned') === null)"
        " localStorage.setItem('oku-drawer-pinned', '0'); } catch (e) {}"
    )
