"""`./ctl deploy` installs every project's oku, so it refuses unmerged code.

On 2026-12-25 an agent ran it by accident from a linked worktree, and for
two minutes every project on the machine built with an untested CLI. The
guard refuses a linked worktree and a HEAD that is not on main, before
anything is installed; `--from-branch` is the deliberate way past it.
"""

import shutil
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def _repo(tmp_path):
    root = tmp_path / "oku"
    root.mkdir()
    for name in ("ctl", "ajans.toml"):
        shutil.copy2(REPO / name, root / name)
    _git(root, "init", "-q", "-b", "main")
    _git(root, "-c", "user.email=t@t", "-c", "user.name=t", "add", ".")
    _git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base")
    return root


def _deploy(cwd, *args):
    return subprocess.run(["./ctl", "deploy", *args], cwd=cwd, capture_output=True, text=True, timeout=60)


def test_a_linked_worktree_is_refused(tmp_path):
    root = _repo(tmp_path)
    wt = tmp_path / "wt"
    _git(root, "worktree", "add", "-q", "-b", "feature", str(wt))
    r = _deploy(wt)
    assert r.returncode == 75, r.stderr
    assert "linked worktree" in r.stderr
    assert "installing the global oku" not in r.stdout


def test_a_commit_not_on_main_is_refused(tmp_path):
    root = _repo(tmp_path)
    _git(root, "checkout", "-q", "-b", "feature")
    (root / "x").write_text("x")
    _git(root, "-c", "user.email=t@t", "-c", "user.name=t", "add", "x")
    _git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x")
    r = _deploy(root)
    assert r.returncode == 75, r.stderr
    assert "not on main" in r.stderr
    assert "installing the global oku" not in r.stdout


def test_from_branch_gets_past_the_guard(tmp_path):
    root = _repo(tmp_path)
    wt = tmp_path / "wt"
    _git(root, "worktree", "add", "-q", "-b", "feature", str(wt))
    # Replace the installer so the test reaches past the guard without
    # touching the machine's real global tool.
    ctl = (wt / "ctl").read_text()
    real = "install_tool() {\n  deploy_guard\n"
    # Without this the test would go on and install the machine's global oku.
    assert ctl.count(real) == 1, "install_tool changed shape; the stub no longer replaces it"
    ctl = ctl.replace(real, real + "  echo PAST-GUARD; return 0\n")
    (wt / "ctl").write_text(ctl)
    r = _deploy(wt, "--from-branch")
    assert r.returncode == 0, r.stderr
    assert "PAST-GUARD" in r.stdout


def test_deploy_fetches_the_browser_verify_webkit_opens():
    # `oku verify --webkit` exits 2 when WebKit is missing; deploy is what
    # installs the global tool's browsers, so it must fetch WebKit too.
    ctl = (REPO / "ctl").read_text()
    body = ctl.split("install_verify_browser() {", 1)[1].split("\n}", 1)[0]
    assert "playwright install" in body
    assert "webkit" in body.split("playwright install", 1)[1].split("\n", 1)[0]
