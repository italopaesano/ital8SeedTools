"""The same program on a computer set up in another way: language, clock, folders, and variables that are not there."""

import json
import locale
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ital8_seed_tools.system import settings

SOURCES = os.pathsep.join([str(Path(settings.__file__).resolve().parents[2]), *filter(None, sys.path)])  # and the libraries, wherever they are
WHOLE = r"""
import hashlib, json, os, sys
from ital8_seed_tools.layers import chain, opening, recipe, seedfile
from ital8_seed_tools.layers.archive import Entry
from ital8_seed_tools.seed import generation, password
from ital8_seed_tools.cli import check, selftest
from ital8_seed_tools.system import envcheck, settings
fast = {"memory_kib": 8192, "passes": 1, "lanes": 1, "version": 19}
session = generation.Generation(); session.add_chip(); session.add_keys(); session.add_dice([(1, 1)])
words, secret = session.words(24), session.inner_password("words")
built = chain.protect(Entry("seed.json", seedfile.build(words)), "x", chain.Inner(secret, params=fast), None, chain.Container("7z", "Ìmmagine.png", "però"))
known = recipe.parse(recipe.Recipe(built.layers, location="Città").to_markdown())
found = opening.whole(built.data, lambda kind, _: {"7z": "però"}.get(kind, secret.upper()), known)
assert found.seed.words == words and not found.problem and known.location == "Città"
assert password.canonical("IDEA Industry") == "idea industry"
assert selftest.generation() and selftest.official() and selftest.file_formats()
envcheck.run(); settings.load(); check.main
print("fatto")
"""


def alone(tmp_path, **variables):
    """In another process, with these variables and no others; None takes one away."""
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "PYTHONPATH": SOURCES, "PYTHONDONTWRITEBYTECODE": "1", **variables}
    (tmp_path / "giro.py").write_text(WHOLE, "utf-8")
    return subprocess.run([sys.executable, "-W", "ignore", "giro.py"], env={name: value for name, value in env.items() if value is not None}, cwd=tmp_path, capture_output=True, text=True)


@pytest.mark.parametrize("variables", [
    {}, {"LANG": "C", "LC_ALL": "C"}, {"LC_ALL": "POSIX", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}, {"LANG": "tr_TR.UTF-8", "LC_ALL": "tr_TR.UTF-8"},
    {"TZ": "Pacific/Kiritimati"}, {"TZ": "America/St_Johns"}, {"TZ": "non esiste"}, {"HOME": None}, {"HOME": "/non-esiste"}, {"XDG_CONFIG_HOME": ""}, {"XDG_CONFIG_HOME": "relativa"},
    {"PYTHONHASHSEED": "1"}, {"PYTHONOPTIMIZE": "2"}, {"PYTHONIOENCODING": "ascii"}, {"COLUMNS": "10"}], ids=lambda v: " ".join(map(str, v.items())) or "plain")
def test_a_whole_circle_anywhere(tmp_path, variables):
    """A seed is made, closed, described, opened again, and the test vectors give the same values."""
    run = alone(tmp_path, **variables)
    assert run.returncode == 0 and "fatto" in run.stdout, run.stderr[-1500:]


def test_nobody_has_a_home(monkeypatch, tmp_path):
    """A user of the system without a folder of their own: the settings of everybody still count."""
    def nowhere():
        raise RuntimeError("Could not determine home directory.")

    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(settings.Path, "home", nowhere)
    assert [str(path) for path in settings.paths()] == ["/etc/xdg/ital8-seed-tools/settings.toml"]


def test_dates_are_written_in_the_same_way_everywhere(tmp_path):
    """UTC, with the digits of everybody, whatever the clock and the language of the computer (Format §2)."""
    code = "import json; from ital8_seed_tools.layers import canonical_json as c; print(json.dumps([c.timestamp(), c.parse_timestamp('2026-01-01T00:30:00+14:00').isoformat()]))"
    seen = set()
    for zone in ("UTC", "Pacific/Kiritimati", "America/Los_Angeles"):
        run = subprocess.run([sys.executable, "-c", code], env={"PATH": os.environ["PATH"], "PYTHONPATH": SOURCES, "TZ": zone, "HOME": str(tmp_path)}, capture_output=True, text=True, check=True)
        now, other = json.loads(run.stdout)
        seen.add(now[:13])
        assert other == "2025-12-31T10:30:00+00:00" and now.endswith("Z") and len(now) == 20 and now.isascii()
    assert len(seen) <= 2  # the hour can change between one and the other
    assert locale.getlocale() is not None
