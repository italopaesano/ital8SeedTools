"""Backups made by every released version, with that version's own program: they must open for ever (Format §10).

They are made by `dev/old_backups.py` and never touched again. If one of these tests fails, somebody's backup would no longer open.
One exception, decided when nobody had any: the images made up to 0.0.5 are no longer read, and are not here (R-TEST-15).
"""

import contextlib
import hashlib
import io
import json
from pathlib import Path

import pytest

from ital8_seed_tools.base.errors import I8stError
from ital8_seed_tools.cli import check
from ital8_seed_tools.layers import opening, recipe

pytestmark = pytest.mark.usefixtures("as_released")

FOLDER = Path(__file__).parent / "backups"
CASES = [(folder.name, name) for folder in sorted(FOLDER.iterdir()) for name in json.loads((folder / "contenuto.json").read_text("utf-8"))]


def load(version, name):
    said = json.loads((FOLDER / version / "contenuto.json").read_text("utf-8"))[name]
    data = (FOLDER / version / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == said["file"], "somebody has changed a backup that is never to be changed"
    return data, (FOLDER / version / f"{name}.md").read_bytes(), said


@pytest.mark.parametrize("version, name", CASES)
def test_it_still_opens(version, name):
    """With its recipe and without, down to the same bytes and the same words."""
    data, sheet, said = load(version, name)
    for known in (recipe.parse(sheet), None):
        found = opening.whole(data, lambda kind, error: None if error else said["passwords"][kind], known)
        assert (found.name, hashlib.sha256(found.content).hexdigest()) == (said["entry"], said["content"])
        assert (found.seed.words if found.seed else None) == said["words"] and not found.problem


@pytest.mark.parametrize("version, name", CASES)
def test_its_recipe_is_still_understood(version, name):
    """The commands can check it, and add a layer to it, without changing what it says."""
    data, sheet, said = load(version, name)
    known = recipe.parse(sheet)
    known.check_outermost(data)
    assert recipe.parse(known.to_markdown()) == known and known.location == "nel cassetto" and known.author["version"] == version
    with contextlib.redirect_stdout(io.StringIO()) as shown:
        check._recipe(sheet, str(FOLDER / version / "ricetta"))
    assert "corrisponde" in shown.getvalue() or name in shown.getvalue()


@pytest.mark.parametrize("version, name", CASES)
def test_the_wrong_passwords_do_not_open_it(version, name):
    data, _, said = load(version, name)
    assert not opening.opened_by("sbagliata del tutto", [data])
    with pytest.raises(I8stError):
        found = opening.whole(data, lambda kind, error: None if error else "sbagliata del tutto")
        if not found.removed:
            raise I8stError("password-or-corrupt")


def test_every_release_is_here():
    """A release without its backups would be a promise that nobody keeps."""
    changelog = (Path(__file__).parent.parent / "docs" / "CHANGELOG.md").read_text("utf-8")
    released = [line.split()[1] for line in changelog.splitlines() if line.startswith("## ") and "in corso" not in line]
    assert sorted(released) == sorted(folder.name for folder in FOLDER.iterdir())
