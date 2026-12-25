"""Recognizes a layer from its leading bytes (Format §3)."""

SEVEN_ZIP, ZIP, OPEN_ZIP, PNG, ENVELOPE = "7z", "zip", "open-zip", "png", "envelope"

SIGNATURES = {
    b"7z\xbc\xaf\x27\x1c": SEVEN_ZIP,
    b"PK\x03\x04": ZIP,
    b"\x89PNG\r\n\x1a\n": PNG,
    b"I8ST": ENVELOPE,
}
# The comment of the archive, preceded by its length: without it, a ZIP is only a ZIP (Format §8.1).
OPEN_MARK = b"I8ST"
_OPEN_END = len(OPEN_MARK).to_bytes(2, "little") + OPEN_MARK


def layer_of(data: bytes | bytearray) -> str | None:
    for signature, layer in SIGNATURES.items():
        if data[: len(signature)] == signature:
            return OPEN_ZIP if layer == ZIP and data[-len(_OPEN_END) :] == _OPEN_END else layer
    return None
