"""Outer container: deterrence and transport, no security credit (Format §8)."""

from . import archive
from .archive import Entry
from .detect import SEVEN_ZIP, ZIP, layer_of
from .errors import CorruptError, VerifyError

_WRITERS = {SEVEN_ZIP: archive.write_7z, ZIP: archive.write_zip}
_READERS = {SEVEN_ZIP: archive.read_7z, ZIP: archive.read_zip}


def pack(entry: Entry, password: str, container: str = SEVEN_ZIP) -> bytes:
    archive.check_name(entry.name)
    archive.check_size(entry.content)
    data = _WRITERS[container](entry, password)
    if unpack(data, password) != entry:
        raise VerifyError("read-back")
    return data


def unpack(data: bytes, password: str) -> Entry:
    reader = _READERS.get(layer_of(data))
    if reader is None:
        raise CorruptError("not-container")
    return reader(data, password)
