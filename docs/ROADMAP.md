# ROADMAP — Ital8SeedTools

> Dalle specifiche alla versione 1.0, in ordine di dipendenza. Ogni fase dichiara quando è finita e quali requisiti di [`SPEC.md`](../SPEC.md) copre. Si spunta quando è verificato, non quando è scritto.

**Nessuna seed vera prima della fine della Fase 9.** Fino ad allora si usano solo seed di prova.

## Verso la 1.0

- [x] **Fase 0 — Specifiche 1.2**
  Solo documenti: le decisioni nate dalle prove sulle librerie vere. *Finita quando* le modifiche ai testi sono registrate.
  - [x] Decisioni D35–D43 e requisiti nuovi (R-CLI-8, R-CLI-9, R-REC-5, R-GUI-5)
  - [x] C6 allineato con D27; vecchi nomi `seed-*` e rimandi alle specifiche v0 corretti
  - [x] R-AMB-8: ammesse le chiavette di destinazione, senza le quali non si poteva salvare nulla
  - [x] Vettori GEN-ACC-1, WRAP-1 e RECIPE-1 resi univoci; aggiunti GEN-PWD-1 e GEN-PWD-2
  - [x] Link interni al repository

- [x] **Fase 1 — Scheletro**
  *Finita quando* `nix flake check` passa su una copia pulita del repository.
  Requisiti: R-DEP-1, 2; R-AMB-5; R-VER-1, 2, 4; R-TEST-1, 2, 8.
  - [x] `flake.nix` con le versioni delle librerie già provate
  - [x] Pacchetto `ital8_seed_tools` con versione, commit e hash di `flake.lock`
  - [x] Moduli di base: `secret_buffer`, `messages`, `canonical_json`, `buildinfo`
  - [x] Vettori ufficiali (RFC e BIP39) come primi test
  - [x] Controlli automatici: moduli sotto le 200 righe, niente GTK nel nucleo, niente generatori non crittografici, hash dei documenti

- [x] **Fase 2 — Generazione**
  *Finita quando* gli stessi record danno sempre le stesse parole e i valori ufficiali tornano tutti.
  Requisiti: R-ACC; R-EST-0, 5; R-GEN-1; R-CON; R-PWD-1, 2, 3; R-TEST-3, 5.
  - [x] Accumulatore ed estrazione di 12 o 24 parole
  - [x] Password interna di 8 parole, anche per un contenuto già esistente
  - [x] Fingerprint confrontato con i valori ufficiali BIP32
  - [x] Crediti e tre livelli di garanzia
  - [x] Programma di prova che ripete una generazione da record salvati, fuori dal pacchetto

- [x] **Fase 3 — Strati, catena e ricetta**
  *Finita quando* una seed di prova e uno zip fanno andata e ritorno identici, e `7zz` apre i nostri archivi.
  Requisiti: R-DEP-3, 4; R-AMB-3; R-WRAP; R-STEGO; R-PACK; R-PROVA; R-REC-1, 2, 5; R-RIC-2, 3, 4, 5; R-VER-3; R-TEST-7.
  - [x] Derivazione delle chiavi, busta e `seed.json`
  - [x] Strato interno 7z, ridecifrato prima di consegnarlo
  - [x] Steganografia, con rifiuto dei PNG a 16 bit
  - [x] Contenitore esterno 7z o zip
  - [x] Ricetta senza segreti
  - [x] Catena completa in memoria, per una seed e per un file qualsiasi
  - [x] File corrotti e password sbagliate: sempre un errore chiaro

- [x] **Fase 4 — Seconda implementazione, formato congelato**
  *Finita quando* non resta nessun `PENDING`. Da qui in poi, cambiare il formato significa fare la versione 2.
  Requisiti: R-TEST-4, 11.
  - [x] Implementazione in Node scritta da un agente separato, che riceve solo i documenti
  - [x] Confronto: ogni differenza si risolve sul testo, corretto se è ambiguo
  - [x] Valori `PENDING` sostituiti, con i commit delle due implementazioni

- [x] **Fase 5 — Hardware, ambiente, impostazioni**
  *Finita quando* ogni sorgente e ogni controllo è stato visto riuscire e fallire in macchina virtuale.
  Requisiti: R-AMB-1, 2, 6; R-G; R-TPM; R-SET; R-TEST-12.
  - [x] Sorgenti in cascata: `/dev/hwrng`, TPM, kernel
  - [x] Lettura del TPM provata anche su risposte corte, troncate e con errore
  - [x] Controlli su rete, swap, dischi e generatori
  - [x] `settings.toml`
  - [x] Montaggio della chiavetta di destinazione da utente normale

- [x] **Fase 6 — Comandi da terminale**
  *Finita quando* una seed di prova si recupera sia con i comandi sia con la sola procedura scritta.
  Requisiti: R-CLI; R-PWD-4; R-RIC-2; R-REC-3; R-VER-6; R-TEST-9, 10, 13.
  - [x] `i8st-show`, `i8st-wrap`, `i8st-hide`, `i8st-reveal`, `i8st-pack`, `i8st-unwrap`, `i8st-check`
  - [x] Password solo dal terminale, codici d'uscita, `--ricetta`
  - [x] Parole mostrate senza restare nella cronologia del terminale
  - [x] Prove dei comandi in catena e delle scritture su disco
  - [x] Procedura di recupero manuale eseguita alla lettera sui file prodotti

- [x] **Fase 7 — Interfaccia**
  *Finita quando* i tre percorsi arrivano in fondo e su disco ci sono solo i file scelti.
  Requisiti: R-GUI; R-F1, R-F2, R-F3; R-GEN-2; R-EST-1, 2, 3, 4, 5; R-CON; R-RIC-1; R-STEGO-4, 6; R-AMB-5a; R-TEST-9, 13.
  - [x] Percorso «Genera», compreso `i8st-gen`
  - [x] Percorso «Proteggi», con prova di recupero immediata
  - [x] Percorso «Recupera», con salvataggio dei file qualsiasi
  - [x] Niente copia e incolla dei segreti, cache di GTK spente
  - [x] I tre percorsi eseguiti su uno schermo virtuale con tasti e clic simulati (in macchina virtuale: Fase 8)

- [x] **Fase 8 — Immagine live**
  *Finita quando* l'immagine completa tutto il ciclo in macchina virtuale.
  Requisiti: R-AMB-7, 8, 9; R-REC-4; R-VER-4.
  - [x] Immagine dallo stesso flake: niente rete né swap, dischi interni non montati, tastiera italiana
  - [x] Avvio diretto nel programma
  - [x] Kit di recupero: `7zz`, OpenSSL con Argon2, documenti e un wallet offline
  - [x] Memoria minima misurata
  - [x] `nix flake check` superato per intero il 23/12/2026. Il blocco precedente veniva dalla prova: a PC molto carico il TPM simulato non rispondeva in tempo e il kernel lo scartava

- [x] **Versione 0.0.2 — Interfaccia rifatta**
  Dopo la prima prova del maintainer. Scaletta, scelte e verifiche: [piano 0.0.2](PIANO-0.0.2.md). Modifica le fasi 2, 7 e 8: valgono le decisioni D46–D61 di `SPEC.md`.

- [x] **Versione 0.0.3 — Due viaggi**
  Dopo il giudizio del maintainer sulla 0.0.2. Scaletta, scelte e verifiche: [piano 0.0.3](PIANO-0.0.3.md). Modifica le fasi 1, 2, 5, 6 e 7: valgono le decisioni D62–D73 di `SPEC.md`.

- [x] **Versione 0.0.4 — Lingue e immagini**
  Dopo la prova del maintainer: [piano 0.0.4](PIANO-0.0.4.md), decisioni D74–D76.

- [x] **Versione 0.0.5 — Un programma che si può controllare**
  Dalle richieste del maintainer: [piano 0.0.5](PIANO-0.0.5.md), decisioni D77–D82.

- [x] **Versione 0.0.6 — Prove, e un'immagine che non parla**
  Licenza, suite di prove estesa, nuovo modo di nascondere nell'immagine: [piano 0.0.6](PIANO-0.0.6.md), decisioni D83–D90.

- [x] **Versione 0.0.7 — Sette lingue**
  Francese, spagnolo, portoghese, tedesco e russo: [piano 0.0.7](PIANO-0.0.7.md), decisioni D91 e D92.

- [x] **Versione 0.0.8 — Pronto per tutti**
  Quattro revisioni, poi il repository diventa pubblico: [piano 0.0.8](PIANO-0.0.8.md), decisioni D93–D100. Il programma è un attrezzo da includere nel sistema live di altri; l'immagine della Fase 8 si conserva, ferma.

- [ ] **Fase 9 — Collaudo e versione 1.0**
  Qui serve il maintainer. *Finita quando* decide che il programma può proteggere una seed vera.
  Requisiti: R-TEST-6, 10.
  - [ ] Uso dentro un sistema live, da chiavetta, su un PC vero con il suo TPM
  - [ ] Seed di prova ripristinata in un altro wallet: fingerprint e primo indirizzo uguali
  - [ ] Procedura manuale eseguita da un'altra persona
  - [ ] Revisione di sicurezza di tutto il codice da parte di un'altra persona (quella dell'autore è nel [piano 0.0.8](PIANO-0.0.8.md))
  - [x] Licenza: GPL versione 3, scelta dal maintainer il 26/12/2026

## Fuori dalla 1.0

- R-VER-5, il pacchetto Python per altre distribuzioni: è facoltativo.
