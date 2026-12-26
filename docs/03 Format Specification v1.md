# ital8 seed tools — Format Specification v1

Dec 19, 2026, revised Dec 26, 2026 · @Italo

This document specifies, byte by byte, the files produced by the ital8 seed tools, so that anyone can read them without the tools’ code.

## 1. Scope and status

This specification is the contract for recovery without the program (manifesto corollary C11): code may change or disappear, the format must remain readable. It is versioned independently of the program.

Status: format version 1, frozen on 2026-12-23 after two independent implementations agreed on every test vector; section 7 has a second version since 2026-12-26, with the same check. From now on a change of the bytes requires a new version (section 10). The project is named Ital8SeedTools; its technical name is `ital8-seed-tools`, and the names derived from it are fixed (section 11).

The key words MUST, MUST NOT, SHOULD and MAY are to be interpreted as described in RFC 2119. Related documents: [Manifesto Part I](01%20Manifesto%20Parte%20I%20-%20Le%20Basi.md), [Manifesto Part II](02%20Manifesto%20Parte%20II%20-%20Cifratura%20occultamento%20e%20recupero.md), [Program specification](../SPEC.md).

## 2. Conventions

These rules apply to every section unless a section says otherwise.

- Integers are unsigned and big-endian.
- Text is UTF-8. Passwords that go through a KDF of this specification (sections 5 and 7) are normalized to Unicode NFKD before use, as BIP39 does for passphrases. The password of the outer container is not (section 8).
- Passwords produced by the tools are pure ASCII, in one of two forms: lowercase BIP39 English words separated by a single space, or a code of 18 characters among `0123456789abcdefghjkmnpqrstvwxyz`, without separators. A password chosen by the user is used as typed, except when all its words belong to the BIP39 English list: then it takes the form of the words.
- Binary values inside JSON are lowercase hexadecimal strings.
- Timestamps are ISO 8601 in UTC, for example `2026-12-19T10:05:00Z`.
- JSON written by the tools is canonical: keys sorted by Unicode code point, no insignificant whitespace, UTF-8 without escaping of non-ASCII characters. Strings escape only `"`, `\` and the control characters below U+0020: `\b`, `\t`, `\n`, `\f` and `\r` in short form, the others as `\u00xx` with lowercase digits. Readers MUST accept any valid JSON.
- `‖` denotes concatenation of byte strings.

## 3. Layers and detection

A backup is a chain of optional layers. The full chain, from outside to inside, is:

1. outer container: 7z or ZIP, weak password (section 8);
2. cover image: PNG with hidden data (section 7);
3. envelope: cleartext header and inner archive (section 4);
4. inner archive: 7z, strong password (section 5);
5. `seed.json` (section 6).

Any sub-chain is valid; the recipe file (section 9) records which layers a given backup uses. When the user chooses no encryption, an open ZIP (section 8.1) takes the place of layers 3 and 4: the content is then only hidden, not protected. Standard formats and the envelope are recognized by their leading bytes:

| Layer | Leading bytes (hex) |
| --- | --- |
| 7z archive | `37 7A BC AF 27 1C` |
| ZIP archive | `50 4B 03 04` |
| Open ZIP (section 8.1) | those of a ZIP archive; besides, the file ends with `04 00 49 38 53 54` |
| PNG image | `89 50 4E 47 0D 0A 1A 0A` |
| Envelope | `49 38 53 54`, ASCII `I8ST` |

Hidden data inside an image cannot be detected from the file by design: the recipe, or the user, states that an image carries a payload.

## 4. Envelope

The envelope carries the project’s own data: a cleartext header describing how to open the inner archive, followed by the archive itself.

| Offset | Size (bytes) | Field |
| --- | --- | --- |
| 0 | 4 | Magic `I8ST` |
| 4 | 4 | Header length L, uint32 |
| 8 | L | Header: canonical JSON, UTF-8 |
| 8 + L | rest | Inner archive (section 5) |

| Key | Type | Required | Meaning |
| --- | --- | --- | --- |
| `format` | integer | yes | Envelope format version, currently 1 |
| `type` | string | yes | Envelope type; currently only `wrap-c` |
| `created` | string | yes | Creation time of this layer |
| `program` | object | yes | `name`, `version` (semantic version) and `commit` of the writer. `commit` is the source commit, 40 hex characters, followed by `-dirty` when the sources had uncommitted changes, or `unknown`; readers use it for information only |
| `kdf` | string | yes | `argon2id` or `scrypt` |
| `params` | object | yes | KDF parameters (section 5) |
| `salt` | string | yes | 16 random bytes |
| `key_encoding` | string | yes | How the derived key becomes the 7z password; currently only `hex-lower` |
| `payload_length` | integer | yes | Length in bytes of the inner archive |

Readers MUST reject a `format` higher than the highest they implement, MUST ignore unknown keys, and MUST check that the bytes after the header number exactly `payload_length`.

KDF parameters are bounded: at most 4 GiB of memory (`memory_kib` × 1024 bytes for Argon2id, 128 × `r` × 2^`log2_n` bytes for scrypt), 64 passes, 64 lanes, and `p` at most 64. Writers MUST NOT exceed these bounds and readers MUST reject larger values, so that an altered header cannot exhaust the machine.

The header is not authenticated. Altering it only makes recovery fail; it cannot weaken the inner layer, because the inner archive cannot be opened without the password. Keeping more than one copy covers this availability risk.

## 5. Inner layer: wrap-c

The password is stretched by a memory-hard KDF, and the result becomes the password of a standard 7z archive.

```text
password  = UTF-8(NFKD(passphrase))
key       = KDF(password, salt, params)      32 bytes
password7 = lowercase hex of key             64 ASCII characters
archive   = 7z, AES-256, encrypted header, password password7
```

| `kdf` | `params` keys | Defaults | Reference |
| --- | --- | --- | --- |
| `argon2id` | `memory_kib`, `passes`, `lanes`, `version` | 2097152 (2 GiB), 1, 4, 19 (0x13) | RFC 9106 |
| `scrypt` | `log2_n`, `r`, `p` | 21, 8, 1 (2 GiB) | RFC 7914 |

All the keys of `params` MUST be present: the defaults are values for writers, and readers MUST NOT assume them. `version` MUST be 19.

The output length is always 32 bytes; Argon2id uses no secret value and no associated data. Implementation note: the default scrypt parameters need 2 GiB, and some APIs cap memory lower (Python’s hashlib.scrypt refuses 2^31 bytes or more; the OpenSSL command line needs maxmem\_bytes raised). The OpenSSL command line computes Argon2id only from version 3.2, when built with Argon2.

The archive uses the standard 7-Zip AES-256 method, whose own SHA-256 key derivation is applied to `password7`. Header encryption MUST be enabled, so entry names and sizes stay hidden. The compression method is free; LZMA2 is recommended.

The archive contains exactly one entry: `seed.json` for a seed backup, or the original file name for any other file. The name `seed.json` is reserved: writers MUST NOT store under it a file that is not a valid `seed.json` (section 6). An entry name is a plain file name, without path separators, and readers MUST NOT use it as a path.

Recovery ends here. The entry is the content being protected, never another layer, whatever its leading bytes: a ZIP or PNG file protected by the user is delivered as it is.

## 6. seed.json

The innermost file: canonical JSON with the following keys.

| Key | Type | Required | Meaning |
| --- | --- | --- | --- |
| `format` | integer | yes | Version of this file, currently 1 |
| `wordlist` | string | yes | `bip39-english` |
| `word_count` | integer | yes | 12 or 24 |
| `words` | array of strings | yes | The mnemonic, in order |
| `created` | string | yes | Generation time |
| `program` | object | yes | As in the envelope header |
| `fingerprint` | string | no | BIP32 master key fingerprint, 8 hex characters, computed without passphrase |

Readers MUST verify the BIP39 checksum of `words` and, when present, that `fingerprint` matches. When a check fails the reader MUST say so, and SHOULD still let the user see the words: they may be the only copy left.

## 7. Steganography: lsb-perm, version 2

The method hides a payload, normally a whole envelope, in a PNG image. What is hidden is not in single points: the password gives a piece of 64 bytes to every value of the image, and the hidden bytes are the sum, without carry, of the pieces of the odd values. Each hidden bit depends on about half of the values of its block, all over the image. Section 7.1 says how a writer chooses which values to make odd, so that nobody can tell.

The image does not say which version it uses. The recipe does (`method_version`); without a recipe, readers try version 2, then version 1.

- **Image.** PNG with 8 bits per channel, colour type RGB or RGBA; other types MUST be rejected. Interlaced images MAY be read. Alpha, if there is one, is ignored.
- **Values.** The R, G and B of every pixel, in raster order: N = width × height × 3 of them, which MUST be fewer than 2^32.
- **Reference pixels.** The pixels whose number `y × width + x` is a multiple of 8. They carry nothing: they give the salt.
- **Carriers.** All the other values, in raster order, numbered 0, 1, 2 … without gaps. In terms of the index `i = (y × width + x) × 3 + c` of a value, with c = 0, 1, 2 for R, G, B: reference pixels are those with `i mod 24 < 3`, and carrier number n has `i = ⌊n / 21⌋ × 24 + n mod 21 + 3`.
- **Salt.** SHA-256 of width (uint32) ‖ height (uint32) ‖ R, G and B of every reference pixel, in raster order.
- **Key.** K = Argon2id(UTF-8(NFKD(password)), salt, 1048576 KiB, 1 pass, 4 lanes, version 0x13), 32 bytes, with no secret value and no associated data.
- **Blocks.** The image always holds B = ⌊width × height / 24000⌋ blocks of 64 bytes, whatever the payload. With B = 0 it carries nothing.
- **Pieces.** The ChaCha20 keystream (RFC 8439) with key K, an all-zero 12-byte nonce and initial block counter 0, cut into pieces of 64 bytes: piece number p is the ChaCha20 block with counter p. The first B pieces belong to the blocks, and piece B + n belongs to carrier n.

```text
block[b] = piece[b]                     for b in 0 … B−1
for n in 0, 1, 2 …, for every carrier:
    if carrier n is odd:
        block[n mod B] = block[n mod B] XOR piece[B + n]
```

- **Content.** block[0] ‖ block[1] ‖ … = payload length (uint32) ‖ payload ‖ anything. Readers MUST ignore what follows the payload: it is noise.
- **Success check.** The length MUST fit in the blocks, and the payload MUST start with one of the leading bytes of section 3, normally those of an envelope; otherwise the password is wrong or the image carries nothing.

Reading, in this section and in section 7.2, MUST be implementable from the text alone: manual recovery relies on it, and no reference decoder is distributed. Any implementation MUST pass the test vectors before it is used on a real backup.

### 7.1 Writing

A reader does not need this section. Any way of making the right values odd gives an image that can be read; this one gives an image that does not look changed.

- **Always a copy.** The writer never changes the user’s image: it makes a copy, cut at random by 1 to 6 % on each side and reduced by a factor of at least 1.2, in real numbers. The traces of a JPEG disappear. The copy has a common size (1280, 1440, 1600 … on the longer side) and no metadata, except the colour profile. Transparent areas become white. The output is a PNG with colour type RGB, not interlaced; writers SHOULD NOT add metadata naming the tool.
- **Rounding.** Every value of the copy, between 0 and 255, becomes a whole number: the nearest one. Except for the coins.
- **Coins.** In each block, the 640 carriers whose value is nearest to halfway between two whole numbers: a fair coin decides whether they go up or down. This is done always, whether something is hidden or not. A grey pixel (R = G = B before rounding) has no coins: it would get a tint. In a photograph the coins are within about 0.005 of halfway, less than the difference between one image program and another. Writers MUST refuse an image where a block does not find 640 within 0.05: too many flat areas, or no colours.
- **Hiding.** For each block that is needed, writers look for the ways of laying its coins that give the wanted bytes. They are the solutions of a system of 512 equations, one for each bit, in 640 unknowns: there are about 2^128. Writers MUST choose one at random, each as likely as the others: for example any way at random, plus the solution of what is missing. Of the last block only the bits that are needed are imposed; the other blocks are left as they are.
- **How well it hides.** Exactly: an image that hides something and one that hides nothing come out with the same probability. To whoever does not know the password the pieces of the blocks look random, so the wanted sums are random too; every sum is given by the same number of ways, so choosing first a random sum, and then a random way of getting it, is the same as tossing every coin. This holds even for whoever has the original, the exact cut, and everything else but the password. It relies only on ChaCha20 and Argon2id, like the rest of this format.
- **Limits.** Writers MUST NOT hide more than 18,000 bytes.
- **What it does not hide.** That the image is a copy made by these tools: whoever has the original, and finds the exact cut, can see the coins. It does not prove that something is hidden, because a copy that hides nothing has them too, but it is a clue: the original SHOULD be deleted, or at least not published. Nor does it hide the password: whoever suspects an image can try passwords on it, and the only defence is that each attempt takes 1 GiB of memory.

### 7.2 Version 1, only for reading

The tools wrote this version until 0.0.5, on 2026-12-26. Writers MUST NOT use it any more: in an image that comes from a JPEG photograph, or from a screenshot, the changes can be found. Readers MUST keep supporting it. The method replaces the least significant bits of a PNG at positions chosen by the password.

- **Image.** As in version 2.
- **Carriers.** Every (pixel, channel) pair in raster order, with index `i = (y × width + x) × 3 + c` and c = 0, 1, 2 for R, G, B. Their number is N = width × height × 3, which MUST be smaller than 2^32.
- **Salt.** SHA-256 of width (uint32) ‖ height (uint32) ‖ every carrier value with its least significant bit cleared, in carrier order. Embedding does not change it, so the reader recomputes it from the stego image.
- **Key.** K = Argon2id(UTF-8(NFKD(password)), salt, 65536 KiB, 3 passes, 4 lanes, version 0x13), 32 bytes, with no secret value and no associated data: the second recommended option of RFC 9106.
- **Order.** A ChaCha20 keystream (RFC 8439) with key K, an all-zero 12-byte nonce and initial block counter 0 is read in groups of 4 bytes, each taken as a big-endian uint32 like every integer in this specification (section 2). These values drive a partial Fisher–Yates shuffle of the carrier indices; only the first M entries are used.

```text
order = [0, 1, …, N−1]
for i in 0 … M−1:
    j = i + uniform(N − i)
    swap(order[i], order[j])

uniform(n):
    repeat: w = next uint32 from the keystream
    until w < ⌊2^32 / n⌋ × n
    return w mod n
```

- **Bitstream.** payload length (uint32) ‖ payload, so M = 32 + 8 × payload length. Bits are taken most significant first; bit k replaces the least significant bit of carrier `order[k]`.
- **Reading.** No entry of `order` depends on M. The reader computes the first 32 entries, decodes the length, stops if 32 + 8 × length exceeds 1 % of N, and otherwise continues the same shuffle with the same keystream.
- **Capacity.** M never exceeds 1 % of N. Readers MUST treat a decoded length above the 1 % limit as a wrong password or an image without payload.
- **Success check.** As in version 2.

This section MUST be implementable from its text alone: manual recovery relies on it, and no reference decoder is distributed. Any implementation MUST pass this section’s test vectors before it is used on a real backup.

## 8. Outer container

A standard archive with a weak password, for deterrence and to protect the cover image from recompression. It carries no security credit.

- **7z (default):** AES-256 with header encryption, so the inner file name and size stay hidden.
- **ZIP:** ZipCrypto or AES; with ZipCrypto the built-in extractors of the major operating systems can open it.
- The password is given to the archive exactly as typed, without normalization, because `7zz` and the other extractors do not normalize; in a ZIP its bytes are UTF-8. Writers SHOULD warn about characters outside ASCII, which are typed differently on other keyboards and systems.
- Either format contains exactly one entry, normally the cover image under a plausible name. Compression in both is lossless, so the image bytes are preserved exactly.

### 8.1 Open ZIP

When there is no inner layer, the content is carried by a ZIP archive without password: it keeps the name of the content, and gives a payload that a reader can recognize (section 7).

- The archive contains exactly one entry, not encrypted, named as in section 5: `seed.json` for a seed, or the original file name.
- Its archive comment is the four ASCII bytes `I8ST`, so that the file ends with their length, `04 00`, and the bytes themselves. The comment tells this archive from a ZIP file that is itself the content, or that has a password.
- Writers SHOULD NOT store dates or other metadata.
- Like an envelope, it ends recovery: its entry is the content, whatever its leading bytes, and no password is asked for it. Any ZIP program opens it.
- It carries no confidentiality at all: whoever removes the outer layers reads the content.

## 9. Recipe file

Each backup gets a recipe: a Markdown file for people, with a machine-readable block that `i8st-unwrap` can follow. It records what the files cannot say about themselves, above all that an image carries a payload.

The recipe MUST NOT contain passwords, password hints, or where passwords are kept. The kind of the inner password, in the key `password` below, is not a hint: it tells the owner what to look for among the papers, and the security of the format does not rely on its being unknown. It SHOULD be stored apart from the backup: found together, it cancels the deception layers, though not the inner layer.

The machine-readable part is the first fenced code block with info string `ital8-seed-tools-recipe`, containing JSON:

| Key | Type | Required | Meaning |
| --- | --- | --- | --- |
| `recipe` | integer | yes | Recipe format version, currently 1 |
| `created` | string | yes | Creation time |
| `program` | object | yes | As in the envelope header, plus `flake_lock_sha256`: SHA-256 of `flake.lock`, 64 hex characters, or `unknown` outside the flake; for information only |
| `layers` | array | yes | Layers from outside to inside; each has `type` and, where relevant, `file`, `sha256`, `method`, `method_version`, `kdf`, `params`, never secrets |
| `fingerprint` | string | no | As in `seed.json` |
| `location` | string | no | Where the backup is kept; highly sensitive |

Each layer type uses the following keys besides `type`; `file` is omitted when the name is not known, for example in a pipeline.

| Layer `type` | Other keys |
| --- | --- |
| `7z-outer`, `zip-outer` | `file`, `sha256` |
| `png-lsb-perm` | `file`, `sha256`, `method` (`lsb-perm`), `method_version` (2; 1 until 0.0.5), `kdf`, `params` |
| `open-zip` | `file`, `sha256` |
| `envelope` | `file`, `sha256`, `kdf`, `params`, `password` |
| `7z-inner` | `sha256` |
| `seed-json` | none |
| `file` | none |

`kdf` and `params` use the names of section 5. `password` is optional, and its values are `words` (eight words produced by the tools), `code` (the code of 18 characters) and `own` (chosen by the user); readers MUST NOT depend on it.

The last layer is `seed-json` for a seed and `file` for any other content, when the chain includes an envelope or an open ZIP. It carries neither a name nor a hash: the name is hidden on purpose by the inner archive, and a hash could confirm a guess about the content. `sha256` is always the hash of the whole file, or byte string, that makes up the layer.

The JSON is written as a single line in canonical form (section 2). The human-readable part repeats the chain step by step, in the user’s language, and is not specified byte by byte.

## 10. Versioning

Each structure carries its own integer version, and a new version is issued only when its bytes change.

- The envelope (`format`), `seed.json` (`format`), the steganography method (`method_version`) and the recipe (`recipe`) are versioned independently.
- Readers MUST keep supporting every earlier version.
- A new optional key, which a reader can ignore and still open the backup, does not need a new version. `password` in the recipe was added this way on 2026-12-24.
- The open ZIP (section 8.1) and its layer type `open-zip` were added on 2026-12-25, before version 1.0 of the tools. Nothing written before that date changes; programs older than 0.0.3 do not know them, but any ZIP program opens the file.
- Version 2 of the steganography method was added on 2026-12-26, before version 1.0 of the tools (section 7). Images of version 1 can still be read; programs older than 0.0.6 do not read version 2, and say that the password is wrong.
- Readers MUST reject versions higher than the ones they implement, and MUST ignore unknown JSON keys. For `seed.json`, rejecting means saying so and not interpreting it: its content is still given to the user (section 6).

## 11. Test vectors and fixed names

Each section has test vectors with known inputs and outputs, published as a separate set so that any reimplementation can be checked against them.

Names fixed on 2026-12-19 together with the project name: the magic `I8ST`, the recipe info string `ital8-seed-tools-recipe` and the `program.name` value `ital8-seed-tools`. The KDFs of sections 5 and 7 use no label. The labels of the generation (HMAC key and HKDF info) are not part of this format, because no file contains them: section 2 of the [program specification](../SPEC.md) lists them. The `program.name` value belongs to the project’s own program: other writers MUST use their own name, and readers MUST NOT check it.

The vector set is published in [Test Vectors v1](05%20Test%20Vectors%20v1.md); its section 7 covers this document’s section 7 and is the one printed in the recovery kit.
