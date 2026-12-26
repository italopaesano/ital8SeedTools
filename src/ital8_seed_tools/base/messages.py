"""Every text shown to the user, loaded from one file so that it can be translated."""

import tomllib
from functools import cache
from importlib.resources import files

LANGUAGES = "it", "en"  # one file each, with the same keys; the first is the one to start from
_language = LANGUAGES[0]


def speak(language: str) -> None:
    """From now on every text is in this language."""
    global _language
    _language = language


def spoken() -> str:
    return _language


@cache
def _load(language: str) -> dict:
    return tomllib.loads(files(__package__).joinpath(f"messages_{language}.toml").read_text("utf-8"))


def printable(value: str) -> str:
    """Names and headers come from files: no terminal commands, no characters that cannot be shown."""
    return "".join(c if c.isprintable() else "\N{REPLACEMENT CHARACTER}" for c in value)


def _plain(value: object) -> object:
    return printable(value) if isinstance(value, str) else value


def text(key: str, /, **values: object) -> str:
    """Return the text for a dotted key, for example `error.truncated`."""
    node = _load(_language)
    for part in key.split("."):
        node = node[part]
    return node.format(**{name: _plain(value) for name, value in values.items()}) if values else node


def table(name: str) -> dict[str, str]:
    """A whole section, for texts whose keys are not known in advance."""
    return dict(_load(_language)[name])
