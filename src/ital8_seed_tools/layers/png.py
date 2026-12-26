"""The images that hide something: PNG with 8 bits per channel, RGB or RGBA, checked strictly (R-STEGO-2)."""

import hashlib
import io
import struct
from dataclasses import dataclass

from PIL import Image

from ..base.errors import CorruptError, UsageError
from .detect import PNG, layer_of

MAX_PIXELS = 100_000_000
Image.MAX_IMAGE_PIXELS = None  # replaced by the explicit limit above
_CHANNELS = {2: 3, 6: 4}  # PNG colour type -> channels


@dataclass
class Picture:
    """R, G and B of every pixel, in raster order. Transparency carries nothing: it is left out."""

    width: int
    height: int
    values: bytearray
    profile: bytes | None = None

    def digest(self, content: bytes) -> bytes:
        return hashlib.sha256(struct.pack(">II", self.width, self.height) + content).digest()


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
    return width, height, _CHANNELS[colour]


def read(data: bytes) -> Picture:
    width, height, channels = header(data)
    try:
        with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
            image.load()
            mode, pixels = image.mode, bytearray(image.tobytes())
    except Exception:  # on a damaged file Pillow raises errors of any type
        raise CorruptError("image") from None
    if mode != ("RGB" if channels == 3 else "RGBA") or len(pixels) != width * height * channels:
        raise CorruptError("image")
    if channels == 4:
        del pixels[3::4]
    return Picture(width, height, pixels)


def write(picture: Picture) -> bytes:
    """Nothing but the pixels and their colour profile: not who made the image, nor when, nor with what."""
    output = io.BytesIO()
    # Pillow copies by itself some of what it knows of an image: this one is new, and knows nothing.
    image = Image.frombytes("RGB", (picture.width, picture.height), bytes(picture.values))
    image.save(output, "PNG", **({"icc_profile": picture.profile} if picture.profile else {}))
    return output.getvalue()
