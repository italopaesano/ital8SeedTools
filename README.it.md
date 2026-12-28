# Ital8SeedTools

*[Read in English](README.md)*

Un attrezzo per un sistema live: crea, protegge, nasconde e recupera seed phrase BIP39 di 12 o 24 parole, senza rete. Gli stessi strati proteggono qualunque altro file. Gira su Linux, in una finestra o da terminale, e parla sette lingue.

**Non usarlo ancora con una seed vera.** Tutto è scritto e provato in automatico, ma finora nessuno l'ha usato davvero: il collaudo su computer veri, e da parte di altre persone, è la Fase 9 della [roadmap](docs/ROADMAP.md). Fino ad allora, solo seed che non valgono niente.

**Puoi fidarti?** [HOW-TO-VERIFY.md](HOW-TO-VERIFY.md), in inglese, dice cosa leggere, in che ordine, e come rifare il conto senza il programma.

| | |
| --- | --- |
| ![La prima pagina](docs/images/start.png) | ![Il viaggio che crea la chiave](docs/images/sea.png) |
| ![Il nascondiglio, dietro tre porte](docs/images/hideout.png) | ![La ricetta del backup, come mappa del tesoro](docs/images/map.png) |

## Metterlo nel tuo sistema live

È fatto per questo: essere uno degli attrezzi dell'immagine NixOS di qualcun altro, nel menu e sul desktop. Lo includi tu; ecco come.

### Senza flake

Salva questo come `seed-tools.nix` e aggiungilo agli `imports` della tua configurazione:

```nix
{ pkgs, ... }:
let
  commit = "0f6d613481593ea27aeb2471923d82996f390c4c";  # 0.0.8; per una versione successiva, vedi la tabella in docs/LIBRERIE.md
  ital8-seed-tools = import (fetchGit { url = "https://github.com/italopaesano/ital8SeedTools"; rev = commit; });
in
{
  imports = [ (ital8-seed-tools { inherit pkgs commit; }).module ];

  programs.ital8-seed-tools = {
    enable = true;
    users = [ "nixos" ];  # chi apre il programma; nelle immagini di NixOS è « nixos »
    desktopIcon = true;
  };
}
```

### Con i flake

```nix
{
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
  inputs.ital8-seed-tools.url = "github:italopaesano/ital8SeedTools";
  inputs.ital8-seed-tools.inputs.nixpkgs.follows = "nixpkgs";

  outputs = { nixpkgs, ital8-seed-tools, ... }: {
    nixosConfigurations.iso = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ./il-tuo-sistema-live.nix
        ital8-seed-tools.nixosModules.default
        { programs.ital8-seed-tools = { enable = true; users = [ "nixos" ]; desktopIcon = true; }; }
      ];
    };
  };
}
```

### Cosa fa il modulo

| Opzione | Effetto |
| --- | --- |
| `enable` | Il programma, i suoi comandi e la voce di menu; i permessi per leggere il chip TPM e il generatore hardware; il montaggio delle chiavette senza essere root (`udisks2`) |
| `users` | Chi riceve quei permessi. Se un nome è sbagliato il programma funziona lo stesso, ma il chip resta chiuso: Nix avvisa mentre costruisce |
| `desktopIcon` | Il programma anche sul desktop di quegli utenti. Di norma è spento, ed è pensato per i sistemi live |

Aggiunge circa 23 MB a un'immagine che ha già un desktop. Costruirlo richiede qualche minuto, perché il pacchetto esegue le sue prove con le librerie del tuo sistema: se non vanno d'accordo col programma, lo sai prima che l'immagine esista.

### Cosa spetta a te

Il programma controlla queste cose all'avvio e le dice a chi lo usa; non cambia il tuo sistema.

| Per una seed vera | Come, in NixOS |
| --- | --- |
| Niente rete | `networking.networkmanager.enable = false;`, oppure la spegne l'utente: il programma dice quando è spenta |
| Niente swap su disco | `swapDevices = lib.mkForce [ ];` e `boot.kernelParams = [ "systemd.gpt_auto=0" ];` (la swap compressa in memoria, zram, va bene) |
| Dischi interni non montati | Non montarli in automatico |
| 3 GB di memoria | La sola cifratura ne usa 2 |
| Tastiera e lingua | Il programma segue la lingua del sistema. La tastiera conta quando si digitano le password: falla scegliere all'utente |
| Un backup che si apre anche senza il programma | `environment.systemPackages = [ pkgs._7zz pkgs.openssl pkgs.python3 ];`: è ciò che usa la [procedura manuale](docs/04%20Procedura%20di%20recupero%20manuale%20v1%20bozza.md) |

Sul computer, il TPM deve essere acceso nel BIOS (di solito `fTPM` su AMD, `PTT` su Intel). Per controllare, dentro il sistema live: `id` deve elencare `tss`, e `ls -l /dev/tpmrm0` deve mostrare quel gruppo.

Chi usa la tua immagine deve poterla controllare: pubblica il suo SHA-256.

### È provato?

Sì, a ogni versione: `nix build .#checks.x86_64-linux.vm-inclusion` accende un desktop MATE in tedesco, senza flake e senza dischi, apre il programma dal desktop, lo trova nel menu, legge il chip (simulato) e spegne la rete. La versione 0.0.7 è stata provata anche dentro l'immagine completa di un altro progetto, con NixOS 26.11: con quelle librerie tutte le sue prove sono passate.

## Provarlo subito

Serve [Nix](https://nixos.org) con i flake attivi.

```sh
nix run github:italopaesano/ital8SeedTools
```

La prima volta impiega alcuni minuti: costruisce il programma ed esegue le sue prove, un migliaio. Su un computer installato dirà che il posto non è adatto a una seed vera, e ha ragione: la rete è accesa e i dischi sono montati. Per provare va bene.

Se dice « chip presente, ma senza permesso »: `sudo setfacl -m u:$USER:rw /dev/tpmrm0` lo apre fino al riavvio. Su NixOS il modulo qui sopra lo fa per sempre.

## Come nasce una seed

È un viaggio per mare. Il generatore del computer pesca subito, con la massima forza possibile. Poi, se c'è, il chip della macchina, quando lo dici tu. Poi tocca a te, se vuoi: tasti battuti a caso e dadi. **Ogni fonte rafforza la chiave o la lascia com'era, mai più debole**, perché le fonti si mettono in fila e la fila può solo allungarsi: serve a coprire il rischio che un generatore sia difettoso senza che nessuno se ne accorga. Abbastanza lanci di dado vero bastano da soli: 100 per 24 parole, 50 per 12.

Alla fine il programma dice di chi ti stai fidando: dei tuoi dadi, di due generatori diversi, o di uno solo. Puoi fermarti lì e custodire le parole da te, oppure nasconderle.

## Come si nasconde

È un secondo viaggio, sotto terra. Un backup completo è una matrioska di tre porte: archivio 7z o zip → fotografia con dati nascosti → strato cifrato → la seed. **Solo lo strato cifrato porta sicurezza** (8 parole o un codice fatti dal programma, oppure una password tua; Argon2id con 2 GiB). Gli altri due scoraggiano e ingannano. Ciò che non vuoi si toglie.

Per l'immagine serve una fotografia tua a colori, PNG o JPEG, meglio se mai mandata a nessuno. Il programma ne usa una copia, ritagliata e rimpicciolita, dove chi cerca non trova niente; il [perché](docs/03%20Format%20Specification%20v1.md) è nella sezione 7.1 del formato.

Alla fine restano un file e la **mappa del tesoro**, che è la ricetta del backup: dice quali porte ci sono e in che ordine si aprono, ma non contiene password. Si può mettere su carta, come mappa disegnata, lettera a macchina o foglio semplice. Poi il programma dimentica tutto, e per rivedere le parole si rifà la strada al contrario, col foglio delle password in mano: è anche la prova che il nascondiglio funziona.

Il formato è [scritto byte per byte](docs/03%20Format%20Specification%20v1.md), e un backup si apre anche senza questo programma.

## Da terminale

Gli stessi passi, uno per comando; le password si digitano solo sul terminale, una alla volta.

```sh
i8st-gen --parole 24 | i8st-wrap --ricetta ricetta.md | i8st-hide --copertura foto.jpg --ricetta ricetta.md | i8st-pack --nome vacanza.png --ricetta ricetta.md -o backup.7z
i8st-unwrap --ricetta ricetta.md backup.7z | i8st-show
i8st-check --vettori     # il programma verifica se stesso
```

Ci sono `i8st-gen`, `i8st-show`, `i8st-wrap`, `i8st-hide`, `i8st-reveal`, `i8st-pack`, `i8st-unwrap` e `i8st-check`; ognuno si spiega con `--help`. Le opzioni hanno anche un nome inglese.

## Lingua e tema

Italiano, inglese, francese, spagnolo, portoghese, tedesco e russo: il programma parte nella lingua del sistema, e le bandiere della prima pagina la cambiano. I temi sono quattro, nel menu della finestra. Per fissarli, in `~/.config/ital8-seed-tools/settings.toml`, oppure in `/etc/xdg/ital8-seed-tools/settings.toml` per tutti:

```toml
language = "it"     # it, en, fr, es, pt, de, ru

[gui]
theme = "scacchi"   # scacchi-chiaro, tavolo-chiaro, scacchi, tavolo
```

Le traduzioni in francese, spagnolo, portoghese, tedesco e russo aspettano la lettura di chi parla quelle lingue: le correzioni sono benvenute.

## Su altre distribuzioni

Per ora è preparato e provato solo con Nix, ma niente nel codice Python ne dipende. **Chi vuole portarlo su un'altra distribuzione è benvenuto.** Ecco cosa serve:

| Cosa | Dettagli |
| --- | --- |
| Linux e Python 3.11 o successivo | Le librerie Python sono in [`pyproject.toml`](pyproject.toml); le versioni provate in [`docs/LIBRERIE.md`](docs/LIBRERIE.md) |
| GTK 4 con i suoi file di introspezione | Solo per la finestra: i comandi `i8st-*` ne fanno a meno, tranne `i8st-gen` |
| Lettura di `/dev/tpmrm0` | Di solito basta mettere l'utente nel gruppo riservato al TPM, spesso `tss` |
| Lettura di `/dev/hwrng` | La regola udev in [`nix/module.nix`](nix/module.nix), e il gruppo `i8st-rng` |
| `udisks2` | Per montare le chiavette senza essere root |
| Caratteri Rubik, Libre Baskerville, PT Serif e TT2020 Style E | Facoltativi: senza, si usano quelli del sistema |
| Voce di menu e icona | In [`share/`](share/) |

[`nix/package.nix`](nix/package.nix) è l'esempio da seguire. Un adattamento è riuscito quando passano `pytest` e `i8st-check --vettori`.

## Come è verificato

`nix flake check` esegue tutto; le prove in macchina virtuale richiedono KVM.

| Prova | Cosa dimostra |
| --- | --- |
| `package` | Nucleo e comandi, contro i valori ufficiali di RFC, BIP39, BIP32 e SeedQR; i backup di ogni versione passata; file rovinati, dischi pieni e chiavette tolte; la procedura manuale eseguita alla lettera |
| `crosscheck` | Una [seconda implementazione](crosscheck/) in un altro linguaggio, scritta dai documenti, dà gli stessi valori e apre gli stessi backup |
| `interface` | I percorsi, con tasti e clic veri, e qualcuno che preme tutto a caso; su disco finiscono solo i file scelti |
| `vm-inclusion` | Il programma dentro il sistema live di qualcun altro |
| `vm-hardware` | Generatori hardware, TPM simulato, controlli sul computer, chiavette |
| `vm-printing` | La ricetta stampata davvero |
| `lint`, `documents`, `libraries` | Errori che si vedono leggendo, hash dei documenti, versioni delle librerie |

Come sono fatte le prove, e come cercare difetti nuovi: [`tests/README.md`](tests/README.md).

**Hai trovato un problema di sicurezza?** [SECURITY.md](SECURITY.md) dice come segnalarlo senza renderlo pubblico.

## Dove sta cosa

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
crosscheck/    la seconda implementazione
nix/           pacchetto, modulo, prove in macchina virtuale
dev/           attrezzi per chi sviluppa
share/         voce di menu e icona
```

| Documento | Contenuto | Lingua |
| --- | --- | --- |
| [`HOW-TO-VERIFY.md`](HOW-TO-VERIFY.md) | Come controllare il programma: cosa leggere, e il conto rifatto con `openssl` | Inglese |
| [`docs/01`](docs/01%20Manifesto%20Parte%20I%20-%20Le%20Basi.md) e [`docs/02`](docs/02%20Manifesto%20Parte%20II%20-%20Cifratura%20occultamento%20e%20recupero.md) | I principi: generazione, modello di minaccia, strati | Italiano |
| [`SPEC.md`](SPEC.md) | Requisiti e decisioni | Italiano |
| [`docs/03 Format Specification v1.md`](docs/03%20Format%20Specification%20v1.md) | I file, byte per byte; congelato | Inglese |
| [`docs/04`](docs/04%20Procedura%20di%20recupero%20manuale%20v1%20bozza.md) | Recupero senza il programma | Italiano |
| [`docs/05 Test Vectors v1.md`](docs/05%20Test%20Vectors%20v1.md) | Vettori di prova accettati | Inglese |
| [`docs/CHANGELOG.md`](docs/CHANGELOG.md), [`docs/ROADMAP.md`](docs/ROADMAP.md), [`docs/LIBRERIE.md`](docs/LIBRERIE.md) | Versioni, fasi, e le librerie di ogni versione | Italiano |

`docs/PIANO-*.md` sono le scalette di ogni versione, e `OLD_SPEC.md` la prima specifica, conservata come storia. `sha256sum -c SHA256SUMS` controlla le specifiche.

C'è anche un'immagine avviabile con questo solo programma. Funziona, ma è messa da parte e non si sviluppa: `nix build .#live`, e [`nix/live/`](nix/live/).

## Licenza

Copyright (C) 2026 italopaesano.

Questo programma è software libero: si può usare, studiare, modificare e ridistribuire secondo la [GNU General Public License, versione 3](LICENSE). Chi ne distribuisce una versione modificata deve darne anche il codice, con la stessa licenza. È distribuito **senza alcuna garanzia**, nella speranza che sia utile.

I caratteri tipografici (Rubik, Libre Baskerville, PT Serif, TT2020) non sono in questo repository: li aggiunge il pacchetto, con la loro licenza, la OFL.
