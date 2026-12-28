"""Runs the scenarios of the interface, only on a virtual screen: they take over keyboard and mouse."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from traces import CALLS, written

TRACED = ["by_hand"]
MONKEYS, SECONDS = range(int(os.environ.get("I8ST_MONKEYS") or 3)), float(os.environ.get("I8ST_MONKEY_SECONDS") or 40)
CONFIGURED = ["theme_menu"]
NAMES = ["by_hand", "skipped", "passing_by", "played_by_the_computer", "warnings_on_passwords", "same_password", "image_alone", "the_map_is_saved", "whole_letters", "printed_page", "without_encryption", "on_paper", "names_already_taken", "choosing_an_image", "in_english", "second_thoughts", "no_image_at_hand", "wrong_paper", "protect_words", "protect_and_recover_file",
         "recover_seed", "unusual_chain", "damaged_seed", "too_little_memory", "leaving", "leaving_while_working", "secrets_cannot_be_copied",
         "words_cover_by_themselves", "two_codes", "words_in_the_clipboard", "folders_in_order", "a_mouse_that_does_not_move", "minimised_and_back", "slow_computer", "too_much_for_a_wall", "no_memory_for_a_wall", "an_image_without_colours", "environment_changes", "a_question_nobody_saw", "chip_without_permission", "chip_that_fails", "readable_colours", "every_page_in_every_theme", "every_page_in_every_language", "letters_of_every_language", "sheets_in_every_language", "there_and_back_in_every_language", "theme_menu", "generation_command", "generation_command_asks"]


@pytest.mark.skipif("I8ST_VIRTUAL_SCREEN" not in os.environ, reason="needs a virtual screen, see nix/interface.nix")
@pytest.mark.parametrize("name", NAMES)
def test_scenario(name, tmp_path):
    shots = Path(os.environ.get("I8ST_SHOTS", tmp_path)) / name
    shots.mkdir(parents=True, exist_ok=True)
    home = tmp_path / "home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home), "CUPS_SERVER": "localhost:1"}  # nobody answers there: no test uses a real printer
    env.pop("XDG_CONFIG_HOME", None)
    command = [sys.executable, Path(__file__).with_name("gui_scenarios.py"), name, shots]
    if name in TRACED:
        command = ["strace", "-f", "-qq", "-y", "-e", f"trace={CALLS}", "-o", tmp_path / "trace", *command]
    run = subprocess.run(command, env=env, cwd=home, capture_output=True, text=True, timeout=400)
    assert run.returncode == 0, run.stderr[-3000:]
    assert "Traceback" not in run.stderr and "CRITICAL" not in run.stderr, run.stderr[-3000:]
    assert not complaints(run.stderr), complaints(run.stderr)  # what whoever starts the program from a terminal would see
    # The program writes only the files the user asked for (R-AMB-3).
    hidden = [str(path.relative_to(home)) for path in home.rglob("*") if path.is_file() and ".cache" in path.parts]
    assert hidden == [] and not (home / ".local").exists() and (home / ".config").exists() == (name in CONFIGURED)
    if name in TRACED:
        check_writes((tmp_path / "trace").read_text(), home, shots)


@pytest.mark.skipif("I8ST_VIRTUAL_SCREEN" not in os.environ or os.path.exists("/run/dbus"), reason="only on a virtual screen, and never on a real computer: see dev/recinto.sh")
@pytest.mark.parametrize("seed", MONKEYS)
def test_monkey(seed, tmp_path):
    """Somebody who presses everything, while sticks disappear and disks fill up: nothing breaks, whatever the order."""
    env = {**os.environ, "HOME": str(tmp_path), "CUPS_SERVER": "localhost:1"}
    env.pop("XDG_CONFIG_HOME", None)
    run = subprocess.run([sys.executable, Path(__file__).with_name("gui_monkey.py"), str(seed), str(SECONDS)], env=env, cwd=tmp_path, capture_output=True, text=True, timeout=SECONDS + 120)
    assert run.returncode == 0, run.stdout[-6000:] + run.stderr[-2500:]


@pytest.mark.skipif("I8ST_VIRTUAL_SCREEN" not in os.environ, reason="needs a virtual screen, see nix/interface.nix")
def test_other_warnings_are_still_shown():
    """Only two known sentences are left out: a new one must reach whoever can understand it."""
    script = """
import ital8_seed_tools.gui
from gi.repository import GLib
for domain, message in (("Gdk", "gdk_frame_timings_submitted() called on submitted frame."), ("Gtk", "Attempting to write '/x/recently-used.xbel'"),
                        ("Gtk", "a new one"), ("Gdk", "another")):
    GLib.log_variant(domain, GLib.LogLevelFlags.LEVEL_WARNING, GLib.Variant("a{sv}", {"MESSAGE": GLib.Variant("s", message)}))
"""
    said = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=60)
    assert said.returncode == 0 and complaints(said.stderr) == ["a new one", "another"], said.stderr


def complaints(said: str) -> list[str]:
    """The warnings of the libraries of the interface; not the ones that the poor screen of the tests brings with it."""
    return sorted({line.split("WARNING **: ")[-1].split(": ", 1)[-1] for line in said.splitlines() if "WARNING" in line and "ontconfig" not in line})


def check_writes(trace: str, home: Path, shots: Path) -> None:
    """Every file opened for writing, by any process, apart from the screenshots (R-TEST-13)."""
    # In the Nix sandbox the builder can write in the cache of the fonts; on a real system it belongs to root.
    found = {path for path in written(trace) if not path.startswith((str(shots), "/var/cache/fontconfig")) and "strano" not in path}
    prepared = {str(home / name) for name in ("chiavetta1", "chiavetta2", "copertura.png", "piccola.png", "appunti.zip")}
    asked = {str(home / name) for name in ("chiavetta1/backup.7z", "chiavetta2/ricetta.md", "chiavetta2/ricetta.pdf")}
    assert found - prepared == asked, sorted(found - prepared - asked)
