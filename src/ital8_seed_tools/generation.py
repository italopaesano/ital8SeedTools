"""A generation session: nine records, always in the same order (§6.1, R-ACC-2).

The interface only collects the data of the three human phases: which records
enter the accumulator, and when, is decided here.
"""

from . import assurance, password, sources
from .accumulator import Accumulator, dice_roll, grid_layout
from .extract import words_from_state
from .password import FULL_DICE, QUICK_DICE, VIRTUAL_DIE

GRID_LIMIT = 64 * 1024  # bytes of the grid phase; extra movements are dropped (R-F2-2)
MIN_WORDS, MIN_CLICKS = 3, 12
CLICK_SIZE, MOTION_SIZE = 29, 24


def rolls_needed(word_count: int, label: str) -> int:
    return {
        FULL_DICE: assurance.full_rolls(word_count),
        QUICK_DICE: assurance.QUICK_ROLLS,
        VIRTUAL_DIE: assurance.VIRTUAL_ROLLS,
    }[label]


def new_grid() -> list[tuple[int, int]]:
    """Numbers from 1 to 25 and five colours, five times each, shuffled by the kernel."""
    numbers, colours = list(range(1, 26)), [colour for colour in range(5) for _ in range(5)]
    sources.shuffle(numbers)
    sources.shuffle(colours)
    return list(zip(numbers, colours))


class Generation:
    def __init__(self, word_count: int) -> None:
        self.word_count = word_count
        self.source = sources.detect()  # once per session (R-G-2)
        self.used: list[str] = []
        self._accumulator = Accumulator.for_seed(word_count)
        self._labels: list[str] = []
        self._physical_rolls = 0

    def _absorb(self, label: str, data: bytes | bytearray) -> None:
        self._accumulator.absorb(label, data)
        self._labels.append(label.split("-")[0])

    def _expect(self, *done: str) -> None:
        if tuple(self._labels) != done:
            raise RuntimeError("phases out of order")

    def _read_hardware(self, name: str) -> None:
        reading = sources.read_hardware(self.source)
        self.used.append(reading.source)
        self._absorb(f"{name}-{reading.source}", reading.record())

    def add_phrase(self, phrase: str, key_events: bytes | bytearray) -> None:
        self._expect()
        if len(phrase.split()) < MIN_WORDS:
            raise ValueError("phrase too short")
        self._absorb("F1-testo", phrase.encode("utf-8", "surrogatepass"))
        self._absorb("F1-tasti", key_events)
        self._absorb("G1-kernel", sources.read_kernel().record())

    def add_grid(self, cells: list[tuple[int, int]], clicks: bytes | bytearray, motions: bytes | bytearray) -> None:
        self._expect("F1", "F1", "G1")
        layout = grid_layout(cells)
        if len(clicks) < MIN_CLICKS * CLICK_SIZE:
            raise ValueError("too few clicks")
        room = max(GRID_LIMIT - len(layout) - len(clicks), 0) // MOTION_SIZE * MOTION_SIZE
        self._absorb("F2-griglia", layout)
        self._absorb("F2-clic", clicks)
        self._absorb("F2-moto", motions[:room])
        self._read_hardware("G2")

    def add_dice(self, label: str, rolls: list[tuple[int, int]]) -> None:
        self._expect("F1", "F1", "G1", "F2", "F2", "F2", "G2")
        if len(rolls) != rolls_needed(self.word_count, label):
            raise ValueError("wrong number of rolls")
        self._absorb(label, b"".join(dice_roll(*roll) for roll in rolls))
        self._physical_rolls = 0 if label == VIRTUAL_DIE else len(rolls)
        self._read_hardware("G3")

    def _finished(self) -> bytearray:
        self._expect("F1", "F1", "G1", "F2", "F2", "F2", "G2", "F3", "G3")
        return self._accumulator.state

    def assurance(self) -> assurance.Assurance:
        self._finished()
        return assurance.assess(self.word_count, self.used, self._physical_rolls)

    def words(self) -> list[str]:
        return words_from_state(self._finished(), self.word_count)

    def password_words(self) -> list[str]:
        """Inner password from the same accumulator, with another label (R-PWD-2, D30)."""
        return password.words_from_state(self._finished())

    def wipe(self) -> None:
        self._accumulator.wipe()
