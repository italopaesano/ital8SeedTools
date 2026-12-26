"""`seed.json`, the innermost file of a seed backup (Format §6)."""

from dataclasses import dataclass

from ..base.buildinfo import program
from ..base.errors import CorruptError, VerifyError
from ..base.messages import printable
from ..seed import extract
from . import canonical_json, fingerprint
from .envelope import check_format

NAME = "seed.json"
FORMAT = 1
WORDLIST = "bip39-english"


@dataclass(frozen=True)
class SeedFile:
    words: list[str]
    fingerprint: str
    created: str
    problem: str = ""  # a failed check: the words are shown all the same (Format §6)


def build(words: list[str], created: str | None = None, author: dict | None = None) -> bytes:
    if not extract.is_valid(words):
        raise VerifyError("checksum")
    return canonical_json.dump({
        "format": FORMAT,
        "wordlist": WORDLIST,
        "word_count": len(words),
        "words": words,
        "created": created or canonical_json.timestamp(),
        "program": author or program(),
        "fingerprint": fingerprint.of_words(words),
    })


def parse(data: bytes) -> SeedFile:
    """Verify structure, checksum and, when present, fingerprint."""
    seed = read(data)
    if seed.problem:
        raise VerifyError(seed.problem)
    return seed


def read(data: bytes) -> SeedFile:
    """Like `parse`, but a failed check is only declared: these may be the last copy of the words."""
    value = canonical_json.load_object(data)
    check_format(value.get("format"), FORMAT)
    words = value.get("words")
    valid = (
        value.get("wordlist") == WORDLIST
        and isinstance(words, list)
        and all(isinstance(word, str) for word in words)
        and value.get("word_count") == len(words)
        and isinstance(value.get("created"), str)
    )
    if not valid:
        raise CorruptError("seed-file")
    words = [printable(word) for word in words]  # they will be shown: a damaged file must not command the terminal
    computed = fingerprint.of_words(words)
    if not extract.is_valid(words):
        problem = "checksum"
    else:
        problem = "fingerprint" if value.get("fingerprint", computed) != computed else ""
    return SeedFile(words, computed, printable(value["created"]), problem)
