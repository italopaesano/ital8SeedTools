"""PNG covers: strict checks on the header, and copy of the metadata (R-STEGO-2, 3)."""

import io
import struct
import zlib
from dataclasses import dataclass

from PIL import Image
from PIL.PngImagePlugin import PngInfo

from ..base.errors import CorruptError, UsageError
from .detect import PNG, layer_of

MAX_PIXELS = 100_000_000
Image.MAX_IMAGE_PIXELS = None  # replaced by the explicit limit above
_CHANNELS = {2: ("RGB", 3), 6: ("RGBA", 4)}  # PNG colour type -> Pillow mode, channels
_STRUCTURAL = {b"IHDR", b"IDAT", b"IEND"}
_BY_PILLOW = {b"iCCP", b"pHYs", b"tRNS", b"eXIf"}  # written from the keyword arguments of save()


@dataclass
class Picture:
    width: int
    height: int
    channels: int
    pixels: bytearray
    source: bytes
    info: dict

    @property
    def carriers(self) -> int:
        """Every pixel offers one bit in R, one in G and one in B."""
        return self.width * self.height * 3


def _chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    chunks, position = [], 8
    while position + 8 <= len(data):
        length = int.from_bytes(data[position : position + 4], "big")
        kind = data[position + 4 : position + 8]
        chunks.append((kind, data[position + 8 : position + 8 + length]))
        position += 12 + length
    return chunks


def header(data: bytes) -> tuple[int, int, int]:
    """Width, height and channels. Pillow turns 16-bit images into 8-bit ones silently: the header decides first."""
    if layer_of(data) != PNG:
        raise UsageError("not-png")
    if len(data) < 33 or data[12:16] != b"IHDR":
        raise CorruptError("image")
    width, height, depth, colour = struct.unpack(">IIBB", data[16:26])
    if depth != 8 or colour not in _CHANNELS:
        raise UsageError("image-type")
    if not 0 < width * height <= MAX_PIXELS:
        raise UsageError("image-size", limit=MAX_PIXELS // 10**6)
    return width, height, _CHANNELS[colour][1]


def read(data: bytes) -> Picture:
    width, height, channels = header(data)
    mode = "RGB" if channels == 3 else "RGBA"
    try:
        with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
            image.load()
            info, actual, pixels = dict(image.info), image.mode, bytearray(image.tobytes())
    except Exception:  # on a damaged file Pillow raises errors of any type
        raise CorruptError("image") from None
    if actual != mode or len(pixels) != width * height * channels:
        raise CorruptError("image")
    return Picture(width, height, channels, pixels, data, info)


def check_cover(data: bytes, channels: int) -> None:
    """Refuse covers whose appearance would change when single bits change."""
    kinds = {kind for kind, _ in _chunks(data)}
    if b"acTL" in kinds:
        raise UsageError("image-animated")
    if channels == 3 and b"tRNS" in kinds:
        raise UsageError("image-transparent-colour")


def write(picture: Picture) -> tuple[bytes, list[str]]:
    """Encode the pixels with the original metadata; return also the metadata that were lost."""
    original = [c for c in _chunks(picture.source) if c[0] not in _STRUCTURAL]
    extra = PngInfo()
    for kind, content in original:
        if kind not in _BY_PILLOW:
            extra.add(kind, content)
    mode = "RGB" if picture.channels == 3 else "RGBA"
    image = Image.frombytes(mode, (picture.width, picture.height), bytes(picture.pixels))
    kept = {key: picture.info[key] for key in ("icc_profile", "exif", "dpi") if key in picture.info}
    output = io.BytesIO()
    image.save(output, "PNG", pnginfo=extra, **kept)
    data = output.getvalue()
    written = [_comparable(*chunk) for chunk in _chunks(data)]
    lost = {kind.decode("latin-1") for kind, content in original if _comparable(kind, content) not in written}
    return data, sorted(lost)


def _comparable(kind: bytes, content: bytes) -> tuple[bytes, bytes]:
    """Colour profiles are compared by content: Pillow compresses them again."""
    if kind == b"iCCP":
        try:
            return kind, zlib.decompress(content[content.index(b"\0") + 2 :])
        except (ValueError, zlib.error):
            pass
    return kind, content
