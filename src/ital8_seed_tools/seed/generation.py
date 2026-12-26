"""A generation session: which sources go into the pool, with which label and when (§6.1, R-ACC-2).

The interface only collects the moves of the two games: everything that enters is decided here.
"""

from ..base.secret_buffer import wipe
from . import assurance, extract, password, sources
from .pool import Pool
from .records import dice_roll

LABEL = b"ital8-seed-tools/v4/seed"
REAL_ROLLS, VIRTUAL_ROLLS = 999, 99

USER, COMPUTER, SKIPPED = "user", "computer", "skipped"
_SUFFIXES = {COMPUTER: "-computer", SKIPPED: "-saltato"}


class Generation:
    """The kernel draws as soon as it exists, the chip when the user says so; the games come later, and are optional.

    One move of the user is enough for a game to be theirs.
    """

    def __init__(self) -> None:
        self.source = sources.detect()  # once per session (R-G-2)
        self.used: list[str] = []
        self.played: dict[str, str] = {}
        self.real_rolls = 0
        self._pool = Pool(LABEL)
        self._pool.add("G1-kernel", sources.read_kernel().record())
        self._done = "computer"  # the last phase that came to its end

    def _begin(self, *after: str) -> None:
        """After a phase that failed half way there is no name, and nothing can follow it."""
        if self.settled:
            raise RuntimeError("the words have already been shown")
        self._expect(*after)
        self._done = ""

    def _expect(self, *after: str) -> None:
        if self._done not in after:
            raise RuntimeError("phases out of order")

    def _read_hardware(self, name: str) -> None:
        reading = sources.read_hardware(self.source)
        self.used.append(reading.source)
        self._pool.add(f"{name}-{reading.source}", reading.record())

    @property
    def chip(self) -> str:
        """The hardware generator of this computer, if it can be read; after `add_chip`, only if it really drew."""
        source = self.used[0] if self.used else self.source
        return "" if source == sources.KERNEL else source

    def add_chip(self) -> None:
        """The second draw, or the kernel again in its place. It waits for the user: the record keeps the moment (R-GEN-4)."""
        self._begin("computer")
        self._read_hardware("G2")
        self._done = "chip"

    def _play(self, game: str, moves: dict[str, bytes | bytearray], played: bool, computer: bool) -> None:
        """The label of each record says who played (R-ACC-3). Moves are overwritten once they have entered."""
        player = USER if played else COMPUTER if computer else SKIPPED
        for label, data in moves.items():
            if player == USER:
                self._pool.add(label, data)
            else:
                self._pool.add(label + _SUFFIXES[player], sources.kernel_bytes() if player == COMPUTER else b"")
            if isinstance(data, bytearray):
                wipe(data)
        self.played[game] = player

    def add_keys(self, typed: bytes | bytearray = b"", events: bytes | bytearray = b"", computer: bool = False) -> None:
        """`typed` are the characters produced by the keys, in UTF-8."""
        self._begin("chip")
        self._play("keys", {"F1-testo": typed, "F1-tasti": events}, bool(events), computer)
        self._done = "keys"

    def add_dice(self, real: list[tuple[int, int]] = (), virtual: list[tuple[int, int]] = (), computer: bool = False) -> None:
        """All the rolls so far. One can come back with more: they are added, and what had entered stays (R-F3-3)."""
        if len(real) > REAL_ROLLS or len(virtual) > VIRTUAL_ROLLS:
            raise ValueError("too many rolls")
        self._begin("keys", "dice")
        for game, label, rolls, by_computer in (("dice", password.REAL_DICE, real, False),
                                                ("virtual-dice", "F3-dadi-virtuali", virtual, computer)):
            self._play(game, {label: b"".join(dice_roll(*roll) for roll in rolls)}, bool(rolls), by_computer)
        self.real_rolls = max(self.real_rolls, len(real))
        self._read_hardware("G3")
        self._done = "dice"

    @property
    def settled(self) -> bool:
        """True once some words have left this object: nothing can change them any more (R-F3-3)."""
        return self._pool.closed

    def trust(self, word_count: int) -> assurance.Trust:
        self._expect("dice")
        return assurance.assess(word_count, self.used, self.real_rolls)

    def words(self, word_count: int) -> list[str]:
        self._expect("dice")
        return extract.words(self._pool, word_count)

    def inner_password(self, kind: str) -> str:
        """From the same pool, for another purpose (R-PWD-2, D30)."""
        self._expect("dice")
        return password.drawn(self._pool, kind)

    def wipe(self) -> None:
        self._pool.wipe()
