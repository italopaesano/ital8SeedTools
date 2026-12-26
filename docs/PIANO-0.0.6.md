# PIANO 0.0.6 — Prove

> Richiesta del maintainer del 26/12/2026: licenza, e una suite di prove completa e approfondita, prima contro le regressioni e poi per scovare difetti. Ramo `collaudo-0.0.6`. `main` non si tocca senza il suo ok.

## Decisioni

| N. | Decisione | Di chi |
| --- | --- | --- |
| 1 | Licenza GPL versione 3 | Maintainer |
| 2 | « Solo la versione 3 », non « la 3 o successive »: si può sempre allargare dopo, non restringere | Da rivedere |
| 3 | Le prove dell'interfaccia girano solo in un recinto | Presa dopo un errore: vedi sotto |
| 4 | Un controllo statico entra nella verifica completa: solo le regole che trovano errori, non quelle di stile | Da rivedere |
| 5 | Chiavetta tolta e disco pieno: bene i controlli fatti, non si va oltre | Maintainer |
| 6 | Steganografia nuova, versione 2, con la 1 solo in lettura | Da rivedere |
| 7 | Le immagini piatte o senza colore si rifiutano, invece di avvisare soltanto | Da rivedere |
| 8 | Al massimo 10.000 byte in un'immagine, dove prima una foto da 12 milioni di pixel ne teneva 45.000 | Da rivedere |

## Fatto

- [x] **1.1** Licenza
- [x] **1.2** Backup di ogni versione passata, che devono aprirsi per sempre
- [x] **1.3** Dati inventati: proprietà che valgono sempre, file ostili, comandi con qualunque opzione
- [x] **1.4** Guasti a ogni chiamata del sistema mentre si salva, chip e memoria che mancano
- [x] **1.5** Una « scimmia » che usa l'interfaccia a caso, nel recinto
- [x] **1.6** Codice rotto in automatico, per trovare i buchi nelle prove, e buchi chiusi
- [x] **1.7** `tests/README.md`, `dev/interfaccia.sh`, `dev/caccia.sh`
- [x] **2.1** La mappa si salva davvero? Sì, ma non si diceva dove: ora si vede
- [x] **2.2** Il mescolamento, misurato
- [x] **2.3** Quanto si vede il segreto in un'immagine, misurato, e un metodo che non si vede
- [x] **2.4** Verifica completa, immagine live compresa
- [ ] **2.5** Prova del maintainer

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
| Su un computer lento il risultato di un lavoro non arrivava mai | La verifica completa, su macchine cariche |
| La mappa salvata non si nominava nell'ultima pagina | Maintainer |
| Un'immagine con un segreto si riconosceva | Domanda del maintainer |

## Il mescolamento

`tests/test_mixing.py`, sul programma vero. Cambiando un solo bit in una fonte qualsiasi cambia in media metà dei bit della seed, e nessun bit della seed resta indifferente a nessuna fonte. Le parole di 1500 sessioni intere sono distribuite come vuole il caso.

## Quanto si vede il segreto in un'immagine

Fotografie libere di Nixpkgs, una seed nascosta, un falso allarme ogni venti. « 5 % » vuol dire che non si vede niente. Si rifà con `dev/steganalysis.py`.

| Chi guarda | Metodo fino alla 0.0.5 | Metodo nuovo |
| --- | --- | --- |
| I valori che un JPEG non può dare, in una foto di qualità 85 | 97 % | 5 % |
| Gli stessi, in foto di qualità 90, 92 e 95 | 30, 22 e 13 % | non misurato: dedotto uguale, perché nella copia rimpicciolita la griglia del JPEG non c'è più |
| I punti che stonano in una zona uniforme, nelle fotografie | 20 % | 5 % |
| Gli stessi, nelle schermate | 100 % | il programma le rifiuta, se sono piatte |
| Due statistiche sui bit (coppie, vicini) | 7 e 8 % | 5 e 5 % |
| Un riconoscitore addestrato: quante volte sbaglia (50 % = tira a caso) | 45,6 % | 50,0 % |

Su 444 copie di 37 fotografie; la seconda e la quarta riga vengono da misure fatte prima, con lo stesso occhio. Quattro fotografie sono state rifiutate: tre senza abbastanza sfumature di colore, una troppo piccola.

Con metà dei punti incerti in più, cioè con la moneta entro 0,1 invece di 0,05, il segreto si nasconde lo stesso, ma la copia si distingue meglio da una riduzione qualunque: il riconoscitore sbaglia il 41 % delle volte invece del 47 %. Per questo la moneta sta entro 0,05.

Cosa resta visibile: con l'originale in mano si capisce che la copia l'ha fatta questo programma. Non prova che ci sia un segreto, perché una copia che non nasconde niente è uguale, ma è un indizio. Il programma lo dice, e consiglia di cancellare l'originale.

## L'errore fatto durante il lavoro

La prima versione della scimmia girava nel sistema vero, con una casa finta. Non bastava: ha scritto quattro file sul disco esterno del maintainer, l'ha smontato e rimontato più volte, e ha tentato un salvataggio in una cartella di server. I quattro file sono stati tolti; nessun dato risulta perso. Da allora queste prove girano solo dove il resto del computer non esiste.
