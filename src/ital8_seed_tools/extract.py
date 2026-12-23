"""Final expansion of the accumulator and conversion into BIP39 words (§6.5)."""

import hmac
from functools import cache

from mnemonic import Mnemonic

WORD_COUNTS = {12: 16, 24: 32}  # words -> bytes of entropy
SEED_INFO = {12: b"ital8-seed-tools/v2/bip39/12", 24: b"ital8-seed-tools/v2/bip39/24"}


@cache
def _codec() -> Mnemonic:
    return Mnemonic("english")


def wordlist() -> list[str]:
    return _codec().wordlist


def hkdf_expand(prk: bytes | bytearray, info: bytes, length: int) -> bytes:
    """HKDF-Expand with SHA-256 (RFC 5869, section 2.3)."""
    if not 0 < length <= 255 * 32:
        raise ValueError("length")
    block, output = b"", b""
    for counter in range(1, -(-length // 32) + 1):
        block = hmac.digest(bytes(prk), block + info + bytes([counter]), "sha256")
        output += block
    return output[:length]


def words_from_entropy(entropy: bytes) -> list[str]:
    if len(entropy) not in WORD_COUNTS.values():
        raise ValueError("entropy length")
    return _codec().to_mnemonic(bytes(entropy)).split(" ")


def entropy_from_state(state: bytes | bytearray, word_count: int) -> bytes:
    """One label for each length: the 12 words reveal nothing about the 24 (R-EST-0)."""
    return hkdf_expand(state, SEED_INFO[word_count], WORD_COUNTS[word_count])


def words_from_state(state: bytes | bytearray, word_count: int) -> list[str]:
    return words_from_entropy(entropy_from_state(state, word_count))


def is_valid(words: list[str]) -> bool:
    """12 or 24 words of the English list, with a matching checksum."""
    return len(words) in WORD_COUNTS and _codec().check(" ".join(words))


def word_indexes(words: list[str]) -> list[int]:
    positions = {word: index for index, word in enumerate(wordlist())}
    return [positions[word] for word in words]


def seedqr_digits(words: list[str]) -> str:
    """Standard SeedQR: the index of each word, from 0, on four digits (R-EST-1)."""
    return "".join(f"{index:04d}" for index in word_indexes(words))
