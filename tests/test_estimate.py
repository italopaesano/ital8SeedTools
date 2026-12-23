"""The estimate encourages, and nothing else (R-STIMA-1)."""

import random
from pathlib import Path

import pytest

from ital8_seed_tools import estimate
from ital8_seed_tools.estimate import Estimate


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


def test_clicks():
    result = Estimate()
    for cell in (3, 3, 4, 3):
        result.click(cell)
    assert result.bits == 4 + 1 + 4 + 4


def test_motions():
    result = Estimate()
    result.motion(10, 10)
    result.motion(11, 11)  # too close
    assert result.bits == pytest.approx(0.02)
    for step in range(5000):
        result.motion(step * 3, 0)
    assert result.bits == pytest.approx(40)


def test_virtual_rolls():
    result = Estimate()
    result.virtual_roll()
    assert result.bits == 1


def test_no_other_core_module_reads_it():
    core = Path(estimate.__file__).parent
    readers = [path.name for path in core.glob("*.py") if path.name != "estimate.py" and "estimate" in path.read_text("utf-8").replace("The estimate shown", "")]
    assert readers == []
