# CHANGELOG — Ital8SeedTools

> Storia delle versioni del programma. Il formato dei file ha versioni proprie: vedi la sezione 10 della [specifica del formato](03%20Format%20Specification%20v1.md).

## 0.0.8 — 28/12/2026

**La prima versione pubblica. Non ancora per una seed vera.** Prima di pubblicarla è stato rivisto tutto: sicurezza, programma, prove e documenti. Nel modo in cui nascono le parole, nella cifratura e nell'immagine non è uscito nessun difetto; ai margini sì, e sono corretti. I backup di prima si aprono. Una ricetta nuova di un backup **senza cripta** non si legge con le versioni precedenti: lì il backup si apre senza ricetta.

- **Per i sistemi live di altri:** il programma si include con un modulo NixOS, con o senza flake, nel menu e, volendo, sul desktop. Le istruzioni sono la prima cosa del README, e una prova automatica le segue.
- **La lingua del sistema:** il programma parte in quella, se è fra le sette; altrimenti in inglese. Prima partiva sempre in italiano.
- **Domande che si vedono:** « Questo computer non è adatto a una seed vera » e « Interrompere? » stanno in mezzo alla finestra, col motivo, e il resto si spegne. Prima stavano in basso, e chi non le notava cliccava a vuoto su pulsanti che non rispondevano. Se si clicca altrove il riquadro diventa rosso e trema.
- **Ricette più silenziose:** quella di un backup senza cripta conteneva l'impronta di un archivio in chiaro. Chi trovava solo la ricetta poteva provare contenuti finché tornava: un PIN sarebbe uscito subito. Una seed no.
- **Salvataggi:** sul dispositivo si forza anche la cartella, non solo il file. Uscendo, il programma smonta le chiavette che aveva montato.
- **Password tue:** si rifiuta quella con meno di 6 caratteri diversi. I comandi avvisano quando i parametri scelti rendono più facile provarle.
- **Controlli sul computer:** si vedono anche i dischi interni con ZFS e bcachefs. La swap compressa in memoria, comune nei sistemi live, non fa più scattare un avviso inutile.
- **Opzioni in inglese:** `--recipe` accanto a `--ricetta`, e così tutte le altre.
- **L'immagine avviabile propria** resta, ma è messa da parte: si costruisce con `nix build .#live`.

## 0.0.7 — 28/12/2026

**Non ancora per una seed vera.** I file sono gli stessi: i backup della 0.0.6 si aprono, e viceversa.

- **Altre cinque lingue:** francese, spagnolo, portoghese, tedesco e russo, con le bandiere nella prima pagina. Cambia tutto: finestra, comandi, ricette, fogli da stampare, nomi proposti per i file. Un backup fatto in una lingua si apre in tutte. Le traduzioni aspettano la lettura di chi parla quelle lingue.
- **Russo:** i titoli e la mappa usano il carattere PT Serif, perché Libre Baskerville non ha le lettere cirilliche. Dove si scrivono le parole, un errore ricorda di controllare la tastiera: le parole BIP39 vogliono quella latina.
- **Icona nuova:** un lucchetto con il cappello dell'omino del bivio. La voce del menu è tradotta anche lei.
- **Terminale pulito, di nuovo:** poteva comparire un avviso di GTK (« throttling_hint »), per esempio riducendo la finestra a icona. Veniva dalla correzione del doppio clic della 0.0.6, e in parte da GTK stesso. È corretto, non nascosto.
- **Scritte che non ci stanno:** dove lo spazio è fisso, una frase più lunga si rimpicciolisce quanto basta.

## 0.0.6 — 27/12/2026

**Non ancora per una seed vera.** I backup fatti con le versioni precedenti si aprono, tranne le immagini, e ora una prova lo controlla a ogni modifica.

- **Licenza:** GPL versione 3.
- **L'immagine non dice più che nasconde qualcosa.** Il metodo di prima si riconosceva quasi sempre nelle schermate, che il programma consigliava, e nelle fotografie JPEG di qualità fino a 85; tre volte su dieci in quelle di qualità 90. Quello nuovo usa una copia ritagliata e rimpicciolita a caso, e sceglie solo come arrotondare i valori che stanno quasi a metà fra due numeri. Un'immagine col segreto e una senza escono con la stessa probabilità: un riconoscitore addestrato apposta tira a indovinare, e non distingue nemmeno la copia da quella di un altro programma. **Le immagini fatte fino alla 0.0.5 non si leggono più:** nessuna seed era stata salvata così.
- **Quale immagine scegliere:** una fotografia a colori, tua, di almeno 480.000 pixel: quelle di qualunque telefono. Disegni piatti e foto in bianco e nero si rifiutano. In un'immagine ci stanno al massimo 18.000 byte; una seed ne occupa 741.
- **Provare password su un'immagine** costa a chi attacca circa 85 volte di più: ogni tentativo chiede 1 GiB di memoria, prima 64 MiB. A te costa meno di un secondo.
- **« Copia »:** mette le parole negli appunti per 60 secondi, anche senza mostrarle. Poi si tolgono da sole, anche se chiudi il programma: GNOME e MATE ne terrebbero una copia, e il programma non gliela dà.
- **Due codici QR:** uno con i numeri delle parole (SeedQR, per i portafogli che lo leggono), uno con le parole separate da spazi. Accanto c'è scritto che cosa contengono. Nel terminale: `i8st-show --qr` e `i8st-show --qr-parole`.
- **File in ordine:** nelle cartelle si sceglie l'ordine per nome, ultima modifica, tipo o dimensione, nei due versi. « foto2 » viene prima di « foto10 ».
- **Con quali librerie:** [`LIBRERIE.md`](LIBRERIE.md) dice in chiaro, per ogni versione, commit e librerie, e cosa fare se un file vecchio non si apre. Anche la ricetta ora riporta le versioni delle librerie. Prima poteva dire il falso: dentro un altro sistema scriveva l'impronta delle nostre librerie anche se ne usava altre.
- **Lettere intere sul foglio:** nella mappa del tesoro in PDF, e stampata, alle « l » mancava la metà di sotto e alle « n » un pezzo di gamba. Era così dalla 0.0.3. Il testo si leggeva, ma un foglio da conservare per anni deve essere pulito: chi ne ha uno può rifarlo con « Stampa una mappa ».
- **Un clic solo:** nella prima mappa, e in ogni altra pagina, un pulsante che compariva sotto il mouse fermo rispondeva solo al secondo clic.
- **La mappa salvata si vede:** l'ultima pagina dice dove sono finiti il file, la mappa e il foglio da stampare. Prima la mappa veniva scritta, ma il suo nome non compariva da nessuna parte.
- **Terminale pulito:** niente più avvisi di GTK. Uno era un difetto nostro, nei pulsanti che vanno a capo; altri due sono frasi di GTK senza effetti, e si zittiscono solo quelle. Se ne compare uno nuovo, le prove falliscono.
- **Computer lenti:** la pagina « un momento » poteva restare per sempre, perché il disegno toglieva il turno al risultato.
- **Chiavetta tolta mentre si salva:** la sessione si chiudeva, e le parole non ancora trascritte andavano perse. Ora il programma dice che non è riuscito, e si sceglie un altro posto.
- **Disco pieno con i comandi:** `i8st-hide` e `i8st-pack` potevano rovinare la ricetta di prima. Ora resta intera finché la nuova non è al sicuro.
- **« Password sbagliata » con la password giusta:** bastava partire da una cartella con un collegamento chiamato come il file nel backup. Il difetto c'era dalla 0.0.1; ora la cartella non conta niente.
- **Nomi come `A:foto.png`:** si rifiutano subito e con le parole giuste, invece di fallire alla fine.
- **Nomi di file lunghi senza spazi:** allargavano la finestra fino al doppio dello schermo.
- **File costruiti ad arte:** ricette, seed, immagini e impostazioni con dentro qualunque cosa danno sempre un errore chiaro, e non possono mandare comandi al terminale.
- **`i8st-show --qr`** con parole che non tornano mostra le parole, invece di fermarsi.
- **Prove:** molte di più, e di tipo nuovo, comprese quelle che misurano se le fonti si mescolano davvero. Come sono fatte: [`tests/README.md`](../tests/README.md).

## 0.0.5 — 26/12/2026

**Non ancora per una seed vera.** I backup fatti con le versioni precedenti si aprono.

- **La barca non parte più da sola verso il chip:** aspetta un clic, e il chip pesca solo allora. Il momento scelto entra nel calcolo.
- **Le fonti si mettono in fila, e la fila può solo allungarsi.** Una riduzione sola, alla fine, con uno standard pubblico. Prima erano sette in catena. Tornando ai dadi si aggiunge, non si sostituisce.
- **[HOW-TO-VERIFY.md](../HOW-TO-VERIFY.md):** in inglese, cosa leggere per fidarsi, in che ordine, e il conto rifatto con `openssl`.
- **Codice in cartelle:** chi controlla come nasce una seed legge `seed/`, meno di 600 righe.
- **Cripta, parete e botola già scelte tutte e tre:** si toglie quello che non si vuole.
- **Senza un'immagine non si resta più bloccati:** dalla scelta dell'immagine si torna alla mappa, e da lì al bivio o al progetto.
- **Password uguali:** se quella che scegli apre già un'altra porta il programma avvisa. Lo scopre provandola: non conserva né le password né una loro firma.
- **Immagine senza archivio:** il programma dice di tenerla com'è nel progetto, alla fine e sulla mappa.
- **File rovinati:** un 7z danneggiato poteva bloccare il programma, circa una volta su cento, e uno zip danneggiato poteva dare in silenzio un contenuto diverso, circa due volte su mille. Ora danno sempre un errore. Il difetto c'era dalla 0.0.1.
- **« Torna al bivio »** è lo stesso pulsante ovunque, con il cartello delle due vie.
- **README:** cosa serve per mettere il programma in una ISO NixOS, e per portarlo su altre distribuzioni.

## 0.0.4 — 25/12/2026

Dopo la prova del maintainer. **Non ancora per una seed vera.** I backup fatti con le versioni precedenti si aprono.

- **Italiano e inglese:** due bandiere nella prima pagina cambiano tutti i testi, comprese le ricette. Per fissare la lingua si scrive `language = "en"` nelle impostazioni.
- **File a icone,** con le miniature delle immagini, i posti abituali e il percorso da toccare.
- **L'immagine della parete** si vede grande prima di usarla, e si può trascinare nel riquadro.
- **Anche fotografie JPEG:** il programma ne usa una copia PNG, senza i dati su dove e quando sono state scattate.
- **Se un file esiste già** il programma chiede: tenerli tutti e due, sovrascrivere, o cambiare nome.
- **Il chip dei processori AMD** ora conta: i controlli non chiedono più due vie quando una basta. E se il chip c'è ma il tuo utente non può leggerlo, il programma lo dice e dà il comando per sbloccarlo.
- **Terminale pulito:** all'avvio non compaiono più gli errori di Fontconfig.
- **La lettera** ha il testo rivisto dal maintainer.

## 0.0.3 — 25/12/2026

Due viaggi al posto dei giochi in fila. **Non ancora per una seed vera.** I backup fatti con le versioni precedenti si aprono.

- **Per mare si crea la chiave.** Una mappa a tappe: computer, chip, tastiera, dadi, forziere. Ogni fonte ha una corsia e un lucchetto: si chiude bene, male o resta aperto, e si vede perché.
- **Le caselle non ci sono più:** l'utente mette tastiera e dadi.
- **24 parole già scelte;** al bivio si può passare a 12.
- **Il bivio:** fermarsi e salvare le parole da sé, oppure nasconderle con il programma. Finché non c'è un file si può tornare indietro.
- **Sotto terra si nasconde.** Il nascondiglio si progetta prima, e la mappa si costruisce mentre si sceglie.
- **Tre modi di chiudere la cripta:** 8 parole, un codice di 18 caratteri, una password propria di almeno 14. Prima di chiudere si può controllare il foglio.
- **La cifratura si può togliere,** ma resta scelta e consigliata: chi la toglie vede prima cosa perde, e il pulsante principale la rimette.
- **La ricetta è la mappa del tesoro,** e su carta ha tre stili: mappa disegnata, lettera scritta a macchina, foglio semplice. Quattro formati: A4, A5, A6 e Letter.
- **Rivedere le parole:** parole e QR hanno due pulsanti, presenti da subito, e un conto alla rovescia silenzioso in un angolo (60 secondi e 10). « Più tempo » lo porta a 120.
- **Salvataggi:** se nella cartella c'è già un file con quel nome il programma ne propone uno libero, invece di rifiutarsi in fondo alla pagina.
- **Stampa e PDF:** il foglio si salva quante volte si vuole, si stampa dove c'è una stampante, e una ricetta già salvata si può rimettere su carta dalla prima pagina.
- **Il ritorno** prende il posto della prova di recupero: il programma dimentica tutto, e le parole si rivedono solo rifacendo la strada, subito o un altro giorno. Senza la mappa si va a tentoni, una porta alla volta.
- **Spiegazione** in due pagine: a parole, poi con le due mappe.
- **Tema iniziale** Scacchi chiaro, poi Tavolo chiaro.
- **Comandi:** `i8st-wrap --password parole|codice|propria`.
- **Calcolo:** sette record al posto di dieci, computer e chip per primi. Cambiano solo i vettori della generazione, confermati dalle due implementazioni.
- **Formato:** uno zip senza password porta il contenuto non cifrato; il resto non cambia.

## 0.0.2 — 24/12/2026

Interfaccia rifatta dopo la prima prova del maintainer. **Non ancora per una seed vera.** I backup fatti con la 0.0.1 si aprono.

- **Finestra normale**, con un'uscita sempre visibile: si torna al desktop o, se non c'è, al terminale. Il programma non spegne più il computer.
- **Tre giochi facoltativi**, tasti, caselle e dadi, che si possono giocare, saltare o lasciare al computer. Nessun minimo, e fino a 99 dadi virtuali.
- **Stima dell'entropia** durante i giochi, tenuta distinta dai lanci di dado vero, che si contano davvero.
- **12 o 24 parole alla fine.** Le due seed sono indipendenti; finché non hai visto le parole puoi ancora tornare ai dadi.
- **Di chi ti fidi:** una frase al posto dei tre livelli di garanzia, senza conferme.
- **Controllo delle parole e prova di recupero** facoltativi: nessuno, parziale o completo.
- **Spiegazione** breve di scopo e logica, prima di cominciare e dietro « Perché? ».
- **Quattro temi:** Tavolo e Scacchi, scuri e chiari.
- **Per altre ISO:** voce di menu, icona e modulo NixOS.
- **Più riservatezza:** gli altri programmi del desktop non possono più leggere le parole digitate dal canale per i lettori di schermo.
- **Calcolo:** dieci record al posto di nove, che dicono anche chi ha giocato. Cambiano solo i vettori della generazione, confermati di nuovo da due implementazioni.

## 0.0.1 — 23/12/2026

Prima versione completa: tutto quello che `SPEC.md` prevede, tranne il collaudo della Fase 9. **Non ancora per una seed vera.**

- **Generazione:** tre prove manuali alternate a tre generatori, con livello di garanzia dichiarato.
- **Protezione:** strato interno, immagine, contenitore e ricetta; prova di recupero prima di scrivere qualsiasi file.
- **Recupero:** dall'interfaccia, da terminale e con la sola procedura scritta.
- **Formato v1 congelato:** confermato da due implementazioni indipendenti.
- **Immagine live** con terminale di recupero e wallet offline.
