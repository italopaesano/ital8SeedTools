"""A generation session: ten records, always in the same order (§6.1, R-ACC-2).

The interface only collects the moves of the three games: which records enter
the accumulator, with which label and when, is decided here.
"""

from . import assurance, password, sources
from .accumulator import Accumulator, dice_roll, grid_layout
from .extract import words_from_state
from .secret_buffer import wipe

KEY_SIZE, MOTION_SIZE = 17, 24
EVENTS_LIMIT = 16 * 1024 * 1024  # bytes of keys, and of movements; the rest is dropped (R-F1-1, R-F2-2)
REAL_ROLLS, VIRTUAL_ROLLS = 999, 99

USER, COMPUTER, SKIPPED = "user", "computer", "skipped"
_SUFFIXES = {COMPUTER: "-computer", SKIPPED: "-saltato"}


def new_grid() -> list[tuple[int, int]]:
    """Numbers from 1 to 25 and five colours, five times each, shuffled by the kernel."""
    numbers, colours = list(range(1, 26)), [colour for colour in range(5) for _ in range(5)]
    sources.shuffle(numbers)
    sources.shuffle(colours)
    return list(zip(numbers, colours))


def _limit(events: bytes | bytearray, size: int) -> bytes | bytearray:
    """Cuts in place, so that no copy of the moves is left behind."""
    room = EVENTS_LIMIT // size * size
    if isinstance(events, bytes):
        return events[:room]
    del events[room:]
    return events


class Generation:
    """Every game is optional: one move of the user is enough for the game to be theirs."""

    def __init__(self) -> None:
        self.source = sources.detect()  # once per session (R-G-2)
        self.used: list[str] = []
        self.played: dict[str, str] = {}
        self._accumulator = Accumulator.for_seed()
        self._records = 0
        self.real_rolls = 0
        self._before_dice = bytearray()

    def _absorb(self, label: str, data: bytes | bytearray) -> None:
        self._accumulator.absorb(label, data)
        self._records += 1

    def _expect(self, records: int) -> None:
        """A phase that failed halfway leaves another count: nothing can follow it."""
        if self._records != records:
            raise RuntimeError("phases out of order")

    def _read_hardware(self, name: str) -> None:
        reading = sources.read_hardware(self.source)
        self.used.append(reading.source)
        self._absorb(f"{name}-{reading.source}", reading.record())

    def _play(self, game: str, moves: dict[str, bytes | bytearray], played: bool, computer: bool) -> None:
        """The label of each record says who played (R-ACC-3). Moves are overwritten once they have entered."""
        player = USER if played else COMPUTER if computer else SKIPPED
        for label, data in moves.items():
            if player == USER:
                self._absorb(label, data)
            else:
                self._absorb(label + _SUFFIXES[player], sources.kernel_bytes() if player == COMPUTER else b"")
            if isinstance(data, bytearray):
                wipe(data)
        self.played[game] = player

    def add_keys(self, typed: bytes | bytearray = b"", events: bytes | bytearray = b"", computer: bool = False) -> None:
        """`typed` are the characters produced by the keys, in UTF-8."""
        self._expect(0)
        self._play("keys", {"F1-testo": typed, "F1-tasti": _limit(events, KEY_SIZE)}, bool(events), computer)
        self._absorb("G1-kernel", sources.read_kernel().record())

    def add_grid(self, cells: list[tuple[int, int]], clicks: bytes | bytearray = b"",
                 motions: bytes | bytearray = b"", computer: bool = False) -> None:
        """Movements count from the first click: before it, the pointer is only passing by (R-F2-2)."""
        self._expect(3)
        moves = {"F2-griglia": grid_layout(cells), "F2-clic": clicks, "F2-moto": _limit(motions, MOTION_SIZE)}
        self._play("grid", moves, bool(clicks), computer)
        self._read_hardware("G2")
        self._before_dice[:] = self._accumulator.state

    def add_dice(self, real: list[tuple[int, int]] = (), virtual: list[tuple[int, int]] = (), computer: bool = False) -> None:
        self._expect(7)
        if len(real) > REAL_ROLLS or len(virtual) > VIRTUAL_ROLLS:
            raise ValueError("too many rolls")
        for game, label, rolls, by_computer in (("dice", password.REAL_DICE, real, False),
                                                ("virtual-dice", "F3-dadi-virtuali", virtual, computer)):
            self._play(game, {label: b"".join(dice_roll(*roll) for roll in rolls)}, bool(rolls), by_computer)
        self.real_rolls = len(real)
        self._read_hardware("G3")

    @property
    def settled(self) -> bool:
        """True once some words have left this object: nothing can change them any more (R-F3-3)."""
        return not self._before_dice

    def back_to_dice(self) -> None:
        """Forget the last game, and only that: it can be played again with more rolls."""
        self._expect(10)
        if self.settled:
            raise RuntimeError("the words have already been shown")
        self._accumulator.state[:] = self._before_dice
        self._records = 7
        del self.used[1:]

    def _settle(self) -> bytearray:
        self._expect(10)
        wipe(self._before_dice)
        self._before_dice = bytearray()
        return self._accumulator.state

    def trust(self, word_count: int) -> assurance.Trust:
        self._expect(10)
        return assurance.assess(word_count, self.used, self.real_rolls)

    def words(self, word_count: int) -> list[str]:
        return words_from_state(self._settle(), word_count)

    def password_words(self) -> list[str]:
        """Inner password from the same accumulator, with another label (R-PWD-2, D30)."""
        return password.words_from_state(self._settle())

    def wipe(self) -> None:
        self._accumulator.wipe()
        wipe(self._before_dice)
