"""Every text shown to the user, loaded from one file so that it can be translated."""

import tomllib
from functools import cache
from importlib.resources import files


@cache
def _texts() -> dict:
    return tomllib.loads(files(__package__).joinpath("messages_it.toml").read_text("utf-8"))


def printable(value: str) -> str:
    """Names and headers come from files: no terminal commands, no characters that cannot be shown."""
    return "".join(c if c.isprintable() else "\N{REPLACEMENT CHARACTER}" for c in value)


def _plain(value: object) -> object:
    return printable(value) if isinstance(value, str) else value


def text(key: str, /, **values: object) -> str:
    """Return the text for a dotted key, for example `error.truncated`."""
    node = _texts()
    for part in key.split("."):
        node = node[part]
    return node.format(**{name: _plain(value) for name, value in values.items()}) if values else node


def table(name: str) -> dict[str, str]:
    """A whole section, for texts whose keys are not known in advance."""
    return dict(_texts()[name])
