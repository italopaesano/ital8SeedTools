#!/usr/bin/env python3
"""Tiene d'accordo docs/LIBRERIE.md, scritto per le persone, e flake.lock, scritto per il computer.

Uso: python dev/librerie.py               controlla, chiedendo a Nix le versioni vere
     python dev/librerie.py VERSIONI.json controlla con le versioni già lette (lo fa « nix flake check »)
     python dev/librerie.py --scrivi      dopo aver cambiato flake.lock: aggiunge la colonna nuova, il resto non si tocca
"""

import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
DA_SCRIVERE = "DA SCRIVERE"


def usate(file: str | None) -> dict[str, str]:
    """Nome e versione di ogni libreria, e di nixpkgs da cui vengono tutte."""
    if file:
        lette = json.loads(Path(file).read_text("utf-8"))
    else:
        comando = ["nix", "eval", "--json", f"{RADICE}#packages.x86_64-linux.default.libraries"]
        lette = json.loads(subprocess.run(comando, check=True, capture_output=True, text=True).stdout)
    fissato = json.loads((RADICE / "flake.lock").read_text("utf-8"))["nodes"]["nixpkgs"]["locked"]
    giorno = datetime.fromtimestamp(fissato["lastModified"], UTC).strftime("%d/%m/%Y")
    return {"nixpkgs": f"`{fissato['rev']}`", "nixpkgs del": giorno, **dict(sorted(lette.items()))}


def tabella(testo: str, titolo: str) -> list[list[str]]:
    """Le righe della tabella sotto un titolo, intestazione compresa."""
    parte = re.search(rf"^## {re.escape(titolo)}\n(.*?)(?=^## |\Z)", testo, re.MULTILINE | re.DOTALL)
    righe = [[cella.strip() for cella in riga.strip()[1:-1].split("|")] for riga in (parte[1] if parte else "").splitlines() if riga.startswith("|")]
    return [righe[0], *righe[2:]] if len(righe) > 2 else []


def errori(testo: str, vere: dict[str, str], pubblicate: list[str], attuale: str) -> list[str]:
    trovati = []
    versioni, insiemi = tabella(testo, "Versioni"), tabella(testo, "Librerie")
    if not versioni or not insiemi:
        return ["le tabelle « Versioni » e « Librerie » non ci sono più"]
    ultimo, scritte = insiemi[0][-1], {riga[0]: riga[-1] for riga in insiemi[1:]}
    trovati += [f"{nome}: nella tabella {scritte.get(nome, 'manca')}, in uso {vere.get(nome, 'nessuna')}"
                for nome in {**scritte, **vere} if scritte.get(nome) != vere.get(nome)]
    if trovati:
        trovati.append("python dev/librerie.py --scrivi aggiunge la colonna nuova")
    righe = {riga[0]: riga for riga in versioni[1:]}
    trovati += [f"la versione {nome} non è in « Versioni », o non ha il suo commit" for nome in pubblicate
                if nome not in righe or not re.fullmatch(r"`[0-9a-f]{7,40}`", righe[nome][2])]
    if attuale not in righe or righe[attuale][3] != ultimo:
        trovati.append(f"la versione {attuale} deve usare l'insieme {ultimo}")
    trovati += [f"non è scritto cosa cambia nell'insieme {numero}" for numero in insiemi[0][1:] if f"- **{numero}** " not in testo]
    if DA_SCRIVERE in testo:
        trovati.append(f"c'è ancora un « {DA_SCRIVERE} »")
    return trovati


def con_colonna_nuova(testo: str, vere: dict[str, str], attuale: str) -> str:
    """Un insieme in più, usato dalla versione in corso. Le colonne vecchie restano come sono."""
    insiemi = tabella(testo, "Librerie")
    numero = str(int(insiemi[0][-1]) + 1)
    colonne = len(insiemi[0]) - 1
    vecchie = {riga[0]: riga[1:] for riga in insiemi[1:]}
    righe = [["", *insiemi[0][1:], numero], ["---"] * (colonne + 2),
             *([nome, *vecchie.get(nome, ["—"] * colonne), vere.get(nome, "—")] for nome in {**vere, **vecchie})]
    nuova = "\n".join("| " + " | ".join(riga) + " |" for riga in righe)
    testo = re.sub(r"(^## Librerie\n.*?)^\|.*?(?=\n\n)", lambda trovato: trovato[1] + nuova, testo, count=1, flags=re.MULTILINE | re.DOTALL)
    if attuale not in {riga[0] for riga in tabella(testo, "Versioni")[1:]}:
        testo = re.sub(r"(^## Versioni\n.*?^\| --- .*?\n)", rf"\g<1>| {attuale} | in corso | — | {numero} |\n", testo, count=1, flags=re.MULTILINE | re.DOTALL)
    testo = re.sub(rf"^(\| {re.escape(attuale)} \|.*\| )\d+ \|$", rf"\g<1>{numero} |", testo, flags=re.MULTILINE)
    return testo.rstrip("\n") + f"\n- **{numero}** — {DA_SCRIVERE}: cosa cambia, e se i backup vecchi si aprono ancora.\n"


def main() -> int:
    scrivi, file = "--scrivi" in sys.argv[1:], next((a for a in sys.argv[1:] if not a.startswith("-")), None)
    documento = RADICE / "docs" / "LIBRERIE.md"
    testo, vere = documento.read_text("utf-8"), usate(file)
    storia = (RADICE / "docs" / "CHANGELOG.md").read_text("utf-8")
    pubblicate = [riga.split()[1] for riga in storia.splitlines() if riga.startswith("## ") and "in corso" not in riga]
    attuale = re.search(r'^VERSION = "(.+)"', (RADICE / "src/ital8_seed_tools/base/buildinfo.py").read_text("utf-8"), re.MULTILINE)[1]
    if scrivi and {riga[0]: riga[-1] for riga in tabella(testo, "Librerie")[1:]} != vere:
        if any(riga[0] == attuale and riga[2] != "—" for riga in tabella(testo, "Versioni")[1:]):
            print(f"la versione {attuale} è già pubblicata, e la sua riga non si tocca: prima serve un numero nuovo in buildinfo.py")
            return 1
        testo = con_colonna_nuova(testo, vere, attuale)
        documento.write_text(testo, "utf-8")
    trovati = errori(testo, vere, pubblicate, attuale)
    print("\n".join(trovati) or f"docs/LIBRERIE.md dice il vero: {len(vere)} voci, insieme {tabella(testo, 'Librerie')[0][-1]}")
    return bool(trovati)


if __name__ == "__main__":
    sys.exit(main())
