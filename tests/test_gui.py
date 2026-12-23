"""Runs the scenarios of the interface, only on a virtual screen: they take over keyboard and mouse."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

CALLS = "openat,open,creat,mkdir,mkdirat,rename,renameat,renameat2,link,linkat,symlink,symlinkat,truncate"
TRACED = ["by_hand"]
CONFIGURED = ["theme_menu"]
NAMES = ["by_hand", "skipped", "passing_by", "played_by_the_computer", "protect_words", "protect_and_recover_file", "recover_seed", "damaged_seed",
         "too_little_memory", "leaving", "leaving_while_working", "secrets_cannot_be_copied", "words_cover_by_themselves",
         "environment_changes", "every_page_in_every_theme", "theme_menu", "generation_command", "generation_command_asks"]


@pytest.mark.skipif("I8ST_VIRTUAL_SCREEN" not in os.environ, reason="needs a virtual screen, see nix/interface.nix")
@pytest.mark.parametrize("name", NAMES)
def test_scenario(name, tmp_path):
    shots = Path(os.environ.get("I8ST_SHOTS", tmp_path)) / name
    shots.mkdir(parents=True, exist_ok=True)
    home = tmp_path / "home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home)}
    env.pop("XDG_CONFIG_HOME", None)
    command = [sys.executable, Path(__file__).with_name("gui_scenarios.py"), name, shots]
    if name in TRACED:
        command = ["strace", "-f", "-qq", "-y", "-e", f"trace={CALLS}", "-o", tmp_path / "trace", *command]
    run = subprocess.run(command, env=env, capture_output=True, text=True, timeout=400)
    assert run.returncode == 0, run.stderr[-3000:]
    assert "Traceback" not in run.stderr and "CRITICAL" not in run.stderr, run.stderr[-3000:]
    # The program writes only the files the user asked for (R-AMB-3).
    hidden = [str(path.relative_to(home)) for path in home.rglob("*") if path.is_file() and ".cache" in path.parts]
    assert hidden == [] and not (home / ".local").exists() and (home / ".config").exists() == (name in CONFIGURED)
    if name in TRACED:
        check_writes((tmp_path / "trace").read_text(), home, shots)


def check_writes(trace: str, home: Path, shots: Path) -> None:
    """Every file opened for writing, by any process, apart from the screenshots (R-TEST-13)."""
    written = set()
    for line in trace.splitlines():
        if re.search(r"O_WRONLY|O_RDWR|O_CREAT|mkdir|rename|link|truncate", line) and not re.search(r"= -1 |readlink", line):
            written |= {path for path in re.findall(r'"([^"]+)"', line) if not path.startswith(("/dev/", "/proc/", str(shots)))}
    # In the Nix sandbox the builder can write here; on a real system the folder belongs to root.
    written = {path for path in written if not path.startswith("/var/cache/fontconfig") and "strano" not in path}
    prepared = {str(home / name) for name in ("chiavetta1", "chiavetta2", "copertura.png", "piccola.png", "appunti.zip")}
    asked = {str(home / name) for name in ("chiavetta1/backup.7z", "chiavetta2/ricetta.md")}
    assert written - prepared == asked, sorted(written - prepared - asked)
