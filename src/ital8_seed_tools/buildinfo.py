"""Name, version and source commit of the program, fixed when the package is built."""

import json
from importlib.resources import files

NAME = "ital8-seed-tools"
VERSION = "0.0.2"
FORMAT_VERSION = 1


def _build_data() -> dict:
    try:
        return json.loads(files(__package__).joinpath("_build.json").read_text("utf-8"))
    except FileNotFoundError:  # running from the sources, outside the flake
        return {}


COMMIT: str = _build_data().get("commit", "unknown")
FLAKE_LOCK_SHA256: str = _build_data().get("flake_lock_sha256", "unknown")


def program() -> dict:
    """The `program` object recorded in every file (Format §4)."""
    return {"name": NAME, "version": VERSION, "commit": COMMIT}
