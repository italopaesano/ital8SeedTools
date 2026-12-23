> **Documento superato.** Sostituito da `SPEC.md` il 19/12/2026 (decisione D29). Conservato come storia del progetto: non è più vincolante.

# Specifiche v0 — Generatore di seed phrase

Dec 17, 2026 · @Italo

Comandi Python separati e componibili per generare, mostrare, proteggere, nascondere e recuperare una seed phrase BIP39. La generazione guidata usa un’interfaccia GTK4 che alterna tre prove umane e tre letture di generatori casuali.

## Riferimenti e requisiti generali

Gli strumenti implementano la [Parte I del manifesto](docs/01%20Manifesto%20Parte%20I%20-%20Le%20Basi.md) e la [Parte II](docs/02%20Manifesto%20Parte%20II%20-%20Cifratura%20occultamento%20e%20recupero.md). Ogni requisito rimanda al principio, alla premessa (P1–P3) o al corollario (C1–C18) da cui discende.

Il formato dei file è definito nella [Specifica del formato v1](docs/03%20Format%20Specification%20v1%20draft.md), in inglese e versionata separatamente: in caso di differenze, prevale quella.

- **R-GEN-1.** Il numero di parole, 12 o 24, si sceglie all’inizio e non cambia durante la sessione.
- **R-GEN-2.** Ogni fase entra nell’accumulatore come record separato, con etichetta e lunghezza (principio fondamentale, P2).
- **R-GEN-3.** Il nucleo crittografico (accumulatore, estrazione, strati, busta) è una libreria separata, senza dipendenze da GTK, condivisa da tutti i comandi; ogni modulo resta sotto le 200 righe (C1).
- **R-GEN-4.** Lista di parole: solo inglese. BIP39 sconsiglia le liste in altre lingue, e molti wallet accettano solo quella inglese.
- **R-GEN-5.** Il codice di produzione non contiene alcun percorso per sostituire le fonti con dati preparati. La modalità di prova è un programma separato (vedi Verifica e test).

## Architettura: comandi separati

Ogni comando fa una cosa sola e si usa da solo o in sequenza con gli altri (C16). I comandi si passano i dati tramite input e output standard, che restano in memoria; nessun segreto passa sulla riga di comando (C6, C14).

| Comando | Funzione | Ingresso | Uscita |
| --- | --- | --- | --- |
| `seed-gen` | Generazione guidata con interfaccia GTK4, fasi F0–F3 | Prove umane e generatori | Seed |
| `seed-show` | Mostra la seed come parole o come SeedQR | Seed | Schermo |
| `seed-wrap` | Strato interno: password allungata e 7z AES-256 | Seed o file qualsiasi | Busta cifrata |
| `seed-hide` | Nasconde dati in un’immagine PNG | Dati e immagine | Immagine |
| `seed-reveal` | Estrae i dati nascosti | Immagine | Dati |
| `seed-pack` | Contenitore esterno, 7z predefinito o zip, con password debole | File | Archivio |
| `seed-unwrap` | Riconosce e toglie gli strati uno alla volta | Archivio, immagine o busta | Seed |
| `seed-check` | Verifiche: checksum BIP39, vettori di prova, andata e ritorno | Seed o file | Esito |

Il prefisso `seed-` è provvisorio: il nome del progetto, da definire, inizierà con ital8 (D8). L’interfaccia GTK4 propone ricette, cioè sequenze di comandi già composte, ma non ne impone nessuna.

## Ambiente di esecuzione

Il programma gira su un sistema live NixOS avviato da USB, con dipendenze incluse nell’immagine (C2).

- **R-AMB-1.** All’avvio il programma controlla: nessuna interfaccia di rete attiva oltre a loopback, swap disattivata, dischi interni non montati, generatore registrato in `/dev/hwrng`, presenza e leggibilità di `/dev/tpmrm0`. Il risultato è mostrato a schermo.
- **R-AMB-2.** Se un controllo fallisce compare un avviso; si prosegue solo con una conferma esplicita.
- **R-AMB-3.** Nessuna scrittura su disco, nessun log, nessun uso degli appunti, nessun segreto stampato sul terminale (C6).
- **R-AMB-4.** Dipendenze: Python 3, PyGObject con GTK4, `python-mnemonic` di Trezor per la conversione in parole; py7zr per il 7z, argon2-cffi per Argon2id, segno per il QR, embit per il fingerprint. scrypt con la libreria cryptography: hashlib.scrypt non accetta un limite di memoria oltre 2^31 − 1 byte, quindi non può calcolare i parametri predefiniti (2 GiB). HMAC-SHA-256 e HKDF usano solo la libreria standard (`hmac`, `hashlib`).
- **R-AMB-5.** I segreti stanno in `bytearray` e vengono sovrascritti a fine sessione.

* **R-AMB-6.** L’immagine live dà la lettura di `/dev/hwrng` a un gruppo dedicato con una regola udev, e l’accesso a `/dev/tpmrm0` tramite il gruppo `tss`; l’utente del sistema live appartiene a entrambi. Il programma gira come utente normale, mai come root (D5).

- **R-AMB-7.** Macchina dedicata, usata solo offline; scheda wireless rimossa o disattivata dal firmware.
- **R-AMB-8.** Il sistema live non monta i dischi interni della macchina: il sistema installato non viene mai eseguito né letto.
- **R-AMB-9.** Chiavetta con protezione da scrittura o immagine montata in sola lettura; nessuna periferica oltre alla chiavetta, preferibilmente con la tastiera integrata di un portatile.
- **R-AMB-10.** Prima di ogni uso si verifica l’hash dell’immagine live rispetto a quello pubblicato con il flake.

Limite dichiarato: Python non garantisce la cancellazione dalla memoria, perché stringhe e `bytes` non si possono sovrascrivere. La protezione reale è lo spegnimento del sistema live a fine sessione.

## Flusso

Le tre prove umane si alternano alle tre letture dei generatori, e ognuna entra nell’accumulatore come record separato. Solo l’ultimo stato viene espanso nella seed phrase.

*Diagram: Sei fasi alternate confluiscono in un solo accumulatore (flusso del generatore · 6 fasi, 1 accumulatore)*

L’ordine delle fasi è fisso. Se una fonte manca, il suo record entra comunque con un’etichetta che lo dichiara.

## Fasi in dettaglio

Tutti i tempi sono letti con `time.monotonic_ns()` dentro il gestore di ogni evento, in nanosecondi. Si registra anche il timestamp dell’evento fornito da GTK, in millisecondi.

### F0 — Configurazione

- Controlli d’ambiente (R-AMB-1) e scelta tra 12 e 24 parole.
- Lettura di `/sys/class/misc/hw_random/rng_current`, che dice quale generatore hardware è attivo, per esempio quello del TPM, oppure `none`. Se vale none, si controlla se /dev/tpmrm0 esiste ed è leggibile.
- Inizializzazione dell’accumulatore (vedi Codifica).

### F1 — Frase

- L’utente digita almeno 3 parole separate da spazi, anche senza senso.
- Si registrano il testo finale e ogni evento di tastiera: pressione o rilascio, codice del tasto, i due timestamp. Le correzioni restano nella sequenza.
- Incolla disattivato: un testo incollato non ha tempi di digitazione.

### G1 — Kernel

- `os.getrandom(32)`: chiamata diretta al CSPRNG del kernel, bloccante finché il generatore non è inizializzato.
- Si registrano i 32 byte e il tempo prima e dopo la chiamata.

### F2 — Griglia colorata

- Griglia 5 × 5 di numeri colorati, disposti in ordine casuale con byte del kernel. La disposizione non riceve credito.
- L’utente clicca almeno 12 celle nell’ordine che preferisce.
- Per ogni clic si registrano numero, colore, coordinate in pixel con decimali, timestamp. Tra un clic e l’altro si registra ogni movimento del puntatore con coordinate e tempo.
- Dati della fase limitati a 64 KiB.

### G2 — Generatore hardware

- La sorgente si sceglie a ogni avvio, in cascata, perché il programma è di uso generale e ogni macchina offre generatori diversi.
- **Prima scelta:** 32 byte da `/dev/hwrng`, se `rng_current` indica un generatore registrato. Etichetta `G2-hwrng`.
- **Seconda scelta:** 32 byte dal TPM, con il comando TPM2\_GetRandom scritto direttamente su `/dev/tpmrm0`, senza passare da `/dev/hwrng`. Serve dove il kernel non registra il TPM come generatore, come su molti fTPM AMD. Il TPM può restituire meno byte di quelli chiesti, quindi la richiesta si ripete fino a 32. Etichetta `G2-tpm`.
- **Ricaduta:** `os.getrandom(32)`, etichetta `G2-kernel`, credito 0.
- Lo schermo dichiara la sorgente usata e il suo credito.
- Verifica del 19/12/2026 sulla macchina di sviluppo: `/dev/hwrng` senza generatore registrato (`none`), lettura diretta del TPM da `/dev/tpmrm0` funzionante.

### F3 — Dadi

L’utente sceglie una modalità:

1. **Dadi fisici completi:** 50 lanci per 12 parole, 100 per 24.
2. **Dadi fisici rapidi:** 3 lanci.
3. **Dado virtuale:** 3 clic su un pulsante; il valore è generato dal kernel e conta solo il tempo del clic.

Con i dadi fisici i valori si inseriscono con sei pulsanti (1–6), uno per lancio, con un contatore a vista. Lo schermo consiglia dadi da casinò e lanci in un bicchiere.

### G3 — Generatore hardware

Come G2: una nuova lettura dalla stessa sorgente scelta in G2, con etichetta `G3-hwrng`, `G3-tpm` o `G3-kernel`. Due letture della stessa sorgente contano come una sola (P1).

## Codifica dei record nell’accumulatore

L’accumulatore è una catena di HMAC-SHA-256 in cui lo stato precedente fa da chiave. Equivale a HKDF-Extract con lo stato come sale e il record come materiale d’ingresso.

```text
acc₀ = HMAC-SHA-256(chiave = "seedgen-v0/init", msg = numero di parole, 1 byte)
accᵢ = HMAC-SHA-256(chiave = accᵢ₋₁,         msg = recordᵢ)

record = lunghezza etichetta (1 byte) ‖ etichetta ASCII
       ‖ lunghezza dati (8 byte, big-endian) ‖ dati
```

Regole di serializzazione (P2):

- Interi a larghezza fissa, big-endian; numeri con la virgola in IEEE-754 a 64 bit, big-endian; testo in UTF-8.
- Tutti i nove record entrano sempre, nell’ordine della tabella. L’etichetta dice quale fonte è stata usata davvero.

| Ordine | Etichetta | Dati |
| --- | --- | --- |
| 1 | F1-testo | Testo finale in UTF-8 |
| 2 | F1-tasti | Per evento: tipo (1 byte), codice tasto (4), tempo ns (8), tempo GTK ms (4) |
| 3 | G1-kernel | 32 byte, tempo prima (8), tempo dopo (8) |
| 4 | F2-griglia | Disposizione: 25 coppie numero (1 byte) e colore (1 byte) |
| 5 | F2-clic | Per clic: cella (1), x (8), y (8), tempo ns (8), tempo GTK ms (4) |
| 6 | F2-moto | Per evento: x (8), y (8), tempo ns (8) |
| 7 | G2-hwrng, G2-tpm oppure G2-kernel | 32 byte, tempo prima (8), tempo dopo (8) |
| 8 | F3-dadi-completi, F3-dadi-rapidi oppure F3-dado-virtuale | Per lancio: valore (1), tempo ns (8) |
| 9 | G3-hwrng, G3-tpm oppure G3-kernel | 32 byte, tempo prima (8), tempo dopo (8) |

## Estrazione finale e presentazione delle parole

L’ultimo stato dell’accumulatore viene sempre espanso a 32 byte, qualunque sia il numero di parole. Per 12 parole si tengono i primi 16 byte; poi la conversione in parole.

```text
okm      = HKDF-Expand(PRK = acc₉, info = "seedgen-v0/bip39", L = 32 byte)
entropia = okm intero per 24 parole; primi 16 byte di okm per 12 parole
parole   = python-mnemonic, lista inglese, da entropia
```

Perché il troncamento è sicuro: i primi byte di un’uscita uniforme sono anch’essi uniformi, quindi i primi 16 byte valgono 128 bit, cioè l’obiettivo T per 12 parole. Con SHA-256, a parità di `info`, i primi 16 byte di un’espansione a 32 coincidono con un’espansione diretta a 16: il risultato è identico, ma resta un solo percorso di codice da verificare (C1).

Il numero di parole non serve più in `info`: è già dentro acc₀, quindi a parità di ingressi le frasi da 12 e da 24 parole restano diverse.

- **R-EST-1.** Il pulsante «Mostra» fa scegliere tra le parole numerate in caratteri grandi e un SeedQR Standard, il formato QR per seed phrase definito da SeedSigner, che codifica gli indici BIP39 come cifre. La visualizzazione si nasconde da sola dopo 120 secondi, o subito con un pulsante, e si può richiamare finché la sessione è aperta. Nessuna copia negli appunti; lo schermo avvisa di non fotografare il QR con un dispositivo connesso.
- **R-EST-2.** Dopo la conferma “ho trascritto”, il programma chiede di reinserire 3 parole in posizioni scelte a caso, per controllare la trascrizione.
- **R-EST-3.** Un errore riporta alla schermata delle parole. Il controllo non si salta.
- **R-EST-4.** A controllo superato si sovrascrivono tutti i `bytearray` della sessione e compare l’invito a spegnere il sistema.

* **R-EST-5.** A fine sessione compare il fingerprint della chiave principale: 8 caratteri esadecimali, calcolato con `embit` senza passphrase, da annotare per verificare il ripristino (D3).

## Conteggio prudente dell’entropia e livelli di garanzia

L’entropia non si misura dall’uscita: il programma la conta per costruzione, assegnando a ogni fonte un credito prudente. L’obiettivo T vale 128 bit per 12 parole e 256 per 24.

| Fonte | Credito prudente | Motivo |
| --- | --- | --- |
| G1, kernel | 256 bit | CSPRNG inizializzato, fonte primaria |
| G2 e G3, `/dev/hwrng` | 256 bit, una volta sola | Origine fisica diversa dal kernel; due letture della stessa sorgente contano come una (P1) |
| G2 e G3, TPM letto direttamente | 256 bit, una volta sola | Indipendente dallo stato del kernel, ma firmware chiuso sullo stesso chip della CPU: P1 soddisfatta solo in parte, e lo schermo lo dichiara |
| G2 e G3, kernel di riserva | 0 bit | Stessa fonte di G1 (P1) |
| Dadi fisici | 2,58 bit a lancio | log₂ 6, supponendo dadi equilibrati |
| Dado virtuale | 0 bit | Generato dal kernel |
| Testo, tasti, clic, movimenti | 0 bit | Input umano, non misurabile |

I dadi completi sono 50 lanci per 12 parole (129,2 bit) e 100 per 24 (258,5 bit): 99 lanci darebbero 255,9 bit, sotto la soglia.

| Livello | Condizione | Fonti forti indipendenti |
| --- | --- | --- |
| Completo | Kernel e dadi fisici con credito ≥ T | Due, di cui una esterna al computer (C3) |
| Intermedio | Kernel e generatore hardware (`/dev/hwrng` o TPM), dadi sotto T | Due, entrambe interne al computer |
| Ridotto | Solo kernel | Una |

- **R-CON-1.** Prima di mostrare le parole, una schermata riassume i crediti di ogni fonte e il livello raggiunto.
- **R-CON-2.** Sotto il livello Completo compare un avviso che nomina le fonti mancanti; si prosegue solo con una conferma esplicita.

## Interfaccia: sequenza delle schermate

Una sola finestra GTK4 a schermo intero; si avanza solo in avanti, salvo il ritorno previsto da R-EST-3. Le letture dei generatori (G1–G3) mostrano solo un indicatore di avanzamento, mai i byte.

1. **Avvio:** esito dei controlli d’ambiente, generatore hardware rilevato, scelta tra 12 e 24 parole.
2. **Frase (F1):** campo di testo, contatore delle parole, incolla disattivato.
3. **Griglia (F2):** 25 celle colorate, contatore dei clic, pulsante “avanti” attivo dopo 12 clic.
4. **Dadi (F3):** scelta della modalità con il credito di ciascuna, poi sei pulsanti 1–6 o il pulsante del dado virtuale.
5. **Riepilogo:** crediti per fonte, livello di garanzia, eventuale avviso (R-CON-1, R-CON-2).
6. **Parole:** visualizzazione unica (R-EST-1).
7. **Controllo:** reinserimento di 3 parole (R-EST-2).
8. **Fine:** conferma della cancellazione e invito a spegnere.

## Busta e intestazione

I formati standard (7z, zip, PNG) si riconoscono dalla loro firma iniziale. I dati propri del progetto viaggiano in una busta: firma di 4 byte `SGEN`, lunghezza dell’intestazione su 4 byte big-endian, intestazione in JSON UTF-8, poi il contenuto.

L’intestazione è in chiaro e leggibile a occhio, per il recupero manuale (C11, C12).

| Chiave JSON | Contenuto |
| --- | --- |
| `format` | Versione del formato della busta |
| `type` | Tipo di busta, per esempio `wrap-c` |
| `created` | Data di creazione dello strato, ISO 8601 UTC |
| `program` | Nome, versione e commit del programma |
| `kdf` | `argon2id` oppure `scrypt` |
| `params` | Parametri della KDF |
| `salt` | 16 byte casuali, in esadecimale |
| `key_encoding` | Come la chiave diventa la password del 7z: `hex-lower` |
| `payload_length` | Lunghezza in byte dell’archivio interno |

Dentro lo strato interno la seed è un file `seed.json` con parole, lista usata, numero di parole, versione del programma, data di creazione e fingerprint.

## Strati di protezione

Tre comandi costruiscono gli strati della Parte II; ciascuno si può usare da solo.

### seed-wrap — strato interno (modalità C)

```text
password (parole BIP39 inglesi, UTF-8 NFKD)
 → Argon2id (predefinito: 2 GiB, 1 passata, 4 corsie)
   oppure scrypt (N = 2^21, r = 8, p = 1: 2 GiB)
 → 32 byte → esadecimale minuscolo → password del 7z
 → 7z AES-256 con intestazione cifrata, scritto con py7zr
```

- **R-WRAP-1.** I parametri predefiniti di Argon2id seguono la prima raccomandazione dell’RFC 9106. Si possono abbassare, e il valore usato finisce comunque nell’intestazione.
- **R-WRAP-2.** La password si genera con l’accumulatore della Parte I, come sequenza di almeno 8 parole BIP39 inglesi (88 bit).
- **R-WRAP-3.** Il 7z si scrive con `py7zr`, dentro il programma: la password non passa mai a un processo esterno.
- **R-WRAP-4.** Prima di uscire, il comando decifra subito il risultato e lo confronta con l’originale (C13).

### seed-hide e seed-reveal — steganografia

- I dati nascosti sono la busta completa: intestazione e 7z cifrato (D1).
- **Metodo:** bit meno significativi dei canali colore dei pixel di un PNG. L’ordine dei pixel da modificare si ricava dalla password della steganografia tramite Argon2id a 64 MiB; i dettagli sono nella sezione 7 della specifica del formato.
- **Carico:** la lunghezza dei dati nascosti precede i dati; il carico è limitato a una piccola frazione dei bit disponibili, perché le modifiche restino sparse. La soglia è l’1 % dei bit disponibili.
- **Immagine di copertura:** deve nascere PNG, per esempio uno screenshot, un grafico o un documento scansionato. Una fotografia in PNG è insolita e attira l’attenzione.

### seed-pack — contenitore esterno

- 7z con intestazione cifrata (predefinito) oppure zip, con password debole e credito zero.
- Il compito è la deterrenza e la protezione dell’immagine dalla ricompressione; entrambi i formati comprimono senza perdita.

## Recupero

Il recupero deve funzionare anche anni dopo, con o senza il programma (C11).

- **R-REC-1.** `seed-unwrap` riconosce lo strato dalla firma iniziale, chiede la password, lo toglie e ripete finché trova `seed.json`. Per le immagini chiede se tentare l’estrazione steganografica.
- **R-REC-2.** Un errore indica quale strato ha fallito: contenitore, immagine o strato interno. Con una password sbagliata py7zr segnala un archivio non valido (Bad7zFile): il messaggio deve dire «password sbagliata o archivio corrotto».
- **R-REC-3.** Procedura manuale scritta per un tecnico che non conosce il progetto, senza il programma (D2): OpenSSL 3.2 o successivo per Argon2id o scrypt, `7zz` per il 7z. La procedura include vettori di prova con valori noti.
- **R-REC-4.** Il recupero gira nello stesso ambiente della generazione: sistema live, offline, nessun file su disco.

* **R-REC-5.** La procedura manuale è un documento a parte, la [Procedura di recupero manuale](docs/04%20Procedura%20di%20recupero%20manuale%20v1%20bozza.md), in italiano, su carta e in copia digitale nel kit. Lo strato steganografico si apre reimplementando la sezione 7 della specifica del formato, verificata prima sui vettori di prova.

## Ricetta del backup

Ogni backup ha una ricetta (C18): descrive la catena degli strati, senza segreti. Il formato è nella sezione 9 della specifica del formato.

- **R-RIC-1.** La ricetta la scrivono i comandi stessi, uno strato alla volta, mai l’utente a mano.
- **R-RIC-2.** Contiene data, versione e commit del programma, hash di `flake.lock`, la catena degli strati con tipo, metodo, versione e parametri non segreti, e l’hash SHA-256 di ogni file prodotto. Fingerprint e luogo del backup sono facoltativi.
- **R-RIC-3.** Non contiene mai password, indizi sulle password o i luoghi in cui sono custodite.
- **R-RIC-4.** `seed-unwrap --ricetta` segue la catena da solo.
- **R-RIC-5.** A fine creazione lo schermo ricorda di custodire la ricetta separata dal backup, per esempio con il kit di recupero.

## Versionamento e pacchettizzazione

Ogni file prodotto deve poter essere ricondotto alla versione esatta che lo ha creato (C15).

- **R-VER-1.** Versioni semantiche (maggiore.minore.correttiva) per il programma, e un numero separato per il formato della busta.
- **R-VER-2.** Ogni busta registra la versione del programma e il commit del codice sorgente.
- **R-VER-3.** Ogni nuova versione legge tutti i formati precedenti.
- **R-VER-4.** Un flake Nix fornisce comandi, dipendenze e immagine NixOS live; `flake.lock` fissa ogni versione. Lo stesso flake fa da kit di recupero.
- **R-VER-5.** Un pacchetto Python per altre distribuzioni è facoltativo.

* **R-VER-6.** Orizzonte di 10 anni (C17): `seed-check` segnala gli strati creati da più di 10 anni o con parametri sotto quelli raccomandati, e propone la ricifratura.

## Verifica e test

Ogni componente del nucleo si verifica contro valori pubblicati da altri, e l’intera catena contro una seconda implementazione (C7).

- **R-TEST-1.** HKDF e HMAC: test vector dell’RFC 5869.
- **R-TEST-2.** Conversione in parole: test vector ufficiali BIP39 (`vectors.json` di Trezor).
- **R-TEST-3.** Accumulatore: record di prova fissi con uscite attese, pubblicati nel repository.
- **R-TEST-4.** Seconda implementazione indipendente, per esempio in Node con `node:crypto` e `@scure/bip39`: dagli stessi record di prova deve produrre le stesse parole.
- **R-TEST-5.** Modalità di prova: programma separato, senza interfaccia, che legge i record da file e stampa ogni stato intermedio dell’accumulatore. Il programma di produzione non può caricarlo (R-GEN-5).
- **R-TEST-6.** Verifica finale dell’utente: ripristino della frase in una seconda implementazione offline e confronto di fingerprint e primo indirizzo.

* **R-TEST-7.** Verifica incrociata del 7z in entrambe le direzioni: scritto con `py7zr` e letto con `7zz`, e viceversa, a ogni versione. Prima prova superata il 19/12/2026 con py7zr 1.1.4 e 7-Zip 26.00: 12 controlli su 12, compresi intestazione cifrata, password esadecimale e rifiuto della password sbagliata.
* **R-TEST-8.** Argon2id contro i vettori di prova dell’RFC 9106, scrypt contro quelli dell’RFC 7914.
* **R-TEST-9.** Andata e ritorno per ogni ricetta e per ogni coppia di comandi componibili.
* **R-TEST-10.** La procedura manuale di recupero si esegue sui vettori di prova a ogni versione.

- **R-TEST-11.** I vettori sono nel documento [Test Vectors v1](docs/05%20Test%20Vectors%20v1%20draft.md) e nei file JSON del repository. Le uscite attese dei vettori nostri si accettano solo quando due implementazioni indipendenti coincidono; fino ad allora valgono `PENDING`.

## Fuori ambito

Cifratura, occultamento e recupero sono ora nell’ambito. Restano fuori dalla versione 0: passphrase BIP39, derivazione di indirizzi, suddivisione della frase in quote (SLIP-39), stampa e conservazione fisica dei supporti.

## Decisioni

Le decisioni segnate come ipotesi sono state assunte in mancanza di risposta e restano da confermare.

| Decisione | Scelta | Stato |
| --- | --- | --- |
| D1 Steganografia | PNG, metodo proprio sui pixel | Decisa |
| D2 Destinatario della procedura di recupero | Tecnico che non conosce il progetto | Ipotesi |
| D3 Fingerprint a fine sessione | Sì, calcolato con `embit` | Ipotesi |
| D4 Griglia di F2 | 5 × 5, almeno 12 clic | Ipotesi |
| D5 Accesso ai generatori hardware | `/dev/hwrng` con regola udev e gruppo dedicato; `/dev/tpmrm0` con il gruppo `tss`; programma come utente normale | Ipotesi |
| D6 Controlli d’ambiente falliti | Sempre avviso con conferma | Decisa |
| D7 Scomparsa della visualizzazione | 120 secondi, o subito con un pulsante | Decisa |
| D8 Nome del progetto | Da definire; inizierà con `ital8` | Aperta |
| D9 Specifica del formato | Documento separato, in inglese | Ipotesi sulla lingua |
| D10 KDF della steganografia | Argon2id a 64 MiB | Ipotesi |
| D11 Soglia del carico nascosto | 1 % dei bit disponibili | Ipotesi |
| D12 Ricetta del backup | Sì, generata dai comandi, custodita separata dal backup | Decisa |
| D13 Steganografia nella procedura manuale | Solo dalla specifica, senza decodificatore distribuito | Decisa |
| D14 Supporto della procedura | Carta e copia digitale nel kit | Decisa |
| D15 Lingua della procedura | Italiano | Decisa |
| D16 Collaudo della procedura | Eseguito dall’autore; prova esterna consigliata | Decisa |
| D17 Uscite attese dei vettori nostri | Accettate solo se due implementazioni indipendenti coincidono | Decisa |
| D18 Copertura dei vettori di steganografia | Sintetica, definita da formula | Decisa |
| D19 Parametri delle KDF nei vettori | Varianti rapide e predefinite | Decisa da Claude su delega |
| D20 Dove vivono i vettori | File JSON nel repository e documento; sezione 7 stampata nel kit | Decisa |
| D21 Libreria per scrypt nel programma | `cryptography`, perché `hashlib.scrypt` non arriva a 2 GiB | Ipotesi, nata dalle verifiche del 19/12/2026 |
| D22 Sorgente di G2 e G3 | Cascata rilevata a ogni avvio: `/dev/hwrng`, poi TPM letto direttamente, poi kernel | Ipotesi, dall’indicazione di uso generale |
