# LIBRERIE — Con che cosa è fatta ogni versione

> Per chi, fra anni, dovesse riaprire un file fatto oggi. `flake.lock` fissa le stesse cose per il computer; questa pagina le dice alle persone, e una prova controlla che siano d'accordo.

## Se un file vecchio non si apre

1. **Prova il programma più recente.** Deve leggere i file di tutte le versioni; le sole immagini fatte fino alla 0.0.5 non si leggono più.
2. **Prova il programma di allora.** La ricetta dice all'inizio con quale versione e con quale commit è stato fatto il backup; lo dice anche la busta, e lo mostra `i8st-check FILE`. Dal commit Nix ricostruisce tutto, librerie comprese:

   ```sh
   nix run 'git+https://github.com/italopaesano/ital8SeedTools?rev=COMMIT'
   ```

   Il commit va scritto per intero, 40 cifre. Serve internet, e finché il progetto è privato anche l'accesso a GitHub. Provato il 27/12/2026 con la 0.0.1: da GitHub il commit si ritrova, e ricostruito dalla copia locale del progetto il programma supera i suoi controlli.
3. **Se non si scarica più niente,** cerca le librerie qui sotto, con queste versioni. Quelle che chiudono e aprono i file sono `argon2-cffi` e `cryptography` per le password, `py7zr` e `pyzipper` per gli archivi, `pillow` per le immagini. Le loro versioni stanno anche nella ricetta.
4. **Senza il programma** c'è la [procedura manuale](04%20Procedura%20di%20recupero%20manuale%20v1%20bozza.md): usa `7zz`, `openssl` e poche righe di Python, seguendo la [specifica del formato](03%20Format%20Specification%20v1.md).

## Versioni

L'ultima colonna è il numero dell'insieme di librerie, nella tabella dopo.

| Programma | Data | Commit | Librerie |
| --- | --- | --- | --- |
| 0.0.8 | in corso | — | 1 |
| 0.0.7 | 28/12/2026 | `910b3d4d08061b6d148bea745b669c1580f031ee` | 1 |
| 0.0.6 | 27/12/2026 | `3383d2344f0929ca1126671467e21f57129e57b9` | 1 |
| 0.0.5 | 26/12/2026 | `3e93e737bfbfcab96130779a1d090c3e4766e92b` | 1 |
| 0.0.4 | 25/12/2026 | `33997de99f9b9aa1f0b43d62398941c40dc49d23` | 1 |
| 0.0.3 | 25/12/2026 | `87bc82a28e34d3da7be65989b79503e4806242cb` | 1 |
| 0.0.2 | 24/12/2026 | `4fe6720906f03c533df46744aadf3cc0b454b856` | 1 |
| 0.0.1 | 23/12/2026 | `b085df8f5125aeffebb1b5781a185be7c10022f5` | 1 |

## Librerie

`nixpkgs` è la raccolta da cui vengono tutte. Chi mette il programma in un altro sistema può usarne un'altra: allora fanno fede le versioni scritte nella ricetta.

| | 1 |
| --- | --- |
| nixpkgs | `1e69be93f90631933f1b6cb823bc985c152d2575` |
| nixpkgs del | 17/12/2026 |
| 7zz | 26.06 |
| argon2-cffi | 25.1.0 |
| cryptography | 50.0.2 |
| gtk4 | 4.24.1 |
| mnemonic | 0.21 |
| openssl | 3.5.9 |
| pillow | 13.0.0 |
| py7zr | 1.1.3 |
| pygobject | 3.58.1 |
| python | 3.14.10 |
| pyzipper | 0.4.0 |
| segno | 1.6.6 |

## Cosa è cambiato

Ogni colonna nuova ha qui la sua riga: cosa cambia, e se i backup vecchi si aprono ancora.

- **1** — Le librerie della prima versione, mai cambiate finora.
