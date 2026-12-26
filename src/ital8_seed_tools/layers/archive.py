"""Archives with exactly one entry, written and read in memory: encrypted 7z and zip, and open zip."""

import io
import struct
import zipfile
from dataclasses import dataclass

import py7zr
import pyzipper
from py7zr import archiveinfo
from py7zr.compressor import SevenZipDecompressor
from py7zr.io import Py7zIO, WriterFactory

from ..base.errors import CorruptError, I8stError, UsageError
from .detect import OPEN_MARK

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


# --- py7zr trusts what is written in the archive. In a damaged one, or with a wrong password, that can be anything:
# --- then it could go on for ever, or fill the memory, instead of saying that something is wrong (R-REC-6).

MANY = 100  # entries, folders and so on; ours has one of each


def _limited(*bounds: int) -> range:
    """Takes the place of `range` where the headers are read: every count written there goes through here."""
    result = range(*bounds)
    if len(result) > MANY and bounds != (archiveinfo.MAX_LENGTH,):  # the only other use: the length of a name
        raise py7zr.Bad7zFile("too many items")
    return result


def _with_progress(self: SevenZipDecompressor, fp: io.BytesIO, max_length: int = -1) -> bytes:
    """It is called again as long as something is missing: with nothing left to read, it has to stop."""
    result = _decompress(self, fp, max_length)
    self.idle = getattr(self, "idle", 0) + 1 if not result and self.consumed >= self.input_size else 0
    if self.idle > MANY:
        raise EOFError("the archive ends too early")
    return result


archiveinfo.range = _limited
_decompress, SevenZipDecompressor.decompress = SevenZipDecompressor.decompress, _with_progress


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
        archive.writestr(zipfile.ZipInfo(entry.name), entry.content, zipfile.ZIP_DEFLATED)
        archive.comment = OPEN_MARK
    return buffer.getvalue()


def _read_zip(data: bytes, password: str) -> Entry:
    with pyzipper.AESZipFile(io.BytesIO(data)) as archive:
        listed = archive.infolist()
        if len(listed) != 1 or listed[0].is_dir():
            raise CorruptError("one-entry")
        if listed[0].file_size > MAX_CONTENT:
            raise I8stError("too-large", limit=MAX_CONTENT // 2**20)
        _check_local_header(data, listed[0])
        return Entry(listed[0].filename, archive.read(listed[0], password.encode("utf-8")))


def _check_local_header(data: bytes, found: pyzipper.ZipInfo) -> None:
    """An AES zip has no checksum of what is inside, and a damaged size or method would give another content in silence.

    Both are written twice, at the end of the file and before the data: they must agree (R-REC-6).
    """
    start = found.header_offset
    flags, *_, size, name, extra = struct.unpack("<6x2H8x2I2H", data[start:start + 30])
    details = data[start + 30 + name:start + 30 + name + extra]
    aes = details.find(b"\x01\x99\x07\x00")  # the field with the method really used (WinZip AE-2)
    method = int.from_bytes(details[aes + 9:aes + 11], "little") if aes >= 0 else found.compress_type
    known_later = flags & 8  # some programs write the size only at the end
    if method != found.compress_type or size != found.file_size and not known_later:
        raise CorruptError("password-or-corrupt")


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
