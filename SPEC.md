# Ital8SeedTools — Specifiche

Versione 2.1 (bozza) · 28/12/2026 · sostituisce `OLD_SPEC.md` (Specifiche v0)

Questo documento è la base dell'implementazione: chi scrive il codice non deve più prendere decisioni di progetto. Ogni requisito ha un identificativo e rimanda al principio, alla premessa (P1–P3) o al corollario (C1–C18) da cui discende.

## 0. Documenti collegati e precedenza

| Documento | Ruolo | Lingua |
| --- | --- | --- |
| [Manifesto — Parte I: Le Basi](docs/01%20Manifesto%20Parte%20I%20-%20Le%20Basi.md) | Principi della generazione, premesse P1–P3, corollari C1–C8 | Italiano |
| [Manifesto — Parte II](docs/02%20Manifesto%20Parte%20II%20-%20Cifratura%20occultamento%20e%20recupero.md) | Modello di minaccia, strati, recuperabilità, corollari C9–C18 | Italiano |
| [Format Specification v1](docs/03%20Format%20Specification%20v1.md) | Formato dei file, byte per byte | Inglese |
| [Procedura di recupero manuale](docs/04%20Procedura%20di%20recupero%20manuale%20v1%20bozza.md) | Recupero senza il programma | Italiano |
| [Test Vectors v1](docs/05%20Test%20Vectors%20v1.md) | Ingressi noti e uscite attese | Inglese |
| [Roadmap](docs/ROADMAP.md) | Fasi dell'implementazione e loro stato | Italiano |
| `OLD_SPEC.md` | Specifiche v0, conservate come storia, non vincolanti | Italiano |

Precedenza: per tutto ciò che riguarda i byte dei file prevale la Format Specification; per il resto prevale questo documento. Il manifesto prevale su entrambi: un requisito che lo contraddice è un errore da correggere. La versione principale di tutti i documenti è questo repository (D39).

Convenzioni di scrittura: "deve" indica un obbligo, "dovrebbe" una raccomandazione, "può" una facoltà. Identificatori, nomi dei comandi e codice sono in inglese; testi e messaggi per l'utente sono in sette lingue (D74, D91).

## 1. Ambito

Ital8SeedTools genera, mostra, protegge, nasconde e recupera seed phrase BIP39 di 12 o 24 parole, e protegge anche file qualsiasi con gli stessi strati.

- Sistema: Linux in generale; un sistema live NixOS costruito dal flake del progetto è l'ambiente raccomandato. Su un sistema installato il programma funziona, ma i controlli d'ambiente produrranno avvisi (sezione 4).
- Fuori ambito nella versione 1: passphrase BIP39, derivazione di indirizzi, suddivisione in quote (SLIP-39), stampa di parole e password, conservazione fisica dei supporti, protezione dalla coercizione.

## 2. Nomi e identificatori (D8)

Questi valori finiscono dentro i file prodotti: cambiarli significa cambiare formato. Fanno eccezione le etichette della generazione, che servono solo a ripetere il calcolo da record noti: sono passate tutte a `v4` insieme alla raccolta di 6.4 (D80), mentre il formato dei file è rimasto 1.

| Uso | Valore |
| --- | --- |
| Nome di presentazione | Ital8SeedTools |
| Nome tecnico (flake, pacchetto, `program.name`) | `ital8-seed-tools` |
| Pacchetto Python | `ital8_seed_tools` |
| Firma della busta | `I8ST` (byte `49 38 53 54`) |
| Prefisso dei comandi | `i8st-` |
| Etichetta della raccolta, per una seed | `ital8-seed-tools/v4/seed` |
| Scopi della seed | `ital8-seed-tools/v4/bip39/12` e `ital8-seed-tools/v4/bip39/24` |
| Scopi della password interna | `ital8-seed-tools/v4/password/words` per le 8 parole, `ital8-seed-tools/v4/password/code` per il codice |
| Etichetta della raccolta, per la sola password | `ital8-seed-tools/v4/password` |
| Etichetta del blocco della ricetta | `ital8-seed-tools-recipe` |
| Cartella delle impostazioni | `$XDG_CONFIG_HOME/ital8-seed-tools/` (di norma `~/.config/ital8-seed-tools/`) |
| Gruppo per `/dev/hwrng` | `i8st-rng` |

## 3. Architettura

Tre livelli, tutti sullo stesso nucleo.

- **Libreria `ital8_seed_tools`**, senza dipendenze da GTK. Contiene tutta la logica crittografica e di formato. Ogni modulo del nucleo resta sotto le 200 righe (C1).
- **Interfaccia GTK4**, comando `ital8-seed-tools`: l'ingresso principale, anche dal menu delle applicazioni. Chiama la libreria direttamente, non i comandi.
- **Comandi da terminale** `i8st-*`: involucri sottili sulla libreria, per usi componibili (C16).

### 3.1 Moduli della libreria

Una cartella per compito (D79). Chi vuole controllare come nasce una seed legge solo `seed/`, con la guida `HOW-TO-VERIFY.md`. Ogni cartella importa solo quelle indicate, e una prova lo verifica; `gui` e `cli` possono importarle tutte, nessuna importa loro.

| Cartella | Contenuto | Importa |
| --- | --- | --- |
| `seed/` | Come nasce una seed | `base` |
| `layers/` | Come si nasconde e si riapre | `seed`, `base` |
| `system/` | Cosa tocca del computer | `seed`, `base` |
| `base/` | Errori, testi, versione, cancellazione dei segreti | nessuna |

| Modulo | Compito |
| --- | --- |
| `seed/sources` | Kernel, `/dev/hwrng`, TPM, dado virtuale (sezione 6.3) |
| `seed/tpm` | Comando TPM2_GetRandom su `/dev/tpmrm0` (sezione 6.3.1) |
| `seed/records` | Cosa contiene ogni record, byte per byte (sezione 6.4) |
| `seed/pool` | La raccolta: si aggiunge e basta, e alla fine diventa una chiave (sezione 6.4) |
| `seed/generation` | Sessione di generazione: quali record, e in che ordine (sezione 6.1) |
| `seed/extract` | Dalla raccolta alle parole (sezione 6.5) |
| `seed/password` | Password interna: 8 parole, codice o scelta dall'utente (sezione 7.1.1) |
| `seed/assurance` | Di chi ci si fida, e quanti lanci di dado mancano (sezione 6.6) |
| `layers/kdf` | Argon2id e scrypt (sezione 7.1) |
| `layers/envelope` | Busta: firma, intestazione JSON canonica, contenuto (Format §4) |
| `layers/wrap` | Strato interno wrap-c con 7z in memoria (Format §5) |
| `layers/archive` | Archivi con una sola voce, in memoria: 7z e zip cifrati, zip aperto |
| `layers/limits` | `py7zr` con un limite ai numeri che trova negli archivi (R-REC-6) |
| `layers/stego` | Steganografia: metodo lsb-perm versione 2 su PNG (Format §7) |
| `layers/cover` | L'immagine scelta, e la sua copia ritagliata e rimpicciolita a caso (R-STEGO-7) |
| `layers/coins` | Arrotondamento con la moneta: dove si nasconde un bit senza lasciare tracce (R-STEGO-3) |
| `layers/png` | Lettura e scrittura delle immagini che nascondono qualcosa, con controlli severi |
| `layers/pack` | Contenitore esterno 7z o zip, e zip aperto per il contenuto non cifrato (Format §8) |
| `layers/chain` | Costruzione della catena di strati, dall'interno verso l'esterno (sezione 7.5) |
| `layers/opening` | Apertura della catena, dall'esterno verso l'interno (sezione 7.4) |
| `layers/recipe` | Ricetta: blocco JSON e parte leggibile (sezione 10) |
| `layers/seedfile` | `seed.json` (Format §6) |
| `layers/fingerprint` | Fingerprint BIP32 (D35) |
| `layers/detect` | Riconoscimento degli strati dalla firma iniziale |
| `layers/canonical_json` | JSON canonico (Format §2) |
| `system/envcheck` | Controlli d'ambiente (sezione 4.1) |
| `system/outfile` | L'unico punto che scrive file: su uno esistente solo se richiesto, sempre riletti (R-PROVA-2) |
| `system/settings` | Lettura di `settings.toml` (sezione 5) |
| `base/errors` | Errori previsti e loro codice d'uscita (R-CLI-6) |
| `base/messages` | Tutti i testi per l'utente, in un solo punto, per una futura traduzione |
| `base/secret_buffer` | `bytearray` dei segreti e loro sovrascrittura (non `secrets`, nome già usato dalla libreria standard) |
| `base/buildinfo` | Versione, commit e hash di `flake.lock` fissati alla costruzione |

I comandi stanno nel sottopacchetto `cli`, l'interfaccia in `gui`. In `gui` c'è anche `estimate`, la stima che incoraggia a continuare i giochi: fuori da lì nessuno la legge (R-STIMA-1).

### 3.2 Dipendenze

- **R-DEP-1.** Python 3.11 o successivo (`tomllib`, `hashlib`, `hmac`, `secrets`, `os.getrandom` sono nella libreria standard).
- **R-DEP-2.** Librerie esterne, tutte fissate da `flake.lock`: PyGObject con GTK4 (interfaccia), `mnemonic` di Trezor (BIP39), `py7zr` (7z), `argon2-cffi` (Argon2id), `cryptography` (scrypt, D21; ChaCha20; curva secp256k1 per il fingerprint, D35), `Pillow` (PNG), `segno` (SeedQR), `pyzipper` (zip cifrato, D31).
- **R-DEP-3.** `hashlib.scrypt` non si usa: non accetta un limite di memoria di 2^31 byte o più, quindi non calcola i parametri predefiniti (verificato il 19/12/2026).
- **R-DEP-5.** I caratteri dei temi e dei fogli, Rubik, Libre Baskerville, PT Serif (per il russo) e TT2020 Style E (licenza OFL), stanno in una cartella di sola lettura che solo il programma guarda; se manca, si usano quelli del sistema.
- **R-DEP-4.** Nessun programma esterno viene avviato durante il funzionamento normale: nessuna password passa mai a un altro processo (C6).

## 4. Ambiente di esecuzione

### 4.1 Controlli all'avvio

- **R-AMB-1.** All'avvio di interfaccia e comandi si controllano:
  1. interfacce di rete attive oltre a `lo` (`/sys/class/net/*/operstate`);
  2. swap attiva (`/proc/swaps`); quella compressa in memoria (zram) conta solo se dietro ha un disco;
  3. file system di dischi interni montati (`/proc/self/mountinfo`, escluso il supporto da cui gira il sistema live), compresi quelli di ZFS e di bcachefs, che non indicano un disco nel modo solito;
  4. un chip generatore leggibile dall'utente: `/dev/hwrng`, se nel kernel c'è un generatore registrato, oppure `/dev/tpmrm0`. Ne basta uno: per i TPM dentro i processori AMD il kernel spegne di proposito il primo (verificato il 25/12/2026). Se il chip c'è ma è chiuso all'utente, lo si dice, insieme al comando per aprirlo fino al riavvio.
- **R-AMB-2.** Se qualche controllo fallisce, il programma lo dice alla prima azione e chiede una sola conferma (D6): in mezzo alla finestra nell'interfaccia, col motivo scritto accanto (R-GUI-14), sul terminale nei comandi. Con un sistema installato i primi tre falliscono quasi sempre: l'avviso lo spiega. L'esito resta visibile in fondo alla finestra per tutta la sessione e si aggiorna da solo.

### 4.2 Regole su disco, memoria e segreti

- **R-AMB-3.** Il programma scrive su disco solo i file d'uscita scelti dall'utente (backup e ricetta). Nessun file temporaneo, nessun log, nessun uso degli appunti per i segreti, tranne le parole della seed quando lo chiede l'utente (R-EST-6). Tutti i passaggi intermedi, 7z compreso, avvengono in memoria (`io.BytesIO`). GTK, Mesa e fontconfig scrivono da soli cache in `~/.cache`: prima di avviare l'interfaccia si indicano cartelle che non possono esistere (verificato il 23/12/2026). Il catalogo dei caratteri del programma è già pronto nel pacchetto, così fontconfig non deve scriverlo e non protesta sul terminale. Anche il salvataggio della memoria dopo un errore (core dump) è disattivato. L'unica eccezione la chiede l'utente: chi stampa la ricetta la affida al sistema di stampa, che ne conserva una copia (verificato il 25/12/2026), e la pagina lo dice. Parole e password non si stampano mai.
- **R-AMB-5.** I segreti propri del programma stanno in `bytearray` e vengono sovrascritti a fine sessione.
- **R-AMB-5a.** Limite dichiarato: oggetti immutabili di Python e testi dei widget GTK non si possono sovrascrivere. La protezione reale è lo spegnimento del sistema live; per questo, a fine sessione, l'interfaccia invita a spegnere.

### 4.3 Accesso ai generatori hardware (D5)

- **R-AMB-6.** Il programma gira come utente normale, mai come root. `/dev/hwrng` è leggibile dal gruppo `i8st-rng` tramite regola udev; `/dev/tpmrm0` dal gruppo `tss`. Sul sistema live l'utente appartiene a entrambi; su un altro sistema NixOS ci pensa il modulo del progetto, per gli utenti che gli si indicano (R-AMB-10); altrove decide l'amministratore.

### 4.4 Dentro un sistema live

Il programma è un attrezzo da mettere nel sistema live di qualcun altro (D94): è quel sistema che lo include, e il progetto fornisce il modulo e le istruzioni. Tastiera, lingua, rete e desktop li decide chi fa il sistema.

- **R-AMB-10.** Il modulo NixOS `programs.ital8-seed-tools` porta programma, permessi e montaggio delle chiavette (D57); il pacchetto contiene voce di menu e icona. Con `desktopIcon` il programma compare anche sul desktop degli utenti indicati. Un utente indicato che non esiste produce un avviso mentre si costruisce: sul sistema acceso nessuno se ne accorgerebbe. Il modulo si usa con i flake (`nixosModules.default`) e senza (`default.nix`). Uscendo si torna al desktop.
- **R-AMB-7.** Il progetto conserva anche una sua immagine live, che contiene solo il programma. È ferma: si costruisce e si prova solo a richiesta (`nix/live/`), e non fa parte della verifica automatica. Ha: programma e dipendenze inclusi; rete disattivata nella configurazione; nessuna swap; nessun montaggio automatico dei dischi interni; regola udev per `/dev/hwrng`; `security.tpm2.enable` attivo; impostazioni predefinite in `/etc/xdg/ital8-seed-tools/settings.toml`; avvio diretto nel programma, con `cage` come unico ambiente grafico (D40); alla chiusura, un terminale con la guida, da cui il comando `i8st` riapre il programma (D51); montaggio delle sole chiavette di destinazione, richiesto dall'utente dentro il programma; tastiera italiana; firmware delle sole schede video; driver Wi-Fi e Bluetooth bloccati; gli strumenti della procedura manuale e un wallet offline (D44), anche da un secondo terminale (Ctrl+Alt+F2) mentre il programma è aperto. Servono 3 GB di memoria con i parametri predefiniti (misurato il 23/12/2026); con meno, il programma lo dichiara e propone parametri più leggeri.
- **R-AMB-8.** Raccomandazioni d'uso, non verificabili dal programma: macchina dedicata, scheda wireless rimossa o disattivata dal firmware, chiavetta live protetta da scrittura, nessuna periferica oltre a questa e alle chiavette di destinazione di backup e ricetta.
- **R-AMB-9.** L'hash SHA-256 dell'immagine da cui si parte, qualunque sia, si annota quando la si costruisce e si confronta prima di ogni uso.

## 5. Impostazioni

- **R-SET-1.** File TOML, letto con `tomllib`; il programma non lo scrive mai. Ordine di ricerca: `$XDG_CONFIG_HOME/ital8-seed-tools/settings.toml`, poi `/etc/xdg/ital8-seed-tools/settings.toml`, poi i valori predefiniti.
- **R-SET-2.** Il file non contiene mai segreti.
- **R-SET-3.** Nessuna impostazione può allentare un limite del formato: può solo renderlo più severo.
- **R-SET-4.** Chiavi della versione 1:

| Chiave | Tipo | Predefinito | Effetto |
| --- | --- | --- | --- |
| `gui.theme` | `scacchi-chiaro`, `tavolo-chiaro`, `scacchi`, `tavolo` | `scacchi-chiaro` | Tema all'apertura dell'interfaccia (R-GUI-7) |
| `stego.min_pixels` | intero ≥ 0 | 0 | Numero minimo di pixel dell'immagine scelta, in aggiunta a quelli che servono al contenuto (D24) |
| `language` | `it`, `en`, `fr`, `es`, `pt`, `de`, `ru` | quella del sistema | Lingua dell'interfaccia, dei comandi e delle ricette (R-GUI-13); va scritta in cima al file, prima delle sezioni |

- **R-SET-5.** Una chiave sconosciuta o un valore non valido producono un avviso e si ignorano.

## 6. Generazione

### 6.1 Flusso

Prima pescano i generatori, poi arrivano due giochi, tutti e due facoltativi, poi un'ultima lettura; ogni fase entra nella raccolta come record separato (principio fondamentale, P2).

| Fase | Contenuto |
| --- | --- |
| F0 Avvio | Controlli d'ambiente, rilevamento della sorgente di G2 e G3 |
| G1 Kernel | `os.getrandom(32)` |
| G2 Hardware | `/dev/hwrng`, poi TPM, poi kernel (D22), quando lo dice l'utente (R-GEN-4) |
| F1 Tasti | Tasti battuti a caso, o una frase, con i loro tempi |
| F3 Dadi | Lanci di dadi veri e di dadi virtuali, quanti se ne vogliono |
| G3 Hardware | Nuova lettura dalla stessa sorgente di G2 |

La fase F2, le caselle da toccare, è stata tolta con la versione 0.0.3 (D62); i nomi delle altre non cambiano.

- **R-GEN-1.** Le parole sono 24; alla fine, dopo G3, se ne possono scegliere 12, e si può cambiare idea finché le parole non sono state viste: le due seed nascono da scopi diversi (R-EST-0, D49).
- **R-GEN-2.** I tempi si leggono con `time.monotonic_ns()` dentro il gestore di ogni evento; si registra anche il tempo dell'evento fornito da GTK, in millisecondi.
- **R-GEN-3.** Ogni gioco si può giocare, far giocare al computer o saltare; dalla mappa si può andare subito al forziere, saltando ciò che manca (D53). Basta una mossa dell'utente (un tasto, un lancio) perché il gioco sia suo: contano solo le sue mosse, anche se poi lascia finire il computer. In questo i dadi veri e quelli virtuali sono due giochi distinti. Non c'è mai un minimo; lo schermo dice che più si gioca, meglio è.
- **R-GEN-4.** Dopo G1 il programma si ferma: G2 si legge solo quando l'utente manda avanti la barca (D77). Il momento del clic entra così nel record di G2, con i tempi di prima e dopo la lettura, senza cambiare il formato dei record. Non è una misura: il suo credito è 0, come per ogni tempo umano (6.6). Il chip non si può saltare, e se manca al suo posto si rilegge il kernel, dopo il clic successivo.

### 6.2 Giochi

- **R-F1-1.** Tasti: si registra ogni pressione e ogni rilascio, Invio, Tab e Cancella compresi, e a parte i caratteri prodotti, nell'ordine in cui sono stati battuti. Non si compone un testo e non si incolla. Lo schermo dice che i tasti a caso vanno meglio di una frase (D47). Entrano tutti, senza un limite: niente viene mai tagliato.
- **R-F3-1.** Dadi veri e dadi virtuali si possono usare insieme, nella quantità che si vuole: fino a 999 lanci veri e 99 virtuali (D52). Il valore di un dado virtuale viene dal kernel (campionamento a rifiuto da 1 a 6): conta solo il tempo del clic.
- **R-F3-2.** I lanci veri si inseriscono con sei pulsanti o con i tasti da 1 a 6. Lo schermo dice quanti ne mancano perché bastino da soli (6.6) e consiglia dadi da casinò, anche più d'uno alla volta.
- **R-F3-3.** Finché nessuna parola è stata mostrata si può tornare ai dadi. Quello che è già entrato resta: si aggiungono altri tre record, con tutti i lanci visti fin lì e una nuova lettura di G3. Ogni lancio vero conta una volta sola. Quando compaiono le parole, o quando si ricava la password interna, la raccolta si chiude: una seed già vista non può più cambiare.

### 6.3 Sorgenti dei generatori

- **R-G-1.** G1 legge 32 byte con `os.getrandom(32)`, chiamata bloccante finché il generatore del kernel non è inizializzato.
- **R-G-2.** G2 e G3 usano la prima sorgente disponibile, rilevata in F0 (D22):
  1. `/dev/hwrng`, se `rng_current` indica un generatore: etichetta `G2-hwrng` / `G3-hwrng`;
  2. TPM letto direttamente su `/dev/tpmrm0` (6.3.1): etichetta `G2-tpm` / `G3-tpm`;
  3. kernel, `os.getrandom(32)`: etichetta `G2-kernel` / `G3-kernel`, credito 0.
- **R-G-3.** Se la sorgente scelta fallisce durante la lettura, si passa alla successiva e lo si dichiara. Lo schermo mostra sempre la sorgente usata.

#### 6.3.1 Lettura diretta del TPM (D28)

- **R-TPM-1.** Dispositivo `/dev/tpmrm0` (gestore di risorse del kernel); `/dev/tpm0` non si usa.
- **R-TPM-2.** Comando TPM2_GetRandom, 12 byte:

| Campo | Byte | Valore |
| --- | --- | --- |
| tag | 2 | `80 01` (TPM_ST_NO_SESSIONS) |
| commandSize | 4 | `00 00 00 0C` |
| commandCode | 4 | `00 00 01 7B` (TPM_CC_GetRandom) |
| bytesRequested | 2 | numero di byte ancora mancanti, al massimo `00 20` |

- **R-TPM-3.** Risposta: tag (2 byte), responseSize (4), responseCode (4), poi, se il codice è 0, una lunghezza (2) seguita da quel numero di byte casuali. Si verificano tag, lunghezza totale e coerenza delle lunghezze.
- **R-TPM-4.** Il TPM può restituire meno byte di quelli chiesti: la richiesta si ripete finché non se ne hanno 32.
- **R-TPM-5.** Codici di riprova: `0x922` (RETRY), `0x908` (YIELDED), `0x90A` (TESTING). Per questi si riprova fino a 3 volte; per qualsiasi altro codice diverso da 0, o per un errore di lettura, si ricade sul kernel (R-G-3).
- **R-TPM-6.** Implementazione propria, senza librerie né programmi esterni.

### 6.4 Raccolta delle fonti

```text
record   = lunghezza etichetta (1 byte) ‖ etichetta ASCII
         ‖ lunghezza dati (8 byte, big-endian) ‖ dati

raccolta = record₁ ‖ record₂ ‖ … ‖ recordₙ

chiave   = HMAC-SHA-256(chiave = "ital8-seed-tools/v4/seed", msg = raccolta)
```

Le fonti si mettono in fila, intere, e la fila può solo allungarsi (D80). La `chiave` si calcola una volta sola, alla fine: è la prima metà di HKDF, l'Extract dell'RFC 5869, con l'etichetta al posto del sale.

**Perché l'imprevedibilità non può diminuire.** Chi non conosce uno dei record non conosce la fila. Indovinare la fila è quindi difficile almeno quanto indovinare il suo record più difficile, qualunque cosa siano gli altri: rotti, ripetuti, noti a tutti. È vero anche quando le fonti dipendono l'una dall'altra, e non chiede ipotesi sull'hash. L'unico punto che ne chiede una è la riduzione finale: se nella fila c'è più di quanto una chiave può contenere, si resta al tetto di 256 bit.

- **R-ACC-0.** Dalla raccolta non si toglie, non si accorcia e non si sostituisce niente. Una prova controlla che nel codice non esista il modo di farlo, e un'altra che ogni byte di ogni fonte cambi il risultato. Come rifare il controllo a mano: `HOW-TO-VERIFY.md`.
- **R-ACC-1.** Interi a larghezza fissa e big-endian; numeri con la virgola in IEEE-754 a 64 bit, big-endian; testo in UTF-8.
- **R-ACC-2.** Entrano sempre sette record, in quest'ordine, e altri tre, dal 5 al 7, ogni volta che si torna ai dadi (R-F3-3); l'etichetta dichiara la sorgente usata davvero e chi ha giocato.
- **R-ACC-3.** Le etichette dei giochi (quelle che iniziano con F) sono scritte così come nella tabella quando ha giocato l'utente. Se ha giocato il computer finiscono con `-computer`, per esempio `F1-testo-computer`, e i dati di ognuno di quei record sono 32 byte del kernel, letti apposta. Se il gioco è stato saltato finiscono con `-saltato`, e i dati sono vuoti (lunghezza 0). I record di uno stesso gioco hanno sempre lo stesso suffisso. Il 5 e il 6 sono due giochi distinti: il computer può giocare solo il 6, anche dopo dei lanci veri dell'utente.

| Ordine | Etichetta | Dati, per ogni elemento |
| --- | --- | --- |
| 1 | `G1-kernel` | 32 byte, tempo prima (8), tempo dopo (8) |
| 2 | `G2-hwrng`, `G2-tpm` o `G2-kernel` | 32 byte, tempo prima (8), tempo dopo (8) |
| 3 | `F1-testo` | Caratteri prodotti dai tasti, in ordine, UTF-8 |
| 4 | `F1-tasti` | tipo (1: 1 = pressione, 2 = rilascio), codice tasto (4), tempo ns (8), tempo GTK ms (4) |
| 5 | `F3-dadi` | valore (1), tempo ns (8), per ogni lancio di dado vero |
| 6 | `F3-dadi-virtuali` | valore (1), tempo ns (8), per ogni lancio virtuale |
| 7 | `G3-hwrng`, `G3-tpm` o `G3-kernel` | 32 byte, tempo prima (8), tempo dopo (8) |

### 6.5 Estrazione

```text
entropia = HKDF-Expand(PRK = chiave, info = "ital8-seed-tools/v4/bip39/12", L = 16 byte)   per 12 parole
           HKDF-Expand(PRK = chiave, info = "ital8-seed-tools/v4/bip39/24", L = 32 byte)   per 24 parole
parole   = BIP39, lista inglese, da entropia
```

È la seconda metà di HKDF. Messe insieme, 6.4 e 6.5 sono `HKDF(salt = etichetta, IKM = raccolta, info = scopo, L)` con SHA-256, senza altre parti: qualunque programma che abbia HKDF dà lo stesso risultato.

- **R-EST-0.** I due scopi rendono indipendenti le due seed: conoscere le 12 parole non dice nulla delle 24, e viceversa. Per questo la lunghezza si può scegliere per ultima, e si può cambiare idea.

### 6.6 Conteggio prudente e fiducia

L'entropia non si misura dal risultato: si conta per costruzione.

| Fonte | Credito prudente | Motivo |
| --- | --- | --- |
| G1, kernel | 256 bit | Fonte primaria |
| G2 e G3, `/dev/hwrng` | 256 bit, una volta sola | Origine fisica diversa dal kernel; due letture della stessa sorgente contano come una (P1) |
| G2 e G3, TPM letto direttamente | 256 bit, una volta sola | Indipendente dallo stato del kernel, ma firmware chiuso sullo stesso chip della CPU: P1 soddisfatta solo in parte, e lo schermo lo dichiara |
| G2 e G3, kernel di riserva | 0 bit | Stessa fonte di G1 |
| Dadi veri | 2,58 bit a lancio | log₂ 6, supponendo dadi equilibrati |
| Dadi virtuali | 0 bit | Generati dal kernel |
| Tasti e loro tempi | 0 bit | Input umano, non misurabile |

Obiettivo T: 128 bit per 12 parole, 256 per 24, 88 per le 8 parole della password interna e 90 per il codice. I dadi veri lo raggiungono da soli con 50 lanci (129,2 bit), 100 (258,5) e 35 (90,5).

| Di chi ci si fida | Condizione | Fonti forti indipendenti |
| --- | --- | --- |
| Dei propri dadi | Dadi veri con credito ≥ T | Almeno due, di cui una esterna al computer (C3) |
| Di due generatori | Kernel e generatore hardware (`/dev/hwrng` o TPM), dadi veri sotto T | Due, entrambe interne al computer |
| Del generatore del computer | Solo kernel, dadi veri sotto T | Una |

- **R-CON-1.** Al bivio, prima di mostrare o nascondere le parole, una frase dice di chi ci si fida secondo la tabella, quanti lanci di dado vero mancano per dipendere solo dai dadi, e chi ha giocato ogni gioco.
- **R-CON-2.** È un'informazione, non un esame: nessun livello e nessuna conferma (D54). C3 chiede una fonte esterna al computer: il programma non la impone, dice quando manca.
- **R-STIMA-1.** Durante i giochi una stima in bit incoraggia a continuare. Non è una misura: non entra nella frase di R-CON-1 né in alcuna decisione del programma, e sullo schermo è disegnata in modo diverso dai lanci di dado vero, che si contano (D48). Regola: un tasto diverso dal precedente vale 1 bit per il tempo, più 1 per il carattere se quella coppia di tasti è comparsa al massimo due volte, mentre un tasto ripetuto o tenuto premuto vale 0. I lanci virtuali non entrano nella stima: sullo schermo si vede quanti sono, e che li ha fatti il computer.

### 6.7 Presentazione e controllo

- **R-EST-1.** Le parole, numerate e in caratteri grandi, sono coperte finché non si chiede di scoprirle; al loro posto si può vedere un codice QR, di due tipi a scelta: un SeedQR Standard, cioè un QR numerico con gli indici BIP39 delle parole (da 0) scritti su 4 cifre ciascuno, come nella specifica SeedSigner; oppure le parole stesse, separate da spazi. Accanto al codice c'è scritto che cosa contiene. Parole e QR hanno ciascuno il suo pulsante, presenti da subito. Si ricoprono da soli alla fine di un conto alla rovescia, scritto in un angolo e senza suoni: 60 secondi per le parole e per le password, 10 per il QR. Un pulsante porta il conto a 120 secondi; un altro ricopre subito. Si possono rivedere finché non si finisce (D7). Lo schermo avvisa di non fotografare il QR con un dispositivo connesso.
- **R-EST-2.** Il controllo della trascrizione è facoltativo (D50): tre parole in posizioni scelte con byte del kernel, oppure tutte. L'esito dice quali parole non coincidono.
- **R-EST-3.** Dal controllo si torna sempre alle parole, che si possono rivedere e ricontrollare quante volte si vuole.
- **R-EST-4.** Quando si esce o si finisce si sovrascrivono i `bytearray` dei segreti. La pagina finale ricorda che solo lo spegnimento cancella tutta la memoria; il programma non spegne il computer (D51).
- **R-EST-5.** Insieme alle parole, e nella pagina finale, compare il fingerprint della chiave principale BIP32, 8 caratteri esadecimali, calcolato senza passphrase (D3, D35).
- **R-EST-6.** Un pulsante copia le parole della seed negli appunti, anche senza mostrarle, per 60 secondi (D87). Gli appunti sono di tutti i programmi, e il sistema li fa sopravvivere al programma da cui venivano: GNOME ne tiene una copia dal primo istante, MATE se la fa dare alla chiusura (misurato il 27/12/2026 su tutti e due). Per questo le parole non si consegnano: si danno ogni volta a chi incolla. Chi le chiede nel primo mezzo secondo è un programma, non una persona, e riceve il vuoto; scaduto il tempo, premuto il pulsante o chiusa la finestra, riceve il vuoto chiunque. Chi copia ha avuto le parole, quindi può andare avanti come chi le ha viste. Le password non si copiano.

## 7. Strati di protezione

Ogni strato si può usare da solo o in catena (C16). Nell'interfaccia i tre strati sono già scelti (D78), e quello interno è il solo consigliato; chi lo toglie vede prima cosa perde, e il backup resta solo nascosto (D64). In quel caso il contenuto viaggia in uno zip aperto (Format §8.1), e lo schermo consiglia password lunghe anche per gli altri strati, che di solito possono averne una semplice. Le password dei tre strati si inseriscono separatamente; usarne una uguale in più strati è una scelta dell'utente, che il programma sconsiglia ma non impedisce (R-PWD-6).

### 7.1 Strato interno: wrap-c

Formato: Format Specification §4 (busta) e §5 (wrap-c).

- **R-WRAP-1.** KDF predefinita Argon2id: 2 GiB (`memory_kib` 2097152), 1 passata, 4 corsie, versione 0x13. In alternativa scrypt: `log2_n` 21, `r` 8, `p` 1, tramite `cryptography`. I parametri si possono abbassare dalle opzioni avanzate, e i comandi avvisano quando provare le password costa meno di quanto consigliato; i valori usati finiscono sempre nell'intestazione (C12) e restano entro i limiti della Format Specification §4 (D42).
- **R-WRAP-2.** La chiave (32 byte) diventa la password del 7z come 64 caratteri esadecimali minuscoli.
- **R-WRAP-3.** Il 7z si scrive con `py7zr` in memoria: AES-256, intestazione cifrata, una sola voce, compressione LZMA2.
- **R-WRAP-4.** Prima di consegnare il risultato, il programma lo decifra e confronta il contenuto con l'originale (C13). Lo stesso vale per l'immagine e per il contenitore, nell'interfaccia e nei comandi.

#### 7.1.1 Password dello strato interno

- **R-PWD-1.** La password dello strato interno è di uno di questi tre tipi, a scelta (C14, D63):
  1. 8 parole della lista BIP39 inglese, 88 bit, senza checksum: le genera il programma, e sono la proposta;
  2. un codice di 18 caratteri, 90 bit: lo genera il programma;
  3. una password scelta dall'utente, di almeno 14 caratteri, di cui almeno 6 diversi: `aaaaaaaaaaaaaa` si rifiuta (D97). Lo schermo dice che la sua forza non si può misurare, e nel dubbio consiglia le 8 parole.
- **R-PWD-2.** In una sessione di generazione la password nasce dalla stessa `chiave` della seed (6.4), per un altro scopo: conoscerla non dice nulla delle parole.
  - parole: `HKDF-Expand(PRK = chiave, info = "ital8-seed-tools/v4/password/words", L = 11 byte)`; gli 88 bit, letti dal più significativo, formano 8 gruppi da 11 bit, ciascuno l'indice di una parola;
  - codice: `HKDF-Expand(PRK = chiave, info = "ital8-seed-tools/v4/password/code", L = 12 byte)`; i primi 90 bit, letti dal più significativo, formano 18 gruppi da 5 bit, ciascuno l'indice di un carattere in `0123456789abcdefghjkmnpqrstvwxyz` (mancano i, l, o, u, che sulla carta si confondono); gli ultimi 6 bit si scartano.
- **R-PWD-3.** Quando si protegge una seed o un file già esistenti: una raccolta più corta, con l'etichetta `ital8-seed-tools/v4/password` al posto di quella di 6.4 e, nell'ordine, i record G1, G2 (cascata di 6.3) e, se l'utente ha lanciato dadi veri, `F3-dadi`, con le etichette e i dati di 6.4; infine l'espansione di R-PWD-2, per il tipo scelto. Di chi ci si fida si dice come in 6.6, con T = 88 o 90 bit.
- **R-PWD-4.** Ciò che il programma genera si mostra da trascrivere, e prima di chiudere si può controllare il foglio ridigitandolo. Nei comandi, `i8st-wrap` lo mostra solo sul terminale di controllo, sullo schermo alternativo perché non resti nella cronologia, poi chiede di ridigitarlo; se non coincide lo mostra di nuovo (D36).
- **R-PWD-5.** Nella KDF entra una forma sola: le parole minuscole, separate da uno spazio; il codice minuscolo, senza spazi né trattini; la password dell'utente così com'è digitata, salvo che sia fatta tutta di parole della lista, e allora vale la forma delle parole. In apertura si perdona ciò che sulla carta si sbaglia: maiuscole e spazi per le parole; maiuscole, spazi, trattini, `i` e `l` al posto di `1`, `o` al posto di `0` per il codice. Se quello che è stato digitato si può leggere in due modi si provano entrambi.
- **R-PWD-6.** Una password uguale in due strati indebolisce: chi attacca la prova sullo strato più veloce. Rispetto a quello interno, un tentativo costa circa la metà sull'immagine, un decimo su un 7z, quasi niente su uno zip (tempo su un computer, misurato il 26/12/2026). Quando si sceglie la password della parete o della botola, il programma la prova sugli strati già chiusi, uno per uno; se ne apre qualcuno avvisa, e il pulsante principale ne fa scegliere un'altra. Così non serve conservare le password già usate, né una loro firma. Nei comandi l'avviso riguarda solo lo strato che entra. Se manca la memoria per provare non si dice nulla.
- **R-PWD-7.** Le password scelte dall'utente non restano nel programma dopo aver chiuso il loro strato. Quella generata si può ricavare di nuovo solo finché si può tornare indietro: quando il file è scritto si cancellano sia lei sia la raccolta da cui nasce.

### 7.2 Steganografia: lsb-perm versione 2

Formato: Format Specification §7, con le precisazioni seguenti. La versione 1, usata fino alla 0.0.5, è stata tolta: nessuno l'aveva usata per una seed (D86).

- **R-STEGO-1.** Chi ha l'immagine in mano, e non la password, non deve poter dire se nasconde qualcosa: né con una statistica, né rifacendo il JPEG da cui veniva, né confrontandola con l'originale. Un'immagine col segreto e una senza escono con la stessa probabilità, esattamente (Format §7.1).
- **R-STEGO-2.** Per nascondere si accetta qualunque PNG o JPEG a colori. Per leggere, solo PNG a 8 bit per canale, RGB o RGBA; tipo e profondità si leggono dall'intestazione del file (IHDR), perché Pillow riduce i 16 bit a 8 senza avvisare. L'interlacciamento è ammesso in lettura; l'uscita è RGB, non interlacciata, senza metadati tranne il profilo colore.
- **R-STEGO-3.** I valori della copia si arrotondano al più vicino, tranne i 640 di ogni blocco che stanno quasi a metà fra due numeri interi: lì decide una moneta, sempre, con o senza un segreto. Per nascondere si sceglie a caso uno dei modi di posare le monete che dicono ciò che serve. Nelle zone uniformi e nei punti grigi non ci sono monete: un disegno piatto o una foto in bianco e nero si rifiutano.
- **R-STEGO-4.** Prima della scelta dell'immagine, l'interfaccia mostra il numero minimo di pixel: il maggiore tra quello che serve al carico da nascondere e `stego.min_pixels`. Le immagini più piccole si rifiutano. Per una seed (una busta di 741 byte) servono 480.000 pixel; al massimo si nascondono 18.000 byte, e per quelli serve la foto di un telefono, 12 milioni di pixel.
- **R-STEGO-5.** La password della steganografia la sceglie l'utente; la KDF è Argon2id a 1 GiB, una passata, 4 corsie (D10). Se nell'immagine non si vede niente, l'unico modo di sapere se c'è qualcosa è provare password: ogni prova deve costare. Se la memoria non basta il programma lo dice, e si torna al progetto.
- **R-STEGO-6.** Lo schermo consiglia una fotografia a colori, propria e mai mandata a nessuno, e alla fine dice di cancellare l'originale: chi li avesse tutti e due vedrebbe i lanci delle monete, che non provano un segreto ma sono un indizio.
- **R-STEGO-7.** L'immagine dell'utente non si tocca. Se ne usa sempre una copia, raddrizzata, ritagliata di pochi centesimi e rimpicciolita almeno di un quinto, con misure a caso: così spariscono le tracce del JPEG, e due copie della stessa foto non sono mai uguali. Il risultato è un PNG: un JPEG, anche alla qualità massima, cambia i bit dove stanno i dati, che non si ritrovano più (misurato il 25/12/2026).
- **R-STEGO-8.** Un'immagine senza un archivio intorno va tenuta com'è: una conversione con perdita, un ridimensionamento o la riduzione dei colori cancellano i dati (misurato il 26/12/2026; una ricompressione senza perdita invece no). Il programma lo dice nel progetto, dove consiglia di aggiungere la botola, nella pagina finale e sulla ricetta; nei comandi, quando `i8st-hide` scrive un file.

### 7.3 Contenitore esterno

Formato: Format Specification §8. Credito 0: deterrenza e protezione dell'immagine dalla ricompressione.

- **R-PACK-1.** 7z predefinito, scritto con `py7zr`, con intestazione cifrata.
- **R-PACK-2.** In alternativa zip cifrato AES-256 (WinZip AE-2) con `pyzipper` (D31). Lo strumento integrato di Windows non apre questo zip; 7-Zip e programmi simili sì.
- **R-PACK-3.** Una sola voce, con il nome scelto dall'utente; la password la sceglie l'utente e passa all'archivio così com'è digitata, senza normalizzazione, come fa `7zz`. Se contiene caratteri fuori dall'ASCII il programma avvisa.

### 7.4 Recupero

- **R-REC-1.** `i8st-unwrap` e il ritorno dell'interfaccia riconoscono lo strato dalla firma iniziale, chiedono la password, lo tolgono e ripetono fino al contenuto protetto. Per un PNG chiedono se tentare l'estrazione steganografica, a meno che la ricetta lo indichi. Nell'interfaccia, con la ricetta si vede tutta la mappa; senza, il sottosuolo è buio e le porte compaiono una alla volta. Una catena in un ordine che l'interfaccia non costruisce si apre lo stesso, senza mappa.
- **R-REC-2.** Un errore indica quale strato ha fallito. Con una password sbagliata `py7zr` solleva eccezioni di tipo diverso, di solito `TypeError`, a volte `Bad7zFile` (verificato il 23/12/2026): diventano tutte lo stesso messaggio, «password sbagliata o archivio corrotto». Se invece lo strato si apre ma il checksum o il fingerprint della seed non tornano, il programma lo dichiara e mostra comunque le parole: potrebbero essere l'unica copia rimasta.
- **R-REC-3.** Il recupero è possibile anche senza il programma, con la procedura manuale (C11), in italiano, su carta e in copia digitale nel kit (D13–D16).
- **R-REC-4.** Il recupero gira nelle stesse condizioni della generazione (sezione 4).
- **R-REC-5.** Il recupero finisce con il contenuto dello strato interno, o dello zip aperto che ne prende il posto, qualunque sia il suo tipo: uno zip o un PNG protetti dall'utente si consegnano così come sono (D38). Se la catena non ha né l'uno né l'altro, l'utente può fermarsi a ogni strato. Il nome scritto nell'archivio è solo un suggerimento e non si usa mai come percorso.
- **R-REC-6.** Un file rovinato, o una password sbagliata, danno sempre un errore in poco tempo, e mai un contenuto diverso da quello protetto. `py7zr` si fida dei numeri scritti nell'archivio: con un file rovinato può non fermarsi più, quindi il programma gli mette un limite (trovato il 26/12/2026). Uno zip AES non ha un checksum del contenuto: dimensione e metodo, che nel file sono scritti due volte, devono coincidere.

### 7.5 Prova di recupero immediata (C13)

- **R-PROVA-1.** Nell'interfaccia la prova è il ritorno (D66). Scritti il backup e la ricetta, il programma cancella parole e password: da lì in poi conosce solo dove ha messo i due file. Propone poi di tornare subito a riprendere il contenuto, rileggendo i file dal dispositivo e le password dal foglio; si può anche uscire e farlo un altro giorno, e la pagina finale avverte che la prova manca. Se una password sul foglio è sbagliata il programma non può mostrarla di nuovo: si ricomincia da capo, con una seed nuova o con l'originale. Per questo, prima di chiudere, la password generata si può controllare sul foglio (R-PWD-4). Il formato non è in dubbio: ogni strato, appena costruito, viene riaperto e confrontato (R-WRAP-4).
- **R-PROVA-2.** Se il nome è occupato l'interfaccia chiede: tenere tutti e due, con un nome libero (è la risposta del pulsante principale), sovrascrivere, o cambiare nome. Il file nuovo si scrive e si rilegge accanto al vecchio, e solo dopo prende il suo posto. Il backup appena salvato non si può sovrascrivere con la mappa. I comandi rifiutano sempre (D43). Dopo la scrittura, rilegge i file dalle destinazioni e ne confronta l'hash SHA-256 con quello calcolato in memoria. Sul dispositivo si forza il file e anche la cartella che ne contiene il nome: chi toglie la chiavetta subito dopo « salvato » trova tutti e due.

## 8. Comandi da terminale

### 8.1 Regole comuni

- **R-CLI-1.** I dati entrano dall'input standard o da un file indicato come argomento; escono sull'output standard o in un file indicato con `-o`.
- **R-CLI-2.** Le password si leggono solo dal terminale di controllo (`/dev/tty`, con `getpass`), mai da argomenti, variabili d'ambiente o file (D27). In creazione si digitano due volte; quella dello strato interno la genera il programma (R-PWD-4). Senza terminale il comando si ferma con un errore.
- **R-CLI-3.** Un comando che scriverebbe un segreto sull'output standard rifiuta se l'output è un terminale; fa eccezione solo `i8st-show`. Una seed in chiaro non si scrive mai su file, nemmeno con `-o` o con una redirezione: esce solo verso un altro comando (D43).
- **R-CLI-10.** Ogni opzione ha un nome inglese e uno italiano, che fanno la stessa cosa in ogni lingua (D98): `--recipe` e `--ricetta`.
- **R-CLI-4.** `--recipe FILE` aggiunge lo strato prodotto in testa alla catena della ricetta, creando il file se manca (sezione 10). `i8st-wrap` inizia sempre una ricetta nuova, con `envelope`, `7z-inner` e `seed-json` o `file`, e rifiuta un file già esistente; gli altri comandi controllano che l'ingresso abbia l'hash dello strato in testa, se la ricetta lo dice (R-RIC-4).
- **R-CLI-5.** Ogni comando accetta `--help` e `--version`; quest'ultimo stampa versione, commit e versione del formato.
- **R-CLI-8.** Ogni comando legge tutto l'ingresso prima di chiedere qualcosa sul terminale: così, in una catena, le domande arrivano una alla volta (D37).
- **R-CLI-9.** Nessun comando sovrascrive un file esistente, tranne la ricetta che aggiorna (D43). Anche lei si scrive prima accanto alla vecchia: se il disco è pieno, o la chiavetta sparisce, quella di prima resta intera.
- **R-CLI-6.** Codici d'uscita:

| Codice | Significato |
| --- | --- |
| 0 | Riuscito |
| 1 | Errore generico |
| 2 | Uso errato (argomenti) |
| 3 | Password sbagliata o dati corrotti |
| 4 | Avviso d'ambiente non confermato |
| 5 | Verifica fallita (checksum, fingerprint, prova di recupero) |

### 8.2 Elenco

| Comando | Ingresso | Uscita | Opzioni principali |
| --- | --- | --- | --- |
| `i8st-gen` | Interfaccia GTK per i giochi | `seed.json` (solo verso un altro comando), senza mostrare le parole | `--words 12/24` (`--parole`); se manca, si sceglie alla fine |
| `i8st-show` | `seed.json` | Parole o codice QR sul terminale | `--qr` (i numeri, SeedQR), `--qr-words` (`--qr-parole`, le parole) |
| `i8st-wrap` | `seed.json` o file qualsiasi | Busta | `--password` (`words`, `code`, `own`; oppure `parole`, `codice`, `propria`), `--kdf`, `--parameter NOME=VALORE` (`--parametro`) per la KDF, `--name` (`--nome`, obbligatorio per un file che arriva dall'input standard), `--dice` (`--dadi`) per aggiungere F3, `--recipe` (`--ricetta`), `--fingerprint` e `--location` (`--luogo`) per i campi facoltativi della ricetta |
| `i8st-hide` | Busta e immagine PNG o JPEG | PNG con dati nascosti | `--cover FILE` (`--copertura`), `--recipe` |
| `i8st-reveal` | PNG | Busta | — |
| `i8st-pack` | File | Archivio 7z o zip | `--format 7z/zip` (`--formato`), `--name`, `--recipe` |
| `i8st-unwrap` | Archivio, immagine o busta | `seed.json` o file originale | `--recipe` |
| `i8st-check` | Seed, file o ricetta | Esito delle verifiche | `--vectors` (`--vettori`), `--age` (`--eta`) |

- **R-CLI-7.** `i8st-check` verifica checksum BIP39, fingerprint, vettori di prova, andata e ritorno, e segnala gli strati con più di 10 anni o con parametri sotto quelli raccomandati (C17).

## 9. Interfaccia GTK4

Si specificano stati, dati raccolti ed errori; della grafica, solo ciò che aiuta a capire.

- **R-GUI-1.** Una sola finestra normale, ridimensionabile: 1010 × 700 pixel all'apertura, almeno 820 × 600 (D46). All'avvio quattro percorsi: «Genera una nuova seed», «Proteggi una seed o un file», «Recupera un backup», «Stampa una mappa».
- **R-GUI-2.** Si avanza solo in avanti, salvo i ritorni al bivio (R-GUI-11), ai dadi (R-F3-3), dal controllo alle parole (R-EST-3), dal salvataggio al foglio della ricetta, e dalla prima pagina di «Proteggi», «Recupera» e «Stampa» a quella iniziale. Da ogni pagina, anche mentre il programma lavora, si esce con un pulsante sempre nello stesso posto o con la X della finestra. Se c'è qualcosa da perdere, una domanda in mezzo alla finestra (R-GUI-14) chiede conferma e dice se dei file sono già stati scritti; intanto niente va avanti da solo. Uscire cancella i segreti, smonta le chiavette che il programma aveva montato e chiude il programma (D34, D51).
- **R-GUI-3.** I campi che contengono segreti non permettono copia né incolla; le parole della seed e delle password sono disegnate, quindi non si possono selezionare. L'unica via verso gli appunti è il pulsante di R-EST-6. Il canale per i lettori di schermo è spento: su un desktop comune, qualsiasi programma della sessione ci leggerebbe le parole mentre si digitano (misurato il 24/12/2026, D61).

| Percorso | Schermate, in ordine |
| --- | --- |
| Genera | Avvio → Spiegazione (R-GUI-8) → Mappa per mare: computer, chip, tastiera, dadi, forziere → Bivio (R-GUI-11) → «Finisco qui»: parole, SeedQR e controllo → Fine; oppure «La nascondo»: Nascondiglio → Il tesoro è nascosto → Ritorno, subito o un altro giorno → Fine |
| Proteggi | Avvio → Inserimento (parole con completamento dalla lista BIP39 e verifica del checksum, oppure file) → Nascondiglio → Il tesoro è nascosto → Ritorno, subito o un altro giorno → Fine |
| Recupera | Avvio → Scelta del file e, se c'è, della mappa → Ritorno → Fine |
| Stampa | Avvio → Scelta di una ricetta già salvata → Foglio (R-RIC-6). Non tocca segreti: i controlli d'ambiente non chiedono conferma |

**Nascondiglio**, dal fondo verso l'alto: progetto (R-GUI-12) → cripta (strato interno), se non è stata tolta: tipo di password, password, controllo del foglio → parete, se scelta (steganografia): immagine, dimensione minima, password → botola, se scelta (contenitore): 7z o zip, nome, password → destinazione del backup → cosa può dire la mappa, il foglio (R-RIC-6) e la sua destinazione. I file si scrivono solo alla fine, uno alla volta: così basta una sola porta USB (D45). Se la memoria non basta si torna alla scelta della password, con la stessa già trascritta e parametri più leggeri a portata di mano.

**Ritorno**, da fuori verso dentro: davanti a ogni porta la sua password, poi le parole, oppure il salvataggio del file (R-GUI-5).

- **R-GUI-4.** La pagina Fine mostra fingerprint e file scritti, ricorda di spegnere il computer (R-EST-4) e offre «Esci» o un'altra operazione.
- **R-GUI-5.** Se il contenuto recuperato non è una seed, una schermata ne mostra nome e dimensione e chiede dove salvarlo.
- **R-GUI-6.** I file si scelgono dentro la finestra, con le chiavette in primo piano: il selettore di GTK registrerebbe i nomi dei file recenti. Le cartelle si vedono a icone, con le miniature delle immagini, i posti abituali in alto e il percorso, di cui si può toccare ogni passo; un clic apre una cartella, due non ne aprono due. Si possono ordinare per nome, ultima modifica, tipo o dimensione, nei due versi; le cartelle vengono sempre prima, e la scelta vale fino alla chiusura del programma (D88). Un file si può anche trascinare sulla pagina. Per l'immagine di copertura c'è un riquadro con l'anteprima grande, che dice subito se va bene. Miniature e anteprime stanno solo in memoria, e si decodificano solo PNG e JPEG. Una destinazione in memoria, che sparirebbe allo spegnimento, produce un avviso.
- **R-GUI-7.** Quattro temi, Tavolo e Scacchi, ciascuno scuro e chiaro (D55). Quello iniziale è nelle impostazioni; dal menu si cambia per la sola sessione, perché il programma non scrive le impostazioni (R-SET-1). Giochi e mappe si muovono; le pagine delle parole e delle password stanno ferme.
- **R-GUI-8.** Prima di partire due pagine, che si possono saltare (D56). La prima dice in parole semplici cosa fa il programma, la regola (ogni fonte rafforza la chiave o la lascia com'era, mai più debole), da dove nasce la chiave e come si può nascondere; in alto delle luci si accendono a caso. La seconda ripete le stesse tappe sulle due mappe. «Perché?» le riapre dai giochi e dalle mappe, con in più una terza pagina: quattro lucchetti da rompere, e il forziere resta chiuso finché ne tiene uno.
- **R-GUI-9.** I percorsi sono viaggi a tappe (D65). Tra una tappa e l'altra una mappa a tutta pagina dice dove si è e cosa si è fatto; in alto resta sempre una striscia con le tappe. Solo la prima tappa è automatica: il computer ha già pescato quando la barca ci arriva. Da lì in poi la barca si muove solo a un clic, anche verso il chip, che pesca quando lei arriva (R-GEN-4). Se il chip non si può leggere la barca salta la sua isola; se fallisce in quel momento, la mappa dice che al suo posto ha pescato il computer.
- **R-GUI-10.** Ogni fonte ha una corsia, con un lucchetto in fondo. Si chiude bene quando la fonte ha dato qualcosa di suo; resta aperto se è saltata o se manca; si chiude male, e si vede, quando al posto dell'utente ha giocato il computer, perché è di nuovo lo stesso generatore. La corsia della tastiera è a strisce, perché è una stima; quella dei dadi veri è piena, perché si contano (R-STIMA-1).
- **R-GUI-11.** Al forziere c'è un bivio: finire lì, e allora le parole si mostrano e salvarle è compito dell'utente, oppure nasconderle con il programma. Al bivio si sceglie tra 24 e 12 parole e si può tornare ai dadi, finché le parole non sono state guardate. Finché non è stato scritto un file si può sempre tornare al bivio.
- **R-GUI-12.** Il nascondiglio si progetta prima di scavare: cripta, parete e botola si aggiungono o si tolgono toccandole, e la mappa si costruisce mentre si sceglie. Sono già scelte tutte e tre (D78): si toglie ciò che non si vuole. Chi arriva alla parete senza un'immagine torna alla mappa, e da lì al bivio o, se la seed esisteva già, al progetto, dove ritrova la stessa password generata. Senza la cripta la pagina avverte che niente protegge davvero, e prima di scendere una domanda propone di rimetterla: è la risposta del pulsante principale. Serve almeno un passaggio. La pagina dice quante password andranno scritte sul foglio. Un nascondiglio senza cripta ha sulla mappa un forziere senza porta, e la pagina finale ricorda che il backup non è cifrato.
- **R-GUI-13.** Il programma parla la lingua del sistema, se è fra le sette; altrimenti l'inglese (D95). Nella prima pagina una bandiera per lingua, col nome sotto, cambia tutti i testi, comprese le ricette e i nomi proposti per i file. Il blocco che il programma legge è lo stesso in ogni lingua. Le prove controllano che le lingue abbiano gli stessi testi, che ogni pagina ci stia nella finestra più piccola e che i caratteri abbiano tutte le lettere. Dove lo spazio è fisso, un testo più lungo si scrive un po' più piccolo.
- **R-GUI-14.** Una domanda che aspetta una risposta sta in mezzo alla finestra, sopra la pagina (D100). Il resto si spegne: non risponde al mouse né alla tastiera, e si vede. Chi clicca lo stesso altrove, o preme di nuovo la X, non l'ha notata: per un secondo il riquadro diventa rosso scuro, e trema appena. La prima risposta, quella su cui si trova la tastiera, è sempre quella prudente.

## 10. Ricetta

Formato: Format Specification §9. La ricetta descrive la catena senza segreti e va custodita separata dal backup (C18).

- **R-RIC-1.** Interfaccia: costruisce la catena in una sessione e scrive la ricetta alla fine. Chiede due destinazioni distinte; se backup e ricetta finiscono sullo stesso dispositivo (stesso `st_dev`), avvisa e chiede conferma. Sullo schermo la ricetta si chiama mappa del tesoro.
- **R-RIC-2.** Comandi: `--recipe FILE`, ogni strato in testa all'elenco (D26).
- **R-RIC-3.** Il blocco JSON è l'unica fonte di verità; la parte leggibile si rigenera da esso a ogni aggiornamento.
- **R-RIC-4.** Contenuto: data, versione e commit del programma, hash di `flake.lock`, versioni delle librerie in uso, catena degli strati con tipo, metodo, versione e parametri non segreti, hash SHA-256 di ogni strato, con due eccezioni: l'ultimo, che non porta né nome né hash, e lo zip aperto, che non porta l'hash (D96). È in chiaro: chi trovasse solo la ricetta potrebbe provare contenuti finché l'hash torna, e uno corto, come un PIN, uscirebbe subito. Fingerprint e luogo del backup sono facoltativi.
- **R-RIC-5.** Mai password, indizi sulle password o luoghi in cui sono custodite. La ricetta dice però di che tipo è la password della cifratura (8 parole, codice, propria): non è un indizio, serve a sapere cosa cercare tra le carte.
- **R-RIC-6.** L'interfaccia mette la ricetta su carta, in tre stili (D71): mappa del tesoro, con le sole porte che ci sono; lettera scritta a macchina, a chi dovrà tornare; foglio semplice, con poco inchiostro. Quattro formati: A4, A5, A6 e Letter. Tutti gli stili dicono le stesse cose: cosa cercare, in che ordine si aprono le porte, cosa serve per ognuna, e i valori per chi apre il backup senza il programma. Se una pagina non basta, la parte tecnica va sul retro. L'anteprima mostra il foglio come uscirà.
- **R-RIC-7.** Il foglio si può salvare in PDF quante volte si vuole. Accanto al file che il programma legge se ne scrive sempre uno, con lo stesso nome ed estensione `.pdf`: i due si scrivono insieme o per niente, e hanno nomi che non attirano l'attenzione.
- **R-RIC-8.** Dove c'è una stampante il foglio si può stampare (D72), con il dialogo di GTK, che resta nello stesso processo; il foglio si ricompone per la carta scelta lì. Nella coda di stampa il documento ha un nome che non dice niente. Sull'immagine live il sistema di stampa non c'è: lo schermo dice di salvare il PDF e stamparlo da un altro computer.
- **R-RIC-9.** Una ricetta già salvata si può rimettere su carta in qualsiasi momento, da qualsiasi computer: non contiene segreti. Siccome arriva da un file, ogni suo testo si tratta come contenuto e mai come istruzione di impaginazione.

## 11. Versionamento e pacchettizzazione

- **R-VER-1.** Versioni semantiche per il programma; un numero intero separato per ogni struttura del formato.
- **R-VER-2.** Ogni busta, `seed.json` e ricetta registrano versione e commit del programma. Se i sorgenti avevano modifiche non registrate, il commit è seguito da `-dirty`; fuori dal flake vale `unknown`.
- **R-VER-3.** Ogni nuova versione legge tutti i formati precedenti.
- **R-VER-4.** Un flake Nix fornisce comandi, interfaccia, dipendenze, modulo per altri sistemi NixOS (R-AMB-10) e, a richiesta, l'immagine live; `default.nix` dà programma e modulo a chi non usa i flake, con le librerie del suo sistema; `flake.lock` fissa ogni versione e fa da kit di recupero.
- **R-VER-5.** Un pacchetto Python per altre distribuzioni è facoltativo.
- **R-VER-6.** Orizzonte di 10 anni (C17): `i8st-check --age` segnala gli strati da ricifrare.
- **R-VER-7.** `docs/LIBRERIE.md` dice alle persone, per ogni versione del programma, il commit e le versioni di tutte le librerie. Una verifica le confronta con quelle usate davvero, e fallisce se `flake.lock` cambia e la tabella no (D90). La ricetta riporta le versioni in uso, chieste alle librerie stesse; l'hash di `flake.lock` c'è solo se le librerie sono proprio quelle che fissa.

## 12. Requisiti di sicurezza trasversali

Riepilogo dei vincoli che valgono per ogni componente.

| Vincolo | Requisiti |
| --- | --- |
| Nessun segreto su riga di comando, ambiente o file | R-CLI-2, R-DEP-4 |
| Nessuna scrittura su disco oltre ai file d'uscita scelti e, se si stampa, al foglio della ricetta | R-AMB-3, R-RIC-8 |
| Nessun segreto negli appunti senza che lo si chieda, o su un terminale non voluto | R-GUI-3, R-EST-6, R-CLI-3, R-EST-1 |
| Segreti sovrascritti, e invito a spegnere | R-AMB-5, R-AMB-5a, R-EST-4 |
| Una seed già vista non può cambiare | R-F3-3 |
| La stima incoraggia, non garantisce | R-STIMA-1 |
| Nessun generatore non crittografico | R-G-1, R-F3-1 |
| Nessun percorso per sostituire le fonti nel programma di produzione | R-TEST-5 |

## 13. Verifica e test

- **R-TEST-1.** HKDF, tutte e due le metà, e HMAC: vettori dell'RFC 5869 e dell'RFC 4231.
- **R-TEST-2.** BIP39: vettori ufficiali (`vectors.json` di Trezor).
- **R-TEST-3.** Raccolta ed estrazione: vettori GEN dei Test Vectors.
- **R-TEST-4.** Seconda implementazione indipendente (Node, con `node:crypto` e `@scure/bip39`) per i vettori propri (D17).
- **R-TEST-5.** Programma di prova separato, non incluso nel pacchetto di produzione, che legge i record da file e stampa ogni stato intermedio. Il programma di produzione non ha alcun percorso per sostituire le fonti.
- **R-TEST-6.** Ripristino della seed in una seconda implementazione offline, con confronto di fingerprint e primo indirizzo.
- **R-TEST-7.** Verifica incrociata del 7z in entrambe le direzioni, `py7zr` e `7zz`, a ogni versione (prima prova superata il 19/12/2026).
- **R-TEST-8.** Argon2id e scrypt: vettori degli RFC 9106 e 7914 e vettori KDF dei Test Vectors (già accettati).
- **R-TEST-9.** Andata e ritorno per ogni percorso dell'interfaccia e per ogni coppia di comandi componibili.
- **R-TEST-10.** La procedura manuale si esegue sui vettori a ogni versione.
- **R-TEST-11.** I vettori propri si accettano solo quando due implementazioni indipendenti coincidono.
- **R-TEST-12.** Lettura del TPM: il parser si verifica su risposte registrate (successo, risposta corta, codici di riprova, errore, risposta troncata).
- **R-TEST-13.** Nessuna scrittura su disco durante una sessione: verificato con una cartella temporanea vuota e il tracciamento delle chiamate di sistema (`strace -e trace=openat,creat`).
- **R-TEST-14.** I fogli della ricetta si rileggono dal PDF, per ogni catena, stile e formato: ogni parola è al suo posto, dentro i margini e non coperta da altre. La stampa si prova in una macchina virtuale con il suo sistema di stampa. I fogli si guardano anche, punto per punto: nel PDF ogni lettera ha la forma che ha sullo schermo.
- **R-TEST-15.** I backup fatti da ogni versione pubblicata, con il programma di quella versione, stanno in `tests/backups` e si devono aprire sempre. Una versione senza i suoi non si pubblica. Unica eccezione, decisa quando nessuno ne aveva: le immagini fatte fino alla 0.0.5 (D86).
- **R-TEST-16.** Qualunque file, comunque rovinato, produce un errore previsto, in poco tempo, e mai un comando per il terminale. Lo provano dati inventati, sempre uguali nelle costruzioni e sempre nuovi nella caccia ai difetti.
- **R-TEST-17.** Ogni chiamata del sistema può fallire mentre si salva: l'errore si mostra, la sessione resta aperta, e il file di prima è intero.
- **R-TEST-18.** L'interfaccia si prova anche usandola a caso. Queste prove girano solo dove il computer vero non esiste: nel recinto di `dev/recinto.sh` o in una costruzione di Nix.
- **R-TEST-19.** Le prove si controllano rompendo il codice, una cosa per volta: ciò che nessuna prova vede si guarda a mano (`dev/mutate_all.py`).
- **R-TEST-20.** Che un'immagine non tradisca il segreto si prova a ogni costruzione: cambiano solo monete, cadono quante volte cadrebbero da sole, le zone uniformi restano uniformi. I riconoscitori addestrati su fotografie vere si provano a mano, quando il metodo cambia (`tests/README.md`).
- **R-TEST-21.** L'inclusione si prova come la farà un altro: un sistema con il desktop MATE, senza flake, senza dischi e in un'altra lingua. Il programma si apre dal desktop, compare nel menu, parla la lingua del sistema, legge il chip e, a rete spenta, trova tutto in ordine.

### 13.1 Tracciabilità

| Gruppo di requisiti | Principi | Test |
| --- | --- | --- |
| Generazione (R-GEN, R-F1–F3, R-G, R-TPM, R-ACC, R-EST) | Principio fondamentale, P1–P3, C3, C4 | R-TEST-1–5, 11, 12 |
| Fiducia e stima (R-CON, R-STIMA) | C3, non misurabilità | Revisione; R-TEST-9 |
| Strato interno e password (R-WRAP, R-PWD) | C9, C12, C13, C14 | R-TEST-7, 8, 9 |
| Steganografia e contenitore (R-STEGO, R-PACK) | C10 | R-TEST-9, 10 |
| Recupero e ricetta (R-REC, R-PROVA, R-RIC) | C11, C13, C18 | R-TEST-6, 9, 10, 14 |
| Ambiente e segreti (R-AMB, R-CLI, R-GUI, R-SET) | C2, C6 | R-TEST-13, 21; revisione |
| Versioni (R-VER) | C15, C17 | R-TEST-7, 10 |

## 14. Registro delle decisioni

| Decisione | Scelta | Stato |
| --- | --- | --- |
| D1 Steganografia | PNG, metodo proprio sui pixel | Decisa |
| D2 Destinatario della procedura | Tecnico che non conosce il progetto | Decisa |
| D3 Fingerprint | Sì; per il calcolo vedi D35 | Decisa |
| D4 Griglia di F2 | Tolta con D62 | Superata |
| D5 Accesso ai generatori hardware | Gruppi `i8st-rng` e `tss`, mai root | Decisa |
| D6 Controlli d'ambiente falliti | Avviso con una sola conferma, alla prima azione (R-AMB-2) | Decisa |
| D7 Scomparsa della visualizzazione | Conto alla rovescia silenzioso, in numeri: 60 secondi per le parole, 10 per il QR; 120 solo se si chiede più tempo (R-EST-1) | Decisa |
| D8 Nome | Ital8SeedTools; identificatori della sezione 2 | Decisa |
| D9 Lingua della specifica del formato | Inglese | Decisa |
| D10 KDF della steganografia | Argon2id a 1 GiB, una passata | Decisa, da rivedere |
| D11 Soglia del carico nascosto | Un blocco di 64 byte ogni 24.000 pixel, al massimo 18.000 byte (Format §7.1) | Decisa, da rivedere |
| D12 Ricetta | Generata dal programma, custodita separata dal backup | Decisa |
| D13 Steganografia nella procedura manuale | Solo dalla specifica, senza decodificatore distribuito | Decisa |
| D14 Supporto della procedura | Carta e copia digitale nel kit | Decisa |
| D15 Lingua della procedura | Italiano | Decisa |
| D16 Collaudo della procedura | Autore; prova esterna consigliata | Decisa |
| D17 Uscite attese dei vettori propri | Due implementazioni indipendenti concordi | Decisa |
| D18 Copertura dei vettori di steganografia | Sintetica, da formula | Decisa |
| D19 Parametri KDF nei vettori | Varianti rapide e predefinite | Decisa |
| D20 Dove vivono i vettori | JSON nel repository e documento; sezione 7 stampata | Decisa |
| D21 Libreria per scrypt | `cryptography` | Decisa |
| D22 Sorgente di G2 e G3 | Cascata `/dev/hwrng` → TPM → kernel | Decisa |
| D23 Lettura del flusso ChaCha20 | Interi a 32 bit big-endian | Decisa |
| D24 Dimensione minima della copertura | `stego.min_pixels` in `settings.toml`, solo più severa | Decisa |
| D25 Password per strato | Inserite separatamente nell'interfaccia; nessun vincolo di diversità | Completata da D81 |
| D26 Ciclo di vita della ricetta | Interfaccia: alla fine; comandi: `--ricetta` in testa | Decisa |
| D27 Password nei comandi | Solo da `/dev/tty`, doppia digitazione in creazione | Decisa |
| D28 Lettura del TPM | Implementazione propria su `/dev/tpmrm0` | Decisa |
| D29 Lingua e ruolo di questo documento | Italiano; sostituisce `OLD_SPEC.md` | Decisa |
| D30 Password dello strato interno | Dalla stessa raccolta della seed, per uno scopo diverso; una raccolta più corta se la seed esiste già (R-PWD-2, R-PWD-3) | Decisa |
| D31 Zip cifrato | `pyzipper`, solo AES-256; disponibile in nixpkgs | Decisa |
| D32 Codici d'uscita e opzioni dei comandi | Codici 0–5 di R-CLI-6; opzioni in italiano (sezione 8.2) | Decisa; per le opzioni vedi D98 |
| D33 Testi per l'utente | Raccolti in un solo punto, un file per lingua (D74) | Decisa |
| D34 Uscita a metà percorso | Definitiva: cancella i segreti della sessione e chiude il programma (R-GUI-2) | Decisa |
| D35 Calcolo del fingerprint | Con `cryptography` e la libreria standard, senza `embit`, che non è in nixpkgs (verificato il 23/12/2026) | Decisa |
| D36 Password interna nei comandi | Generata, mostrata solo sul terminale di controllo e ridigitata (R-PWD-4) | Decisa |
| D37 Comandi in catena | Tutto l'ingresso si legge prima di chiedere qualcosa (R-CLI-8) | Decisa |
| D38 File qualsiasi | Il recupero si ferma dopo lo strato interno; tipo `file` nella ricetta; schermata di salvataggio (R-REC-5, R-GUI-5) | Decisa |
| D39 Versione principale dei documenti | Il repository; i documenti online non si aggiornano più | Decisa |
| D40 Ambiente grafico dell'immagine live | `cage`: la sola finestra del programma, senza desktop; dopo, il terminale (D51) | Decisa |
| D41 Nomi dei moduli aggiunti | `secret_buffer`, `fingerprint`, `assurance`, `chain`, `canonical_json`, `buildinfo`, `errors`, `archive`, `png`, `outfile`, `estimate`, `cli`, `gui` | Decisa, da rivedere |
| D42 Limiti ai parametri delle KDF | 4 GiB, 64 passate, 64 corsie, `p` 64: un'intestazione alterata non deve bloccare la macchina | Decisa, da rivedere |
| D43 Scritture dei comandi | Nessuna seed in chiaro su file; nessun file esistente sovrascritto (R-CLI-3, R-CLI-9) | Decisa, da rivedere |
| D44 Wallet offline del kit | Sparrow: mostra il fingerprint appena si inseriscono le parole, ed è più leggero di Electrum (1,3 GiB contro 2,3) | Decisa, da rivedere |
| D45 Ordine dei salvataggi | Backup, poi mappa; la prova è il ritorno (D66) | Decisa, da rivedere |
| D46 Finestra | Normale, non a schermo intero; uscita sempre visibile e X funzionante | Decisa |
| D47 Primo gioco | Tasti battuti a caso, meglio di una frase; più a lungo, meglio è | Decisa |
| D48 Stima dell'entropia | Mostrata durante i giochi, disegnata in modo diverso dai lanci di dado contati; non alza la garanzia (R-STIMA-1) | Decisa |
| D49 Numero di parole | 24 già scelte; al bivio si può passare a 12 (R-GEN-1) | Decisa |
| D50 Controllo delle parole | Facoltativo: nessuno, parziale o completo; il programma rilegge comunque ciò che costruisce. Per la prova di recupero vale D66 | Decisa |
| D51 Fine del programma | Si esce e basta: al desktop o, se non c'è, al terminale. Nessun pulsante per spegnere | Decisa |
| D52 Quantità di dadi | Quanti se ne vogliono: fino a 99 virtuali e 999 veri, anche insieme | Decisa |
| D53 Giochi facoltativi | «Fallo tu» su ognuno, con il lucchetto chiuso male; «Vai subito al forziere» dalla mappa; è scritto che è meglio se gioca l'utente | Decisa |
| D54 Giudizio finale | Di chi ci si fida, senza livelli e senza conferme (R-CON-1, R-CON-2) | Decisa |
| D55 Stile | Temi Tavolo e Scacchi, scuri e chiari; sobrie le pagine di parole e password | Decisa |
| D56 Spiegazione | Due pagine che si possono saltare, e dietro «Perché?» (R-GUI-8) | Decisa |
| D57 Uso in un'altra ISO | Voce di menu, icona e modulo NixOS (R-AMB-10) | Decisa |
| D58 Etichette della generazione | `v3` per la seed, insieme ai sette record; il formato dei file resta 1 e i backup già fatti si aprono | Decisa, da rivedere |
| D59 Tema iniziale | Scacchi chiaro, poi Tavolo chiaro; non segue il sistema, perché non tutti i desktop comunicano la preferenza a GTK | Decisa |
| D60 Movimenti del puntatore | Tolti con D62 | Superata |
| D61 Lettori di schermo | Spenti nell'interfaccia (R-GUI-3): i segreti non escono dalla finestra, ma con un lettore di schermo restano solo i comandi, che non generano una seed nuova | Decisa, da rivedere |
| D62 Cosa mette l'utente | Solo tastiera e dadi: la griglia di caselle è stata tolta. Computer e chip pescano per primi | Decisa |
| D63 Password della cifratura | 8 parole, proposte; in alternativa un codice generato di 18 caratteri o una password propria di almeno 14 (R-PWD-1) | Decisa |
| D64 Cifratura nell'interfaccia | Già scelta e consigliata; si può togliere, con un avviso, e allora il contenuto viaggia in uno zip aperto (R-GUI-12) | Decisa |
| D65 Due viaggi | Per mare si crea la chiave, sotto terra la si nasconde; in mezzo un bivio (R-GUI-9–12) | Decisa |
| D66 Prova di recupero | È il ritorno: scritti i file il programma dimentica tutto, e si rivede il contenuto solo rifacendo la strada, subito o un altro giorno. Se il foglio è sbagliato si ricomincia da capo (R-PROVA-1) | Decisa |
| D67 Ricetta | È la mappa del tesoro: disegnata, e su un foglio da stampare (R-RIC-6) | Decisa |
| D68 Forma del codice | 18 caratteri da 5 bit, minuscoli, senza i, l, o, u; in lettura si perdonano maiuscole, spazi, trattini e lettere simili (R-PWD-5) | Decisa, da rivedere |
| D69 Tipo di password nella ricetta | Scritto, perché dopo anni bisogna sapere cosa cercare; non è un indizio (R-RIC-5) | Decisa, da rivedere |
| D70 «Rivedi le parole» | Tolto: al suo posto ci sono il bivio e il ritorno | Decisa, da rivedere |
| D71 Stili e formati della ricetta | Mappa del tesoro, lettera a macchina, foglio semplice; A4, A5, A6 e Letter (R-RIC-6) | Decisa; i formati da rivedere |
| D72 Stampa | Dal programma, solo della ricetta, dove c'è una stampante; altrove il PDF (R-RIC-8) | Decisa |
| D73 Forma del contenuto non cifrato | Uno zip senza password, riconoscibile da un commento di quattro byte: lo apre qualunque programma, e il recupero sa che è l'ultimo strato (Format §8.1) | Decisa, da rivedere |
| D74 Lingue | Italiano, da cui si parte, e inglese; la scelta con le bandiere dura finché il programma è aperto, come il tema. Per quella iniziale vale D95 | Decisa |
| D75 Nome già occupato | Si chiede se sovrascrivere (R-PROVA-2) | Decisa |
| D76 Scelta dell'immagine | Cartelle a icone, anteprima, trascinamento; PNG e JPEG, di cui si usa una copia (R-GUI-6, R-STEGO-7) | Decisa |
| D77 Avanzamento verso il chip | Mai da solo: la barca aspetta un clic, e il chip si legge in quel momento (R-GEN-4, R-GUI-9) | Decisa |
| D78 Porte del nascondiglio | Cripta, parete e botola già scelte tutte e tre; per cambiare idea basta tornare al bivio (R-GUI-12) | Decisa |
| D79 Cartelle | `seed`, `layers`, `system`, `base`, più `cli` e `gui`: chi controlla la nascita di una seed legge una cartella sola (3.1) | Decisa |
| D80 Somma delle fonti | Una fila che può solo allungarsi, ridotta una volta sola alla fine con HKDF, al posto di sette riduzioni in catena: si dimostra senza essere crittografi e si rifà con `openssl` (6.4). Tornando ai dadi si aggiunge, non si sostituisce (R-F3-3) | Decisa |
| D81 Password uguali | Solo un avviso, senza conservare password né firme: si prova quella nuova sugli strati già chiusi (R-PWD-6, R-PWD-7) | Decisa |
| D82 Immagine senza archivio | Tre avvisi: progetto, fine, mappa (R-STEGO-8) | Decisa |
| D83 Licenza | GPL versione 3 | Decisa |
| D84 Prove | Oltre agli esempi: dati inventati, guasti a ogni chiamata del sistema, uso a caso dell'interfaccia, backup di ogni versione, codice rotto in automatico per controllare le prove (`tests/README.md`) | Decisa |
| D85 Steganografia | Metodo nuovo, versione 2: somma di pezzi e arrotondamento con la moneta; la 1 si riconosceva quasi sempre nelle schermate e nelle foto JPEG di qualità fino a 85 (misurato) (R-STEGO-1–7) | Decisa, da rivedere |
| D86 Immagini fatte fino alla 0.0.5 | Non si leggono più: nessuna seed era stata salvata così | Decisa |
| D87 Parole negli appunti | Un pulsante, anche senza mostrarle; per 60 secondi, e date solo a chi incolla (R-EST-6) | Decisa; i modi e la durata da rivedere |
| D88 Ordine nelle cartelle | Nome, ultima modifica, tipo, dimensione, nei due versi (R-GUI-6) | Decisa |
| D89 Due codici QR | Uno con i numeri (SeedQR), uno con le parole separate da spazi (R-EST-1) | Decisa |
| D90 Versioni delle librerie | Una tabella leggibile accanto a `flake.lock`, controllata a ogni verifica, e le versioni vere nella ricetta (R-VER-7) | Decisa |
| D91 Altre cinque lingue | Francese, spagnolo, portoghese (del Portogallo), tedesco e russo. I valori delle opzioni dei comandi (`parole`, `codice`, `propria`) restano gli stessi in ogni lingua | Decisa |
| D92 Icona | Un lucchetto con il cappello dell'omino del bivio | Decisa |
| D93 Pubblicazione | Il repository diventa pubblico con la 0.0.8, storia compresa | Decisa |
| D94 Che cosa è | Un attrezzo da includere nel sistema live di altri, nel menu e sul desktop: chi fa il sistema include lui, e qui si danno istruzioni chiare. L'immagine propria si conserva, ferma (R-AMB-7, R-AMB-10) | Decisa |
| D95 Lingua iniziale | Quella del sistema; inglese, se non è fra le sette (R-GUI-13) | Decisa |
| D96 Hash dello zip aperto | Tolto dalla ricetta: confermava a chi indovina il contenuto (R-RIC-4). Le ricette già scritte si leggono | Decisa, da rivedere |
| D97 Password ripetitive | Si rifiuta una password propria con meno di 6 caratteri diversi: è l'unica debolezza che un programma può riconoscere con certezza (R-PWD-1) | Decisa, da rivedere |
| D98 Nomi delle opzioni | Inglesi e italiani insieme; quelli italiani già in uso restano (R-CLI-10) | Decisa, da rivedere |
| D99 Lingua del README | Inglese il principale, italiano quello accanto | Decisa, da rivedere |
| D100 Posto delle domande | In mezzo alla finestra, col resto spento; prima stavano in basso, e chi non le vedeva cliccava a vuoto (R-GUI-14) | Decisa |

## 15. Storico delle versioni

| Versione | Data | Modifiche |
| --- | --- | --- |
| 1.0 (bozza) | 19/12/2026 | Prima stesura; decisioni D1–D29; cinque scelte di dettaglio in revisione |
| 1.1 (bozza) | 19/12/2026 | Le cinque scelte di dettaglio confermate e registrate come D30–D34; verificata la presenza di `pyzipper` in nixpkgs |
| 1.2 (bozza) | 23/12/2026 | Decisioni D35–D43, nate dalle prove sulle librerie vere; chiariti la numerazione delle celle, i record della sola password, il campo `commit`, le periferiche di R-AMB-8; link interni al repository |
| 1.3 (bozza) | 23/12/2026 | Allineate al programma: D44, D45, R-GUI-6, moduli aggiunti, opzioni dei comandi, memoria minima misurata; correzioni nate dalla seconda implementazione (normalizzazione delle password, record della sola password, seed che non supera i controlli) |
| 1.4 (bozza) | 24/12/2026 | Dopo la prima prova del maintainer: interfaccia nuova (D46–D61), giochi facoltativi, dieci record, 12 o 24 parole alla fine, fiducia al posto dei livelli di garanzia, prova di recupero proposta e non imposta |
| 1.5 (bozza) | 24/12/2026 | Due viaggi (D62–D70): caselle tolte e sette record, 24 parole già scelte, bivio, nascondiglio su misura, tre tipi di password, ricetta come mappa del tesoro, ritorno al posto della prova di recupero, tema iniziale Scacchi chiaro |
| 1.6 (bozza) | 25/12/2026 | La cifratura si può togliere, con un avviso (D64, D73); ricetta su carta in tre stili e quattro formati, stampa dal programma (D71, D72) |
| 1.7 (bozza) | 25/12/2026 | Versione 0.0.4: inglese (D74), sovrascrittura su richiesta (D75), cartelle a icone con anteprima, trascinamento e JPEG (D76) |
| 1.8 (bozza) | 26/12/2026 | Versione 0.0.5: la barca aspetta un clic prima del chip (D77), tre porte già scelte (D78), una cartella per compito (D79), le fonti in una fila che può solo allungarsi, ridotta una volta sola (D80), avvisi su password uguali e immagine senza archivio (D81, D82) |
| 1.9 (bozza) | 27/12/2026 | Versione 0.0.6: licenza (D83), suite di prove estesa (D84), requisiti R-TEST-15–20; steganografia versione 2 (D85, D86); parole negli appunti (D87), ordine nelle cartelle (D88), due codici QR (D89), versioni delle librerie (D90) |
| 2.0 (bozza) | 28/12/2026 | Versione 0.0.7: francese, spagnolo, portoghese, tedesco e russo (D91, R-GUI-13); icona nuova (D92) |
| 2.1 (bozza) | 28/12/2026 | Versione 0.0.8, la prima pubblica (D93): attrezzo da includere (D94, R-AMB-10, R-TEST-21), lingua del sistema (D95), correzioni nate dalla revisione della sicurezza (D96, D97, R-AMB-1, R-PROVA-2), nomi inglesi delle opzioni (D98), domande in mezzo alla finestra (D100, R-GUI-14) |
