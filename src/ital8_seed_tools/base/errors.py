"""Errors the user can meet; each class maps to an exit code (R-CLI-6)."""

from .messages import text


class I8stError(Exception):
    """An expected failure, described by a key of `messages`."""

    exit_code = 1

    def __init__(self, key: str, /, **values: object) -> None:
        super().__init__(text(f"error.{key}", **values))
        self.key = key


class UsageError(I8stError):
    exit_code = 2


class CorruptError(I8stError):
    """Wrong password or damaged data."""

    exit_code = 3


class RefusedError(I8stError):
    """The user did not confirm a warning."""

    exit_code = 4


class VerifyError(I8stError):
    """A checksum, a fingerprint or a recovery test does not match."""

    exit_code = 5
