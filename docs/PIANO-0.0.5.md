# PIANO 0.0.5 — Un programma che si può controllare

> Nata dalle richieste del maintainer del 26/12/2026. Ramo `controllo-0.0.5`. Unita a `main` il 26/12/2026, con il suo ok.

## Decisioni

| N. | Decisione | Di chi |
| --- | --- | --- |
| 1 | Tra il computer e il chip la barca aspetta sempre un clic | Maintainer |
| 2 | Cripta, parete e botola già scelte tutte e tre | Maintainer |
| 3 | Per cambiare idea a metà basta « Torna al bivio »: niente pulsante « Cambia il progetto » | Maintainer |
| 4 | Somma nuova, cartelle e guida | Maintainer |
| 5 | Password uguali: solo un avviso; non si conserva la password, né una sua firma, più dello stretto necessario | Maintainer |
| 6 | Avviso sull'immagine senza archivio, in tre posti | Maintainer |
| 7 | Il chip non si può saltare: costa un clic, ed è un secondo generatore | Da rivedere |
| 8 | « Indietro » dalla scelta dell'immagine; dove non c'è un bivio, « Torna al progetto » | Da rivedere |
| 9 | Nomi: `pool` (la fila), `records`; etichette `v4` | Da rivedere |
| 10 | Manifesto, parte I: l'accumulatore è descritto come una fila | Da rivedere |
| 11 | La guida per chi controlla è in inglese e si chiama `HOW-TO-VERIFY.md` | Maintainer |

## Fatto

- [x] **1.1** README: requisiti per una ISO NixOS, invito alle altre distribuzioni
- [x] **1.2** Il chip si legge al clic
- [x] **1.3** Tre porte già scelte, e nessun vicolo cieco per chi non ha un'immagine
- [x] **1.4** « Torna al bivio » uguale ovunque, con il cartello delle due vie
- [x] **2.1** Somma delle fonti in una fila che può solo allungarsi, con una sola riduzione alla fine, rifatta con `openssl`
- [x] **2.2** Cartelle: `seed/`, `layers/`, `system/`, `base/`, `cli/`, `gui/`
- [x] **2.3** `HOW-TO-VERIFY.md`, eseguito alla lettera da una prova; 29 guasti messi di proposito, tutti visti
- [x] **2.4** Password uguali in strati diversi: solo un avviso, senza conservare password né firme
- [x] **2.5** Avviso sull'immagine senza archivio, nel progetto, alla fine e sulla mappa
- [x] **2.6** Verifica completa: `nix flake check` per intero il 26/12/2026 sul commit `4b0a7a8`, con 34 percorsi dell'interfaccia, due implementazioni, hardware simulato, stampa e immagine live
- [x] **2.7** File rovinati: niente più blocchi con i 7z, niente contenuti sbagliati con gli zip (trovato durante la verifica)
- [x] **2.8** Unita a `main` con l'ok del maintainer, il 26/12/2026

## Rimandato

- « Prova aperta »: vedere tutti gli ingredienti di una seed che poi si butta, per rifare il conto altrove (0.0.6)
- Licenza, prima di rendere pubblico il repository
