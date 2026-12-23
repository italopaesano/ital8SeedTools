"""Password of the inner layer: 8 words, 88 bits, from an accumulator (§7.1.1)."""

from .extract import hkdf_expand, wordlist

PASSWORD_INFO = b"ital8-seed-tools/v1/password"
WORDS = 8
BITS = WORDS * 11


def words_from_state(state: bytes | bytearray) -> list[str]:
    """Split 88 bits, most significant first, into 8 indexes of 11 bits (R-PWD-2)."""
    bits = int.from_bytes(hkdf_expand(state, PASSWORD_INFO, BITS // 8), "big")
    shifts = range(BITS - 11, -1, -11)
    return [wordlist()[bits >> shift & 0x7FF] for shift in shifts]


def join(words: list[str]) -> str:
    """The form used by the key derivation: lowercase words, single spaces (Format §2)."""
    return " ".join(words)
