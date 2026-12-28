import fcntl
import json
import os
import tempfile
from pathlib import Path

import pytest
from hypothesis import HealthCheck, settings

from ital8_seed_tools.layers import kdf, stego

os.environ["LANGUAGE"] = "it"  # the program follows the system: here its texts are read in one language, on any computer

ROOT = Path(__file__).resolve().parent.parent
VECTORS = ROOT / "vectors"

# Invented data: always the same in a build, that must not fail by chance; new ones, and many more, when looking for faults.
_ALWAYS = {"deadline": None, "database": None, "suppress_health_check": [HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.data_too_large]}
settings.register_profile("build", derandomize=True, max_examples=100, **_ALWAYS)
settings.register_profile("deep", max_examples=int(os.environ.get("I8ST_DEEP") or 1), **_ALWAYS)
settings.load_profile("deep" if os.environ.get("I8ST_DEEP") else "build")


LOCK = Path(tempfile.gettempdir()) / f"ital8-seed-tools-{os.getuid()}.lock"
_derive = kdf.derive


def one_at_a_time(name, params, password, salt):
    """Some passwords take two gigabytes: many tests run together, but these wait for each other."""
    try:
        large = kdf.memory_needed(name, params) > 2**28
    except (KeyError, TypeError, OverflowError):  # parameters made to be refused
        large = False
    if not large:
        return _derive(name, params, password, salt)
    with open(LOCK, "w", encoding="ascii") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _derive(name, params, password, salt)


kdf.derive = one_at_a_time

# One gigabyte for each password of an image, and many tests at once: here almost nothing, except where it is asked for.
REAL = dict(stego.PARAMS)
stego.PARAMS.update(memory_kib=64, passes=1, lanes=1)


@pytest.fixture
def as_released(monkeypatch):
    """The password of an image as slow as it really is: for the values and the backups that have to stay the same."""
    for name, value in REAL.items():
        monkeypatch.setitem(stego.PARAMS, name, value)


@pytest.fixture(scope="session")
def ext():
    """Vectors published by the RFCs, by BIP32 and by SeedSigner."""
    return json.loads((VECTORS / "ext.json").read_text("utf-8"))
