"""The only place that writes files: never over an existing one, always read back (R-PROVA-2)."""

import hashlib
import itertools
import os
from collections.abc import Callable, Iterable

from ..base.errors import I8stError, UsageError, VerifyError


def free_name(folder: str, name: str, written: Callable[[str], Iterable[str]]) -> str:
    """The name itself, or the first of `name-2`, `name-3`… that finds nothing there; `written` lists the files a name stands for."""
    stem, extension = os.path.splitext(name)
    for number in itertools.count(1):
        candidate = name if number == 1 else f"{stem}-{number}{extension}"
        if not any(os.path.lexists(path) for path in written(os.path.join(folder, candidate))):
            return candidate


def _write_and_compare(descriptor: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        view = view[os.write(descriptor, view) :]
    os.ftruncate(descriptor, len(data))
    os.fsync(descriptor)
    # Drop the cached pages, so that the comparison reads the device.
    os.posix_fadvise(descriptor, 0, 0, os.POSIX_FADV_DONTNEED)
    os.lseek(descriptor, 0, os.SEEK_SET)
    digest = hashlib.sha256()
    while block := os.read(descriptor, 1 << 20):
        digest.update(block)
    if digest.digest() != hashlib.sha256(data).digest():
        raise VerifyError("read-back")


def create(path: str, data: bytes) -> None:
    try:
        descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    except FileExistsError:
        raise UsageError("file-exists", path=path) from None
    except OSError as error:
        raise I8stError("write", path=path, reason=error.strerror) from None
    try:
        _write_and_compare(descriptor, data)
    except BaseException as error:
        os.unlink(path)  # nothing half-written is left behind
        if isinstance(error, OSError):
            raise I8stError("write", path=path, reason=error.strerror) from None
        raise
    finally:
        os.close(descriptor)


def create_together(files: dict[str, bytes], overwrite: bool = False) -> None:
    """All of them or none: what was already written goes away if another one fails (R-RIC-7).

    To `overwrite`, the new files are first written and read back beside the old ones: until then nothing is lost.
    """
    if overwrite:
        beside = {path: os.path.join(os.path.dirname(path), f".{os.path.basename(path)}.{os.getpid()}") for path in files}
        create_together({beside[path]: data for path, data in files.items()})
        try:
            for path, new in beside.items():
                os.replace(new, path)
        except OSError as error:
            for new in filter(os.path.lexists, beside.values()):
                os.unlink(new)
            raise I8stError("write", path=path, reason=error.strerror) from None
        return
    written = []
    try:
        for path, data in files.items():
            create(path, data)
            written.append(path)
    except BaseException:
        for path in written:
            os.unlink(path)
        raise


def update(path: str, data: bytes) -> None:
    """Rewrite in place an existing recipe, the only file the program changes."""
    try:
        descriptor = os.open(path, os.O_RDWR | os.O_CLOEXEC)
        try:
            _write_and_compare(descriptor, data)
        finally:
            os.close(descriptor)
    except OSError as error:
        raise I8stError("write", path=path, reason=error.strerror) from None


def same_device(first: str, second: str) -> bool:
    """Whether two destinations are on the same device (R-RIC-1)."""
    folders = (os.path.dirname(os.path.abspath(path)) for path in (first, second))
    try:
        return len({os.stat(folder).st_dev for folder in folders}) == 1
    except OSError:  # the first stick has already been removed
        return False


def is_volatile(path: str) -> bool:
    """Whether the folder lives in memory, and disappears when the computer is turned off."""
    device = os.stat(os.path.dirname(os.path.abspath(path))).st_dev
    number = f"{os.major(device)}:{os.minor(device)}"
    with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as file:
        for line in file:
            mount, _, filesystem = line.partition(" - ")
            if mount.split()[2] == number:
                return filesystem.split()[0] in ("tmpfs", "ramfs", "overlay")
    return False
