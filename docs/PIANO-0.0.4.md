# PIANO 0.0.4 — Lingue e immagini

> Nata dalla prova della 0.0.3 (25/12/2026). Ramo `lingue-0.0.4`, che contiene anche la 0.0.3. `main` non si tocca senza l'ok del maintainer.

## Decisioni

| N. | Decisione | Di chi |
| --- | --- | --- |
| 1 | Se il nome è occupato si chiede se sovrascrivere | Maintainer |
| 2 | I JPEG si accettano, come copia PNG | Maintainer (1A) |
| 3 | Due lingue, italiano e inglese, con le bandiere nella prima pagina | Maintainer |
| 4 | Testo della lettera rivisto, con « un velo di segretezza » | Maintainer |
| 5 | Le cartelle a icone valgono in tutte le pagine dei file, non solo per l'immagine | Consigliata, da confermare |
| 6 | Alla domanda « sovrascrivo? » il pulsante principale tiene tutti e due i file | Da rivedere |
| 7 | « (se nel frattempo non è stato rinominato) » sta fuori dalle virgolette del nome; « il tesoro: il tesoro fatto di parole » è diventato « il tesoro: un tesoro fatto di parole » | Da rivedere |
| 8 | Il dipinto e il tesoro fatto di parole valgono in tutti e tre gli stili | Da rivedere |
| 9 | La ricetta con una password propria dice « di almeno 14 caratteri » | Dal promemoria del maintainer |

## Passi

- [x] **1.1** Lingue: due file di testi con le stesse chiavi, bandiere, impostazione `language`
- [x] **1.2** Sovrascrittura su richiesta, senza perdere il vecchio finché il nuovo non è al sicuro
- [x] **1.3** Cartelle a icone, miniature, anteprima, trascinamento, JPEG
- [x] **1.4** Testo della lettera
- [x] **1.5** Prove e documenti
- [x] **1.6** Verifica completa
- [x] **1.7** Il chip: un controllo solo, che distingue « non c'è » da « chiuso al tuo utente » (segnalato dal maintainer, che ha approvato il resto)

## Cosa è stato verificato (25/12/2026)

- `nix flake check` per intero sul commit `d547599`: nucleo, comandi, 29 percorsi dell'interfaccia, due implementazioni, hardware simulato, stampa, immagine live.
- Un file trascinato davvero nel riquadro, da un'altra finestra; un doppio clic con la mano che si muove.
- Ogni pagina in inglese nella finestra più piccola, e un percorso intero in inglese fino ai file.
- I backup della 0.0.1 e della 0.0.2 si aprono.

- Il chip: `nix flake check` per intero sul commit `8c521b9`, con 30 percorsi dell'interfaccia. In macchina virtuale il comando suggerito apre davvero il TPM a un utente comune.
- Immagine live `ital8-seed-tools-0.0.4-live.iso`, dal commit `8c521b9`. SHA-256: `1f1dd07abaff5042225484c6814f23166d96ae663b26b5a554d2a356038635b4`.

- Il chip AMD vero, sul PC del maintainer e con il permesso dato: 20 letture da 32 byte, tutte diverse, circa 4 millisecondi l'una.
- Gli otto errori di Fontconfig all'avvio, uno per cartella di caratteri: il catalogo ora è già nel pacchetto.

**Resta da provare:** una stampante vera; la Fase 9.
