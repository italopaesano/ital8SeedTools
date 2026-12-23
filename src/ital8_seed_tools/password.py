"""Password of the inner layer: 8 words, 88 bits, from an accumulator (§7.1.1)."""

from dataclasses import dataclass

from . import assurance, sources
from .accumulator import Accumulator, dice_roll
from .extract import hkdf_expand, wordlist

PASSWORD_INFO = b"ital8-seed-tools/v1/password"
WORDS = 8
BITS = WORDS * 11
FULL_DICE, QUICK_DICE, VIRTUAL_DIE = "F3-dadi-completi", "F3-dadi-rapidi", "F3-dado-virtuale"


def words_from_state(state: bytes | bytearray) -> list[str]:
    """Split 88 bits, most significant first, into 8 indexes of 11 bits (R-PWD-2)."""
    bits = int.from_bytes(hkdf_expand(state, PASSWORD_INFO, BITS // 8), "big")
    shifts = range(BITS - 11, -1, -11)
    return [wordlist()[bits >> shift & 0x7FF] for shift in shifts]


def join(words: list[str]) -> str:
    """The form used by the key derivation: lowercase words, single spaces (Format §2)."""
    return " ".join(words)


def normalize(typed: str) -> str:
    """Forgive case and spacing when every word belongs to the list; otherwise change nothing."""
    words = typed.lower().split()
    return join(words) if words and set(words) <= set(wordlist()) else typed


@dataclass(frozen=True)
class Generated:
    words: list[str]
    source: str  # the one read for G2
    assurance: assurance.Assurance


def generate(rolls: list[tuple[int, int]] = (), dice_label: str = FULL_DICE) -> Generated:
    """Password for existing content: kernel, hardware and, if wanted, dice (R-PWD-3).

    `rolls` are pairs (value, time in ns).
    """
    accumulator = Accumulator.for_password()
    accumulator.absorb("G1-kernel", sources.read_kernel().record())
    reading = sources.read_hardware(sources.detect())
    accumulator.absorb(f"G2-{reading.source}", reading.record())
    if rolls:
        accumulator.absorb(dice_label, b"".join(dice_roll(*roll) for roll in rolls))
    words = words_from_state(accumulator.state)
    accumulator.wipe()
    physical = 0 if dice_label == VIRTUAL_DIE else len(rolls)
    return Generated(words, reading.source, assurance.assess(WORDS, [reading.source], physical))
