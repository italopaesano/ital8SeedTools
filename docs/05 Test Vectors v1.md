# ital8 seed tools — Test Vectors v1

Dec 19, 2026, revised Dec 26, 2026 · @Italo

Known inputs and expected outputs for every part of the [format specification](03%20Format%20Specification%20v1.md) and of the generator, so that any implementation can check itself.

## 1. Purpose and acceptance rule

Each vector pairs fixed inputs with expected outputs, so that any implementation, including one written by hand during manual recovery, can check itself.

**Acceptance rule.** An expected output of our own vectors is recorded only when two independent implementations produce it: implementation A, the program itself, and implementation B, written separately, for example in Node. Until then the value reads `PENDING`. All the values below, except the first four of section 5, were accepted on 2026-12-23 with both implementations at commit `de9cbcf45da7aafa67d61cd0b22a2a746cb57740`: A in `src/`, B in `crosscheck/`, written from the documents alone. The generation vectors of section 4 were replaced and accepted again on 2026-12-26, at commit `e50470331aa9942b943e0df878ff65dfba3881d7`: B was updated from the documents by the same author as A. STEGO-5 was accepted on the same day in the same way. External vectors (section 2) come from their standards and are never recomputed.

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

These exercise the gathering of the sources and the final extraction described in the [program specification](../SPEC.md), sections 6.4 and 6.5. In every vector the data of a record that is not empty, whatever its label, are the same 32 bytes `00 01 … 1f`: they exercise the sum, not the inner layout of each record. `line` is the whole gathering, record after record; `key` is what it becomes.

- **GEN-ACC-1.** Every game played by the user. Records: the seven records of the program specification, in order, each with its label; where the specification allows alternatives, the labels are `G2-hwrng` and `G3-hwrng`. Expected: `line`, `key`, then the entropy and the words, for 12 words and for 24.

  ```text
  line = 0947312d6b65726e656c0000000000000020000102030405060708090a0b0c0d0e0f10111213141
         5161718191a1b1c1d1e1f0847322d6877726e670000000000000020000102030405060708090a0b
         0c0d0e0f101112131415161718191a1b1c1d1e1f0846312d746573746f000000000000002000010
         2030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0846312d746173746900
         00000000000020000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0
         746332d646164690000000000000020000102030405060708090a0b0c0d0e0f1011121314151617
         18191a1b1c1d1e1f1046332d646164692d7669727475616c6900000000000000200001020304050
         60708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0847332d6877726e670000000000
         000020000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f
  key  = 49ad0763c63704896b0b6293d36203e9a0c664d014f8448b849175c482ae0ad1
  entropy, 12 words = 9fd2d2216b9fde511e23844753d3b225
  words = panther notable marriage strong worth chuckle joy identify elder ozone uncle
          enter
  entropy, 24 words = f266e6b88419f86a96bd1e5615f91365734c217c56f035ac3a3116182cf8e545
  words = venue damp purchase amused panel crystal foot phrase figure quit dynamic slab
          crumble awful vanish task cup gift middle club lizard ladder never peace
  ```

- **GEN-ACC-2.** Every game skipped, and no hardware generator: the four labels that begin with `F` have the suffix `-saltato` and no data (length 0); the others are `G1-kernel`, `G2-kernel` and `G3-kernel`. Expected: as for GEN-ACC-1.

  ```text
  line = 0947312d6b65726e656c0000000000000020000102030405060708090a0b0c0d0e0f10111213141
         5161718191a1b1c1d1e1f0947322d6b65726e656c0000000000000020000102030405060708090a
         0b0c0d0e0f101112131415161718191a1b1c1d1e1f1046312d746573746f2d73616c7461746f000
         00000000000001046312d74617374692d73616c7461746f00000000000000000f46332d64616469
         2d73616c7461746f00000000000000001846332d646164692d7669727475616c692d73616c74617
         46f00000000000000000947332d6b65726e656c0000000000000020000102030405060708090a0b
         0c0d0e0f101112131415161718191a1b1c1d1e1f
  key  = e58c7c316b9abccae814c3f5b7c99adf05e78811131e7d6842b70ab1e2d99e75
  entropy, 12 words = c0f886d680a022014e14ed3056c5e8b1
  words = science service remember access acquire absent debate oval core renew kick
          glimpse
  entropy, 24 words = 207b9c5fde97e28fc589dab79738ca5842b7f0f70b5af6c04d3469bb562704bb
  words = call table blood rule lawsuit elevator bike deputy resource right crater rack
          clock wear switch hero walnut act escape square rely bean base inhale
  ```

- **GEN-ACC-3.** As GEN-ACC-1, then back to the dice once: after the seven records come `F3-dadi`, `F3-dadi-virtuali` and `G3-hwrng` again. Expected: as for GEN-ACC-1, with ten records.

  ```text
  line = 0947312d6b65726e656c0000000000000020000102030405060708090a0b0c0d0e0f10111213141
         5161718191a1b1c1d1e1f0847322d6877726e670000000000000020000102030405060708090a0b
         0c0d0e0f101112131415161718191a1b1c1d1e1f0846312d746573746f000000000000002000010
         2030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0846312d746173746900
         00000000000020000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0
         746332d646164690000000000000020000102030405060708090a0b0c0d0e0f1011121314151617
         18191a1b1c1d1e1f1046332d646164692d7669727475616c6900000000000000200001020304050
         60708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0847332d6877726e670000000000
         000020000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0746332d6
         46164690000000000000020000102030405060708090a0b0c0d0e0f101112131415161718191a1b
         1c1d1e1f1046332d646164692d7669727475616c690000000000000020000102030405060708090
         a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0847332d6877726e67000000000000002000
         0102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f
  key  = c5529a6746906e694d14e82aaffac68f5fd2de4a69694aafc641a015151f18ea
  entropy, 12 words = e9a5fa4b1b88b523635df435f67a5999
  words = trust cool name damage mercy museum miracle salon curious record nose crop
  entropy, 24 words = 8498c164864337f93bc24ba56ffcf1b061441af7b2180f5a2a8dbb466f232f9b
  words = loyal ship float arrive cricket wish upper enact pistol lend detect general
          begin aspect tell drink aunt spend pet isolate group muscle salmon jaguar
  ```

- **GEN-PWD-1.** Eight words, from a generation session: the 11-byte expansion of the `key` of GEN-ACC-1 and the 8 words.

  ```text
  okm   = 5ec9fdfcefe441a3286e7d
  words = gain exit left thank dune spice payment soul
  ```

- **GEN-PWD-2.** Eight words, for existing content: the shorter gathering, with its own label and, in order, the records `G1-kernel`, `G2-hwrng` and `F3-dadi`. Expected: `line`, `key`, the 11-byte expansion and the 8 words.

  ```text
  line = 0947312d6b65726e656c0000000000000020000102030405060708090a0b0c0d0e0f10111213141
         5161718191a1b1c1d1e1f0847322d6877726e670000000000000020000102030405060708090a0b
         0c0d0e0f101112131415161718191a1b1c1d1e1f0746332d6461646900000000000000200001020
         30405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f
  key  = 0f2ddba9ee822d88caf583156eaad05fcbe0712f1259fc8325929dc4a2999781
  okm   = 06a0680944a443849d66d5
  words = allow addict across matter during seat intact survey
  ```

- **GEN-PWD-3.** Code, from a generation session: the 12-byte expansion of the `key` of GEN-ACC-1 and the 18 characters.

  ```text
  okm   = a2066aa2de13e5f278fbe3b3
  code  = m836n8py2fjz4y7vwe
  ```

- **GEN-PWD-4.** Code, for existing content: the 12-byte expansion of the `key` of GEN-PWD-2 and the 18 characters.

  ```text
  okm   = 6aec08ab21ff70aeffef7398
  code  = dbp0has1zxraxzzfee
  ```

Labels used: `ital8-seed-tools/v4/seed` for the gathering of a session and `ital8-seed-tools/v4/password` for the shorter one; `ital8-seed-tools/v4/bip39/12`, `ital8-seed-tools/v4/bip39/24`, `ital8-seed-tools/v4/password/words` and `ital8-seed-tools/v4/password/code` for the expansions. All of them were fixed on 2026-12-26.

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
- **PACK-3.** Open ZIP (format specification, section 8.1): a fixed file kept with the vectors, `open-1.zip`, without password, with the same entry and content as PACK-1. Check: both implementations recognize it as an open ZIP, and not as an outer container, and read its entry. Added on 2026-12-25.
- **RECIPE-1.** The JSON block of a recipe for the full chain: `recipe` 1, `created` `TIME_1`, `program` `PROGRAM_1` plus `flake_lock_sha256` equal to 64 zeros, no `fingerprint` and no `location`. Layers, in order: `7z-outer` with `file` `backup.7z`; `png-lsb-perm` with `file` `foto.png`, the method, in its version 1, and the KDF of section 7.2 of the format specification; `envelope` with `file` `busta.i8st` and the KDF of KDF-A-FAST; `7z-inner`; `seed-json`. Every `sha256` is the SHA-256 of the ASCII layer type, for example of `7z-outer`. Expected: SHA-256 of the canonical bytes `69cf5b7e68401f631d861d1d88b686fff5e14873c4d27bc3149473c522631da3`. Check: from a Markdown file containing the block, the parser yields the same layer types in the same order.

## 7. Steganography vectors (printable)

STEGO-5 is for version 2 of the method, the one in use; the others are for version 1 (format specification, section 7.2), that readers still support.

### 7.1 Version 2

STEGO-5 can be rebuilt from this page alone, without any file: it is the vector printed in the recovery kit for the manual procedure.

```text
image: 240 pixels wide, 200 high, RGB, 8 bits per channel
for y in 0…199, x in 0…239:
    R = (7·x + 13·y) mod 256
    G = (11·x + 3·y) mod 256
    B = (x·y) mod 256
N = 144000 values, 126000 carriers; B = 2 blocks, 128 bytes
password: photo hidden layer test     (PW_STEGO: 23 ASCII characters)
```

| Value | Expected |
| --- | --- |
| Salt, defined in section 7 of the format specification | `d6adf9c8fde749e0d96184c49418f56c8ed620a9433de22ac419b540f567406c` |
| Key K | `6ed1533a003bac52f75b367ae43b689a87ada06621f1bc92ab803a80bb9399d2` |

```text
piece 0, that block 0 starts from
4f0dda5cc8985ede66a5e14907113c3778db731ab8c4fac3b35e6f1e7ec735db
ae58790c8c4afa1fe133e85617b24ed3525b3b4a90c6c7ea73ae5c308f293d2f
piece 1, that block 1 starts from
b011815628fb3c517c1242867cb6679b14c4bf24f227dafc7e3357ccc565953a
aa5efda8286e2990f0b881dd64aa5e28e2d3ad53b8231dc674ceec9197f203eb
piece 2, of carrier 0: the value of index 3, in block 0
4181c31dcb305b269e2cf48ec1872da57186ba7f6ce551f1cf8ab8d5b8443fa7
5409733d42f2bca45f6efd2d207d2f34cc6f94484c4f9e92c7b3b97b37f7e708
the two blocks, at the end
1b18b666db11691ed2cdda76b2d1068b76abd81b5c9ca000ebdf90fa8d380b02
11fd0885238a146703c8dcad153cca653d85370e2935614c7128bef1bbc8a976
df773b35415dd97ca527d8db9f6a9991b8af296876f99fb203342cffbefda486
2512bd3675c52123da1d77369da28c3461326ea38cce4427733845f0300cb39c
```

This image hides nothing: the first four bytes are a length above 124. To hide the 8 bytes `I8STtest` in it, change the least significant bit of these 44 values, given by their index i (an even value goes up by one, an odd one goes down). None of them belongs to a reference pixel, so the salt and the key do not change.

```text
21, 23, 42, 46, 51, 53, 55, 57, 59, 61, 65, 69, 71, 80, 82, 86, 90, 103,
107, 111, 115, 130, 132, 134, 138, 140, 142, 151, 153, 155, 157, 163, 165,
167, 178, 182, 184, 186, 195, 197, 203, 205, 207, 220
```

| Value | Expected |
| --- | --- |
| SHA-256 of all the values, in order | `39df7368bab043f133e98b368b761610c6c1143e30ea88a19f16e2d9b5c90648` |
| Decoded length | 8 |
| Decoded payload | `I8STtest` |

With the password `wrong password` the decoded data MUST fail the success check. The values are changed here in the simplest way, that can be done by hand: it is good for testing a reader, not for hiding (format specification, section 7.1). Added on 2026-12-26.

### 7.2 Version 1

STEGO-1 can also be rebuilt from this page alone.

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
| Salt, defined in section 7.2 of the format specification | `f0f11236f03c540e4194ca1cf7ee70fc556110bf0ce9d959aa8be1868c5e0c4c` |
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
- **Versions:** vectors follow the format version; a new format version brings a new vector set, and earlier sets are kept. The generation vectors are the exception: no file depends on them, so they follow the program, and version 0.0.2 replaced them.
- **Fixed names:** ENV-1, SEEDJSON-1 and RECIPE-1 use the names fixed on 2026-12-19 (format specification, section 11); GEN uses the labels listed in section 4.
