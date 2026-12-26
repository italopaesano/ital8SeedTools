"""Mutable copies of secrets, overwritten when the session ends (R-AMB-5).

Python strings and `bytes` cannot be overwritten: the real protection is turning
the live system off (R-AMB-5a). This module covers what the program controls.
"""

import ctypes

_PR_SET_DUMPABLE = 4


def forbid_memory_dumps() -> None:
    """After a crash Linux may save the memory of the process, secrets included, to disk."""
    ctypes.CDLL(None).prctl(_PR_SET_DUMPABLE, 0, 0, 0, 0)


def wipe(buffer: bytearray) -> None:
    """Overwrite in place: same length, so the memory is not reallocated."""
    buffer[:] = bytes(len(buffer))
