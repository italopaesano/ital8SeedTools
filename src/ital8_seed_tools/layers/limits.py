"""py7zr, with a limit to what it believes, and nothing to do with the folder where the program is started (R-REC-6).

It trusts what is written in the archive. In a damaged one, or with a wrong password, that can be anything: then it could go
on for ever, or fill the memory, instead of saying that something is wrong. Whoever needs py7zr takes it from here.
"""

import io
import pathlib

import py7zr
from py7zr import archiveinfo, py7zr as extraction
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


def _any_name(name: str, _: object) -> pathlib.Path:
    """py7zr refuses a name that would leave the current folder, and to know it looks at what is there now: a link with the
    same name was enough, and a good backup looked closed by a wrong password. Here nothing is ever written with that name,
    and the ones that go into an archive have already been checked, by `archive.check_name`."""
    return pathlib.Path(name)


archiveinfo.range = _limited
extraction.get_sanitized_output_path = _any_name
extraction.check_archive_path = lambda name: True
_decompress, SevenZipDecompressor.decompress = SevenZipDecompressor.decompress, _with_progress
