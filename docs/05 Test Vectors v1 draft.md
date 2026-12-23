# ital8 seed tools — Test Vectors v1 (draft)

Dec 19, 2026, revised Dec 23, 2026 · @Italo

Known inputs and expected outputs for every part of the [format specification](03%20Format%20Specification%20v1%20draft.md) and of the generator, so that any implementation can check itself.

## 1. Purpose and acceptance rule

Each vector pairs fixed inputs with expected outputs, so that any implementation, including one written by hand during manual recovery, can check itself.

**Acceptance rule.** An expected output of our own vectors is recorded only when two independent implementations produce it: implementation A, the program itself, and implementation B, written separately, for example in Node. Both commits are noted next to the value. Until then the value reads `PENDING`. External vectors (section 2) come from their standards and are never recomputed.

**Variants.** Every KDF-dependent group has a fast variant, with small parameters for quick development cycles, and a default variant, with the real parameters, for conformance.

## 2. External vectors

These check the primitives and the libraries, not our constructions. Their values are not copied here, to avoid transcription errors: implementations load them from the sources.

| ID | Covers | Source |
| --- | --- | --- |
| EXT-ARGON2 | Argon2id | RFC 9106, section 5.3 |
| EXT-SCRYPT | scrypt | RFC 7914, section 12 |
| EXT-CHACHA20 | ChaCha20 block function and keystream | RFC 8439, sections 2.3.2 and 2.4.2 |
| EXT-HKDF | HKDF-SHA-256 | RFC 5869, appendix A.1 |
| EXT-HMAC | HMAC-SHA-256 | RFC 4231 |
| EXT-BIP39 | Mnemonic encoding and checksum, English wordlist | Trezor `vectors.json` |

## 3. Common inputs

Named inputs reused by several vectors. They are test values only and MUST never protect a real backup.

| Name | Value |
| --- | --- |
| `PW_INNER` | `abandon ability able about above absent absorb abstract` |
| `PW_STEGO` | `photo hidden layer test` |
| `PW_ACCENTS` | `perché così`, typed as the UTF-8 bytes `7065726368c3a920636f73c3ac`; in NFKD form they become `706572636865cc8120636f7369cc80` |
| `SALT_1` | `000102030405060708090a0b0c0d0e0f` |
| `M24` | The 24-word mnemonic of the Trezor BIP39 vector whose entropy is `7f` repeated 32 times |
| `TIME_1` | `2026-12-19T00:00:00Z` |
| `PROGRAM_1` | `{"commit":"0000000000000000000000000000000000000000","name":"ital8-seed-tools","version":"0.0.0"}` |

## 4. Generation vectors

These exercise the accumulator and the final extraction described in the [program specification](../SPEC.md).

- **GEN-ACC-1.** Word count 24. Records: the nine records of the program specification, in order, each with its label; where the specification allows alternatives, the labels are `G2-hwrng`, `F3-dadi-completi` and `G3-hwrng`. The data of every record, whatever its label, are the same 32 bytes `00 01 … 1f`: this vector exercises the chain, not the inner layout of each record. Expected: `acc₀` … `acc₉` (32 bytes each), the 32-byte HKDF-Expand output and the 24 words, all `PENDING`.
- **GEN-ACC-2.** As GEN-ACC-1 with word count 12. Expected: its own `acc₀` … `acc₉`, all different from those of GEN-ACC-1 because the word count enters `acc₀`, the first 16 bytes of the output and the 12 words, all `PENDING`.
- **GEN-PWD-1.** Inner password of a generation session: the 11-byte expansion of `acc₉` of GEN-ACC-1 and the 8 words, all `PENDING`.
- **GEN-PWD-2.** Inner password for existing content: reduced accumulator with initial message `08` and, in order, the records `G1-kernel`, `G2-hwrng` and `F3-dadi-completi`, each with data `00 01 … 1f`. Expected: `acc₀` … `acc₃`, the 11-byte expansion and the 8 words, all `PENDING`.

Labels used: `ital8-seed-tools/v1/init` for acc₀ and `ital8-seed-tools/v1/bip39` for the expansion, `ital8-seed-tools/v1/password-init` and `ital8-seed-tools/v1/password` for the inner password, fixed on 2026-12-19.

## 5. KDF vectors

Password `PW_INNER` and salt `SALT_1` in every case, except KDF-A-NFKD, whose password is `PW_ACCENTS`. Each expected key, as 64 lowercase hex characters, is also the 7z password of section 5 of the format specification; the `openssl kdf` commands of the manual procedure are checked against these values.

| ID | kdf | params | Expected key |
| --- | --- | --- | --- |
| KDF-A-FAST | `argon2id` | `memory_kib` 8192, `passes` 1, `lanes` 1, `version` 19 | `81e41a3ee5a3dfd954cd94b2ca4f0b718fb54f3a4e4b00e075371493c3d8e161` |
| KDF-A-DEF | `argon2id` | `memory_kib` 2097152, `passes` 1, `lanes` 4, `version` 19 | `2b0e6c9b77d5e6a991c2a24eae85e7291535b108d91f0d7485b6e469023cb350` |
| KDF-S-FAST | `scrypt` | `log2_n` 10, `r` 8, `p` 1 | `3a5c0e6dffabe4a4655ff1625a262d90a8c1f11b83453671259208d750cefe83` |
| KDF-S-DEF | `scrypt` | `log2_n` 21, `r` 8, `p` 1 | `149085c5e7b2cc640d00afc6d147b9af59afb8d02d748403ddc1e3f48939bf81` |
| KDF-A-NFKD | `argon2id` | as KDF-A-FAST | `PENDING` |

The first four were accepted on 2026-12-19: each value was produced identically by two independent implementations. Argon2id: OpenSSL 3.5.4 (`openssl kdf`) and the reference libargon2 through argon2-cffi 25.1.0. scrypt: OpenSSL 3.0.13 (`openssl kdf`) and Tarsnap’s scrypt through the `scrypt` Python package. They exercise libraries, not our constructions; the program must reproduce them. KDF-A-NFKD checks the normalization of section 2 of the format specification, and follows the acceptance rule of section 1.

## 6. File vectors

Envelope, `seed.json` and recipe are deterministic and get byte-exact vectors; the inner 7z archive is not, because 7z adds random values, so it gets a decrypt-only vector.

- **ENV-1.** Header: `format` 1, `type` `wrap-c`, `created` `TIME_1`, `program` `PROGRAM_1`, `kdf` `argon2id` with the params of KDF-A-FAST, `salt` `SALT_1`, `key_encoding` `hex-lower`, `payload_length` 16. Payload: the 16 bytes `00 01 … 0f`. Expected: header length L, full envelope as hex and its SHA-256, all `PENDING`.
- **SEEDJSON-1.** `format` 1, `wordlist` `bip39-english`, `word_count` 24, `words` `M24`, `created` `TIME_1`, `program` `PROGRAM_1`, `fingerprint` of `M24` without passphrase. Expected: SHA-256 of the canonical bytes and the fingerprint, both `PENDING`; the fingerprint can also be checked with any BIP32 wallet.
- **WRAP-1.** A fixed file `wrap-1.7z` kept with the vectors: written by implementation A with the KDF-A-FAST key as password, containing SEEDJSON-1. Check: implementation B derives the key on its own and passes it to `7zz`, which extracts the entry; the result equals SEEDJSON-1 byte for byte. Implementation B does not reimplement the 7z format, exactly like the manual procedure.
- **PACK-1, PACK-2.** Two fixed files kept with the vectors, `pack-1.7z` and `pack-2.zip` (AES-256), whose password is `PW_ACCENTS` exactly as typed, without normalization. Each contains the entry `prova.txt` with the 16 ASCII bytes `ital8-seed-tools`. Check: both implementations open them with the password as typed, and neither file opens with the NFKD form.
- **RECIPE-1.** The JSON block of a recipe for the full chain: `recipe` 1, `created` `TIME_1`, `program` `PROGRAM_1` plus `flake_lock_sha256` equal to 64 zeros, no `fingerprint` and no `location`. Layers, in order: `7z-outer` with `file` `backup.7z`; `png-lsb-perm` with `file` `foto.png`, the method and the KDF of section 7 of the format specification; `envelope` with `file` `busta.i8st` and the KDF of KDF-A-FAST; `7z-inner`; `seed-json`. Every `sha256` is the SHA-256 of the ASCII layer type, for example of `7z-outer`. Expected: SHA-256 of the canonical bytes, `PENDING`. Check: from a Markdown file containing the block, the parser yields the same layer types in the same order.

## 7. Steganography vectors (printable)

STEGO-1 can be rebuilt from this page alone, without any file: it is the vector printed in the recovery kit for the manual procedure.

```text
cover: 80 pixels wide, 50 high, RGB, 8 bits per channel
for y in 0…49, x in 0…79:
    R = (7·x + 13·y) mod 256
    G = (11·x + 3·y) mod 256
    B = (x·y) mod 256
N = 12000 carriers; capacity 1 % → at most 120 bits
password: photo hidden layer test     (PW_STEGO: 23 ASCII characters)
payload:  ASCII "I8STtest" (8 bytes) → M = 32 + 64 = 96 bits
```

| Value | Expected |
| --- | --- |
| Salt, defined in section 7 of the format specification | `PENDING` |
| Key K | `PENDING` |
| First 4 keystream bytes, and the big-endian uint32 they form | `PENDING` |
| `order[0]` … `order[15]` | `PENDING` |
| SHA-256 of the stego carrier values, in carrier order | `PENDING` |
| Decoded length | 8 |
| Decoded payload | `I8STtest` |

Two more vectors check the shuffle alone: STEGO-1 is too small to notice a decoder that skips the rejection of unfair words or the swap. Both use the key K = `00 01 … 1f` (32 bytes) directly, without password or salt.

| ID | N | Expected |
| --- | --- | --- |
| ORDER-1 | 40 | all of `order`, 40 entries: `PENDING` |
| ORDER-2 | 3000000000 | `order[0]` … `order[7]`: `PENDING` |

**STEGO-2.** The same stego image read with the password `wrong password`: the decoded data MUST fail the success check, either through a length above the capacity or through unknown leading bytes.

**STEGO-3.** The cover of STEGO-1 with an alpha channel, A = (5·x + 9·y) mod 256, colour type RGBA. Alpha is not a carrier: every value in the table above MUST be the same, and the alpha values MUST be unchanged after embedding.

**STEGO-4.** The key K for the cover of STEGO-1 with the password `perché così` (`PW_ACCENTS`: é and ì typed as single characters, normalized to NFKD before the KDF): `PENDING`. The steganography password is chosen by the user, so it can contain accents.

## 8. Storage and versioning

The vectors live in two forms that must stay aligned: files for programs, this document for people.

- **Machine-readable:** one JSON file per group in the repository (`vectors/ext.json`, `gen.json`, `kdf.json`, `files.json`, `stego.json`), plus the binary files `wrap-1.7z`, `pack-1.7z` and `pack-2.zip`.
- **Human-readable:** this document. Section 7 is printed and kept in the recovery kit with the manual procedure.
- **Versions:** vectors follow the format version; a new format version brings a new vector set, and earlier sets are kept.
- **Fixed names:** GEN, ENV-1, SEEDJSON-1 and RECIPE-1 use the names fixed on 2026-12-19 (format specification, section 11).
