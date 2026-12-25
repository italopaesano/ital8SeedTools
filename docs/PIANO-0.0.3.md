# PIANO 0.0.3 — Due viaggi: la chiave per mare, il nascondiglio sotto terra

> Scaletta esecutiva. Il bozzetto approvato la sera del 24/12/2026 (commit `dffa00a`, cartella `sketch/`) qui si porta nel programma vero, un passo alla volta, senza fermarsi a chiedere.

## Regole per chi esegue

1. **Dove.** Cartella di lavoro di questo ramo; il ramo remoto è `rotta-0.0.3`. **`main` non si tocca**: si unisce solo dopo l'ok del maintainer.
2. **Ordine.** `dev/piano.py prossimo` dice la voce da fare; finita e verificata, `dev/piano.py fatto N.N`.
3. **A fine passo** `dev/salva.sh "titolo" "descrizione"`: prove veloci, hash, commit, caricamento.
4. **Non chiedere.** Se manca una decisione vale la più prudente e reversibile, e si annota in « Decisioni prese strada facendo ».
5. **Se una voce non riesce** dopo tre tentativi diversi: `dev/piano.py bloccato N.N "motivo"` e si passa alla prima che non ne dipende.
6. **Se la sessione si interrompe**: si rilegge questo file, si guarda `git log -3` e si riparte da `dev/piano.py prossimo`.
7. **Mai**: seed vere, pubblicazioni, modifiche fuori da questa cartella, etichette di versione su GitHub, `git stash`.
8. **Economia.** Niente agenti. `nix flake check` per intero solo al passo 8. Le schermate si guardano a gruppi.

## Decisioni già prese

| N. | Decisione | Di chi |
| --- | --- | --- |
| 1 | L'utente mette solo tastiera e dadi: le caselle spariscono | Maintainer |
| 2 | 24 parole già scelte, 12 a richiesta | Maintainer |
| 3 | Due pagine all'inizio: la prima con le luci in alto e un testo piccolo e spiegato (i punti della chiave, la cifratura, il nascondiglio facoltativo), la seconda con le due mappe | Maintainer |
| 4 | Tema di partenza Scacchi chiaro, secondo Tavolo chiaro | Maintainer |
| 5 | Prima mappa per mare: computer, chip, tastiera, dadi, forziere; quattro corsie con il lucchetto in fondo; senza chip la barca salta l'isola e il lucchetto resta aperto | Maintainer |
| 6 | « Fallo tu » resta, con il lucchetto chiuso male; lo stesso per i dadi virtuali | Maintainer |
| 7 | Al forziere c'è un bivio: finire lì e salvare le parole da sé, oppure nasconderle | Maintainer |
| 8 | I passaggi si scelgono prima, e la mappa si costruisce su misura | Maintainer |
| 9 | La cripta si chiude con 8 parole (proposte), un codice di 18 caratteri o una password propria di almeno 14 | Maintainer (3A) |
| 10 | La cripta è la scelta consigliata e già fatta; si può togliere, con un avviso | Maintainer (B, 25/12/2026) |
| 11 | Scritti i file il programma dimentica tutto; se una password sul foglio è sbagliata si ricomincia con una chiave nuova | Maintainer (1B) |
| 12 | Il ritorno si propone subito, ma si può uscire e farlo un altro giorno | Maintainer (2A) |
| 13 | « Recupera un backup » è lo stesso ritorno; senza la mappa il sottosuolo è buio | Maintainer (2A) |
| 14 | La ricetta è la mappa del tesoro: disegnata, e anche in una pagina da stampare accanto al file che il programma legge; nomi dei file discreti | Maintainer (1A) |
| 15 | A `main` si unisce solo dopo la 0.0.3, col suo ok; non ci sono backup vecchi da salvaguardare | Maintainer (4A) |
| 16 | La ricetta si può stampare dal programma e salvare in PDF, in più formati di foglio e in più stili: mappa del tesoro, lettera scritta a macchina | Maintainer (25/12/2026) |
| 17 | Rivedendo la seed, « Mostra parole » e « Mostra QR code » ci sono da subito: 60 secondi le parole, 10 il QR, con un conto silenzioso in un angolo; « Più tempo » porta a 120 | Maintainer (25/12/2026) |

## Decisioni prese strada facendo

Da rivedere: nessuna di queste è scritta nella pietra.

| N. | Decisione | Perché |
| --- | --- | --- |
| E1 | Il computer e il chip pescano **per primi**; i record diventano sette e le etichette della seed passano a `v3` | È l'ordine della mappa. Il risultato non cambia di forza: conta che ogni fonte entri, non quando |
| E2 | La fase dei dadi continua a chiamarsi F3 anche senza F2 | I requisiti restano rintracciabili; il nome non lo vede nessuno |
| E3 | Il codice nasce dalla stessa pesca delle 8 parole, con un'etichetta sua: 18 caratteri da 5 bit, 90 bit | Stessa forza delle 8 parole (88), e contano anche i dadi |
| E4 | Il codice si scrive minuscolo e tutto attaccato; rileggendolo si perdonano maiuscole, spazi, trattini, e i, l, o al posto di 1, 1, 0 | Sulla carta si sbaglia così |
| E5 | La ricetta dice che tipo di password serve (8 parole, codice, propria), mai la password | Dopo anni bisogna sapere cosa cercare tra le carte |
| E6 | Al ritorno i file si rileggono dalle chiavette, non dalla memoria | Altrimenti la prova non proverebbe niente |
| E7 | « Rivedi le parole » sparisce | Al suo posto c'è il bivio |
| E8 | I comandi restano componibili: `i8st-hide` e `i8st-pack` lavorano su qualunque file | La decisione 10 riguarda l'interfaccia |
| E9 | Nessun agente per la seconda implementazione: la aggiorna chi scrive questo piano, a partire dai documenti | Non è stato chiesto. È meno indipendente di un'altra persona: va detto nel riepilogo |
| E10 | Guardate le parole, lunghezza e dadi non si cambiano più; nata la password della cripta, si fermano i dadi | Una chiave già scritta su carta non deve poter diventare un'altra |
| E11 | Le pagine già viste svuotano parole e password appena lasciano lo schermo | La pagina dice « il programma ha dimenticato »: deve essere vero. Una prova lo controlla |
| E12 | Nei temi chiari i testi piccoli e il verde sono più scuri; nei temi Tavolo il rosso è più scuro | La riga in fondo aveva poco contrasto proprio nel tema iniziale |
| E13 | Una catena in un ordine insolito, fatta con i comandi, si apre senza mappa | Il disegno conosce solo l'ordine botola, parete, cripta |
| E14 | Le stanze si scelgono anche con i tasti 1, 2 e 3 | Chi non usa il mouse deve poter fare tutto |
| E15 | Senza la cripta il contenuto viaggia in uno zip senza password, riconoscibile da un commento di quattro byte | Lo apre qualunque programma, e il ritorno sa di essere arrivato in fondo |
| E16 | Senza la cripta lo schermo consiglia password lunghe anche per parete e botola | « Può essere semplice », il consiglio di prima, qui diventerebbe dannoso |
| E17 | « In vari formati » è inteso come formati di foglio: A4, A5, A6 e Letter | È la lettura più naturale. Se servivano altri tipi di file si aggiungono |
| E18 | Oltre a mappa e lettera c'è un terzo stile, il foglio semplice | Una pergamena consuma inchiostro, e non a tutti piace |
| E19 | « Salva la mappa » scrive sempre anche la ricetta per il programma; il PDF da solo è in più | Senza la ricetta il ritorno va a tentoni |
| E20 | Si può stampare anche una ricetta già salvata, dalla prima pagina, senza domande sull'ambiente | Dentro non ci sono segreti, e una stampante di solito non c'è dove si crea la chiave |
| E21 | Dalla prima pagina di « Proteggi », « Recupera » e « Stampa » si torna all'inizio | Un clic sbagliato non deve costare la chiusura del programma |

## Passi

### Passo 0 — Preparazione

- [x] **0.1** Piano scritto; `dev/piano.py` e `dev/salva.sh` puntano a questo piano e a questo ramo

### Passo 1 — Il calcolo

- [x] **1.1** Documenti per primi: SPEC 2 e 6 (sette record, `v3`, caselle tolte), 7.1.1 (tre tipi di password), Test Vectors sezione 4
- [x] **1.2** `accumulator`, `generation`, `extract`, `estimate`: sette record, computer e chip per primi, ritorno ai dadi
- [x] **1.3** `password`: parole, codice, propria; forme perdonate alla rilettura
- [x] **1.4** Prove del nucleo aggiornate, `dev/accept_gen.py` generale
- [x] **1.5** Seconda implementazione aggiornata dai documenti; vettori nuovi accettati solo se le due coincidono

### Passo 2 — Ricetta e comandi

- [x] **2.1** Ricetta: tipo di password nello strato `envelope`, parte leggibile diversa per ogni tipo; Format Specification §2 e §9
- [x] **2.2** `i8st-wrap --password parole|codice|propria`; `i8st-unwrap` accetta le forme perdonate
- [x] **2.3** Procedura manuale: tre tipi di password, prova eseguita alla lettera
- [x] **2.4** Prove dei comandi

### Passo 3 — Il primo viaggio

- [x] **3.1** Temi: ordine e tema di partenza
- [x] **3.2** Disegni di base: forziere, lucchetti, corsie, isole, barca, stella e spunta
- [x] **3.3** Viaggio a tappe: pagina della mappa, timbri, striscia in alto
- [x] **3.4** Mappa per mare, con la pesca vera del computer e del chip
- [x] **3.5** Le due pagine all'inizio, con il testo nuovo della prima, e « rompi i lucchetti » dietro « Perché? »
- [x] **3.6** Tastiera e dadi adattati; caselle e vecchia spiegazione tolte
- [x] **3.7** Bivio, parole da salvare da sé, fine
- [x] **3.8** `i8st-gen` con lo stesso viaggio

### Passo 4 — Nascondere

- [x] **4.1** Il sottosuolo su misura
- [x] **4.2** « Progetta il nascondiglio »
- [x] **4.3** Cripta: tre tipi di password, controllo prima di chiudere, opzioni avanzate, poca memoria
- [x] **4.4** Parete e botola
- [x] **4.5** File, poi mappa: cosa può dire, disegno, `.md` e pagina da stampare
- [x] **4.6** « Proteggi una seed o un file » parte dal progetto

### Passo 5 — Tornare

- [x] **5.1** « Il tesoro è nascosto »: segreti cancellati, subito o un altro giorno
- [x] **5.2** Il ritorno sui file veri, porta per porta
- [x] **5.3** « Recupera »: con la mappa, al buio, catene insolite, seed rovinata, file qualsiasi

### Passo 6 — Prove dell'interfaccia

- [x] **6.1** Scenari riscritti: percorso intero, saltato, fatto dal computer, ritorno, password sbagliate, recupero al buio
- [x] **6.2** Scritture su disco, uscita durante il lavoro, segreti non copiabili, poca memoria
- [x] **6.3** Ogni pagina in ogni tema e in due misure; tempi di disegno

### Passo 7 — Documenti

- [x] **7.1** SPEC 1.5 completa: interfaccia, decisioni nuove, storico
- [x] **7.2** Manifesto: C13 (prova di recupero) e C14 (tipi di password)
- [x] **7.3** README, CHANGELOG, ROADMAP; versione 0.0.3

### Passo 8 — Macchine virtuali e immagine

- [x] **8.1** Prova dell'immagine live riscritta per i due viaggi
- [x] **8.2** `nix flake check` per intero
- [x] **8.3** Immagine live costruita, SHA-256 annotato

### Passo 9 — Rilettura

- [x] **9.1** Rilettura di sicurezza del codice nuovo
- [x] **9.2** Errori messi apposta nel codice nuovo: le prove li vedono?
- [x] **9.3** Bozzetto tolto, dati personali cercati nel ramo, riepilogo « Cosa guardare »

### Passo 10 — Cifratura facoltativa e ricetta su carta (25/12/2026)

- [x] **10.1** Contenuto senza cripta: uno zip senza password come ultimo strato; catena, ricetta, formato, procedura manuale, seconda implementazione
- [x] **10.2** Interfaccia: la cripta si può togliere, con un avviso; progetto, mappe, scatole, ritorno
- [x] **10.3** Ricetta su carta: più stili, più fogli, con l'anteprima
- [x] **10.4** Stampa dal programma dove c'è una stampante; PDF da solo; una mappa già salvata si può ristampare
- [x] **10.5** Prove: scenari, stampa vera in macchina virtuale, errori messi apposta
- [x] **10.6** Documenti
- [x] **10.7** Verifica completa e immagine live

## Cosa guardare

**Cosa è stato verificato** (25/12/2026)

- `nix flake check` per intero sul commit `b1a093e`: 459 prove di nucleo e comandi, 26 percorsi dell'interfaccia con tasti e clic veri, vettori uguali tra le due implementazioni, hardware simulato, stampa, immagine live dall'accensione allo spegnimento.
- **Senza cripta:** andata, ritorno con la mappa e ritorno al buio. Il file si riapre anche a mano, con i soli comandi della procedura, e con la seconda implementazione.
- **I fogli:** ogni catena in tre stili e quattro formati, riletti dal PDF. Ogni parola è dentro i margini e nessuna è coperta. A4 e Letter stanno in una pagina, A5 e A6 al massimo in due.
- **La stampa:** in macchina virtuale, con un sistema di stampa vero e una stampante che produce PDF. Il foglio esce identico all'anteprima. Il sistema di stampa ne tiene una copia: la pagina lo dice.
- L'immagine live, in macchina virtuale: andata, ritorno subito, ritorno un altro giorno, e la stessa ricetta rifatta come lettera. I dischi interni non si toccano.
- I backup fatti con la 0.0.1 e la 0.0.2 si aprono, con e senza ricetta, e le loro ricette si possono mettere su carta.
- Errori messi apposta nel codice nuovo: 63 per i due viaggi, visti tutti. 60 per la cripta facoltativa e i fogli: visti tutti tranne uno, che non cambia niente di visibile. Per arrivarci sono stati chiusi tredici buchi nelle prove.
- Immagine live `ital8-seed-tools-0.0.3-live.iso`, dal commit `b1a093e`. SHA-256: `01c4cafd53d499337a3f9792ef1e73b089802c029b2231860a46644090798f6c`.

**Dopo la prima prova del maintainer** (25/12/2026, pomeriggio)

- La mappa non si salvava dove c'era già una `ricetta.md`, e il motivo era in fondo alla pagina: ora si propone un nome libero, e i problemi si leggono in alto.
- Parole e QR come da decisione 17; lo stesso conto vale per la password della cripta.
- `nix flake check` per intero sul commit `d1056b8`: tutto superato, con 27 percorsi dell'interfaccia. **L'immagine live qui sopra è precedente a queste correzioni:** va rifatta quando la versione è approvata.
- In attesa di una scelta: come si sceglie l'immagine della parete (cartelle a icone, anteprima, trascinamento).

**Domande rimaste al maintainer**

1. **« In vari formati »:** è stato inteso come formati di foglio (E17). Se servono altri tipi di file, come un'immagine PNG, si aggiungono.
2. **Il corollario C3 del manifesto** chiede una fonte fisica esterna al computer; il programma la consiglia e dice quando manca, ma non la impone. Il testo di C3 è ancora quello di prima.
3. **I lettori di schermo restano spenti** (D61): chi ne usa uno ha solo i comandi, che non generano una seed nuova.
4. **Il ramo remoto `implementazione-v1`** è un doppione e si può cancellare.

**Da rivedere quando capita:** le scelte E1–E21 qui sopra e, in `SPEC.md`, quelle segnate « Decisa, da rivedere ».

**Cosa resta da provare:** tutto quello che un computer non può fare da solo. Una stampante vera, di carta. E la Fase 9: un PC vero con il suo chip, chiavette vere, un altro wallet, un'altra persona. La seconda implementazione l'ha aggiornata lo stesso autore della prima (E9): il confronto vale meno di quello della 0.0.1.

## Appendice — Testo della prima pagina

Più piccolo e più spiegato, come chiesto. Le metafore (cripta, parete, botola) arrivano solo nella seconda pagina.

- **Titolo:** Questo programma crea la tua chiave segreta e, se vuoi, ti aiuta a nasconderla.
- **Regola:** Ogni numero pescato a caso la rafforza o la lascia com'era: mai più debole.
- **Come nasce la chiave:** il computer pesca per primo; il chip, se c'è, pesca anche lui; tu batti tasti a caso; tu lanci dadi veri. Alla fine: 24 parole da scrivere su carta.
- **Come si nasconde (facoltativo):** la cifratura, consigliata, il solo passaggio che protegge davvero; un'immagine, se vuoi; un archivio, se vuoi; la mappa per ritrovarla. Alla fine: si torna a riprenderla, ed è la prova che funziona.
