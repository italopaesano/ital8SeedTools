"""The rule of the whole program: what enters can only add, never take away (§6.4). See also HOW-TO-VERIFY.md."""

import ast
import itertools
import os
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from ital8_seed_tools.seed import extract, generation, password, pool, sources
from ital8_seed_tools.seed.pool import Pool, encode_record

SEED = Path(pool.__file__).parent
RECORDS = [("G1-kernel", os.urandom(48)), ("G2-tpm", os.urandom(48)), ("F1-tasti", os.urandom(170)), ("F3-dadi", os.urandom(90)), ("G3-tpm", os.urandom(48))]
RECORDS += [(f"F3-dadi-{number}", os.urandom(9)) for number in range(12)]  # as if one had gone back to the dice many times


def filled(records, label=b"any"):
    result = Pool(label)
    for name, data in records:
        result.add(name, data)
    return result


def test_the_official_values_of_hkdf(ext):
    h = bytes.fromhex
    for v in ext["hkdf_sha256"]:
        assert pool.extract(h(v["salt"]), [h(v["ikm"])]).hex() == v["prk"], v["id"]
        assert pool.expand(h(v["prk"]), h(v["info"]), v["length"]).hex() == v["okm"], v["id"]


@pytest.mark.parametrize("length", [11, 12, 16, 32])
def test_it_is_the_hkdf_of_everybody(length):
    """Nothing of our own invention: another library gives the same, from the same line."""
    line = b"".join(encode_record(*record) for record in RECORDS)
    theirs = HKDF(algorithm=SHA256(), length=length, salt=b"any", info=b"purpose").derive(line)
    assert filled(RECORDS).draw(b"purpose", length) == theirs


def test_every_byte_of_every_source_counts():
    """None of them is dropped, cut or covered by another one: change a single bit, and the result is another."""
    reference, seen = filled(RECORDS).draw(b"x", 32), set()
    for number, (name, data) in enumerate(RECORDS):
        for place in range(len(data)):
            changed = bytearray(data)
            changed[place] ^= 1
            seen.add(filled([*RECORDS[:number], (name, bytes(changed)), *RECORDS[number + 1:]]).draw(b"x", 32))
    assert len(seen) == sum(len(data) for _, data in RECORDS) and reference not in seen


def test_a_long_source_enters_whole():
    """Hours of keys: the last byte still counts as much as the first."""
    keys = bytearray(20_000_000)
    reference = filled([("F1-tasti", keys)]).draw(b"x", 32)
    for place in (0, 4096, 2**16, 2**24, -1):
        keys[place] ^= 1
        assert filled([("F1-tasti", keys)]).draw(b"x", 32) != reference
        keys[place] ^= 1


def test_one_good_source_is_enough():
    """All the others known, repeated or empty: the result still changes with the only one that nobody knows."""
    for good in range(len(RECORDS)):
        found = {filled([(name, os.urandom(32) if number == good else b"") for number, (name, _) in enumerate(RECORDS)]).draw(b"x", 32) for _ in range(100)}
        assert len(found) == 100


def test_what_is_in_line_stays_there():
    gathered = Pool(b"any")
    for number, record in enumerate(RECORDS):
        before = [bytes(item) for item in gathered._line]
        gathered.add(*record)
        assert [bytes(item) for item in gathered._line] == [*before, bytes(encode_record(*record))] and len(before) == number


def test_a_line_can_be_read_in_one_way_only():
    """Pieces of names and data that, one after the other, would look the same."""
    pieces = [b"", b"a", b"b", b"ab", b"ba", b"\x01a", bytes(8), b"\x01"]
    names = ["a", "b", "ab", "ba"]
    lines = [b"".join(encode_record(*record) for record in records) for size in (1, 2)
             for records in itertools.product(itertools.product(names, pieces), repeat=size)]
    assert len(set(lines)) == len(lines)


def test_nothing_enters_after_the_first_draw():
    gathered = filled(RECORDS)
    line = list(gathered._line)
    first = gathered.draw(b"x", 32)
    with pytest.raises(RuntimeError):
        gathered.add("F3-dadi", b"\x06")
    assert gathered.draw(b"x", 32) == first != gathered.draw(b"y", 32)
    assert gathered._line == [] and not any(any(record) for record in line)


def test_nothing_comes_from_an_empty_pool():
    erased = filled(RECORDS)
    erased.wipe()
    for nothing in (Pool(b"any"), erased):
        with pytest.raises(RuntimeError):
            nothing.draw(b"x", 32)
    with pytest.raises(RuntimeError):
        erased.add("G1-kernel", b"x")


def test_a_whole_session_only_adds(monkeypatch):
    """At every step of a real session the line is the one of before, with something more at the end."""
    monkeypatch.setattr(sources, "detect", lambda: sources.KERNEL)
    session, before = generation.Generation(), []
    for step in (lambda: None, session.add_chip, lambda: session.add_keys(b"a", bytes(17)), lambda: session.add_dice([(1, 1)]),
                 lambda: session.add_dice([(1, 1), (2, 2)]), lambda: session.add_dice(computer=True)):
        step()
        now = [bytes(record) for record in session._pool._line]
        assert now[:len(before)] == before and len(now) > len(before)
        before = now


# --- what can be checked by reading the sources ----------------------------------------------

def test_only_the_pool_touches_its_line():
    """The line is born empty, grows, is read once, and is erased: nothing else, and only in its own file."""
    assert not [path.name for path in SEED.parent.rglob("*.py") if "_pool._" in path.read_text("utf-8")]
    uses = {path.name for path in SEED.glob("*.py") for node in ast.walk(ast.parse(path.read_text("utf-8")))
            if isinstance(node, ast.Attribute) and node.attr in ("_line", "_key")}
    assert uses == {"pool.py"}
    methods = {node.func.attr for node in ast.walk(ast.parse((SEED / "pool.py").read_text("utf-8")))
               if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == "_line"}
    assert methods == {"append", "clear"}
    source = (SEED / "pool.py").read_text("utf-8")
    assert source.count("_line.clear()") == 1 and "del " not in source and "_line[" not in source


def test_words_and_passwords_come_only_from_a_pool():
    """Nobody else makes them: no hash, and no random number, between the pool and the result."""
    for name in ("extract.py", "password.py", "generation.py"):
        tree = ast.parse((SEED / name).read_text("utf-8"))
        modules = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        modules |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and not node.level}
        assert modules <= {"functools", "mnemonic", "dataclasses"}, name


def test_the_purposes_are_all_different():
    purposes = [*extract.PURPOSES.values(), *password.PURPOSES.values()]
    assert len(set(purposes)) == 4 and generation.LABEL != password.LABEL
