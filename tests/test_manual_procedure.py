"""Runs the commands written in the manual recovery procedure, taken from the document (R-TEST-10).

Only step 2 is replaced: the document asks the reader to write a decoder from the
format specification. The Node implementation in `crosscheck/` is one; here ours is used.
"""

import os
import re
import shutil
from pathlib import Path

import pytest
from console import converse
from samples import FAST, FAST_SCRYPT, WORDS_12, picture

from ital8_seed_tools.layers import chain, envelope, seedfile, stego
from ital8_seed_tools.layers.archive import Entry

DOCUMENT = next((Path(__file__).resolve().parent.parent / "docs").glob("04 *.md"))
SEED = Entry("seed.json", seedfile.build(WORDS_12))
WORDS, CODE, OWN = "zoo zone zero youth young you yellow year", "7k3f9a2mwq8xh4tz10", "perché l'ho scelta io"


def blocks() -> list[str]:
    return re.findall(r"^```sh\n(.*?)^```", DOCUMENT.read_text("utf-8"), re.MULTILINE | re.DOTALL)


def desk(tmp_path, backup: bytes, container: str):
    """The memory stick with the backup, and the folder where the commands of the document run."""
    stick, work = tmp_path / "chiavetta", tmp_path / "recupero"
    stick.mkdir()
    (stick / f"backup.{container}").write_bytes(backup)
    env = {**os.environ, "HISTFILE": str(tmp_path / "history")}

    def run(script, answers=(), cwd=work):
        script = script.replace("/tmp/recupero", str(work)).replace("<percorso>", str(stick))
        script = script.replace("backup.7z", f"backup.{container}").replace("backup.zip", f"backup.{container}")
        result = converse(f"set -e\n{script}", list(answers), cwd, env)
        assert result.code == 0 and not result.pending, result.screen
        return result.screen

    return work, run


def test_the_document_has_the_expected_commands():
    assert [block.split()[0] for block in blocks()] == ["unset", "7zz", "head", "7zz", "L=$((", "python3", "openssl", "openssl", "7zz"]


@pytest.mark.parametrize("kdf_name, params, container, password", [
    ("argon2id", FAST, "7z", WORDS), ("scrypt", FAST_SCRYPT, "zip", WORDS),
    ("argon2id", FAST, "zip", CODE), ("argon2id", FAST, "7z", OWN), ("scrypt", FAST_SCRYPT, "7z", OWN),
    ("argon2id", None, "7z", WORDS), ("scrypt", None, "7z", WORDS),  # default parameters, 2 GiB
], ids=["argon2id", "scrypt", "code", "own", "own-scrypt", "argon2id-default", "scrypt-default"])
def test_manual_recovery(tmp_path, kdf_name, params, container, password):
    prepare, outer, check, _, split, to_hex, argon2id, scrypt, inner = blocks()
    built = chain.protect(
        SEED, f"backup.{container}", chain.Inner(password, kdf_name, params),
        chain.Hiding(picture(640, 620), "nascosta"), chain.Container(container, "immagine.png", "debole"))
    work, run = desk(tmp_path, built.data, container)
    run(prepare, cwd=tmp_path)
    run(outer, [(r"Enter password.*:", "debole\n")])
    (work / "busta.bin").write_bytes(stego.reveal((work / "immagine.png").read_bytes(), "nascosta"))  # step 2
    assert "I8ST" in run(check)

    header = envelope.parse((work / "busta.bin").read_bytes()).header
    shown = run(split)
    assert header["salt"] in shown and str(header["payload_length"]) in shown.split()

    # Step 4: replace the placeholders with the values read in the header.
    values = {**header["params"], "salt": header["salt"], "N": 2 ** header["params"].get("log2_n", 0)}
    command = (argon2id if kdf_name == "argon2id" else scrypt)
    command = re.sub(r"<(\w+)>", lambda m: str(values[m[1]]), command)
    given = f"pass:'{password}'"
    if password == OWN:  # accents and an apostrophe: the document asks for another form
        given = "hexpass:" + re.search(r"\b[0-9a-f]{30,}\b", run(to_hex, [(r"Password: $", password + "\n")]))[0]
    command, found = re.subn(r"pass:'parola1[^']*'", lambda m: given, command)
    assert found == 1
    key = re.search(r"\b[0-9a-f]{64}\b", run(command))[0]

    run(inner, [(r"Enter password.*:", key + "\n")])
    assert (work / "seed.json").read_bytes() == SEED.content
    shutil.rmtree(work)


@pytest.mark.parametrize("container", ["7z", "zip"])
def test_manual_recovery_without_encryption(tmp_path, container):
    """The recipe says « zip senza password »: from step 2 straight to the content."""
    prepare, outer, _, plain, *_ = blocks()
    built = chain.protect(SEED, f"backup.{container}", None, chain.Hiding(picture(640, 620), "nascosta"),
                          chain.Container(container, "immagine.png", "debole"))
    work, run = desk(tmp_path, built.data, container)
    run(prepare, cwd=tmp_path)
    run(outer, [(r"Enter password.*:", "debole\n")])
    (work / "busta.bin").write_bytes(stego.reveal((work / "immagine.png").read_bytes(), "nascosta"))  # step 2
    assert (work / "busta.bin").read_bytes().startswith(b"PK")
    run(plain)
    assert (work / "seed.json").read_bytes() == SEED.content
    shutil.rmtree(work)
