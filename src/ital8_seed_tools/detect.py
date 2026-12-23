"""Recognizes a layer from its leading bytes (Format §3)."""

SEVEN_ZIP, ZIP, PNG, ENVELOPE = "7z", "zip", "png", "envelope"

SIGNATURES = {
    b"7z\xbc\xaf\x27\x1c": SEVEN_ZIP,
    b"PK\x03\x04": ZIP,
    b"\x89PNG\r\n\x1a\n": PNG,
    b"I8ST": ENVELOPE,
}


def layer_of(data: bytes | bytearray) -> str | None:
    for signature, layer in SIGNATURES.items():
        if data[: len(signature)] == signature:
            return layer
    return None
