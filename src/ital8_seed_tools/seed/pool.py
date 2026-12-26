"""The sum of all the sources (§6.4). This is the heart of the program, and the first file to check.

Whatever comes in goes at the end of a line, whole, and nobody touches it any more:

    line = record ‖ record ‖ record ‖ …

Who does not know one of the records does not know the line: guessing the line is at least as hard as
guessing the hardest of its records. So a new record can make it harder or leave it as it was, never
easier, not even when it comes from a source that is broken, or repeated, or known to everybody.

Only once, at the end, the whole line becomes a key of 32 bytes; from the key come the words. It is
HKDF with SHA-256, a public standard (RFC 5869): any other program that has it gives the same result.
"""

import hmac

from ..base.secret_buffer import wipe


def encode_record(label: str, data: bytes | bytearray) -> bytearray:
    """Label and data, each preceded by its length: two different lines can never look the same (P2)."""
    name = label.encode("ascii")
    if not 0 < len(name) < 256:
        raise ValueError("record label")
    record = bytearray([len(name)]) + name + len(data).to_bytes(8, "big")
    record += data
    return record


def extract(label: bytes, line: list[bytearray]) -> bytes:
    """The first half of HKDF: the whole line, one record after the other, becomes a key."""
    total = hmac.new(label, digestmod="sha256")
    for record in line:
        total.update(record)
    return total.digest()


def expand(key: bytes | bytearray, purpose: bytes, length: int) -> bytes:
    """The second half of HKDF: a result for each purpose, and none says anything about the others."""
    if not 0 < length <= 255 * 32:
        raise ValueError("length")
    block, output = b"", b""
    for counter in range(1, -(-length // 32) + 1):
        block = hmac.digest(bytes(key), block + purpose + bytes([counter]), "sha256")
        output += block
    return output[:length]


class Pool:
    """One can `add`, and at the end `draw`. There is no way to take something out, or to look at it."""

    def __init__(self, label: bytes) -> None:
        self.closed = False
        self._label = label
        self._line: list[bytearray] = []
        self._key = bytearray()

    def add(self, label: str, data: bytes | bytearray) -> None:
        if self.closed:
            raise RuntimeError("something has already been drawn")
        self._line.append(encode_record(label, data))

    def draw(self, purpose: bytes, length: int) -> bytes:
        """The first time the line becomes the key, and is erased: from then on nothing can change the result."""
        if not self.closed and self._line:
            self._key[:] = extract(self._label, self._line)
            self._close()
        if not self._key:
            raise RuntimeError("there is nothing to draw from")
        return expand(self._key, purpose, length)

    def _close(self) -> None:
        self.closed = True
        for record in self._line:
            wipe(record)
        self._line.clear()

    def wipe(self) -> None:
        """At the end of the session (R-AMB-5)."""
        self._close()
        wipe(self._key)
        self._key.clear()
