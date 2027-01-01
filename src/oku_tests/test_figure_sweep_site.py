"""`build.py --site` empties the folder it is given, so it takes only the name of a folder of its own.

The deletion is replaced before `main` runs: a guard that fails here removes nothing.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "_figure_sweep_build_site", ROOT / "tools" / "figure_sweep" / "build.py"
)
_build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_build)


@pytest.mark.parametrize("site", ["", ".", "..", "../other", "site/../../other", "{abs}"])
def test_site_outside_the_sweep_is_refused(site, tmp_path, monkeypatch, capsys):
    removed: list[object] = []
    (tmp_path / "sweep" / "site").mkdir(parents=True)
    (tmp_path / "other").mkdir()

    def record(path, *_, **__):
        removed.append(path)
        raise AssertionError(f"would have removed {path}")

    monkeypatch.setattr(_build.shutil, "rmtree", record)
    monkeypatch.setattr(_build, "OUT", tmp_path / "sweep")
    monkeypatch.setattr(_build, "SITE", tmp_path / "sweep" / "site")
    monkeypatch.setattr("sys.argv", ["build.py", "--no-build", "--site", site.format(abs=tmp_path / "other")])
    with pytest.raises(SystemExit) as stopped:
        _build.main()
    assert stopped.value.code == 2
    assert removed == []
    assert "--site is the name of one folder" in capsys.readouterr().err
