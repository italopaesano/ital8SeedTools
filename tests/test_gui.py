"""Runs the scenarios of the interface, only on a virtual screen: they take over keyboard and mouse."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

NAMES = ["generate", "protect_words", "protect_and_recover_file", "recover_seed", "damaged_seed", "cancel_and_clipboard",
         "words_hide_by_themselves", "generation_command"]


@pytest.mark.skipif("I8ST_VIRTUAL_SCREEN" not in os.environ, reason="needs a virtual screen, see nix/interface.nix")
@pytest.mark.parametrize("name", NAMES)
def test_scenario(name, tmp_path):
    shots = Path(os.environ.get("I8ST_SHOTS", tmp_path)) / name
    shots.mkdir(parents=True, exist_ok=True)
    home = tmp_path / "home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home)}
    env.pop("XDG_CONFIG_HOME", None)
    run = subprocess.run([sys.executable, Path(__file__).with_name("gui_scenarios.py"), name, shots],
                         env=env, capture_output=True, text=True, timeout=400)
    assert run.returncode == 0, run.stderr[-3000:]
    assert "Traceback" not in run.stderr and "CRITICAL" not in run.stderr, run.stderr[-3000:]
    # The program writes only the files the user asked for (R-AMB-3).
    hidden = [str(path.relative_to(home)) for path in home.rglob("*") if path.is_file() and ".cache" in path.parts]
    assert hidden == [] and not (home / ".local").exists() and not (home / ".config").exists()
