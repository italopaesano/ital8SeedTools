# How to verify this program

A program that makes secret keys should not be taken at its word. This guide says what to read, in which order, and what to look for. You need to read a little Python. To do the calculation again, instead, you only copy four commands.

## What it promises

**Every source of randomness can make the key stronger or leave it as it was, never weaker.** This also holds for a source that is broken, repeated, or built by somebody hostile.

## Why it is true

The sources are put in a line, whole, one after the other. The line can only get longer.

```text
kernel ‖ chip ‖ keys ‖ dice ‖ chip   →   one standard function (HKDF)   →   words
```

Whoever does not know your dice does not know the line. So guessing the line is at least as hard as guessing the dice, whatever the other sources are. You do not need to be a cryptographer to see it, and you do not need to trust a formula.

The line is reduced only once, at the end, with HKDF (RFC 5869): a public standard, found in almost every cryptographic library. There lies the only assumption, shared by all of today's cryptography: that SHA-256 is sound. And there lies the ceiling: the key holds at most 256 bits, so beyond that point new sources add nothing more, but they cover the faults of the others.

## What to read

Everything that decides the seed is in [`src/ital8_seed_tools/seed/`](src/ital8_seed_tools/seed/): fewer than 600 lines. In this order:

| | File | What it does | What to look for |
| --- | --- | --- | --- |
| 1 | `pool.py` | The line, and its final reduction | `add` puts something at the end, and nothing else. No line of code removes, shortens or replaces. The line is emptied only after the key has been computed |
| 2 | `records.py` | What each piece of the line holds | Every value goes in whole, with its moment |
| 3 | `sources.py` | Where the numbers come from | `os.getrandom` and the chip, unchanged. No other generator |
| 4 | `tpm.py` | The question asked to the TPM chip | A question of 12 bytes, and an answer that is checked |
| 5 | `generation.py` | The order of the steps | Every step calls `add`. A step that fails half way stops everything |
| 6 | `extract.py` | From the key to the words | A single call to `draw`, then the BIP39 library |
| 7 | `password.py` | The password of the crypt | It comes from the same line, for another purpose: it says nothing about the words |
| 8 | `assurance.py` | The sentence that says whom you are trusting | It only counts: it does not enter the key |

Those files use only the folder `base/`: errors, texts, erasing of secrets. The windows are in `gui/` and hold no cryptography: they collect keys and rolls, and hand them to `generation.py`.

So that nothing gets out unseen, the code has no network function at all, it starts no other program, and only one file writes to disk: `system/outfile.py`. A test checks it. Only the map, if you print it, goes to the printing system: it holds no secrets.

## Doing the calculation again without the program

A shell and `openssl`, version 3, are enough. The example uses fake, public sources, all the same: it is the vector GEN-ACC-1 of the [test vectors](docs/05%20Test%20Vectors%20v1.md). The names of the pieces are those that the program uses, in Italian.

```sh
numbers=$(seq 0 31 | xargs printf '%02x')
record() { printf '%02x%s%016x%s' "${#1}" "$(printf %s "$1" | od -An -tx1 | tr -d ' \n')" "$((${#2} / 2))" "$2"; }
line=$(for name in G1-kernel G2-hwrng F1-testo F1-tasti F3-dadi F3-dadi-virtuali G3-hwrng; do record "$name" "$numbers"; done)
openssl kdf -keylen 32 -kdfopt digest:SHA256 -kdfopt "hexkey:$line" -kdfopt salt:ital8-seed-tools/v4/seed -kdfopt info:ital8-seed-tools/v4/bip39/24 HKDF
```

It must print:

```text
F2:66:E6:B8:84:19:F8:6A:96:BD:1E:56:15:F9:13:65:73:4C:21:7C:56:F0:35:AC:3A:31:16:18:2C:F8:E5:45
```

These are the 32 bytes that become the 24 words `venue damp purchase …`, which any BIP39 program gets from them. Change a single digit of a single piece, and the whole result changes.

## The automatic tests

```sh
nix develop
pytest tests/test_pool.py tests/test_architecture.py tests/test_checking_guide.py
```

| What they check | How |
| --- | --- |
| Every byte of every source counts | They change one at a time, all of them, and the result is always different |
| One good source is enough | All the others empty: the result still changes with that one alone |
| The line only grows | At every step of a session, what was there before is still there, unchanged |
| It really is HKDF | It agrees with the values of the RFC, with the library `cryptography` and with `openssl` |
| Nothing gets out unseen | They read the code: no network, no other program, a single file that writes |
| Nobody touches the line behind your back | They read the code: only `pool.py` uses it, and only to add, to read, and to erase at the end |
| `seed/` depends on nothing else | They read the imports of every file |

And who checks the tests? `python dev/mutate.py dev/seed_faults.py` puts 29 faults in the code, one at a time, such as a source that is forgotten or cut: the tests must notice them all.

`nix flake check` runs everything else. Among other things, it compares the program with a [second implementation](crosscheck/), written in another language.

## Is this the program you are running?

`ital8-seed-tools --version` says from which commit it was built. If you do not trust a ready-made file, build it yourself, from that same commit, with `nix build`. The result is always the same, byte for byte: `nix build --rebuild` builds it once more and compares.

## What this guide does not prove

- **The computer.** If it is compromised it sees everything, even with the best program. This is why the program is made for a live system, without a network and with nothing on the disks.
- **The chip and the kernel.** The firmware of the chip is closed. The program cannot tell whether its numbers are good: it can only make sure that they are not enough to spoil the others. A source that already knew all the others could try to steer the result: this is why it is worth adding real dice, which no generator knows.
- **The libraries.** `mnemonic`, `cryptography`, `argon2-cffi`, `py7zr`, `Pillow` and GTK are written by others, and fixed to an exact version by `flake.lock`. Inside somebody else's system they are the ones of that system: the recipe says which. `Pillow` also opens the pictures of a USB stick, to show them small, while the program may hold the seed: use sticks of yours.
- **An independent review.** So far nobody else has checked this code. The part of the second implementation that repeats this calculation was updated by the same author as the program.
