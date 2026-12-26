"""The two implementations against each other: vectors, and backups in both directions (R-TEST-4).

Usage: python crosscheck_files.py FOLDER_OF_THE_NODE_PROGRAMS WORK_FOLDER
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import own_vectors
from samples import FAST, FAST_SCRYPT, WORDS_12, noise, picture

from ital8_seed_tools.layers import chain, seedfile, stego, wrap
from ital8_seed_tools.layers.archive import Entry

NODE, WORK = Path(sys.argv[1]), Path(sys.argv[2])
PASSWORDS = {"container": "perché no", "stego": "città nascosta"}
WORDS, CODE, OWN = "zoo zone zero youth young you yellow year", "7k3f9a2mwq8xh4tz10", "perché l'ho scelta io"


def node(program: str, *arguments: object) -> subprocess.CompletedProcess:
    return subprocess.run(["node", NODE / program, *map(str, arguments)], capture_output=True, check=True)


assert json.loads(node("vectors.mjs", own_vectors.VECTORS).stdout) == own_vectors.accepted()
print("vectors: the Node implementation gives the accepted values")

seed, other = Entry("seed.json", seedfile.build(WORDS_12)), Entry("appunti.zip", b"PK\x03\x04" + noise(700))
for entry, inner, mode, kind in ((seed, chain.Inner(WORDS, "argon2id", FAST), "RGBA", "7z"),
                                 (other, chain.Inner(OWN, "scrypt", FAST_SCRYPT), "RGB", "zip"),
                                 (seed, chain.Inner(CODE, "argon2id", FAST), "RGB", "7z")):
    (WORK / "passwords.json").write_text(json.dumps({**PASSWORDS, "inner": inner.password}), "utf-8")
    built = chain.protect(entry, "backup", inner, chain.Hiding(picture(1900, 1850, mode), PASSWORDS["stego"]),
                          chain.Container(kind, "foto.png", PASSWORDS["container"]))
    (WORK / "backup").write_bytes(built.data)
    result = node("recover.mjs", WORK / "backup", WORK / "passwords.json")
    assert result.stdout == entry.content and result.stderr.decode().split()[-1] == entry.name
    print(f"Python -> Node: {kind}, {mode}, {entry.name}")

    # The same without encryption: the open ZIP must end the recovery, even when the content is a ZIP.
    built = chain.protect(entry, "backup", None, chain.Hiding(picture(1900, 1850, mode), PASSWORDS["stego"]),
                          chain.Container(kind, "foto.png", PASSWORDS["container"]))
    (WORK / "backup").write_bytes(built.data)
    result = node("recover.mjs", WORK / "backup", WORK / "passwords.json")
    assert result.stdout == entry.content and result.stderr.decode().split()[-1] == entry.name
    print(f"Python -> Node: {kind}, {mode}, {entry.name}, without encryption")

    (WORK / "content").write_bytes(entry.content)
    (WORK / "cover.png").write_bytes(picture(1500, 1400, mode))
    (WORK / "hidden.png").unlink(missing_ok=True)
    node("protect.mjs", WORK / "content", entry.name, WORK / "cover.png", WORK / "passwords.json", WORK / "hidden.png")
    envelope = stego.reveal((WORK / "hidden.png").read_bytes(), PASSWORDS["stego"])
    assert wrap.unwrap(envelope, inner.password) == entry
    print(f"Node -> Python: {mode}, {entry.name}, envelope {hashlib.sha256(envelope).hexdigest()[:12]}")
