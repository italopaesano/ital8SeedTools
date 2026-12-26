"""The bytes that a key decides, in pieces (Format §7): where things are in an image, and what hides them."""

from collections.abc import Iterator

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms


def pieces(key: bytes, size: int) -> Iterator[bytes]:
    """ChaCha20 from counter 0 and a zero nonce, `size` bytes at a time: what it makes of zeros is the keystream."""
    source, many = Cipher(algorithms.ChaCha20(key, bytes(16)), mode=None).encryptor(), bytes(1024 * size)
    while True:
        chunk = source.update(many)
        for start in range(0, len(chunk), size):
            yield chunk[start : start + size]
