# ital8 seed tools — Test Vectors v1

Dec 19, 2026, revised Dec 23, 2026 · @Italo

Known inputs and expected outputs for every part of the [format specification](03%20Format%20Specification%20v1%20draft.md) and of the generator, so that any implementation can check itself.

## 1. Purpose and acceptance rule

Each vector pairs fixed inputs with expected outputs, so that any implementation, including one written by hand during manual recovery, can check itself.

**Acceptance rule.** An expected output of our own vectors is recorded only when two independent implementations produce it: implementation A, the program itself, and implementation B, written separately, for example in Node. Until then the value reads `PENDING`. All the values below, except the first four of section 5, were accepted on 2026-12-23 with both implementations at commit `de9cbcf45da7aafa67d61cd0b22a2a746cb57740`: A in `src/`, B in `crosscheck/`, written from the documents alone. External vectors (section 2) come from their standards and are never recomputed.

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

- **GEN-ACC-1.** Word count 24. Records: the nine records of the program specification, in order, each with its label; where the specification allows alternatives, the labels are `G2-hwrng`, `F3-dadi-completi` and `G3-hwrng`. The data of every record, whatever its label, are the same 32 bytes `00 01 … 1f`: this vector exercises the chain, not the inner layout of each record. Expected: `acc₀` … `acc₉` (32 bytes each), the 32-byte HKDF-Expand output and the 24 words.

  ```text
  acc₀ = 35cc01e5e1e362f5b90912a4efbf3fe916f12b2f3942ee95fa19a5b6874ad458
  acc₁ = 92502abd9b0545a1f35f474f5ca1f76d012b68420cb17758218205d869c4ddcd
  acc₂ = 7c2b23c8f983a3a1856140b494cdcda5fbf2bfddca734fe77c9421bb7870cebd
  acc₃ = 5eb0658201c91893f3b28303a7080d182ec617cfb5206adddbaa5524375431cc
  acc₄ = b3253f242b5a44c1e6e395b0105b661e8ceb5e8bd61b0139d9de160041b9db2a
  acc₅ = 9b6c2769fe2943c7c487ec4cd52fe6d7aa99d001aef36ab84cbf9fa073fd57df
  acc₆ = e55d477a6d1b933b5a8bfbb4bdcadbd7e41a18d358140db4d5f0e9d208895426
  acc₇ = 63105beb7d9fda0bbae0767d5b0f3b768458a8cdc1fc578ca69d78803b052102
  acc₈ = 334aa6da1d1c1fffbf21882f52093f6d4b34c304fe8e45b2dca3e4093dddecec
  acc₉ = 09135b639bab7a2a894569f0abc1c5ca0f447333a4961c29f663fe5fa6dba5c1
  okm  = ca69d01c8ed99589f1b2f8da1e0ec487eab8475a29b4b6c4b1d27e4e482d5997
  words = skill excess already buffalo off shaft short gallery sure vacant raise average
          process casual hamster custom replace cereal innocent wish tonight birth green
          unit
  ```

- **GEN-ACC-2.** As GEN-ACC-1 with word count 12. Expected: its own `acc₀` … `acc₉`, all different from those of GEN-ACC-1 because the word count enters `acc₀`, the first 16 bytes of the output and the 12 words.

  ```text
  acc₀ = a2f3c6e16273e35404d786e0e85b7a8e34a4e3d07d86463cff12d04a03d3a575
  acc₁ = f492eebbcfbec2055a0cc29959055d5963c3583b9e16aef954b5955cb55f1050
  acc₂ = c716d7e3589f5c5d27a959e184d1e563c5c582db51a38b379c9659cb163db21a
  acc₃ = 4d5d947405eeca10cb1f0dfd54f66f879c9f55836861a959eb28ff2df8dfb3cc
  acc₄ = aaab741f195ad420b8fb9b64560bfed018c2535b595d37ea584a9be74f7c17c2
  acc₅ = da6b3d3dcd6ad6388b82d80a78473c1d4c75b52a0259a10e9b5e28bd6f85dfe3
  acc₆ = aad9d53cabf6443f2aa9ccb5645008b2607a2ede0733770eadda5f2871d7ec20
  acc₇ = 5ceca99a23f781a86b5c94de6de50b2983b70cc9fb0cef9690c9bb47456619c4
  acc₈ = b9fa313261fb1d12731db34108ac7b5ca924a9f876342211b3b0eab4db77b8c2
  acc₉ = b1216799ca9470a81358d15e63a1ea7e8d8963d6a09cbdb42383829f646ac5b1
  okm₁₆ = 4f430f22cf96fe79bdb57d9eceed87b4
  words = exercise blur silly palace husband devote walnut quick paddle jazz giggle
          hazard
  ```

- **GEN-PWD-1.** Inner password of a generation session: the 11-byte expansion of `acc₉` of GEN-ACC-1 and the 8 words.

  ```text
  okm  = 6fbe30ff7462324520027f
  words = hurry various divert trip case card length exit
  ```

- **GEN-PWD-2.** Inner password for existing content: reduced accumulator with initial message `08` and, in order, the records `G1-kernel`, `G2-hwrng` and `F3-dadi-completi`, each with data `00 01 … 1f`. Expected: `acc₀` … `acc₃`, the 11-byte expansion and the 8 words.

  ```text
  acc₀ = a46adb294a517509b124bfb8b6b24fa172c6b5d2db4bdcd8ee79b491f7227f51
  acc₁ = 0134c606484e19a8e675a1b5d999f84c6a8e98780e01b23abc75dae8f7fa1756
  acc₂ = 7b6cdc9a072af970935ba3ab32812543e61a35eb57f7934dcc36335086466bda
  acc₃ = a81057c6a9eb40ac6ca17c756b32424cd5775553cad4680a4aea2fba86f4492d
  okm  = 9cc4b346c1c24332ece3da
  words = orphan cereal spider logic category offer receive kitten
  ```


Labels used: `ital8-seed-tools/v1/init` for acc₀ and `ital8-seed-tools/v1/bip39` for the expansion, `ital8-seed-tools/v1/password-init` and `ital8-seed-tools/v1/password` for the inner password, fixed on 2026-12-19.

## 5. KDF vectors

Password `PW_INNER` and salt `SALT_1` in every case, except KDF-A-NFKD, whose password is `PW_ACCENTS`. Each expected key, as 64 lowercase hex characters, is also the 7z password of section 5 of the format specification; the `openssl kdf` commands of the manual procedure are checked against these values.

| ID | kdf | params | Expected key |
| --- | --- | --- | --- |
| KDF-A-FAST | `argon2id` | `memory_kib` 8192, `passes` 1, `lanes` 1, `version` 19 | `81e41a3ee5a3dfd954cd94b2ca4f0b718fb54f3a4e4b00e075371493c3d8e161` |
| KDF-A-DEF | `argon2id` | `memory_kib` 2097152, `passes` 1, `lanes` 4, `version` 19 | `2b0e6c9b77d5e6a991c2a24eae85e7291535b108d91f0d7485b6e469023cb350` |
| KDF-S-FAST | `scrypt` | `log2_n` 10, `r` 8, `p` 1 | `3a5c0e6dffabe4a4655ff1625a262d90a8c1f11b83453671259208d750cefe83` |
| KDF-S-DEF | `scrypt` | `log2_n` 21, `r` 8, `p` 1 | `149085c5e7b2cc640d00afc6d147b9af59afb8d02d748403ddc1e3f48939bf81` |
| KDF-A-NFKD | `argon2id` | as KDF-A-FAST | `1ed9669c16bd5a99e9c57818bc75b185765b06765b23c57147b0b3dc36bab552` |

The first four were accepted on 2026-12-19: each value was produced identically by two independent implementations. Argon2id: OpenSSL 3.5.4 (`openssl kdf`) and the reference libargon2 through argon2-cffi 25.1.0. scrypt: OpenSSL 3.0.13 (`openssl kdf`) and Tarsnap’s scrypt through the `scrypt` Python package. They exercise libraries, not our constructions; the program must reproduce them. KDF-A-NFKD checks the normalization of section 2 of the format specification, and follows the acceptance rule of section 1.

## 6. File vectors

Envelope, `seed.json` and recipe are deterministic and get byte-exact vectors; the inner 7z archive is not, because 7z adds random values, so it gets a decrypt-only vector.

- **ENV-1.** Header: `format` 1, `type` `wrap-c`, `created` `TIME_1`, `program` `PROGRAM_1`, `kdf` `argon2id` with the params of KDF-A-FAST, `salt` `SALT_1`, `key_encoding` `hex-lower`, `payload_length` 16. Payload: the 16 bytes `00 01 … 0f`. Expected: header length L, full envelope as hex and its SHA-256.

  ```text
  L       = 338
  SHA-256 = 78c340e9dadc047a63a79a7d01059e40b26268e9b95c9fb7dd0c2d5c3400c15b
  envelope, 80 digits per line:
  49385354000001527b2263726561746564223a22323032362d31322d31395430303a30303a30305a
  222c22666f726d6174223a312c226b6466223a226172676f6e326964222c226b65795f656e636f64
  696e67223a226865782d6c6f776572222c22706172616d73223a7b226c616e6573223a312c226d65
  6d6f72795f6b6962223a383139322c22706173736573223a312c2276657273696f6e223a31397d2c
  227061796c6f61645f6c656e677468223a31362c2270726f6772616d223a7b22636f6d6d6974223a
  22303030303030303030303030303030303030303030303030303030303030303030303030303030
  30222c226e616d65223a226974616c382d736565642d746f6f6c73222c2276657273696f6e223a22
  302e302e30227d2c2273616c74223a22303030313032303330343035303630373038303930613062
  3063306430653066222c2274797065223a22777261702d63227d000102030405060708090a0b0c0d
  0e0f
  ```

- **SEEDJSON-1.** `format` 1, `wordlist` `bip39-english`, `word_count` 24, `words` `M24`, `created` `TIME_1`, `program` `PROGRAM_1`, `fingerprint` of `M24` without passphrase. Expected: SHA-256 of the canonical bytes `28e868f9af01136a7a9a148e85b0b124d4ef6ba9a225941cf3e5e9d82da00eb4` and fingerprint `0d9250da`, which can also be checked with any BIP32 wallet.
- **WRAP-1.** A fixed file `wrap-1.7z` kept with the vectors: written by implementation A with the KDF-A-FAST key as password, containing SEEDJSON-1. Check: implementation B derives the key on its own and passes it to `7zz`, which extracts the entry; the result equals SEEDJSON-1 byte for byte. Implementation B does not reimplement the 7z format, exactly like the manual procedure.
- **PACK-1, PACK-2.** Two fixed files kept with the vectors, `pack-1.7z` and `pack-2.zip` (AES-256), whose password is `PW_ACCENTS` exactly as typed, without normalization. Each contains the entry `prova.txt` with the 16 ASCII bytes `ital8-seed-tools`. Check: both implementations open them with the password as typed, and neither file opens with the NFKD form.
- **RECIPE-1.** The JSON block of a recipe for the full chain: `recipe` 1, `created` `TIME_1`, `program` `PROGRAM_1` plus `flake_lock_sha256` equal to 64 zeros, no `fingerprint` and no `location`. Layers, in order: `7z-outer` with `file` `backup.7z`; `png-lsb-perm` with `file` `foto.png`, the method and the KDF of section 7 of the format specification; `envelope` with `file` `busta.i8st` and the KDF of KDF-A-FAST; `7z-inner`; `seed-json`. Every `sha256` is the SHA-256 of the ASCII layer type, for example of `7z-outer`. Expected: SHA-256 of the canonical bytes `69cf5b7e68401f631d861d1d88b686fff5e14873c4d27bc3149473c522631da3`. Check: from a Markdown file containing the block, the parser yields the same layer types in the same order.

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
| Salt, defined in section 7 of the format specification | `f0f11236f03c540e4194ca1cf7ee70fc556110bf0ce9d959aa8be1868c5e0c4c` |
| Key K | `cbc51f646734894db4e9ed9dd9523fcbd30e197f25c25575657e03072b473ebb` |
| First 4 keystream bytes, and the big-endian uint32 they form | `959e8b6c`, 2510195564 |
| `order[0]` … `order[15]` | 11564, 4293, 11618, 7806, 3774, 3318, 3476, 8725, 1946, 8213, 7602, 8529, 9779, 7183, 10609, 9134 |
| SHA-256 of the stego carrier values, in carrier order | `e1efab948f5dfa4748b05050d25c3bfe6ca92d8f7eb2d229de14773e452c94ca` |
| Decoded length | 8 |
| Decoded payload | `I8STtest` |

Two more vectors check the shuffle alone: STEGO-1 is too small to notice a decoder that skips the rejection of unfair words or the swap. Both use the key K = `00 01 … 1f` (32 bytes) directly, without password or salt.

| ID | N | Expected |
| --- | --- | --- |
| ORDER-1 | 40 | all of `order`, 40 entries: 13, 9, 1, 11, 39, 5, 28, 15, 7, 20, 3, 4, 34, 33, 6, 2, 0, 36, 10, 21, 16, 14, 32, 38, 37, 25, 23, 12, 26, 29, 31, 22, 17, 18, 35, 30, 19, 24, 27, 8 |
| ORDER-2 | 3000000000 | `order[0]` … `order[7]`: 972893053, 2377974648, 2318784625, 2999745871, 723766507, 2724209584, 1057943407, 986218347 |

**STEGO-2.** The same stego image read with the password `wrong password`: the decoded data MUST fail the success check, either through a length above the capacity or through unknown leading bytes.

**STEGO-3.** The cover of STEGO-1 with an alpha channel, A = (5·x + 9·y) mod 256, colour type RGBA. Alpha is not a carrier: every value in the table above MUST be the same, and the alpha values MUST be unchanged after embedding.

**STEGO-4.** The key K for the cover of STEGO-1 with the password `perché così` (`PW_ACCENTS`: é and ì typed as single characters, normalized to NFKD before the KDF): `fafca0424fae02a8b9d3d8ecc3d9c6ff4bba3896e5fd6e3c37fcfbd9d1fc3c95`. The steganography password is chosen by the user, so it can contain accents.

## 8. Storage and versioning

The vectors live in two forms that must stay aligned: files for programs, this document for people.

- **Machine-readable:** one JSON file per group in the repository (`vectors/ext.json`, `gen.json`, `kdf.json`, `files.json`, `stego.json`), plus the binary files `wrap-1.7z`, `pack-1.7z` and `pack-2.zip`.
- **Human-readable:** this document. Section 7 is printed and kept in the recovery kit with the manual procedure.
- **Versions:** vectors follow the format version; a new format version brings a new vector set, and earlier sets are kept.
- **Fixed names:** GEN, ENV-1, SEEDJSON-1 and RECIPE-1 use the names fixed on 2026-12-19 (format specification, section 11).
