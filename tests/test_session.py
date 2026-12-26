import struct
import time

import pytest
from replay_records import replay

from ital8_seed_tools.seed import assurance, password, pool, sources
from ital8_seed_tools.seed.generation import Generation
from ital8_seed_tools.seed.records import key_event

KEYS = key_event(1, 30, 1, 2) * 5


@pytest.fixture
def records(monkeypatch):
    """Every record that enters a pool, in order."""
    seen = []
    original = pool.Pool.add

    def add(self, label, data):
        seen.append({"label": label, "data": bytes(data).hex()})
        original(self, label, data)

    monkeypatch.setattr(pool.Pool, "add", add)
    return seen


@pytest.fixture(autouse=True)
def second_generator(monkeypatch):
    """The computer that runs the tests may have no hardware generator."""
    monkeypatch.setattr(sources, "detect", lambda: "tpm")
    monkeypatch.setitem(sources._READERS, "tpm", lambda: bytes(32))


def begun():
    """The computer has drawn, and the user has told the chip to draw."""
    session = Generation()
    session.add_chip()
    return session


def play(real=100, virtual=2):
    session = begun()
    session.add_keys(b"uno due", KEYS)
    session.add_dice([(6, 1)] * real, [(2, 1)] * virtual)
    return session


def labels(records):
    return [record["label"] for record in records]


def test_the_computer_draws_first(records):
    session = Generation()
    assert labels(records) == ["G1-kernel"] and session.chip == "tpm" and session.used == []
    for early in (session.add_keys, session.add_dice):  # the chip cannot be forgotten
        with pytest.raises(RuntimeError):
            early()
    session.add_chip()
    assert labels(records) == ["G1-kernel", "G2-tpm"] and session.chip == "tpm"
    assert session.played == {}
    with pytest.raises(RuntimeError):
        session.add_chip()


def test_the_chip_draws_when_told_to(records):
    """The time spent waiting for the user is in the record: before the reading, and after that of the computer (R-GEN-4)."""
    session = Generation()
    told_at = time.monotonic_ns()
    session.add_chip()
    (_, _, first), (_, before, after) = (struct.unpack(">32sQQ", bytes.fromhex(record["data"])) for record in records)
    assert first <= told_at <= before <= after


def test_a_chip_that_does_not_answer(records, monkeypatch):
    """The kernel takes its place, and the program does not count it as a second generator (R-G-3)."""
    def broken():
        raise OSError

    session = Generation()
    monkeypatch.setitem(sources._READERS, "tpm", broken)
    assert session.chip == "tpm"
    session.add_chip()
    assert labels(records) == ["G1-kernel", "G2-kernel"] and session.chip == ""


def test_a_computer_without_a_chip(records, monkeypatch):
    monkeypatch.setattr(sources, "detect", lambda: "kernel")
    session = Generation()
    assert session.chip == ""
    session.add_chip()
    assert labels(records) == ["G1-kernel", "G2-kernel"] and session.chip == ""
    session.add_keys()
    session.add_dice()
    assert labels(records)[-1] == "G3-kernel" and session.trust(24) == assurance.Trust("computer", 100, "")


def test_played_by_hand(records):
    session = play()
    assert labels(records) == ["G1-kernel", "G2-tpm", "F1-testo", "F1-tasti", "F3-dadi", "F3-dadi-virtuali", "G3-tpm"]
    assert set(session.played.values()) == {"user"}
    assert session.trust(24) == assurance.Trust("dice", 0, "tpm")
    # The independent replay of the same records gives the same words.
    again = replay({"kind": "seed", "records": list(records)})
    assert again["words24"].split() == session.words(24) and again["words12"].split() == session.words(12)
    assert [again[f"password_{kind}"] for kind in ("words", "code")] == [session.inner_password(kind) for kind in ("words", "code")]
    assert play().words(24) != session.words(24)


def test_everything_skipped(records):
    session = begun()
    session.add_keys()
    session.add_dice()
    assert labels(records) == ["G1-kernel", "G2-tpm", "F1-testo-saltato", "F1-tasti-saltato", "F3-dadi-saltato", "F3-dadi-virtuali-saltato", "G3-tpm"]
    assert [r["data"] == "" for r in records] == ["saltato" in label for label in labels(records)]
    assert set(session.played.values()) == {"skipped"}
    assert session.trust(12) == assurance.Trust("two-generators", 50, "tpm")
    assert len(session.words(24)) == 24


def test_played_by_the_computer(records):
    session = begun()
    session.add_keys(computer=True)
    session.add_dice(computer=True)
    played = [r for r in records if r["label"].endswith("-computer")]
    assert labels(played) == ["F1-testo-computer", "F1-tasti-computer", "F3-dadi-virtuali-computer"]
    assert len({r["data"] for r in played}) == 3 and {len(r["data"]) for r in played} == {64}
    # The computer has no real dice to throw.
    assert session.played == {"keys": "computer", "dice": "skipped", "virtual-dice": "computer"}


def test_one_move_is_enough_to_be_the_player(records):
    session = begun()
    session.add_keys(b"", KEYS[:17], computer=True)
    session.add_dice(virtual=[(1, 1)], computer=True)
    assert session.played == {"keys": "user", "dice": "skipped", "virtual-dice": "user"}
    assert records[3]["data"] == KEYS[:17].hex()


def test_order_is_enforced():
    session = begun()
    for step in (lambda: session.words(12), lambda: session.inner_password("words"), lambda: session.trust(12), session.add_dice):
        with pytest.raises(RuntimeError):
            step()
    session.add_keys()
    for step in (session.add_keys, session.add_chip, lambda: session.words(12)):
        with pytest.raises(RuntimeError):
            step()


def test_a_phase_that_failed_cannot_be_repeated(monkeypatch):
    session = begun()
    with monkeypatch.context() as broken:
        broken.setattr(sources, "kernel_bytes", lambda: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            session.add_keys(computer=True)
    for step in (session.add_keys, session.add_dice):
        with pytest.raises(RuntimeError):
            step()


def test_more_dice(records):
    """Going back to the dice adds to what is already there: nothing that has entered goes out (R-F3-3)."""
    session = play(real=20)
    assert session.trust(24).missing_rolls == 80 and not session.settled
    before = list(session._pool._line)
    rolls = [(6, 1)] * 20 + [(5, 1)] * 10
    session.add_dice(rolls, [(2, 1)] * 2)
    assert session._pool._line[:7] == before and len(session._pool._line) == 10
    assert labels(records)[7:] == ["F3-dadi", "F3-dadi-virtuali", "G3-tpm"] and len(records[7]["data"]) == 30 * 9 * 2
    assert session.trust(24).missing_rolls == 70 and session.used == ["tpm"] * 3  # each roll counts once
    session.add_dice()  # one changes one's mind: the rolls of before are still there, and still count
    assert session.trust(24).missing_rolls == 70
    assert replay({"kind": "seed", "records": list(records)})["words24"].split() == session.words(24)


@pytest.mark.parametrize("reveal", [lambda s: s.words(12), lambda s: s.words(24), lambda s: s.inner_password("words"), lambda s: s.inner_password("code")])
def test_words_that_were_shown_cannot_change(reveal):
    session = play()
    first = reveal(session)
    assert session.settled
    with pytest.raises(RuntimeError):
        session.add_dice([(6, 1)])
    assert reveal(session) == first


def test_changing_the_length_and_back_gives_the_same_words():
    session = play()
    long = session.words(24)
    assert session.words(12) != long[:12] and session.words(24) == long


def test_limits(records):
    session = begun()
    session.add_keys(b"x", bytearray(17 * 1_000_000))
    assert len(records[3]["data"]) // 2 == 17 * 1_000_000  # whole: nothing is ever cut
    for rolls in ({"real": [(1, 1)] * 1000}, {"virtual": [(1, 1)] * 100}):
        with pytest.raises(ValueError):
            session.add_dice(**rolls)
    session.add_dice([(1, 1)] * 999, [(1, 1)] * 99)


def test_moves_are_overwritten_once_they_have_entered(records):
    typed, events = bytearray(b"uno"), bytearray(KEYS)
    session = begun()
    session.add_keys(typed, events)
    assert [records[i]["data"] for i in (2, 3)] == [b"uno".hex(), KEYS.hex()]
    assert not any(typed + events) and len(events) == len(KEYS)


def test_wipe():
    session = play()
    line = list(session._pool._line)
    session.words(12)
    assert len(line) == 7 and not any(any(record) for record in line)  # once the key is there, what made it is erased
    session.wipe()
    assert not session._pool._key
    for step in (lambda: session.words(12), session.add_dice):  # and never a seed made of zeros
        with pytest.raises(RuntimeError):
            step()


@pytest.mark.parametrize("kind", [password.WORDS, password.CODE])
@pytest.mark.parametrize("rolls", [[], [(3, 7), (6, 9)]])
def test_password_for_something_that_already_exists(records, kind, rolls):
    """Kernel, hardware and, if there are any, real dice (R-PWD-3)."""
    made = password.generate(kind, rolls)
    assert labels(records) == ["G1-kernel", "G2-tpm"] + ["F3-dadi"] * bool(rolls)
    assert replay({"kind": "password", "records": list(records)})[f"password_{kind}"] == made.value
    assert (made.source, made.trust.missing_rolls) == ("tpm", 35 - len(rolls)) and password.generate(kind, rolls).value != made.value


def test_source_is_chosen_once(monkeypatch):
    session = begun()
    monkeypatch.setattr(sources, "detect", lambda: "hwrng")
    assert session.source == "tpm"
