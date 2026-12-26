"""Outer container, for deterrence and transport, and the open one, that only carries: no security credit (Format §8)."""

from ..base.errors import CorruptError, VerifyError
from . import archive
from .archive import Entry
from .detect import OPEN_ZIP, SEVEN_ZIP, ZIP, layer_of

_WRITERS = {SEVEN_ZIP: archive.write_7z, ZIP: archive.write_zip}
_READERS = {SEVEN_ZIP: archive.read_7z, ZIP: archive.read_zip, OPEN_ZIP: archive.read_zip}


def pack(entry: Entry, password: str, container: str = SEVEN_ZIP) -> bytes:
    archive.check_name(entry.name)
    archive.check_size(entry.content)
    data = _WRITERS[container](entry, password)
    if unpack(data, password) != entry:
        raise VerifyError("read-back")
    return data


def carry(entry: Entry) -> bytes:
    """What takes the place of the envelope when the content is not encrypted (Format §8.1)."""
    archive.check_name(entry.name)
    archive.check_size(entry.content)
    data = archive.write_open_zip(entry)
    if layer_of(data) != OPEN_ZIP or unpack(data) != entry:
        raise VerifyError("read-back")
    return data


def unpack(data: bytes, password: str = "") -> Entry:
    reader = _READERS.get(layer_of(data))
    if reader is None:
        raise CorruptError("not-container")
    return reader(data, password)
