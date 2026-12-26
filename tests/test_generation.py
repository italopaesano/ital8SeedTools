import json
import math
import os
import struct

import pytest
from replay_records import replay

from ital8_seed_tools.layers import fingerprint
from ital8_seed_tools.seed import accumulator, assurance, extract, password
from ital8_seed_tools.seed.accumulator import Accumulator, encode_record

DATA = bytes(range(32)).hex()
LABELS = ["G1-kernel", "G2-hwrng", "F1-testo", "F1-tasti", "F3-dadi", "F3-dadi-virtuali", "G3-hwrng"]
BASE = {"kind": "seed", "records": [{"label": label, "data": DATA} for label in LABELS]}


def test_record_layout():
    assert encode_record("ab", b"xyz") == b"\x02ab" + (3).to_bytes(8, "big") + b"xyz"


def test_records_are_unambiguous():
    assert encode_record("a", b"bc") != encode_record("ab", b"c")


@pytest.mark.parametrize("label", ["", "x" * 256, "città"])
def test_bad_labels_are_refused(label):
    with pytest.raises(ValueError):
        encode_record(label, b"")


def test_element_sizes():
    # Sizes written in the table of §6.4.
    assert len(accumulator.key_event(1, 2, 3, 4)) == 1 + 4 + 8 + 4
    assert len(accumulator.generator_reading(bytes(32), 1, 2)) == 32 + 8 + 8
    assert accumulator.dice_roll(6, 1) == struct.pack(">BQ", 6, 1)


def test_dice_values_are_checked():
    for value in (0, 7):
        with pytest.raises(ValueError):
            accumulator.dice_roll(value, 0)


def test_every_record_changes_the_result():
    reference = replay(BASE)
    assert replay(BASE) == reference  # same records, same words
    for position in range(len(LABELS)):
        for change in ({"data": DATA[:-1] + "e"}, {"label": LABELS[position] + "-saltato"}):
            records = [dict(r) for r in BASE["records"]]
            records[position] |= change
            again = replay({**BASE, "records": records})
            assert again["words12"] != reference["words12"] and again["words24"] != reference["words24"]


def test_12_words_and_24_words_are_unrelated():
    result = replay(BASE)
    short, long = (bytes.fromhex(result[f"entropy{count}"]) for count in (12, 24))
    assert (len(short), len(long)) == (16, 32)
    assert short not in (long[:16], long[16:])
    assert [len(result[f"words{count}"].split()) for count in (12, 24)] == [12, 24]


def test_state_is_wiped():
    acc = Accumulator.for_seed()
    acc.absorb("F1-testo", b"x")
    acc.wipe()
    assert acc.state == bytearray(32)


def test_hkdf_expand(ext):
    for v in ext["hkdf_expand_sha256"]:
        okm = extract.hkdf_expand(bytes.fromhex(v["prk"]), bytes.fromhex(v["info"]), v["length"])
        assert okm.hex() == v["okm"], v["id"]


def test_official_words():
    with open(os.environ["BIP39_VECTORS"], encoding="utf-8") as file:
        for entropy, words, _, _ in json.load(file)["english"]:
            if len(entropy) in (32, 64):
                assert extract.words_from_entropy(bytes.fromhex(entropy)) == words.split()
                assert extract.is_valid(words.split())


def test_invalid_words():
    good = ["abandon"] * 11 + ["about"]
    assert extract.is_valid(good)
    assert not extract.is_valid(["abandon"] * 12)
    assert not extract.is_valid(good[:-1] + ["xyz"])
    assert not extract.is_valid(good[:-1])
    assert not extract.is_valid(["abandon"] * 17 + ["agent"])  # valid BIP39, but 18 words


def test_seedqr(ext):
    for v in ext["seedqr"]:
        assert extract.seedqr_digits(v["words"].split()) == v["digits"], v["id"]


def test_password_words_cover_all_88_bits():
    state = bytes(range(32))
    words = password.from_state(state, password.WORDS).split()
    bits = "".join(f"{index:011b}" for index in extract.word_indexes(words))
    assert len(words) == 8 and int(bits, 2).to_bytes(11, "big") == extract.hkdf_expand(state, password.WORDS_INFO, 11)


def test_the_code_covers_90_bits():
    state = bytes(range(32))
    code = password.from_state(state, password.CODE)
    bits = "".join(f"{password.ALPHABET.index(letter):05b}" for letter in code)
    expansion = int.from_bytes(extract.hkdf_expand(state, password.CODE_INFO, 12), "big")
    assert len(code) == 18 and int(bits, 2) == expansion >> 6
    assert len(set(password.ALPHABET)) == 32 and not set(password.ALPHABET) & set("ilou")


def test_only_two_kinds_of_password_are_generated():
    with pytest.raises(ValueError):
        password.from_state(bytes(32), password.OWN)


@pytest.mark.parametrize("typed, form", [
    ("  Abandon  ABILITY\tabout ", "abandon ability about"),  # only words of the list
    ("abandon ability Casa", "abandon ability Casa"),  # one word is not: nothing changes
    ("La mia nonna, nel 1962", "La mia nonna, nel 1962"),
    ("  spazi voluti  ", "  spazi voluti  "),
    ("", ""),
])
def test_only_one_form_enters_the_key_derivation(typed, form):
    assert password.canonical(typed) == form and password.canonical(form) == form


def test_a_code_copied_from_paper():
    code = "7k3f9a2mwq8xh4tz10"
    for typed in (code, code.upper(), "7k3f9a 2mwq8x h4tz10", "7K3F9A-2MWQ8X-H4TZIO", " 7k3f9a2mwq8xh4tzlo "):
        assert password.readings(typed)[0] == code, typed
    assert password.readings(code) == [code]
    # The same characters could be a password chosen by the user: that reading is tried too.
    assert password.readings("7K3F9A2MWQ8XH4TZ10") == [code, "7K3F9A2MWQ8XH4TZ10"]
    for typed in (code[:-1], code + "0", code[:-1] + "u", code[:-1] + "!"):
        assert password.readings(typed) == [typed]
    assert password.readings("Gatto Nero Vecchio") == ["Gatto Nero Vecchio"]  # the letters would do, the length does not
    assert password.grouped(code) == ["7k3f9a", "2mwq8x", "h4tz10"]


def test_fingerprint(ext):
    for v in ext["bip32_fingerprint"]:
        assert fingerprint.of_bip32_seed(bytes.fromhex(v["seed"])) == v["fingerprint"], v["id"]


def test_enough_rolls_is_the_smallest_number_that_reaches_the_target():
    for words, bits in {12: 128, 24: 256, 8: 88}.items():
        rolls = assurance.ENOUGH_ROLLS[words]
        assert (rolls - 1) * math.log2(6) < bits <= rolls * math.log2(6)
    assert 5 * password.CODE_LENGTH <= assurance.ENOUGH_ROLLS[password.WORD_COUNT] * math.log2(6)  # the code asks for 90 bits


@pytest.mark.parametrize("sources, rolls, whom, missing, second", [
    (["hwrng", "hwrng"], 100, "dice", 0, "hwrng"),
    (["kernel", "kernel"], 101, "dice", 0, ""),
    (["tpm", "tpm"], 99, "two-generators", 1, "tpm"),
    (["kernel", "tpm"], 0, "two-generators", 100, "tpm"),
    (["hwrng", "kernel"], 0, "two-generators", 100, "hwrng"),
    (["kernel", "kernel"], 3, "computer", 97, ""),
])
def test_trust(sources, rolls, whom, missing, second):
    assert assurance.assess(24, sources, rolls) == assurance.Trust(whom, missing, second)


def test_the_second_generator_is_named():
    assert "(TPM)" in assurance.assess(12, ["tpm", "tpm"], 0).explain()[1]  # R-G-3
    assert "50 lanci" in assurance.assess(12, ["kernel", "kernel"], 0).explain()[1]
