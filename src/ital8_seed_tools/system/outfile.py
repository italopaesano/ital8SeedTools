"""The only place that writes files: never over an existing one, always read back (R-PROVA-2)."""

import errno
import hashlib
import itertools
import os
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager, suppress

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


@contextmanager
def _reported(path: str) -> Iterator[None]:
    """Every failure of the system becomes an error that can be shown: any other one would close the session, and take the words with it."""
    try:
        yield
    except OSError as error:
        raise I8stError("write", path=path, reason=error.strerror or str(error)) from None


def _settle(path: str) -> None:
    """The name of a new file belongs to its folder, and has to reach the device too: a stick can be pulled out at any moment."""
    try:
        descriptor = os.open(os.path.dirname(path) or ".", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    except OSError as error:
        if error.errno not in (errno.EINVAL, errno.ENOTSUP, errno.EACCES):  # a file system that does not know how, or a folder that cannot be read
            raise


def _remove(paths: Iterable[str]) -> None:
    """What was left half done goes away, if the device is still there."""
    for path in paths:
        with suppress(OSError):
            os.unlink(path)


def create(path: str, data: bytes, place: str | None = None) -> None:
    """`place` is where it is written for now, if not at `path`: the errors name the file that was asked for."""
    place = place or path
    with _reported(path):
        try:
            descriptor = os.open(place, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
        except FileExistsError:
            raise UsageError("file-exists", path=path) from None
        try:
            try:
                _write_and_compare(descriptor, data)
            finally:
                os.close(descriptor)
            _settle(place)
        except BaseException:
            _remove([place])
            raise


def create_together(files: dict[str, bytes], overwrite: bool = False) -> None:
    """All of them or none: what was already written goes away if another one fails (R-RIC-7).

    To `overwrite`, the new files are first written and read back beside the old ones: until then nothing is lost.
    """
    places = {path: os.path.join(os.path.dirname(path), f".i8st-{os.getpid()}-{number}") if overwrite else path for number, path in enumerate(files)}
    written = []
    try:
        for path, data in files.items():
            create(path, data, places[path])
            written.append(places[path])
        for path in files if overwrite else ():
            with _reported(path):
                os.replace(places[path], path)
                _settle(path)
    except BaseException:
        _remove(written)
        raise


def update(path: str, data: bytes) -> None:
    """A new version of an existing recipe, the only file the program changes: the old one stays until the new one is safe."""
    create_together({os.path.realpath(path): data}, overwrite=True)


def same_device(first: str, second: str) -> bool:
    """Whether two destinations are on the same device (R-RIC-1)."""
    folders = (os.path.dirname(os.path.abspath(path)) for path in (first, second))
    try:
        return len({os.stat(folder).st_dev for folder in folders}) == 1
    except OSError:  # the first stick has already been removed
        return False


def is_volatile(path: str) -> bool:
    """Whether the folder lives in memory, and disappears when the computer is turned off."""
    try:
        device = os.stat(os.path.dirname(os.path.abspath(path))).st_dev
    except OSError:  # it is not there any more: writing will say it
        return False
    number = f"{os.major(device)}:{os.minor(device)}"
    with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as file:
        for line in file:
            mount, _, filesystem = line.partition(" - ")
            if mount.split()[2] == number:
                return filesystem.split()[0] in ("tmpfs", "ramfs", "overlay")
    return False
