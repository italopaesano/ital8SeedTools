"""Rules of SPEC.md that can be checked by reading the sources."""

import ast
import re
import tomllib
from pathlib import Path

import pytest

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


def used_message_keys():
    for path in ALL:
        source = path.read_text("utf-8")
        for key in re.findall(r"""\btext\(\s*["']([a-z0-9_.-]+)["']""", source):
            yield key
        for name in re.findall(r"""\btable\(\s*["']([a-z]+)["']""", source):
            yield f"{name}."
        for key in re.findall(r"""\b(?:I8st|Usage|Corrupt|Refused|Verify)Error\(\s*["']([a-z0-9_-]+)["']""", source):
            yield f"error.{key}"


def leaves(node, prefix=""):
    for key, value in node.items():
        if isinstance(value, dict):
            yield from leaves(value, f"{prefix}{key}.")
        else:
            yield prefix + key


def test_messages_match_the_code():
    texts = set(leaves(tomllib.loads((PACKAGE / "messages_it.toml").read_text("utf-8"))))
    used = set(used_message_keys())
    prefixes = tuple(key for key in used if key.endswith("."))  # e.g. text("recipe.layer." + type)
    assert not {key for key in used if not key.endswith(".")} - texts, "missing texts"
    assert not {key for key in texts - used if not key.startswith(prefixes)}, "unused texts"
