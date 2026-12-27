"""With what each version is made: the recipe says it, and so does docs/LIBRERIE.md (R-VER-7)."""

import importlib.util
import json
import platform
import shutil
from importlib import metadata

import pytest
from conftest import ROOT

from ital8_seed_tools.base import buildinfo
from ital8_seed_tools.layers import recipe

OURS = (ROOT / "flake.lock").exists() and (ROOT / "dev").exists()  # not in the package, that another system can build with its own libraries
only_here = pytest.mark.skipif(not OURS, reason="only in the whole project")


def test_the_recipe_says_which_libraries():
    """The ones really in use, for the program and for people."""
    value = recipe.Recipe([recipe.layer(recipe.FILE)])
    found = value.author["libraries"]
    assert found["python"] == platform.python_version() and found["py7zr"] == metadata.version("py7zr")
    assert set(found) == {"python", "argon2-cffi", "cryptography", "pillow", "py7zr", "pyzipper"} and "unknown" not in found.values()
    sheet = value.to_markdown().decode()
    assert f"py7zr {found['py7zr']}" in sheet and recipe.parse(sheet.encode()) == value


def test_a_library_that_does_not_say_its_version(monkeypatch):
    monkeypatch.setattr(buildinfo, "LIBRARIES", ("something-that-is-not-there",))
    assert buildinfo.libraries()["something-that-is-not-there"] == "unknown"


@pytest.mark.parametrize("author", [{}, {"libraries": None}, {"libraries": ["py7zr"]}, {"libraries": {}}])
def test_a_recipe_without_them_does_not_mention_them(author):
    """Those of the first versions, or made by somebody else."""
    assert recipe.Recipe([], author=author).made_with == "" and b"Librerie" not in recipe.Recipe([], author=author).to_markdown()


# ---- The table for people -------------------------------------------------------------------------------------------

@pytest.fixture
def tool(tmp_path, monkeypatch):
    """The script of the project, on a copy of the files that it reads."""
    for name in ("docs/LIBRERIE.md", "docs/CHANGELOG.md", "flake.lock", "src/ital8_seed_tools/base/buildinfo.py"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, tmp_path / name)
    spec = importlib.util.spec_from_file_location("librerie", ROOT / "dev" / "librerie.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "RADICE", tmp_path)
    written = {row[0]: row[-1] for row in module.tabella((tmp_path / "docs/LIBRERIE.md").read_text("utf-8"), "Librerie")[1:]}
    (tmp_path / "versions.json").write_text(json.dumps({name: value for name, value in written.items() if not name.startswith("nixpkgs")}), "utf-8")

    def run(*arguments):
        monkeypatch.setattr(module.sys, "argv", ["librerie.py", str(tmp_path / "versions.json"), *arguments])
        return module.main()

    return run, tmp_path


def change(path, old, new):
    text = path.read_text("utf-8")
    assert old in text
    path.write_text(text.replace(old, new), "utf-8")


@only_here
def test_the_table_says_the_truth(tool):
    assert tool[0]() == 0


@only_here
@pytest.mark.parametrize("file, old, new, said", [
    ("versions.json", "1.1.3", "1.2.0", "py7zr: nella tabella 1.1.3, in uso 1.2.0"),
    ("versions.json", '"segno"', '"other"', "other: nella tabella manca"),
    ("flake.lock", "1e69be93", "00000000", "nixpkgs: nella tabella"),
    ("docs/CHANGELOG.md", "## 0.0.5 —", "## 0.0.9 —", "la versione 0.0.9 non è in"),
    ("docs/LIBRERIE.md", "`b085df8f5125aeffebb1b5781a185be7c10022f5`", "—", "la versione 0.0.1 non è in"),
    ("docs/LIBRERIE.md", "- **1** —", "-", "non è scritto cosa cambia nell'insieme 1"),
    ("docs/LIBRERIE.md", "## Librerie", "## Altro", "non ci sono più")])
def test_what_is_not_true_is_noticed(tool, capsys, file, old, new, said):
    run, folder = tool
    change(folder / file, old, new)
    assert run() == 1 and said in capsys.readouterr().out


@only_here
def test_a_new_set_of_libraries(tool, capsys):
    """A column more, for the version in progress only; and it is not enough: somebody has to write what changes."""
    run, folder = tool
    before = (folder / "docs/LIBRERIE.md").read_text("utf-8")
    change(folder / "src/ital8_seed_tools/base/buildinfo.py", f'VERSION = "{buildinfo.VERSION}"', 'VERSION = "9.9.9"')
    change(folder / "versions.json", "1.1.3", "1.2.0")
    assert run("--scrivi") == 1 and "DA SCRIVERE" in capsys.readouterr().out
    after = (folder / "docs/LIBRERIE.md").read_text("utf-8")
    assert "|  | 1 | 2 |\n| --- | --- | --- |\n" in after and "| py7zr | 1.1.3 | 1.2.0 |" in after and "| segno | 1.6.6 | 1.6.6 |" in after
    assert "| --- | --- | --- | --- |\n| 9.9.9 | in corso | — | 2 |\n" in after and [line for line in before.splitlines() if "| 0.0.5 |" in line][0] in after
    change(folder / "docs/LIBRERIE.md", "DA SCRIVERE: cosa cambia, e se i backup vecchi si aprono ancora", "py7zr più recente; i backup vecchi si aprono")
    assert run() == 0 and run("--scrivi") == 0


@only_here
def test_a_released_version_is_never_changed(tool, capsys):
    """Its files have already been made with those libraries: other libraries want another version."""
    run, folder = tool
    before = (folder / "docs/LIBRERIE.md").read_text("utf-8")
    change(folder / "src/ital8_seed_tools/base/buildinfo.py", f'VERSION = "{buildinfo.VERSION}"', 'VERSION = "0.0.5"')
    change(folder / "versions.json", "1.1.3", "1.2.0")
    assert run("--scrivi") == 1 and "è già pubblicata" in capsys.readouterr().out
    assert (folder / "docs/LIBRERIE.md").read_text("utf-8") == before
