"""The estimate encourages, and nothing else (R-STIMA-1)."""

import random
from pathlib import Path

from ital8_seed_tools.gui import estimate
from ital8_seed_tools.gui.estimate import Estimate


def keys(codes):
    result = Estimate()
    for code in codes:
        result.key(ord(code))
    return result.bits


def test_keys():
    chosen = random.Random(1)
    assert keys(chosen.sample([chr(i) for i in range(33, 127)], 56)) == 112  # two bits for each key
    assert keys("asdf" * 14) == 65  # a habit: only the moment counts
    assert keys("a" * 500) == 2  # a key held down
    sentence = "la casa di mia nonna aveva una porta verde e due finestre"
    assert 95 < keys(sentence) < 2 * len(sentence)


def test_only_the_interface_reads_it():
    package = Path(estimate.__file__).parent.parent
    readers = [path.name for folder in ("base", "seed", "layers", "system", "cli") for path in (package / folder).glob("*.py")
               if "estimate" in path.read_text("utf-8").replace("The estimate shown", "")]
    assert readers == []
