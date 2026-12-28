"""Reads `settings.toml`; it never writes it and it never holds secrets (§5)."""

import os
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from ..base.buildinfo import NAME
from ..base.messages import LANGUAGES, text

MAX_PIXELS = 100_000_000  # more than any image that can be used
THEMES = ("scacchi-chiaro", "tavolo-chiaro", "scacchi", "tavolo")  # the first is the one to start from


def language_of_the_system(variables: Mapping[str, str] = os.environ) -> str:
    """The one of the desktop, or of the terminal, if it is among ours; otherwise English, that more people can read (R-GUI-13)."""
    chosen = next((value for name in ("LC_ALL", "LC_MESSAGES", "LANG") if (value := variables.get(name))), "")
    wanted = [re.split("[_.@]", name)[0].lower() for name in (*variables.get("LANGUAGE", "").split(":"), chosen)]
    return next((name for name in wanted if name in LANGUAGES), "en")


@dataclass(frozen=True)
class Settings:
    min_pixels: int = 0
    theme: str = THEMES[0]
    language: str = field(default_factory=language_of_the_system)


# Key in the file -> field, and which values are valid (R-SET-4).
_KEYS = {
    "stego.min_pixels": ("min_pixels", lambda value: type(value) is int and 0 <= value <= MAX_PIXELS),
    "gui.theme": ("theme", lambda value: value in THEMES),
    "language": ("language", lambda value: value in LANGUAGES),
}


def paths() -> list[Path]:
    folders = ["/etc/xdg"]
    try:
        folders.insert(0, os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    except RuntimeError:  # a user without a folder
        pass
    return [Path(folder) / NAME / "settings.toml" for folder in folders]


def load() -> tuple[Settings, list[str]]:
    """Return the settings and the warnings about what was ignored (R-SET-5)."""
    for path in paths():
        try:
            data = tomllib.loads(path.read_text("utf-8"))
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            return Settings(), [text("settings.unreadable", path=path)]
        return _interpret(data, path)
    return Settings(), []


def _interpret(data: dict, path: Path) -> tuple[Settings, list[str]]:
    given: dict[str, object] = {}
    for section, content in data.items():
        given |= {f"{section}.{key}": value for key, value in content.items()} if isinstance(content, dict) else {section: content}
    values, warnings = {}, []
    for key, value in given.items():
        if key not in _KEYS:
            warnings.append(text("settings.unknown", key=key, path=path))
            continue
        name, valid = _KEYS[key]
        if valid(value):
            values[name] = value
        else:
            warnings.append(text("settings.invalid", key=key, path=path))
    return Settings(**values), warnings
