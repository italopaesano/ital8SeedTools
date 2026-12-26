"""py7zr, with a limit to what it believes (R-REC-6).

It trusts what is written in the archive. In a damaged one, or with a wrong password, that can be anything: then it could go
on for ever, or fill the memory, instead of saying that something is wrong. Whoever needs py7zr takes it from here.
"""

import io

import py7zr
from py7zr import archiveinfo
from py7zr.compressor import SevenZipDecompressor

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
