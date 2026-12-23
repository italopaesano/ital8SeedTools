"""Random sources: kernel, hardware generators in cascade, virtual die (§6.3)."""

import os
import time
from collections.abc import MutableSequence
from dataclasses import dataclass

from . import tpm
from .accumulator import generator_reading

HWRNG, TPM, KERNEL = "hwrng", "tpm", "kernel"
HWRNG_DEVICE = "/dev/hwrng"
HWRNG_CURRENT = "/sys/class/misc/hw_random/rng_current"
LENGTH = 32


@dataclass(frozen=True)
class Reading:
    source: str  # the one actually used, declared in the record label
    data: bytes
    before_ns: int
    after_ns: int

    def record(self) -> bytes:
        return generator_reading(self.data, self.before_ns, self.after_ns)


def kernel_bytes() -> bytes:
    """Blocks until the kernel generator is initialized (R-G-1)."""
    return os.getrandom(LENGTH)


def hwrng_bytes() -> bytes:
    descriptor = os.open(HWRNG_DEVICE, os.O_RDONLY | os.O_CLOEXEC)
    try:
        data = b""
        while len(data) < LENGTH:
            block = os.read(descriptor, LENGTH - len(data))
            if not block:
                raise OSError("no data from the hardware generator")
            data += block
        return data
    finally:
        os.close(descriptor)


_READERS = {HWRNG: hwrng_bytes, TPM: tpm.random_bytes, KERNEL: kernel_bytes}
_CASCADE = [HWRNG, TPM, KERNEL]


def current_generator() -> str | None:
    """Name of the generator behind `/dev/hwrng`, if the kernel registered one."""
    try:
        with open(HWRNG_CURRENT, encoding="ascii", errors="replace") as file:
            name = file.read().strip()
    except OSError:
        return None
    return name if name not in ("", "none") else None


def detect() -> str:
    """First available source, chosen once per session (R-G-2)."""
    if current_generator() and os.access(HWRNG_DEVICE, os.R_OK):
        return HWRNG
    if os.access(tpm.DEVICE, os.R_OK | os.W_OK):
        return TPM
    return KERNEL


def _timed(source: str) -> Reading:
    before = time.monotonic_ns()
    data = _READERS[source]()
    return Reading(source, data, before, time.monotonic_ns())


def read_kernel() -> Reading:
    return _timed(KERNEL)


def read_hardware(preferred: str) -> Reading:
    """Read from the chosen source; if it fails, from the next one (R-G-3)."""
    for source in _CASCADE[_CASCADE.index(preferred) :]:
        try:
            return _timed(source)
        except OSError:
            if source == KERNEL:
                raise
    raise AssertionError("unreachable")


def below(limit: int) -> int:
    """Uniform integer in [0, limit) from kernel bytes, by rejection sampling."""
    if not 0 < limit <= 256:
        raise ValueError("limit")
    fair = 256 // limit * limit
    while True:
        value = os.getrandom(1)[0]
        if value < fair:
            return value % limit


def virtual_die() -> int:
    return below(6) + 1


def shuffle(items: MutableSequence) -> None:
    """Fisher-Yates with kernel bytes (R-F2-1)."""
    for last in range(len(items) - 1, 0, -1):
        chosen = below(last + 1)
        items[last], items[chosen] = items[chosen], items[last]


def positions(total: int, count: int) -> list[int]:
    """Distinct positions, in increasing order, for the transcription check (R-EST-2)."""
    order = list(range(total))
    shuffle(order)
    return sorted(order[:count])
