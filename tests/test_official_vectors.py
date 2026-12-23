"""The libraries against the values published by the standards (R-TEST-1, 2, 8)."""

import hmac
import json
import os

from argon2.low_level import Type, core, ffi
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from mnemonic import Mnemonic

h = bytes.fromhex


def test_hmac_sha256(ext):
    for v in ext["hmac_sha256"]:
        assert hmac.digest(h(v["key"]), h(v["data"]), "sha256") == h(v["mac"]), v["id"]


def test_chacha20(ext):
    for v in ext["chacha20"]:
        nonce = v["counter"].to_bytes(4, "little") + h(v["nonce"])
        stream = Cipher(algorithms.ChaCha20(h(v["key"]), nonce), mode=None).encryptor()
        expected = h(v["keystream"])
        assert stream.update(bytes(len(expected))) == expected, v["id"]


def test_scrypt(ext):
    for v in ext["scrypt"]:
        key = Scrypt(h(v["salt"]), 64, v["n"], v["r"], v["p"]).derive(h(v["password"]))
        assert key == h(v["key"]), v["id"]


def test_argon2id(ext):
    # The published vector uses a secret and associated data, reachable only from the C API.
    for v in ext["argon2id"]:
        out = ffi.new("uint8_t[32]")
        fields = {}
        for name, key in (("pwd", "password"), ("salt", "salt"), ("secret", "secret"), ("ad", "ad")):
            fields[name] = ffi.new("uint8_t[]", h(v[key]))
            fields[name + "len"] = len(h(v[key]))
        context = ffi.new("argon2_context *", {
            **fields, "out": out, "outlen": 32, "t_cost": v["passes"], "m_cost": v["memory_kib"],
            "lanes": v["lanes"], "threads": v["lanes"], "version": v["version"],
            "allocate_cbk": ffi.NULL, "free_cbk": ffi.NULL, "flags": 0,
        })
        assert core(context, Type.ID.value) == 0
        assert bytes(out) == h(v["tag"]), v["id"]


def test_bip39():
    with open(os.environ["BIP39_VECTORS"], encoding="utf-8") as file:
        vectors = json.load(file)["english"]
    assert len(vectors) == 24
    codec = Mnemonic("english")
    for entropy, words, seed, _ in vectors:
        assert codec.to_mnemonic(h(entropy)) == words
        assert codec.to_entropy(words) == bytearray(h(entropy))
        assert Mnemonic.to_seed(words, "TREZOR") == h(seed)
