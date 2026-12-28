# PIANO 0.0.7 — Sette lingue

> Richiesta del maintainer del 27/12/2026: « Aggiungi anche la traduzione per il francese lo spagnolo il portoghese il tedesco ed il russo ». Ramo `lingue-0.0.7`. `main` non si tocca senza il suo ok.

## Decisioni

| N. | Decisione | Di chi |
| --- | --- | --- |
| 1 | Cinque lingue in più: francese, spagnolo, portoghese, tedesco, russo | Maintainer |
| 2 | Portoghese del Portogallo, con la sua bandiera: « palavra-passe », « ficheiro » | Da rivedere |
| 3 | Si dà del tu, come in italiano; in russo del voi (« вы »), perché il tu di un programma suona brusco | Da rivedere |
| 4 | « Seed » resta com'è in francese, portoghese e tedesco; diventa « semilla » in spagnolo e « сид-фраза » in russo, come nei portafogli più diffusi | Da rivedere |
| 5 | « Fingerprint » non si traduce: è il nome che mostrano i portafogli | Da rivedere |
| 6 | I valori delle opzioni nei comandi (`parole`, `codice`, `propria`) restano in italiano in ogni lingua: così gli script non cambiano | Da rivedere |
| 7 | I nomi proposti per i file sono nella lingua scelta, in russo in cirillico | Da rivedere |
| 8 | Bandiera col nome sotto, invece che accanto: in sette ci stanno anche nella finestra più piccola | Da rivedere |
| 9 | Carattere PT Serif per il russo | Da rivedere |
| 10 | Icona nuova: il lucchetto col cappello, scelto fra sette proposte | Maintainer |

## Fatto

- [x] **1.1** I testi: 771 per lingua, tradotti uno per uno
- [x] **1.2** `dev/lingue.py`: stesse chiavi, stessi valori da riempire, niente dimenticato in italiano
- [x] **1.3** Ortografia, con i correttori delle cinque lingue
- [x] **1.4** Bandiere, carattere per il cirillico
- [x] **1.5** Prove: ogni pagina in ogni lingua, ogni foglio in ogni lingua, tutte le lettere nei caratteri, un viaggio intero per lingua
- [x] **2.1** Icona nuova, e voce del menu nelle sette lingue
- [x] **2.2** Avviso di GTK sul terminale, tolto alla radice
- [x] **1.6** Verifica completa, immagine live compresa
- [ ] **1.7** Lettura di chi parla quelle lingue
- [x] **1.8** Ok del maintainer per `main`, il 28/12/2026

## Difetti trovati e corretti

| Difetto | Chi l'ha trovato |
| --- | --- |
| Avviso di GTK sul terminale: dopo ogni disegno il programma chiedeva un giro in più che restava aperto. GTK fa lo stesso da solo, a ogni movimento del mouse: ora ogni giro si chiude | Il maintainer, usandolo. Era comparso anche in una prova, e non gli era stato dato peso |
| Lo spazio francese prima di « : » veniva preso per un carattere sospetto, e stampato come « � » | Prova dei fogli |
| Nei testi disegnati una riga poteva cominciare con « : » | Riletto il codice |
| Pulsanti, frasi e riquadri troppo stretti per le lingue più lunghe | Prova di ogni pagina |
| Nella pagina della mappa le righe lunghe erano tagliate a destra | Guardando le schermate; ora anche una prova |

## Non fatto

- **La tastiera dell'immagine live resta italiana.** Chi ha una tastiera tedesca, francese o russa trova alcune lettere in posti diversi. Il programma mostra sempre che cosa si è scritto, se glielo si chiede con l'occhio accanto al campo.
