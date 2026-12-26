"""What a record holds, for each kind of source (§6.4): integers of fixed size, most significant byte first."""

import struct

PRESSED, RELEASED = 1, 2


def generator_reading(data: bytes, before_ns: int, after_ns: int) -> bytes:
    """What a generator gave, and the times just before and just after."""
    if len(data) != 32:
        raise ValueError("generator reading")
    return struct.pack(">32sQQ", data, before_ns, after_ns)


def key_event(kind: int, keycode: int, time_ns: int, gtk_ms: int) -> bytes:
    """A key pressed or released, and when."""
    return struct.pack(">BIQI", kind, keycode, time_ns, gtk_ms)


def dice_roll(value: int, time_ns: int) -> bytes:
    """A roll, and when."""
    if not 1 <= value <= 6:
        raise ValueError("dice roll")
    return struct.pack(">BQ", value, time_ns)
