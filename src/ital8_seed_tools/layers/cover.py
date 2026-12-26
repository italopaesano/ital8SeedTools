"""The image chosen as a cover: a PNG as it is, or a PNG copy of a JPEG photograph (R-STEGO-7).

A JPEG cannot carry anything itself: when it is saved again, its compression changes the bits where the data would be.
"""

import io
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from PIL import Image, ImageOps

from ..base.errors import CorruptError, UsageError
from . import png

_JPEG = b"\xff\xd8\xff"
_ORIENTATION, _LYING = 274, (5, 6, 7, 8)  # EXIF: how the camera was held


@dataclass(frozen=True)
class Look:
    """What can be said of an image without decoding it."""

    width: int
    height: int
    is_jpeg: bool


def _open(data: bytes) -> Image.Image:
    with _damaged():
        return Image.open(io.BytesIO(data), formats=["JPEG"])


@contextmanager
def _damaged() -> Iterator[None]:
    """On a damaged file Pillow raises errors of any type, even while it reads the metadata."""
    try:
        yield
    except Exception:
        raise CorruptError("image") from None


def look(data: bytes, needed: int = 0) -> Look:
    """Refuse at once what cannot be used, or is smaller than `needed` pixels."""
    if data.startswith(_JPEG):
        with _open(data) as image, _damaged():
            width, height = image.size
            if image.getexif().get(_ORIENTATION) in _LYING:
                width, height = height, width
        if not 0 < width * height <= png.MAX_PIXELS:
            raise UsageError("image-size", limit=png.MAX_PIXELS // 10**6)
        found = Look(width, height, True)
    elif data.startswith(b"\x89PNG"):
        width, height, channels = png.header(data)
        png.check_cover(data, channels)
        found = Look(width, height, False)
    else:
        raise UsageError("not-cover")
    if found.width * found.height < needed:
        raise UsageError("image-too-small", pixels=needed)
    return found


def prepare(data: bytes) -> bytes:
    """The PNG to use. Of a photograph only the picture is kept: not where and when it was taken."""
    if not data.startswith(_JPEG):
        return data
    look(data)
    output = io.BytesIO()
    with _open(data) as image:
        profile = image.info.get("icc_profile") if image.mode == "RGB" else None
        with _damaged():
            upright = ImageOps.exif_transpose(image).convert("RGB")
        # A new image, that has never known the metadata: what `save` copies by itself changes with the version of Pillow.
        clean = Image.frombytes("RGB", upright.size, upright.tobytes())
        clean.save(output, "PNG", **({"icc_profile": profile} if profile else {}))
    return output.getvalue()
