#!/usr/bin/env python3
"""Tiene il segno nel piano: `stato`, `prossimo`, `fatto 2.3`, `bloccato 2.3 "motivo"`."""

import re
import sys
from pathlib import Path

PIANO = Path(__file__).resolve().parent.parent / "docs" / "PIANO-0.0.2.md"
VOCE = re.compile(r"^- \[([ x!])\] \*\*(\d+\.\d+)\*\* (.*)$", re.MULTILINE)


def main() -> int:
    comando, *resto = sys.argv[1:] or ["stato"]
    testo = PIANO.read_text("utf-8")
    voci = VOCE.findall(testo)
    if comando == "stato":
        fatte, bloccate = (sum(v[0] == s for v in voci) for s in "x!")
        print(f"{fatte} fatte, {bloccate} bloccate, {len(voci) - fatte - bloccate} da fare, {len(voci)} in tutto")
    elif comando == "prossimo":
        voce = next((v for v in voci if v[0] == " "), None)
        print(f"{voce[1]}  {voce[2]}" if voce else "Piano finito.")
    elif comando in ("fatto", "bloccato"):
        numero = resto[0]
        segno, nota = ("x", "") if comando == "fatto" else ("!", f" — **bloccato:** {resto[1]}")
        nuovo, quante = re.subn(rf"^- \[[ x!]\] (\*\*{re.escape(numero)}\*\* .*)$", rf"- [{segno}] \1{nota}", testo, flags=re.MULTILINE)
        if quante != 1:
            print(f"voce {numero}: trovata {quante} volte", file=sys.stderr)
            return 1
        PIANO.write_text(nuovo, "utf-8")
        return main_stato()
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


def main_stato() -> int:
    sys.argv[1:] = ["stato"]
    return main()


if __name__ == "__main__":
    sys.exit(main())
