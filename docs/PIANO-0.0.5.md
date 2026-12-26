# PIANO 0.0.5 — Un programma che si può controllare

> Nata dalle richieste del maintainer del 26/12/2026. Ramo `controllo-0.0.5`. `main` non si tocca senza il suo ok.

## Decisioni

| N. | Decisione | Di chi |
| --- | --- | --- |
| 1 | Tra il computer e il chip la barca aspetta sempre un clic | Maintainer |
| 2 | Cripta, parete e botola già scelte tutte e tre | Maintainer |
| 3 | Per cambiare idea a metà basta « Torna al bivio »: niente pulsante « Cambia il progetto » | Maintainer |
| 4 | Il chip non si può saltare: costa un clic, ed è un secondo generatore | Da rivedere |
| 5 | « Indietro » dalla scelta dell'immagine; dove non c'è un bivio, « Torna al progetto » | Da rivedere |

## Fatto

- [x] **1.1** README: requisiti per una ISO NixOS, invito alle altre distribuzioni
- [x] **1.2** Il chip si legge al clic
- [x] **1.3** Tre porte già scelte, e nessun vicolo cieco per chi non ha un'immagine

## Proposto, in attesa del maintainer

- [ ] **2.1** Somma delle fonti in una lista che può solo crescere, con una sola riduzione alla fine (HKDF), rifacibile con `openssl`. Cambiano i vettori della generazione, non il formato dei file
- [ ] **2.2** Cartelle: `seed/`, `layers/`, `system/`, `base/`, `cli/`, `gui/`
- [ ] **2.3** `CONTROLLARE.md`: quali file leggere, in che ordine, cosa cercare; prove che falliscono se una fonte viene tolta o accorciata
- [ ] **2.4** Password uguali in strati diversi: rifiutarle o avvisare. La porta più debole costa a chi attacca circa un quindicesimo della cripta (misurato: 0,05 secondi contro 0,72 a tentativo)
- [ ] **2.5** Avviso sull'immagine senza archivio, nel progetto, alla fine e sulla mappa. Misurato: JPEG e WebP con perdita, ridimensionamento e 256 colori cancellano i dati; una ricompressione senza perdita no
- [ ] **2.6** « Prova aperta »: vedere tutti gli ingredienti di una seed che poi si butta, per rifare il conto altrove
- [ ] **2.7** Licenza, prima di rendere pubblico il repository
