# Ital8SeedTools

Genera, mostra, protegge, nasconde e recupera seed phrase BIP39 di 12 o 24 parole, con strumenti che funzionano offline e un formato leggibile anche senza il programma. Gli stessi strati proteggono anche file qualsiasi.

**Vuoi sapere se puoi fidarti?** [HOW-TO-VERIFY.md](HOW-TO-VERIFY.md), in inglese, dice cosa leggere, in che ordine, e come rifare il conto senza il programma.

**Non usarlo ancora con una seed vera.** Tutto è scritto e provato in automatico, ma manca il collaudo su un PC reale e da parte di un'altra persona: è la Fase 9 della [roadmap](docs/ROADMAP.md).

## Com'è fatto

| Parte | Cosa fa |
| --- | --- |
| `ital8-seed-tools` | Interfaccia: genera, protegge, recupera, stampa la ricetta. Anche dal menu delle applicazioni |
| `i8st-gen`, `i8st-show`, `i8st-wrap`, `i8st-hide`, `i8st-reveal`, `i8st-pack`, `i8st-unwrap`, `i8st-check` | Gli stessi passi da terminale, uno per comando, da collegare tra loro |
| Immagine live | Un sistema che si avvia da chiavetta, senza rete, senza swap e senza dischi interni: è il posto giusto per una seed vera |

Un backup completo è una matrioska: contenitore 7z o zip → immagine PNG con dati nascosti → strato interno cifrato → `seed.json`. **Solo lo strato interno porta sicurezza** (8 parole o un codice generati dal programma, oppure una password tua; Argon2id a 2 GiB); gli altri due scoraggiano e ingannano. Nell'interfaccia si chiamano botola, parete e cripta.

```text
src/ital8_seed_tools/
├── seed/      come nasce una seed: chi controlla parte da qui
├── layers/    come si nasconde e si riapre: cifratura, immagine, archivio, mappa
├── system/    cosa tocca del computer: controlli, file, impostazioni
├── base/      errori, testi, versione, cancellazione dei segreti
├── cli/       comandi da terminale
└── gui/       finestre e disegni: nessuna crittografia
docs/          principi, formato dei file, procedura manuale, vettori di prova
tests/         prove automatiche
vectors/       gli stessi vettori, per i programmi
crosscheck/    la seconda implementazione, in un altro linguaggio
nix/           pacchetto, immagine live, modulo NixOS, prove in macchina virtuale
dev/           attrezzi per chi sviluppa
share/         voce di menu e icona
```

## Come nasce una seed

È un viaggio per mare, a tappe. Il generatore del computer pesca subito, con la massima forza possibile. Poi, se c'è, il chip della macchina, che pesca quando lo dici tu. Poi tocca a te, se vuoi: tasti battuti a caso e dadi. Ogni tappa rafforza la chiave o la lascia com'era, mai più debole, perché le fonti si mettono in fila e la fila può solo allungarsi: serve a coprire il rischio che un generatore sia difettoso senza che nessuno se ne accorga. Abbastanza lanci di dado vero bastano da soli: 100 per 24 parole, 50 per 12.

Alla fine c'è un bivio, e il programma dice di chi ti stai fidando: dei tuoi dadi, di due generatori diversi, o di uno solo. Puoi fermarti lì e salvare le parole da te, oppure nasconderle.

## Come si nasconde

È un secondo viaggio, sotto terra, su misura: cifratura, immagine e archivio sono già scelti, e si toglie ciò che non si vuole. Per l'immagine serve una fotografia tua a colori, PNG o JPEG, meglio se mai mandata a nessuno: il programma ne usa una copia ritagliata e rimpicciolita, dove chi cerca non trova niente. Senza l'archivio intorno l'immagine va tenuta com'è: se una chat o un album in rete la converte, i dati si perdono. Si può togliere anche la cifratura, ma allora il backup è solo nascosto: il programma lo sconsiglia e lo dice.

Alla fine restano un file e la **mappa del tesoro**, che è la ricetta del backup: dice quali porte ci sono e in che ordine si aprono, ma non contiene password. Su carta può essere una mappa disegnata, una lettera scritta a macchina o un foglio semplice, in A4, A5, A6 o Letter. Si salva in PDF, si stampa dove c'è una stampante, e si può rifare in qualsiasi momento da « Stampa una mappa ».

Poi il programma dimentica tutto. Per rivedere le parole si rifà la strada al contrario, subito o un altro giorno, con il foglio delle password in mano: è anche la prova che il nascondiglio funziona.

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

## Lingua e tema

Italiano, inglese, francese, spagnolo, portoghese, tedesco e russo: si cambia con le bandiere della prima pagina, e vale finché il programma è aperto. Per fissarla si scrive `language = "en"` in cima al file delle impostazioni; le altre sigle sono `fr`, `es`, `pt`, `de`, `ru`.

Quattro temi: `scacchi-chiaro` (quello iniziale), `tavolo-chiaro`, `scacchi`, `tavolo`. Dal menu « Tema » la scelta vale finché il programma è aperto; per fissarla si scrive in `~/.config/ital8-seed-tools/settings.toml`:

```toml
[gui]
theme = "scacchi"
```

## Dentro un'altra ISO o un altro sistema NixOS

Un modulo porta il programma con la sua voce di menu, i permessi per leggere TPM e generatore hardware, e il montaggio delle chiavette. Un `flake.nix` completo, da cui prendere ciò che serve:

```nix
{
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
  inputs.ital8-seed-tools.url = "git+https://github.com/italopaesano/ital8SeedTools";
  inputs.ital8-seed-tools.inputs.nixpkgs.follows = "nixpkgs";

  outputs = { nixpkgs, ital8-seed-tools, ... }: {
    nixosConfigurations.iso = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        "${nixpkgs}/nixos/modules/installer/cd-dvd/installation-cd-graphical-gnome.nix"
        ital8-seed-tools.nixosModules.default
        ({ lib, ... }: {
          # Il programma, e il permesso di leggere il chip per l'utente della ISO.
          programs.ital8-seed-tools = { enable = true; users = [ "nixos" ]; };
          # Niente memoria copiata sul disco.
          swapDevices = lib.mkForce [ ];
          boot.kernelParams = [ "systemd.gpt_auto=0" ];
        })
      ];
    };
  };
}
```

In `users` va il nome dell'utente che apre il programma: nelle immagini d'installazione di NixOS è `nixos`. Se è sbagliato il programma parte lo stesso, ma il chip resta chiuso e lavora il solo generatore del kernel.

L'esempio è stato valutato da Nix senza errori (26/12/2026), ma quell'immagine non è stata costruita né avviata. Il modulo è provato in macchina virtuale, con un TPM simulato.

### Cosa fa il modulo

Lo stesso, scritto a mano:

```nix
security.tpm2.enable = true;                  # apre /dev/tpmrm0 al gruppo tss
users.groups.tss.members = [ "nixos" ];
users.groups.i8st-rng.members = [ "nixos" ];  # per leggere /dev/hwrng
services.udev.extraRules = ''
  KERNEL=="hw_random", SUBSYSTEM=="misc", GROUP="i8st-rng", MODE="0440"
'';
services.udisks2.enable = true;               # monta le chiavette senza essere root
```

### Cosa deve avere la macchina

| Requisito | Perché |
| --- | --- |
| TPM acceso nel BIOS (di solito `fTPM` su AMD, `PTT` su Intel) | Se è spento, nessuna configurazione lo fa comparire |
| Almeno 3 GB di memoria | La cifratura ne usa 2 |
| Secure Boot spento | Un'immagine fatta in casa non è firmata |
| Per una seed vera: niente rete, niente swap, dischi interni non montati | Il programma li controlla all'avvio e lo dice. L'esempio toglie solo la swap: [`nix/live.nix`](nix/live.nix) mostra come fare il resto |

Per controllare, dentro la ISO: `id` deve elencare `tss`, e `ls -l /dev/tpmrm0` deve mostrare quel gruppo.

### Su un PC già installato: il permesso per il chip

Quasi tutti i PC recenti hanno un generatore nel TPM, ma di norma lo legge solo l'amministratore. Se il programma dice « chip presente, ma senza permesso »:

- **Per provare, fino al riavvio:** `sudo setfacl -m u:$USER:rw /dev/tpmrm0`
- **Per sempre, su NixOS:** il modulo qui sopra, oppure `security.tpm2.enable = true;` e il gruppo `tss` tra quelli dell'utente. Poi si riavvia.

Il permesso vale per tutto il TPM, non solo per i numeri casuali.

## Su altre distribuzioni

Per ora il programma è preparato e provato solo con Nix. **Chi vuole impegnarsi a portarlo su un'altra distribuzione è il benvenuto**: niente nel codice Python dipende da NixOS. Ecco cosa serve:

| Cosa | Dettagli |
| --- | --- |
| Linux e Python 3.11 o successivo | Le librerie Python sono in [`pyproject.toml`](pyproject.toml); le versioni provate sono quelle di `flake.lock` |
| GTK 4 con i suoi file di introspezione | Solo per l'interfaccia: i comandi `i8st-*` ne fanno a meno, tranne `i8st-gen` |
| Lettura di `/dev/tpmrm0` | Di solito basta mettere l'utente nel gruppo che la distribuzione riserva al TPM, spesso `tss` |
| Lettura di `/dev/hwrng` | La regola udev scritta qui sopra e il gruppo `i8st-rng` |
| `udisks2` | Per montare le chiavette senza essere root |
| Caratteri Rubik, Libre Baskerville, PT Serif e TT2020 Style E | Facoltativi: senza, si usano quelli del sistema |
| Voce di menu e icona | Nella cartella [`share/`](share/) |

[`nix/package.nix`](nix/package.nix) è l'esempio da seguire: mostra ogni passo della preparazione. Un adattamento si considera riuscito quando passano `pytest` e `i8st-check --vettori`.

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
| `package` | Nucleo e comandi, contro i valori ufficiali di RFC, BIP39, BIP32 e SeedQR; i backup di ogni versione passata; file rovinati, dischi pieni e chiavette tolte; la procedura manuale eseguita alla lettera |
| `lint` | Errori che si vedono leggendo il codice |
| `crosscheck` | Una [seconda implementazione](crosscheck/) in Node, scritta a partire dai documenti, dà gli stessi valori e apre gli stessi backup |
| `interface` | I percorsi dell'interfaccia con tasti e clic veri, e qualcuno che preme tutto a caso; su disco finiscono solo i file scelti |
| `vm-hardware` | Generatori hardware, TPM simulato, controlli d'ambiente, chiavette |
| `vm-printing` | La ricetta stampata davvero, con il sistema di stampa |
| `vm-live` | L'immagine vera, dall'accensione allo spegnimento |
| `documents` | Hash di specifiche e allegati |

Come sono fatte le prove, e come cercare difetti nuovi: [`tests/README.md`](tests/README.md).

## Documenti

| File | Contenuto | Lingua |
| --- | --- | --- |
| `SPEC.md` | Specifiche del programma, versione 2.0 (bozza): requisiti e decisioni D1–D92 | Italiano |
| `HOW-TO-VERIFY.md` | Come controllare il programma: cosa leggere, e il conto rifatto con `openssl` | Inglese |
| `OLD_SPEC.md` | Specifiche v0, superate da `SPEC.md`, conservate come storia | Italiano |
| `docs/01 Manifesto Parte I - Le Basi.md` | Principi della generazione, corollari C1–C8 | Italiano |
| `docs/02 Manifesto Parte II - Cifratura occultamento e recupero.md` | Modello di minaccia, strati, recuperabilità, corollari C9–C18 | Italiano |
| `docs/03 Format Specification v1.md` | Formato dei file byte per byte, congelato | Inglese |
| `docs/04 Procedura di recupero manuale v1 bozza.md` | Recupero senza il programma | Italiano |
| `docs/05 Test Vectors v1.md` | Vettori di prova accettati | Inglese |
| `docs/ROADMAP.md` | Fasi dell'implementazione e loro stato | Italiano |
| `docs/PIANO-0.0.2.md`, `docs/PIANO-0.0.3.md`, `docs/PIANO-0.0.4.md`, `docs/PIANO-0.0.5.md`, `docs/PIANO-0.0.6.md` | Scalette delle versioni, con le scelte da rivedere | Italiano |
| `docs/CHANGELOG.md` | Storia delle versioni del programma | Italiano |
| `docs/LIBRERIE.md` | Commit e librerie di ogni versione, e cosa fare se un file vecchio non si apre | Italiano |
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
| v1.4 | Interfaccia nuova e giochi facoltativi (D46–D61); vettori della generazione sostituiti, formato dei file invariato |
| v1.5 | Due viaggi, bivio, ricetta come mappa del tesoro e ritorno (D62–D70); vettori della generazione sostituiti, un campo facoltativo in più nella ricetta |
| v1.6 | Cifratura che si può togliere (D64, D73), ricetta su carta in tre stili e stampa (D71, D72); nel formato, lo zip aperto e un vettore in più |
| v1.7 | Inglese, sovrascrittura su richiesta, scelta dell'immagine con anteprima, JPEG (D74–D76) |
| v1.8 | La barca aspetta un clic prima del chip, tre porte già scelte, una cartella per compito, le fonti in una fila che può solo allungarsi (D77–D80), due avvisi (D81, D82); vettori della generazione sostituiti, formato dei file invariato |
| v1.9 | Licenza GPL versione 3, suite di prove estesa, immagini che non parlano, parole negli appunti, due codici QR (D83–D90) |
| v2.0 | Sette lingue, icona nuova (D91, D92) |

## Licenza

Copyright (C) 2026 italopaesano.

Questo programma è software libero: si può usare, studiare, modificare e ridistribuire secondo la [GNU General Public License, versione 3](LICENSE). Chi ne distribuisce una versione modificata deve darne anche il codice, con la stessa licenza.

È distribuito **senza alcuna garanzia**, nella speranza che sia utile.

I caratteri tipografici (Rubik, Libre Baskerville, PT Serif, TT2020) non sono in questo repository: li aggiunge il pacchetto, e hanno la loro licenza, la OFL.
