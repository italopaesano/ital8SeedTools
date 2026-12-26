"""A damaged file, or a wrong password: always an answer, in a short time, and never another content (R-REC-6).

The derivation of the key inside a 7z is replaced with a quick one: it takes no part in what is tried here.
"""

import hashlib
import os
import random
import signal
from contextlib import contextmanager

import pytest
from py7zr import compressor

from ital8_seed_tools.base.errors import CorruptError, I8stError
from ital8_seed_tools.layers import archive, limits
from ital8_seed_tools.layers.archive import Entry

ENTRY = Entry("vacanze al mare.png", b'{"words": "' + b"abandon " * 23 + b'art"}')
FORMATS = {"7z": (archive.write_7z, archive.read_7z), "zip": (archive.write_zip, archive.read_zip)}


class Endless(BaseException):
    """Not an ordinary error: the program must not be able to take it for a wrong password."""


@contextmanager
def at_most(seconds):
    def ring(*_):
        raise Endless

    before = signal.signal(signal.SIGALRM, ring)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(compressor, "calculate_key", lambda password, cycles, salt, digest: hashlib.sha256(password + salt).digest())


@pytest.mark.parametrize("kind", FORMATS)
def test_damaged_archives(kind):
    """Every byte in turn: a bit changed, or a whole block, or the end missing."""
    write, read = FORMATS[kind]
    chosen, tried = random.Random(kind), 0
    for _ in range(8):  # each archive is different: its salt is random
        whole = write(ENTRY, "giusta")
        for place in range(len(whole)):
            bit, block = bytearray(whole), bytearray(whole)
            bit[place] ^= 1 << chosen.randrange(8)
            block[place:place + 16] = os.urandom(16)
            for damaged in (bit, block, whole[:place]):
                tried += 1
                with at_most(5):
                    try:
                        assert read(bytes(damaged), "giusta").content == ENTRY.content
                    except I8stError:
                        pass
    assert tried > 4000


def test_every_bit_of_a_zip():
    """It has no checksum of its own: a wrong size, or a wrong method, would give another content."""
    whole = archive.write_zip(ENTRY, "giusta")
    for place in range(len(whole) * 8):
        damaged = bytearray(whole)
        damaged[place // 8] ^= 1 << place % 8
        try:
            assert archive.read_zip(bytes(damaged), "giusta").content == ENTRY.content, place
        except I8stError:
            pass


@pytest.mark.parametrize("kind", FORMATS)
def test_wrong_passwords(kind):
    write, read = FORMATS[kind]
    whole = write(ENTRY, "giusta")
    for number in range(4000):
        with at_most(5), pytest.raises(CorruptError):
            read(whole, f"sbagliata {number}")


def test_too_many_items_are_refused_and_not_counted():
    """What stopped the program: a number that says how many files there are, and can be anything."""
    with pytest.raises(limits.py7zr.Bad7zFile):
        limits.archiveinfo.range(2**40)
    assert list(limits.archiveinfo.range(3)) == [0, 1, 2]
