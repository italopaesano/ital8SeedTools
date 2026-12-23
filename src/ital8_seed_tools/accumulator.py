"""HMAC-SHA-256 chain that collects every source, and the layout of its records (§6.4)."""

import hmac
import struct
from collections.abc import Iterable

from .secret_buffer import wipe

SEED_INIT = b"ital8-seed-tools/v1/init"
PASSWORD_INIT = b"ital8-seed-tools/v1/password-init"

PRESSED, RELEASED = 1, 2


def encode_record(label: str, data: bytes | bytearray) -> bytes:
    """Label and data, each preceded by its length: no two records can be confused (P2)."""
    name = label.encode("ascii")
    if not 0 < len(name) < 256:
        raise ValueError("record label")
    return bytes([len(name)]) + name + struct.pack(">Q", len(data)) + bytes(data)


class Accumulator:
    """Each state is the HMAC of a new record, keyed by the previous state."""

    def __init__(self, init_label: bytes, first_message: bytes) -> None:
        self.state = bytearray(hmac.digest(init_label, first_message, "sha256"))

    @classmethod
    def for_seed(cls, word_count: int) -> "Accumulator":
        if word_count not in (12, 24):
            raise ValueError("word count")
        return cls(SEED_INIT, bytes([word_count]))

    @classmethod
    def for_password(cls) -> "Accumulator":
        """Reduced accumulator, for a password that protects existing content (R-PWD-3)."""
        return cls(PASSWORD_INIT, bytes([8]))

    def absorb(self, label: str, data: bytes | bytearray) -> None:
        # Same length: the previous state is overwritten in place.
        self.state[:] = hmac.digest(bytes(self.state), encode_record(label, data), "sha256")

    def wipe(self) -> None:
        wipe(self.state)


def key_event(kind: int, keycode: int, time_ns: int, gtk_ms: int) -> bytes:
    return struct.pack(">BIQI", kind, keycode, time_ns, gtk_ms)


def generator_reading(data: bytes, before_ns: int, after_ns: int) -> bytes:
    if len(data) != 32:
        raise ValueError("generator reading")
    return struct.pack(">32sQQ", data, before_ns, after_ns)


def grid_layout(cells: Iterable[tuple[int, int]]) -> bytes:
    """The 25 pairs (number, colour), in cell order."""
    data = b"".join(struct.pack(">BB", number, colour) for number, colour in cells)
    if len(data) != 50:
        raise ValueError("grid layout")
    return data


def grid_click(cell: int, x: float, y: float, time_ns: int, gtk_ms: int) -> bytes:
    return struct.pack(">BddQI", cell, x, y, time_ns, gtk_ms)


def pointer_motion(x: float, y: float, time_ns: int) -> bytes:
    return struct.pack(">ddQ", x, y, time_ns)


def dice_roll(value: int, time_ns: int) -> bytes:
    if not 1 <= value <= 6:
        raise ValueError("dice roll")
    return struct.pack(">BQ", value, time_ns)
