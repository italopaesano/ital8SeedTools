import pytest
from replay_records import replay

from ital8_seed_tools import accumulator, assurance, generation, sources
from ital8_seed_tools.generation import Generation

KEYS = accumulator.key_event(1, 30, 1, 2) * 5
CLICK = accumulator.grid_click(3, 1.0, 2.0, 3, 4)
MOTIONS = accumulator.pointer_motion(1, 2, 3) * 9
GRID = generation.new_grid()


@pytest.fixture
def records(monkeypatch):
    """Every record that enters an accumulator, in order."""
    seen = []
    original = accumulator.Accumulator.absorb

    def absorb(self, label, data):
        seen.append({"label": label, "data": bytes(data).hex()})
        original(self, label, data)

    monkeypatch.setattr(accumulator.Accumulator, "absorb", absorb)
    return seen


@pytest.fixture(autouse=True)
def second_generator(monkeypatch):
    """The computer that runs the tests may have no hardware generator."""
    monkeypatch.setattr(sources, "detect", lambda: "tpm")
    monkeypatch.setitem(sources._READERS, "tpm", lambda: bytes(32))


def play(real=100, virtual=2):
    session = Generation()
    session.add_keys(b"uno due", KEYS)
    session.add_grid(GRID, CLICK * 3, MOTIONS)
    session.add_dice([(6, 1)] * real, [(2, 1)] * virtual)
    return session


def labels(records):
    return [record["label"] for record in records]


def test_played_by_hand(records):
    session = play()
    assert labels(records) == ["F1-testo", "F1-tasti", "G1-kernel", "F2-griglia", "F2-clic", "F2-moto", "G2-tpm",
                               "F3-dadi", "F3-dadi-virtuali", "G3-tpm"]
    assert set(session.played.values()) == {"user"}
    assert session.trust(24) == assurance.Trust("dice", 0, "tpm")
    # The independent replay of the same records gives the same words.
    again = replay({"kind": "seed", "records": list(records)})
    assert again["words24"].split() == session.words(24) and again["words12"].split() == session.words(12)
    assert again["password"].split() == session.password_words()
    assert play().words(24) != session.words(24)


def test_everything_skipped(records):
    session = Generation()
    session.add_keys()
    session.add_grid(GRID)
    session.add_dice()
    assert labels(records) == ["F1-testo-saltato", "F1-tasti-saltato", "G1-kernel", "F2-griglia-saltato", "F2-clic-saltato",
                               "F2-moto-saltato", "G2-tpm", "F3-dadi-saltato", "F3-dadi-virtuali-saltato", "G3-tpm"]
    assert [r["data"] == "" for r in records] == ["saltato" in label for label in labels(records)]
    assert set(session.played.values()) == {"skipped"}
    assert session.trust(12) == assurance.Trust("two-generators", 50, "tpm")
    assert len(session.words(24)) == 24


def test_played_by_the_computer(records):
    session = Generation()
    session.add_keys(computer=True)
    session.add_grid(GRID, computer=True)
    session.add_dice(computer=True)
    played = [r for r in records if r["label"].endswith("-computer")]
    assert labels(played) == ["F1-testo-computer", "F1-tasti-computer", "F2-griglia-computer", "F2-clic-computer",
                              "F2-moto-computer", "F3-dadi-virtuali-computer"]
    assert len({r["data"] for r in played}) == 6 and {len(r["data"]) for r in played} == {64}
    # The computer has no real dice to throw.
    assert session.played == {"keys": "computer", "grid": "computer", "dice": "skipped", "virtual-dice": "computer"}


def test_one_move_is_enough_to_be_the_player(records):
    session = Generation()
    session.add_keys(b"", KEYS[:17], computer=True)
    session.add_grid(GRID, CLICK, computer=True)
    session.add_dice(virtual=[(1, 1)], computer=True)
    assert session.played == {"keys": "user", "grid": "user", "dice": "skipped", "virtual-dice": "user"}
    assert records[1]["data"] == KEYS[:17].hex() and records[4]["data"] == CLICK.hex()


def test_movements_without_clicks_are_not_a_move(records):
    session = Generation()
    session.add_keys()
    session.add_grid(GRID, motions=MOTIONS)
    assert session.played["grid"] == "skipped" and records[5] == {"label": "F2-moto-saltato", "data": ""}


def test_order_is_enforced():
    session = Generation()
    for step in (lambda: session.words(12), session.password_words, lambda: session.trust(12), session.back_to_dice,
                 lambda: session.add_grid(GRID), session.add_dice):
        with pytest.raises(RuntimeError):
            step()
    session.add_keys()
    with pytest.raises(RuntimeError):
        session.add_keys()
    session.add_grid(GRID)
    with pytest.raises(RuntimeError):  # nothing to undo yet
        session.back_to_dice()


def test_a_phase_that_failed_cannot_be_repeated(monkeypatch):
    session = Generation()
    with monkeypatch.context() as broken:
        broken.setattr(sources, "read_kernel", lambda: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            session.add_keys(b"uno", KEYS)
    for step in (session.add_keys, lambda: session.add_grid(GRID)):
        with pytest.raises(RuntimeError):
            step()


def test_back_to_the_dice(records):
    session = play(real=20)
    assert session.trust(24).missing_rolls == 80 and not session.settled
    session.back_to_dice()
    session.add_dice([(5, 1)] * 30, [(2, 1)])
    assert session.trust(24).missing_rolls == 70 and session.used == ["tpm", "tpm"]
    # The same as a session where the first attempt never happened.
    kept = records[:7] + records[10:]
    assert replay({"kind": "seed", "records": kept})["words24"].split() == session.words(24)


@pytest.mark.parametrize("reveal", [lambda s: s.words(12), lambda s: s.words(24), lambda s: s.password_words()])
def test_words_that_were_shown_cannot_change(reveal):
    session = play()
    first = reveal(session)
    assert session.settled
    with pytest.raises(RuntimeError):
        session.back_to_dice()
    assert reveal(session) == first


def test_changing_the_length_and_back_gives_the_same_words():
    session = play()
    long = session.words(24)
    assert session.words(12) != long[:12] and session.words(24) == long


def test_limits(records):
    session = Generation()
    session.add_keys(b"x", bytearray(17 * 1_000_000))
    session.add_grid(GRID, CLICK, bytes(24 * 700_000))
    limit = 16 * 1024 * 1024
    assert [len(records[i]["data"]) // 2 for i in (1, 5)] == [limit // 17 * 17, limit // 24 * 24]
    for rolls in ({"real": [(1, 1)] * 1000}, {"virtual": [(1, 1)] * 100}):
        with pytest.raises(ValueError):
            session.add_dice(**rolls)
    session.add_dice([(1, 1)] * 999, [(1, 1)] * 99)


def test_moves_are_overwritten_once_they_have_entered(records):
    typed, events, clicks, motions = bytearray(b"uno"), bytearray(KEYS), bytearray(CLICK), bytearray(MOTIONS)
    session = Generation()
    session.add_keys(typed, events)
    session.add_grid(GRID, clicks, motions)
    assert [records[i]["data"] for i in (0, 1, 4, 5)] == [b"uno".hex(), KEYS.hex(), CLICK.hex(), MOTIONS.hex()]
    assert not any(typed + events + clicks + motions) and len(events) == len(KEYS)


def test_wipe():
    session = play()
    states = session._accumulator.state, session._before_dice
    session.wipe()
    assert [bytes(state) for state in states] == [bytes(32)] * 2


def test_settling_wipes_the_copy_of_the_state():
    session = play()
    copy = session._before_dice
    session.words(12)
    assert copy == bytearray(32)


def test_grid_layout():
    assert sorted(number for number, _ in GRID) == list(range(1, 26))
    assert sorted(colour for _, colour in GRID) == [c for c in range(5) for _ in range(5)]
    assert GRID != generation.new_grid()


def test_source_is_chosen_once(monkeypatch):
    session = Generation()
    monkeypatch.setattr(sources, "detect", lambda: "hwrng")
    assert session.source == "tpm"
