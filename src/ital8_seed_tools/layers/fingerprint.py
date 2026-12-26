"""BIP32 fingerprint of the master key, without passphrase (R-EST-5, D35)."""

import hashlib
import hmac

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from mnemonic import Mnemonic


def of_bip32_seed(seed: bytes) -> str:
    """First 4 bytes of RIPEMD-160(SHA-256(compressed master public key))."""
    private = int.from_bytes(hmac.digest(b"Bitcoin seed", seed, "sha512")[:32], "big")
    public = ec.derive_private_key(private, ec.SECP256K1()).public_key()
    point = public.public_bytes(Encoding.X962, PublicFormat.CompressedPoint)
    return hashlib.new("ripemd160", hashlib.sha256(point).digest()).hexdigest()[:8]


def of_words(words: list[str]) -> str:
    return of_bip32_seed(Mnemonic.to_seed(" ".join(words), passphrase=""))
