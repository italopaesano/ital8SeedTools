# Ital8SeedTools

Genera, mostra, protegge, nasconde e recupera seed phrase BIP39 di 12 o 24 parole, con strumenti che funzionano offline e un formato leggibile anche senza il programma. Gli stessi strati proteggono anche file qualsiasi.

**Non usarlo ancora con una seed vera.** Tutto è scritto e provato in automatico, ma manca il collaudo su un PC reale e da parte di un'altra persona: è la Fase 9 della [roadmap](docs/ROADMAP.md).

## Com'è fatto

| Parte | Cosa fa |
| --- | --- |
| `ital8-seed-tools` | Interfaccia: genera, protegge, recupera. Anche dal menu delle applicazioni |
| `i8st-gen`, `i8st-show`, `i8st-wrap`, `i8st-hide`, `i8st-reveal`, `i8st-pack`, `i8st-unwrap`, `i8st-check` | Gli stessi passi da terminale, uno per comando, da collegare tra loro |
| Immagine live | Un sistema che si avvia da chiavetta, senza rete, senza swap e senza dischi interni: è il posto giusto per una seed vera |

Un backup completo è una matrioska: contenitore 7z o zip → immagine PNG con dati nascosti → strato interno cifrato → `seed.json`. **Solo lo strato interno porta sicurezza** (password di 8 parole generata dal programma, Argon2id a 2 GiB); gli altri due scoraggiano e ingannano.

## Come nasce una seed

Il generatore del computer la pesca subito, con la massima forza possibile. Poi tre giochi facoltativi, tasti battuti a caso, caselle da toccare e dadi, ci mescolano qualcosa di tuo: non possono indebolirla, e coprono il rischio che quel generatore sia difettoso senza che nessuno se ne accorga. Abbastanza lanci di dado vero bastano da soli: 50 per 12 parole, 100 per 24.

Alla fine scegli tra 12 e 24 parole, e il programma dice di chi ti stai fidando: dei tuoi dadi, di due generatori diversi, o di uno solo.

## Provarlo

Serve [Nix](https://nixos.org) con i flake attivi.

```sh
nix run .                          # interfaccia
nix develop                        # ambiente di sviluppo; poi: pytest
nix shell . --command i8st-check --vettori   # il programma verifica se stesso
```

Da terminale i comandi si collegano; le password si digitano solo sul terminale, una alla volta:

```sh
i8st-gen --parole 24 | i8st-wrap --ricetta ricetta.md | i8st-hide --copertura disegno.png --ricetta ricetta.md | i8st-pack --nome vacanza.png --ricetta ricetta.md -o backup.7z
i8st-unwrap --ricetta ricetta.md backup.7z | i8st-show
```

Ogni comando spiega le sue opzioni con `--help`.

## Tema

Quattro temi: `tavolo`, `tavolo-chiaro`, `scacchi`, `scacchi-chiaro`. Dal menu « Tema » la scelta vale finché il programma è aperto; per fissarla si scrive in `~/.config/ital8-seed-tools/settings.toml`:

```toml
[gui]
theme = "scacchi"
```

## Dentro un'altra ISO o un altro sistema NixOS

Un modulo porta il programma con la sua voce di menu, i permessi per leggere TPM e generatore hardware, e il montaggio delle chiavette. Nel `flake.nix` del sistema:

```nix
inputs.ital8-seed-tools.url = "git+ssh://git@github.com/italopaesano/ital8SeedTools";
# …poi, tra i moduli del sistema:
imports = [ inputs.ital8-seed-tools.nixosModules.default ];
programs.ital8-seed-tools = { enable = true; users = [ "nome-utente" ]; };
```

Senza il modulo il programma funziona lo stesso, ma si affida al solo generatore del kernel.

## Immagine live

Un sistema già pronto, che contiene solo questo programma e gli strumenti per il recupero manuale.

```sh
nix build .#live
cat result/SHA256SUMS              # da annotare su carta, e da ricontrollare prima di ogni uso
lsblk                              # trova la chiavetta: il comando successivo ne cancella il contenuto
sudo dd if=$(echo result/*.iso) of=/dev/sdX bs=4M conv=fsync status=progress
```

- Servono 3 GB di memoria e una chiavetta da 4 GB. Il Secure Boot va disattivato: l'immagine non è firmata.
- Si avvia nel programma; uscendo si resta in un terminale con gli strumenti della [procedura manuale](docs/04%20Procedura%20di%20recupero%20manuale%20v1%20bozza.md) e un wallet offline. `i8st` riapre il programma, `poweroff` spegne e cancella la memoria.
- Backup e ricetta vanno su altre chiavette, possibilmente due diverse.

## Come è verificato

`nix flake check` esegue tutto; le prove in macchina virtuale richiedono KVM.

| Prova | Cosa dimostra |
| --- | --- |
| `package` | Nucleo e comandi, contro i valori ufficiali di RFC, BIP39, BIP32 e SeedQR; la procedura manuale eseguita alla lettera |
| `crosscheck` | Una [seconda implementazione](crosscheck/) in Node, scritta dai soli documenti, dà gli stessi valori e apre gli stessi backup |
| `interface` | I percorsi dell'interfaccia con tasti e clic veri; su disco finiscono solo i file scelti |
| `vm-hardware` | Generatori hardware, TPM simulato, controlli d'ambiente, chiavette |
| `vm-live` | L'immagine vera, dall'accensione allo spegnimento |
| `documents` | Hash di specifiche e allegati |

## Documenti

| File | Contenuto | Lingua |
| --- | --- | --- |
| `SPEC.md` | Specifiche del programma, versione 1.4 (bozza): requisiti e decisioni D1–D60 | Italiano |
| `OLD_SPEC.md` | Specifiche v0, superate da `SPEC.md`, conservate come storia | Italiano |
| `docs/01 Manifesto Parte I - Le Basi.md` | Principi della generazione, corollari C1–C8 | Italiano |
| `docs/02 Manifesto Parte II - Cifratura occultamento e recupero.md` | Modello di minaccia, strati, recuperabilità, corollari C9–C18 | Italiano |
| `docs/03 Format Specification v1.md` | Formato dei file byte per byte, congelato | Inglese |
| `docs/04 Procedura di recupero manuale v1 bozza.md` | Recupero senza il programma | Italiano |
| `docs/05 Test Vectors v1.md` | Vettori di prova accettati | Inglese |
| `docs/ROADMAP.md` | Fasi dell'implementazione e loro stato | Italiano |
| `docs/PIANO-0.0.2.md` | Scaletta della versione 0.0.2, con le scelte da rivedere | Italiano |
| `docs/CHANGELOG.md` | Storia delle versioni del programma | Italiano |
| `SHA256SUMS` | Hash SHA-256 di specifiche e allegati, verificabili con `sha256sum -c SHA256SUMS` | — |

Ordine di lettura: manifesto (01, 02), poi `SPEC.md`; formato, procedura e vettori come allegati tecnici.

La versione principale dei documenti è questo repository. I diagrammi delle prime stesure online compaiono qui solo come didascalia (righe *Diagram: …*).

## Storico dei documenti

| Versione | Contenuto |
| --- | --- |
| v1.0 | Prima stesura di `SPEC.md`; nome Ital8SeedTools applicato a tutti i documenti |
| v1.1 | Scelte di dettaglio confermate (D30–D34) |
| v1.2 | Decisioni nate dalle prove sulle librerie vere (D35–D43); il repository diventa la versione principale |
| v1.3 | Documenti allineati al programma (D44, D45); formato e vettori congelati |
| v1.4 | Interfaccia nuova e giochi facoltativi (D46–D60); vettori della generazione sostituiti, formato dei file invariato |
