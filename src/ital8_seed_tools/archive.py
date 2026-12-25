"""Archives with exactly one entry, written and read in memory: encrypted 7z and zip, and open zip."""

import io
import zipfile
from dataclasses import dataclass

import py7zr
import pyzipper
from py7zr.io import Py7zIO, WriterFactory

from .detect import OPEN_MARK
from .errors import CorruptError, I8stError, UsageError

MAX_CONTENT = 2**30
_FILTERS = [
    {"id": py7zr.FILTER_LZMA2, "preset": 7},
    {"id": py7zr.FILTER_CRYPTO_AES256_SHA256},
]


@dataclass(frozen=True)
class Entry:
    name: str
    content: bytes


def check_name(name: str) -> str:
    """A plain file name: no separators, no control characters (Format §5)."""
    valid = (
        name not in ("", ".", "..")
        and not any(c in "/\\" or not c.isprintable() for c in name)
        and len(name.encode("utf-8", "replace")) <= 255
    )
    if not valid:
        raise UsageError("entry-name")
    return name


def check_size(content: bytes) -> None:
    if len(content) > MAX_CONTENT:
        raise I8stError("too-large", limit=MAX_CONTENT // 2**20)


class _Memory(Py7zIO):
    """Replaces the in-memory writer of py7zr, which silently truncates large entries."""

    def __init__(self) -> None:
        self.data = bytearray()
        self._position = 0

    def write(self, s: bytes | bytearray) -> int:
        if len(self.data) + len(s) > MAX_CONTENT:
            raise I8stError("too-large", limit=MAX_CONTENT // 2**20)
        self.data += s
        return len(s)

    def read(self, size: int | None = None) -> bytes:
        end = None if size is None else self._position + size
        chunk = bytes(self.data[self._position : end])
        self._position += len(chunk)
        return chunk

    def seek(self, offset: int, whence: int = 0) -> int:
        self._position = offset + {0: 0, 1: self._position, 2: len(self.data)}[whence]
        return self._position

    def flush(self) -> None: ...

    def size(self) -> int:
        return len(self.data)


class _MemoryFactory(WriterFactory):
    def __init__(self) -> None:
        self.entries: list[_Memory] = []

    def create(self, filename: str) -> Py7zIO:
        self.entries.append(_Memory())
        return self.entries[-1]


def write_7z(entry: Entry, password: str) -> bytes:
    buffer = io.BytesIO()
    with py7zr.SevenZipFile(
        buffer, "w", filters=_FILTERS, password=password, header_encryption=True
    ) as archive:
        archive.writestr(entry.content, entry.name)
    return buffer.getvalue()


def _read_7z(data: bytes, password: str) -> Entry:
    factory = _MemoryFactory()
    with py7zr.SevenZipFile(io.BytesIO(data), "r", password=password) as archive:
        listed = archive.list()
        if len(listed) != 1 or listed[0].is_directory:
            raise CorruptError("one-entry")
        archive.extractall(factory=factory)
    # py7zr creates no writer for an empty file.
    content = bytes(factory.entries[0].data) if factory.entries else b""
    return Entry(listed[0].filename, content)


def write_zip(entry: Entry, password: str) -> bytes:
    buffer = io.BytesIO()
    with pyzipper.AESZipFile(
        buffer, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES
    ) as archive:
        archive.setpassword(password.encode("utf-8"))
        archive.writestr(entry.name, entry.content)
    return buffer.getvalue()


def write_open_zip(entry: Entry) -> bytes:
    """No password: it only keeps the name next to the content. No date either (Format §8.1)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        info = zipfile.ZipInfo(entry.name)
        info.external_attr = 0o600 << 16  # otherwise some programs extract a file nobody can read
        archive.writestr(info, entry.content, zipfile.ZIP_DEFLATED)
        archive.comment = OPEN_MARK
    return buffer.getvalue()


def _read_zip(data: bytes, password: str) -> Entry:
    with pyzipper.AESZipFile(io.BytesIO(data)) as archive:
        listed = archive.infolist()
        if len(listed) != 1 or listed[0].is_dir():
            raise CorruptError("one-entry")
        if listed[0].file_size > MAX_CONTENT:
            raise I8stError("too-large", limit=MAX_CONTENT // 2**20)
        return Entry(listed[0].filename, archive.read(listed[0], password.encode("utf-8")))


def _read(reader, data: bytes, password: str) -> Entry:
    """With a wrong password the libraries raise errors of any type (R-REC-2)."""
    try:
        return reader(data, password)
    except I8stError:
        raise
    except Exception:
        raise CorruptError("password-or-corrupt") from None


def read_7z(data: bytes, password: str) -> Entry:
    return _read(_read_7z, data, password)


def read_zip(data: bytes, password: str) -> Entry:
    return _read(_read_zip, data, password)
