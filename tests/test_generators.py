"""The generators as they are read from the devices, byte after byte; and what the program does with chance."""

import math
import os
import struct
import threading
import tty
from collections import Counter

import pytest
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF, HKDFExpand
from hypothesis import given
from hypothesis import strategies as st

from ital8_seed_tools.seed import extract, password, pool, records, sources, tpm

DATA = bytes(range(100, 132))


def open_files() -> int:
    return len(os.listdir("/proc/self/fd"))


# --- /dev/hwrng ----------------------------------------------------------------------------------

@pytest.mark.parametrize("pieces", [(32,), (10, 10, 12), (1,) * 32, (31, 1)], ids=str)
def test_the_hardware_generator_can_give_a_little_at_a_time(tmp_path, monkeypatch, pieces):
    """All 32 bytes, in order, and none more than once."""
    device = tmp_path / "hwrng"
    os.mkfifo(device)
    monkeypatch.setattr(sources, "HWRNG_DEVICE", str(device))

    def give():
        with open(device, "wb", buffering=0) as out:
            left = DATA
            for size in pieces:
                out.write(left[:size])
                left = left[size:]
                threading.Event().wait(0.01)

    before = open_files()
    writer = threading.Thread(target=give)
    writer.start()
    assert sources.hwrng_bytes() == DATA
    writer.join()
    assert open_files() == before


def test_it_asks_only_for_what_is_missing(monkeypatch):
    asked = []

    def read(_, count):
        asked.append(count)
        return DATA[32 - count:][:count - 1 or 1]

    with monkeypatch.context() as patch:
        patch.setattr(sources.os, "open", lambda path, flags: os.memfd_create("x"))
        patch.setattr(sources.os, "read", read)
        assert sources.hwrng_bytes() == DATA
    assert asked == [32, 1]


def test_a_hardware_generator_that_stops(tmp_path, monkeypatch):
    device = tmp_path / "hwrng"
    device.write_bytes(DATA[:10])
    monkeypatch.setattr(sources, "HWRNG_DEVICE", str(device))
    before = open_files()
    with pytest.raises(OSError):
        sources.hwrng_bytes()
    assert open_files() == before


# --- the TPM, behind a device that answers -------------------------------------------------------------

def test_the_tpm_through_its_device(monkeypatch):
    """The whole conversation: twelve bytes of question, and as many answers as are needed."""
    master, slave = os.openpty()
    tty.setraw(slave)
    monkeypatch.setattr(tpm, "DEVICE", os.ttyname(slave))
    questions = []

    def answer():
        given_ = 0
        while given_ < 32:
            question = os.read(master, 100)
            questions.append(question)
            piece = DATA[given_:given_ + 20][:int.from_bytes(question[10:], "big")]
            given_ += len(piece)
            os.write(master, struct.pack(">HIIH", 0x8001, 12 + len(piece), 0, len(piece)) + piece)

    before = open_files()
    chip = threading.Thread(target=answer)
    chip.start()
    assert tpm.random_bytes() == DATA
    chip.join()
    assert questions == [bytes.fromhex("80010000000c0000017b0020"), bytes.fromhex("80010000000c0000017b000c")] and open_files() == before
    os.close(master)
    os.close(slave)


def test_the_names_of_the_devices():
    """Nobody else checks them on a computer without a chip: a wrong letter would only mean « no chip »."""
    assert (tpm.DEVICE, sources.HWRNG_DEVICE, sources.HWRNG_CURRENT) == ("/dev/tpmrm0", "/dev/hwrng", "/sys/class/misc/hw_random/rng_current")
    assert all(function.__defaults__ == ("/",) for function in (sources.detect, sources.chip, sources.current_generator))


def test_the_tpm_is_given_more_and_more_time(monkeypatch):
    waited = []
    monkeypatch.setattr(tpm.time, "sleep", waited.append)
    answers = iter([struct.pack(">HII", 0x8001, 10, 0x922)] * 3 + [struct.pack(">HIIH", 0x8001, 44, 0, 32) + DATA])
    assert tpm.collect(32, lambda request: next(answers)) == DATA and waited == pytest.approx([0.02, 0.04, 0.06])


@pytest.mark.parametrize("response, good", [
    (struct.pack(">HII", 0x8001, 10, 0x101), (0x101, b"")), (struct.pack(">HIIH", 0x8001, 12, 0, 0), (0, b"")),
    (struct.pack(">HIIHB", 0x8001, 13, 0, 1, 7), (0, b"\x07")), (struct.pack(">HIIHB", 0x8001, 13, 0, 2, 7), None),
    (struct.pack(">HIIB", 0x8001, 11, 0, 0), None), (struct.pack(">HII", 0x8001, 10, 0), None), (struct.pack(">HI", 0x8001, 9) + bytes(3), None)])
def test_answers_of_every_length(response, good):
    if good:
        assert tpm.parse(response) == good
    else:
        with pytest.raises(tpm.TpmError):
            tpm.parse(response)


# --- chance -----------------------------------------------------------------------------------------------

def unlikely(observed: Counter, outcomes: int) -> bool:
    """Chi square, far beyond what happens once in a thousand million tests."""
    total = observed.total()
    expected = total / outcomes
    square = sum((observed[value] - expected) ** 2 / expected for value in range(outcomes))
    return square > outcomes - 1 + 6.5 * math.sqrt(2 * (outcomes - 1)) + 30


@pytest.mark.parametrize("limit", [1, 2, 3, 6, 7, 100, 200, 255, 256])
def test_every_value_is_as_likely_as_the_others(limit):
    found = Counter(sources.below(limit) for _ in range(300 * limit))
    assert set(found) <= set(range(limit)) and not unlikely(found, limit)


@pytest.mark.parametrize("limit", [0, 257, -1])
def test_a_limit_that_a_byte_cannot_reach(limit):
    with pytest.raises(ValueError):
        sources.below(limit)


def test_the_faces_of_the_virtual_die():
    found = Counter(sources.virtual_die() - 1 for _ in range(6000))
    assert set(found) == set(range(6)) and not unlikely(found, 6)


def test_every_order_is_as_likely_as_the_others():
    orders, found = {}, Counter()
    for _ in range(24 * 250):
        items = [0, 1, 2, 3]
        sources.shuffle(items)
        found[orders.setdefault(tuple(items), len(orders))] += 1
    assert len(orders) == 24 and not unlikely(found, 24)


def test_the_words_to_check_are_never_always_the_same():
    found = Counter()
    for _ in range(3000):
        chosen = sources.positions(24, 3)
        assert len(set(chosen)) == 3 and chosen == sorted(chosen)
        found.update(chosen)
    assert set(found) == set(range(24)) and not unlikely(found, 24)
    assert sources.positions(12, 12) == list(range(12))


# --- the pool, at the edges -----------------------------------------------------------------------------------

@given(st.binary(min_size=32, max_size=32), st.binary(max_size=40), st.integers(1, 255 * 32))
def test_any_length_as_another_library_gives_it(key, purpose, length):
    assert pool.expand(key, purpose, length) == HKDFExpand(SHA256(), length, purpose).derive(key)


@given(st.binary(max_size=40), st.lists(st.tuples(st.text(st.characters(codec="ascii"), min_size=1, max_size=255), st.binary(max_size=200)), min_size=1, max_size=5), st.binary(max_size=20))
def test_any_line_as_another_library_reduces_it(label, line, purpose):
    gathered = pool.Pool(label)
    for name, data in line:
        gathered.add(name, data)
    whole = b"".join(pool.encode_record(*record) for record in line)
    assert gathered.draw(purpose, 32) == HKDF(SHA256(), 32, label, purpose).derive(whole)


@pytest.mark.parametrize("length", [0, -1, 255 * 32 + 1])
def test_lengths_that_do_not_exist(length):
    with pytest.raises(ValueError):
        pool.expand(bytes(32), b"", length)


def test_the_longest_name_of_a_record():
    assert pool.encode_record("x" * 255, b"")[0] == 255
    with pytest.raises(ValueError):
        pool.encode_record("x" * 256, b"")


def test_the_key_is_overwritten_before_it_is_let_go(monkeypatch):
    """Not only forgotten: the memory it was in is filled with zeros."""
    wiped = []
    real = pool.wipe
    monkeypatch.setattr(pool, "wipe", lambda buffer: (wiped.append(bytes(buffer)), real(buffer)))
    gathered = pool.Pool(b"x")
    gathered.add("a", b"b")
    line = pool.encode_record("a", b"b")
    gathered.draw(b"", 1)
    gathered.wipe()
    assert wiped == [bytes(line), pool.extract(b"x", [line])]
    del wiped[:]
    assert password.generate().value and len(wiped) == 3  # two records and the key, also for a password made alone


@pytest.mark.parametrize("size", [0, 15, 17, 24, 33])
def test_an_entropy_of_the_wrong_size_gives_no_words(size):
    with pytest.raises(ValueError):
        extract.words_from_entropy(bytes(size))


def test_the_numbers_of_the_records():
    """They are written in the specification (§6.4), and in no other test."""
    assert (records.PRESSED, records.RELEASED) == (1, 2)
    for size in (31, 33):
        with pytest.raises(ValueError):
            records.generator_reading(bytes(size), 1, 2)


def test_when_every_generator_fails(monkeypatch):
    """Not even the kernel answers: the error comes out, and nothing takes its place."""
    def broken():
        raise OSError("rotto")

    for name in list(sources._READERS):
        monkeypatch.setitem(sources._READERS, name, broken)
    with pytest.raises(OSError, match="rotto"):
        sources.read_hardware(sources.HWRNG)
