import pytest
from replay_records import replay

from ital8_seed_tools import accumulator, generation, sources
from ital8_seed_tools.generation import FULL_DICE, QUICK_DICE, VIRTUAL_DIE, Generation

KEYS = accumulator.key_event(1, 30, 1, 2) * 5
CLICKS = accumulator.grid_click(3, 1.0, 2.0, 3, 4) * 12


def complete(count=24, label=FULL_DICE):
    session = Generation(count)
    session.add_phrase("uno due tre", KEYS)
    session.add_grid(generation.new_grid(), CLICKS, accumulator.pointer_motion(1, 2, 3) * 9)
    session.add_dice(label, [(6, 1)] * generation.rolls_needed(count, label))
    return session


@pytest.mark.parametrize("count", [12, 24])
def test_a_session_produces_valid_words(count):
    session = complete(count)
    assert len(session.words()) == count and len(session.password_words()) == 8
    assert session.assurance().level == "complete"
    assert complete(count).words() != session.words()


def test_nine_records_in_order_and_nothing_else(monkeypatch):
    seen = []
    original = accumulator.Accumulator.absorb
    monkeypatch.setattr(accumulator.Accumulator, "absorb",
                        lambda self, label, data: (seen.append({"label": label, "data": bytes(data).hex()}), original(self, label, data)))
    session = complete()
    monkeypatch.undo()  # the replay below must not add records
    kind = session.source
    assert [r["label"] for r in seen] == ["F1-testo", "F1-tasti", "G1-kernel", "F2-griglia", "F2-clic", "F2-moto",
                                          f"G2-{kind}", "F3-dadi-completi", f"G3-{kind}"]
    # The independent replay of the same records gives the same words.
    again = replay({"kind": "seed", "word_count": 24, "records": seen})
    assert again["words"].split() == session.words() and again["password"].split() == session.password_words()


def test_order_is_enforced():
    session = Generation(12)
    with pytest.raises(RuntimeError):
        session.words()
    with pytest.raises(RuntimeError):
        session.add_grid(generation.new_grid(), CLICKS, b"")
    session.add_phrase("a b c", KEYS)
    for step in (lambda: session.add_phrase("a b c", KEYS), lambda: session.add_dice(QUICK_DICE, [(1, 1)] * 3), session.assurance):
        with pytest.raises(RuntimeError):
            step()


def test_minimums():
    session = Generation(12)
    with pytest.raises(ValueError):
        session.add_phrase("due parole", KEYS)
    session.add_phrase("tre parole ora", KEYS)
    with pytest.raises(ValueError):
        session.add_grid(generation.new_grid(), CLICKS[:-1], b"")
    session.add_grid(generation.new_grid(), CLICKS, b"")
    with pytest.raises(ValueError):
        session.add_dice(FULL_DICE, [(1, 1)] * 49)


def test_grid_data_are_limited(monkeypatch):
    sizes = {}
    original = accumulator.Accumulator.absorb
    monkeypatch.setattr(accumulator.Accumulator, "absorb",
                        lambda self, label, data: (sizes.update({label: len(data)}), original(self, label, data)))
    session = Generation(12)
    session.add_phrase("a b c", KEYS)
    session.add_grid(generation.new_grid(), CLICKS, bytes(24 * 5000))
    assert sizes["F2-moto"] % 24 == 0
    assert 64 * 1024 - 24 < sum(sizes[k] for k in ("F2-griglia", "F2-clic", "F2-moto")) <= 64 * 1024


def test_virtual_and_quick_dice_give_little_or_nothing():
    assert complete(label=QUICK_DICE).assurance().dice < 8
    assert complete(label=VIRTUAL_DIE).assurance().dice == 0


def test_grid_layout():
    cells = generation.new_grid()
    assert sorted(number for number, _ in cells) == list(range(1, 26))
    assert sorted(colour for _, colour in cells) == [c for c in range(5) for _ in range(5)]
    assert cells != generation.new_grid()


def test_source_is_chosen_once(monkeypatch):
    monkeypatch.setattr(sources, "detect", lambda: "tpm")
    session = Generation(12)
    monkeypatch.setattr(sources, "detect", lambda: "hwrng")
    assert session.source == "tpm"
