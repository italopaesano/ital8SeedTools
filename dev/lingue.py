#!/usr/bin/env python3
"""Controlla una traduzione: le stesse chiavi dell'italiano, gli stessi valori da riempire, niente dimenticato in italiano.

Uso: python dev/lingue.py [CODICE...]        senza codici: tutte. In francese mette anche gli spazi che non vanno a capo.
"""

import re
import sys
import tomllib
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent.parent / "src" / "ital8_seed_tools" / "base"


def piatte(nodo: dict, prima: str = "") -> dict[str, str]:
    trovate = {}
    for chiave, valore in nodo.items():
        trovate |= piatte(valore, f"{prima}{chiave}/") if isinstance(valore, dict) else {prima + chiave: valore}
    return trovate


def testi(lingua: str) -> dict[str, str]:
    return piatte(tomllib.loads((CARTELLA / f"messages_{lingua}.toml").read_text("utf-8")))


def spazi_francesi() -> None:
    """Prima di ? ! : ; e dentro « » uno spazio che non lascia il segno da solo a capo."""
    file = CARTELLA / "messages_fr.toml"
    file.write_text(re.sub(r"« ", "« ", re.sub(r" ([?!:;»])", " \\1", file.read_text("utf-8"))), "utf-8")


def errori(lingua: str) -> list[str]:
    prime, sue = testi("it"), testi(lingua)
    buchi = lambda valore: sorted(re.findall(r"\{[^}]*\}|%\([a-z_]+\)[sr]|%[sr]", valore))
    trovati = [f"manca {chiave}" for chiave in prime.keys() - sue.keys()] + [f"in più {chiave}" for chiave in sue.keys() - prime.keys()]
    for chiave in prime.keys() & sue.keys():
        parole = re.findall(r"[^\W\d_]{2,}", re.sub(r"\{[^}]*\}", "", prime[chiave]))
        if buchi(prime[chiave]) != buchi(sue[chiave]):
            trovati.append(f"{chiave}: valori diversi, {buchi(prime[chiave])} e {buchi(sue[chiave])}")
        if prime[chiave] == sue[chiave] and len(parole) > 2 and not chiave.startswith("argparse/"):
            trovati.append(f"{chiave}: è ancora in italiano")
        if (prime[chiave].count("\n"), prime[chiave].count("**"), prime[chiave].count("`")) != (sue[chiave].count("\n"), sue[chiave].count("**"), sue[chiave].count("`")):
            trovati.append(f"{chiave}: a capo, grassetti o apici diversi")
    for chiave, quante in (("gui/paper/months", 12), ("gui/paper/numbers", 6)):
        if len(sue.get(chiave, "").split()) != quante:
            trovati.append(f"{chiave}: devono essere {quante} parole")
    return sorted(trovati)


def main() -> int:
    lingue = sys.argv[1:] or sorted(file.stem.split("_")[1] for file in CARTELLA.glob("messages_*.toml"))
    if "fr" in lingue:
        spazi_francesi()
    male = {lingua: trovati for lingua in lingue if lingua != "it" and (trovati := errori(lingua))}
    for lingua, trovati in male.items():
        print(f"{lingua}: " + f"\n{lingua}: ".join(trovati))
    print(f"{len(lingue) - len(male)} lingue a posto su {len(lingue)}, {len(testi('it'))} testi ciascuna")
    return bool(male)


if __name__ == "__main__":
    sys.exit(main())
