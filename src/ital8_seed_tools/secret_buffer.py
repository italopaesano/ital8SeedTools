"""Mutable copies of secrets, overwritten when the session ends (R-AMB-5).

Python strings and `bytes` cannot be overwritten: the real protection is turning
the live system off (R-AMB-5a). This module covers what the program controls.
"""


def wipe(buffer: bytearray) -> None:
    """Overwrite in place: same length, so the memory is not reallocated."""
    buffer[:] = bytes(len(buffer))


class SecretStore:
    """Keeps the secrets of a session and overwrites them all together."""

    def __init__(self) -> None:
        self._kept: list[bytearray] = []

    def keep(self, data: bytes | bytearray) -> bytearray:
        copy = bytearray(data)
        self._kept.append(copy)
        return copy

    def wipe(self) -> None:
        for buffer in self._kept:
            wipe(buffer)
        self._kept.clear()

    def __enter__(self) -> "SecretStore":
        return self

    def __exit__(self, *_: object) -> None:
        self.wipe()
