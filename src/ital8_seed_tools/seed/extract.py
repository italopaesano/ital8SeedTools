"""From the pool to the BIP39 words (§6.5)."""

from functools import cache

from mnemonic import Mnemonic

from .pool import Pool

WORD_COUNTS = {12: 16, 24: 32}  # words -> bytes of entropy
PURPOSES = {12: b"ital8-seed-tools/v4/bip39/12", 24: b"ital8-seed-tools/v4/bip39/24"}


@cache
def _codec() -> Mnemonic:
    return Mnemonic("english")


def wordlist() -> list[str]:
    return _codec().wordlist


def words_from_entropy(entropy: bytes) -> list[str]:
    if len(entropy) not in WORD_COUNTS.values():
        raise ValueError("entropy length")
    return _codec().to_mnemonic(bytes(entropy)).split(" ")


def entropy(pool: Pool, word_count: int) -> bytes:
    """One purpose for each length: the 12 words reveal nothing about the 24 (R-EST-0)."""
    return pool.draw(PURPOSES[word_count], WORD_COUNTS[word_count])


def words(pool: Pool, word_count: int) -> list[str]:
    return words_from_entropy(entropy(pool, word_count))


def is_valid(words: list[str]) -> bool:
    """12 or 24 words of the English list, with a matching checksum."""
    return len(words) in WORD_COUNTS and set(words) <= set(wordlist()) and _codec().check(" ".join(words))


def word_indexes(words: list[str]) -> list[int]:
    positions = {word: index for index, word in enumerate(wordlist())}
    return [positions[word] for word in words]


def seedqr_digits(words: list[str]) -> str:
    """Standard SeedQR: the index of each word, from 0, on four digits (R-EST-1)."""
    return "".join(f"{index:04d}" for index in word_indexes(words))


CODES = {"numbers": seedqr_digits, "words": " ".join}  # what a QR code can hold
