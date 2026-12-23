"""Reads `settings.toml`; it never writes it and it never holds secrets (§5)."""

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .buildinfo import NAME
from .messages import text


@dataclass(frozen=True)
class Settings:
    min_pixels: int = 0


def paths() -> list[Path]:
    user = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return [Path(folder) / NAME / "settings.toml" for folder in (user, "/etc/xdg")]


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
    warnings, min_pixels = [], 0
    stego = data.pop("stego", {})
    unknown = [str(key) for key in data]
    if isinstance(stego, dict):
        value = stego.pop("min_pixels", 0)
        unknown += [f"stego.{key}" for key in stego]
        if type(value) is int and value >= 0:
            min_pixels = value
        else:
            warnings.append(text("settings.invalid", key="stego.min_pixels", path=path))
    else:
        unknown.append("stego")
    warnings += [text("settings.unknown", key=key, path=path) for key in unknown]
    return Settings(min_pixels), warnings
