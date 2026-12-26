# PIANO 0.0.6 — Prove

> Richiesta del maintainer del 26/12/2026: licenza, e una suite di prove completa e approfondita, prima contro le regressioni e poi per scovare difetti. Ramo `collaudo-0.0.6`. `main` non si tocca senza il suo ok.

## Decisioni

| N. | Decisione | Di chi |
| --- | --- | --- |
| 1 | Licenza GPL versione 3 | Maintainer |
| 2 | « Solo la versione 3 », non « la 3 o successive »: si può sempre allargare dopo, non restringere | Da rivedere |
| 3 | Le prove dell'interfaccia girano solo in un recinto | Presa dopo un errore: vedi sotto |
| 4 | Un controllo statico entra nella verifica completa: solo le regole che trovano errori, non quelle di stile | Da rivedere |

## Fatto

- [x] **1.1** Licenza
- [x] **1.2** Backup di ogni versione passata, che devono aprirsi per sempre
- [x] **1.3** Dati inventati: proprietà che valgono sempre, file ostili, comandi con qualunque opzione
- [x] **1.4** Guasti a ogni chiamata del sistema mentre si salva, chip e memoria che mancano
- [x] **1.5** Una « scimmia » che usa l'interfaccia a caso, nel recinto
- [x] **1.6** Codice rotto in automatico, per trovare i buchi nelle prove, e buchi chiusi
- [x] **1.7** `tests/README.md`, `dev/interfaccia.sh`, `dev/caccia.sh`
- [ ] **1.8** Verifica completa
- [ ] **1.9** Prova del maintainer

## Difetti trovati e corretti

Da chi li ha trovati, in ordine di gravità.

| Difetto | Chi l'ha trovato |
| --- | --- |
| Chiavetta tolta durante il salvataggio: la sessione si chiudeva e le parole andavano perse | Guasti a ogni chiamata |
| Backup dichiarato « password sbagliata » se la cartella di partenza conteneva un collegamento con lo stesso nome, o non esisteva più | Dati inventati, per caso: un nome strano ha portato a quel punto della libreria |
| Disco pieno: i comandi rovinavano la ricetta già esistente | Guasti a ogni chiamata |
| Un nome di file lungo senza spazi allargava la finestra oltre lo schermo | Scimmia |
| Ricetta senza un campo, o con un campo del tipo sbagliato: errore del programma invece di « ricetta danneggiata » | Dati inventati |
| Seed con caratteri di controllo al posto delle parole: potevano comandare il terminale | Dati inventati |
| `i8st-show --qr` con una parola fuori lista: errore del programma | Dati inventati |
| Immagine con metadati rovinati: errore del programma | Dati inventati |
| Una seed con due parole in una casella passava per valida | Dati inventati |
| Nomi come `A:foto.png`: il backup non si chiudeva, con un messaggio fuorviante | Dati inventati |
| Password con byte che non sono testo: errore del programma in `i8st-pack` | Comandi a caso |
| Una pagina già finita rispondeva ancora ai clic, per un istante | Scimmia |

## L'errore fatto durante il lavoro

La prima versione della scimmia girava nel sistema vero, con una casa finta. Non bastava: ha scritto quattro file sul disco esterno del maintainer, l'ha smontato e rimontato più volte, e ha tentato un salvataggio in una cartella di server. I quattro file sono stati tolti; nessun dato risulta perso. Da allora queste prove girano solo dove il resto del computer non esiste.
