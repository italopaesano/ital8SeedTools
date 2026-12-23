"""Every text shown to the user, loaded from one file so that it can be translated."""

import tomllib
from functools import cache
from importlib.resources import files


@cache
def _texts() -> dict:
    return tomllib.loads(files(__package__).joinpath("messages_it.toml").read_text("utf-8"))


def text(key: str, /, **values: object) -> str:
    """Return the text for a dotted key, for example `error.truncated`."""
    node = _texts()
    for part in key.split("."):
        node = node[part]
    return node.format(**values) if values else node
