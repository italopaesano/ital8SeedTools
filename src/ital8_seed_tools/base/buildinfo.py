"""Name, version and source commit of the program, fixed when the package is built."""

import json
import platform
from importlib import metadata
from importlib.resources import files

NAME = "ital8-seed-tools"
VERSION = "0.0.8"
FORMAT_VERSION = 1
LIBRARIES = ("argon2-cffi", "cryptography", "pillow", "py7zr", "pyzipper")  # the ones that close the files, and open them


def _build_data() -> dict:
    try:
        return json.loads(files(__package__).joinpath("_build.json").read_text("utf-8"))
    except FileNotFoundError:  # running from the sources, outside the flake
        return {}


COMMIT: str = _build_data().get("commit", "unknown")
FLAKE_LOCK_SHA256: str = _build_data().get("flake_lock_sha256", "unknown")


def libraries() -> dict[str, str]:
    """The versions really in use, asked to the libraries themselves: another system can put its own in place of ours."""
    found = {"python": platform.python_version()}
    for name in LIBRARIES:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            found[name] = "unknown"
    return found


def program() -> dict:
    """The `program` object recorded in every file (Format §4)."""
    return {"name": NAME, "version": VERSION, "commit": COMMIT}
