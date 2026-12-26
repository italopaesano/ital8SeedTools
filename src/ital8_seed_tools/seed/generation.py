"""A generation session: seven records, always in the same order (§6.1, R-ACC-2).

The interface only collects the moves of the two games: which records enter
the accumulator, with which label and when, is decided here.
"""

from ..base.secret_buffer import wipe
from . import assurance, password, sources
from .accumulator import Accumulator, dice_roll
from .extract import words_from_state

KEY_SIZE = 17
EVENTS_LIMIT = 16 * 1024 * 1024  # bytes of keys; the rest is dropped (R-F1-1)
REAL_ROLLS, VIRTUAL_ROLLS = 999, 99

USER, COMPUTER, SKIPPED = "user", "computer", "skipped"
_SUFFIXES = {COMPUTER: "-computer", SKIPPED: "-saltato"}


def _limit(events: bytes | bytearray) -> bytes | bytearray:
    """Cuts in place, so that no copy of the moves is left behind."""
    room = EVENTS_LIMIT // KEY_SIZE * KEY_SIZE
    if isinstance(events, bytes):
        return events[:room]
    del events[room:]
    return events


class Generation:
    """The kernel draws as soon as it exists, the chip when the user says so; the games come later, and are optional.

    One move of the user is enough for a game to be theirs.
    """

    def __init__(self) -> None:
        self.source = sources.detect()  # once per session (R-G-2)
        self.used: list[str] = []
        self.played: dict[str, str] = {}
        self.real_rolls = 0
        self._accumulator = Accumulator.for_seed()
        self._records = 0
        self._before_dice = bytearray()
        self._absorb("G1-kernel", sources.read_kernel().record())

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

    @property
    def chip(self) -> str:
        """The hardware generator of this computer, if it can be read; after `add_chip`, only if it really drew."""
        source = self.used[0] if self.used else self.source
        return "" if source == sources.KERNEL else source

    def add_chip(self) -> None:
        """The second draw, or the kernel again in its place. It waits for the user: the record keeps the moment (R-GEN-4)."""
        self._expect(1)
        self._read_hardware("G2")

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
        self._expect(2)
        self._play("keys", {"F1-testo": typed, "F1-tasti": _limit(events)}, bool(events), computer)
        self._before_dice[:] = self._accumulator.state

    def add_dice(self, real: list[tuple[int, int]] = (), virtual: list[tuple[int, int]] = (), computer: bool = False) -> None:
        self._expect(4)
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
        self._expect(7)
        if self.settled:
            raise RuntimeError("the words have already been shown")
        self._accumulator.state[:] = self._before_dice
        self._records = 4
        del self.used[1:]

    def _settle(self) -> bytearray:
        self._expect(7)
        wipe(self._before_dice)
        self._before_dice = bytearray()
        return self._accumulator.state

    def trust(self, word_count: int) -> assurance.Trust:
        self._expect(7)
        return assurance.assess(word_count, self.used, self.real_rolls)

    def words(self, word_count: int) -> list[str]:
        return words_from_state(self._settle(), word_count)

    def inner_password(self, kind: str) -> str:
        """From the same accumulator, with another label (R-PWD-2, D30)."""
        return password.from_state(self._settle(), kind)

    def wipe(self) -> None:
        self._accumulator.wipe()
        wipe(self._before_dice)
