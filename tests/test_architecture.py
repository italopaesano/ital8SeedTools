"""Rules of SPEC.md that can be checked by reading the sources."""

import ast
import re
import tomllib
from pathlib import Path

import pytest

from ital8_seed_tools.messages import LANGUAGES

PACKAGE = Path(__file__).resolve().parent.parent / "src" / "ital8_seed_tools"
CORE = sorted(PACKAGE.glob("*.py"))
ALL = sorted(PACKAGE.rglob("*.py"))


def imports(path):
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield "." * node.level + (node.module or "")
            yield from ("." * node.level + alias.name for alias in node.names)


@pytest.mark.parametrize("path", CORE, ids=lambda p: p.stem)
def test_core_module_is_short(path):
    assert len(path.read_text("utf-8").splitlines()) < 200  # C1


@pytest.mark.parametrize("path", CORE, ids=lambda p: p.stem)
def test_core_does_not_depend_on_interfaces(path):
    for name in imports(path):
        assert name.split(".")[0] != "gi"
        assert not re.match(r"\.+(gui|cli)\b", name)


@pytest.mark.parametrize("path", ALL, ids=lambda p: str(p.relative_to(PACKAGE)))
def test_forbidden_modules(path):
    # No weak generator (C4), no external program that could receive a password (C6).
    assert not {name.split(".")[0] for name in imports(path)} & {"random", "subprocess", "tempfile", "logging"}


def message_keys(node):
    """Keys, or prefixes ending with a dot, that the first argument of `text` can take."""
    if isinstance(node, ast.Constant):
        yield node.value
    elif isinstance(node, ast.IfExp):
        yield from message_keys(node.body)
        yield from message_keys(node.orelse)
    elif isinstance(node, ast.BinOp):
        yield from message_keys(node.left)
    elif isinstance(node, ast.JoinedStr):
        yield from message_keys(node.values[0])
    else:
        raise AssertionError(f"key not readable from the source, line {node.lineno}")


def used_message_keys():
    for path in ALL:
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name) or not node.args:
                continue
            if node.func.id == "text" and path.name != "errors.py":
                yield from message_keys(node.args[0])
            elif node.func.id == "table" and isinstance(node.args[0], ast.Constant):
                yield node.args[0].value + "."
            elif re.fullmatch(r"(I8st|Usage|Corrupt|Refused|Verify)Error", node.func.id):
                if isinstance(node.args[0], ast.Constant):
                    yield "error." + node.args[0].value


def leaves(node, prefix=""):
    for key, value in node.items():
        if isinstance(value, dict):
            yield from leaves(value, f"{prefix}{key}.")
        else:
            yield prefix + key


def in_language(language):
    return tomllib.loads((PACKAGE / f"messages_{language}.toml").read_text("utf-8"))


def test_every_language_says_the_same_things():
    """The same keys, with the same values to fill in; and nothing left in the first language by oversight."""
    def values(node, prefix=""):
        for key, value in node.items():
            yield from values(value, f"{prefix}{key}/") if isinstance(value, dict) else [(prefix + key, value)]

    first, *others = [dict(values(in_language(language))) for language in LANGUAGES]
    holes = lambda value: sorted(re.findall(r"\{[^}]*\}", value))
    for other in others:
        assert other.keys() == first.keys()
        assert not [key for key in first if not key.startswith("argparse/") and holes(first[key]) != holes(other[key])]
        same = {key for key in first if first[key] == other[key] and len(re.sub(r"\{[^}]*\}", "", first[key]).split()) > 2 and not key.startswith("argparse/")}
        assert not same, same
        assert all(len(other[f"gui/paper/{key}"].split()) == len(first[f"gui/paper/{key}"].split()) for key in ("months", "numbers"))


def test_messages_match_the_code():
    texts = set(leaves(in_language("it")))
    used = set(used_message_keys())
    prefixes = tuple(key for key in used if key.endswith("."))  # e.g. text("recipe.layer." + type)
    assert not {key for key in used if not key.endswith(".")} - texts, "missing texts"
    assert not {key for key in texts - used if not key.startswith(prefixes)}, "unused texts"


def test_the_specification_lists_every_module():
    text = (PACKAGE.parent.parent / "SPEC.md").read_text("utf-8")
    table = text[text.index("### 3.1 Moduli della libreria"):text.index("### 3.2 Dipendenze")]
    listed = set(re.findall(r"^\| `([a-z_]+)` \|", table, re.MULTILINE))
    assert listed == {path.stem for path in CORE} - {"__init__"}
