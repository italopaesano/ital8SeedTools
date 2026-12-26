"""The picture chosen as a cover, and the copy of it that is really used: cut and reduced at random (R-STEGO-7).

The original is never touched, and never has to be shown to anyone: whoever could compare it with the copy would see which
points have been changed. The copy is made here in real numbers: `coins` rounds them.
"""

import io
import math
import secrets
from array import array
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from PIL import Image, ImageOps

from ..base.errors import CorruptError, UsageError
from .png import MAX_PIXELS

SIGNATURES = (b"\xff\xd8\xff", b"\x89PNG")
CUT = (0.94, 0.99)  # the part of each side that is kept
REDUCTION = 1.2  # at least: below, the traces of a JPEG would survive
SIDES = (1280, 1440, 1600, 1920, 2048, 2560, 3000, 3200, 3840, 4096, 5120)  # common ones, for the longer side
_ORIENTATION, _LYING = 274, (5, 6, 7, 8)  # EXIF: how the camera was held
_RANDOM = secrets.SystemRandom()


@dataclass(frozen=True)
class Reduced:
    """The copy, before its values are rounded: R, G and B of every pixel, from 0 to 255."""

    width: int
    height: int
    values: array
    profile: bytes | None


@contextmanager
def _damaged() -> Iterator[None]:
    """On a damaged file Pillow raises errors of any type, even while it reads the metadata."""
    try:
        yield
    except Exception:
        raise CorruptError("image") from None


def _open(data: bytes) -> Image.Image:
    if not data.startswith(SIGNATURES):
        raise UsageError("not-cover")
    with _damaged():
        return Image.open(io.BytesIO(data), formats=["JPEG", "PNG"])


def min_pixels(copied: int) -> int:
    """The smallest picture from which a copy of so many pixels can be made; a little more, so that the number is a round one."""
    return math.ceil(copied * (REDUCTION / CUT[0]) ** 2 * 1.01 / 10_000) * 10_000


def look(data: bytes, needed: int = 0) -> tuple[int, int]:
    """Width and height, without decoding it. Refuse at once what cannot be used, or is smaller than `needed` pixels."""
    with _open(data) as image, _damaged():
        width, height = image.size
        if image.format == "JPEG" and image.getexif().get(_ORIENTATION) in _LYING:  # to know it of a PNG, all of it is decoded
            width, height = height, width
    if not 0 < width * height <= MAX_PIXELS:
        raise UsageError("image-size", limit=MAX_PIXELS // 10**6)
    if width * height < needed:
        raise UsageError("image-too-small", pixels=needed)
    return width, height


def _size(width: int, height: int, pixels: int) -> tuple[int, int]:
    """The first common size that is large enough; otherwise the largest that can be made."""
    longer = max(width, height)
    largest = int(longer * CUT[0] / REDUCTION)
    for side in (*SIDES, largest):
        size = round(width * side / longer), round(height * side / longer)
        if side <= largest and size[0] * size[1] >= pixels:
            return size
    raise UsageError("image-too-small", pixels=min_pixels(pixels))


def _upright(image: Image.Image) -> Image.Image:
    """Turned as it is seen, on white where it is transparent: only the picture, not where and when it was taken."""
    turned = ImageOps.exif_transpose(image)
    if turned.has_transparency_data:
        white = Image.new("RGBA", turned.size, "white")
        white.alpha_composite(turned.convert("RGBA"))
        turned = white
    return turned.convert("RGB")


def reduced(data: bytes, pixels: int) -> Reduced:
    """A copy with at least so many pixels. No two are alike, not even of the same picture."""
    look(data)
    with _open(data) as image, _damaged():
        profile = image.info.get("icc_profile") if image.mode in ("RGB", "RGBA") else None
        whole = _upright(image)
    width, height = _size(*whole.size, pixels)
    kept = _RANDOM.uniform(*CUT)
    left, top = (_RANDOM.uniform(0, side * (1 - kept)) for side in whole.size)
    box = (left, top, min(left + whole.width * kept, whole.width), min(top + whole.height * kept, whole.height))
    values = array("f", bytes(12 * width * height))
    for channel, plane in enumerate(whole.split()):
        smaller = plane.convert("F").resize((width, height), Image.Resampling.BICUBIC, box)
        values[channel::3] = array("f", smaller.tobytes())
    return Reduced(width, height, values, profile)
