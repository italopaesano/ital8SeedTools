"""Every text shown to the user, loaded from one file so that it can be translated."""

import tomllib
from functools import cache
from importlib.resources import files


@cache
def _texts() -> dict:
    return tomllib.loads(files(__package__).joinpath("messages_it.toml").read_text("utf-8"))


def _plain(value: object) -> object:
    """Names and headers come from files: they must not send commands to the terminal."""
    if not isinstance(value, str):
        return value
    return "".join(c if c.isprintable() else "\N{REPLACEMENT CHARACTER}" for c in value)


def text(key: str, /, **values: object) -> str:
    """Return the text for a dotted key, for example `error.truncated`."""
    node = _texts()
    for part in key.split("."):
        node = node[part]
    return node.format(**{name: _plain(value) for name, value in values.items()}) if values else node


def table(name: str) -> dict[str, str]:
    """A whole section, for texts whose keys are not known in advance."""
    return dict(_texts()[name])
