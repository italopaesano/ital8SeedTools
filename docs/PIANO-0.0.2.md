# PIANO 0.0.2 — Interfaccia nuova, giochi facoltativi, 12 o 24 parole alla fine

> Scaletta esecutiva. È scritta per essere eseguita **senza fermarsi a chiedere**: le decisioni sono già prese, i punti incerti sono già stati misurati, e per ogni rischio c'è la strada alternativa. Il bozzetto approvato è in `sketch/bozzetto.py` (`nix run .#bozzetto`).

## Regole per chi esegue

1. **Dove.** Cartella di lavoro di questo ramo; il ramo remoto è `interfaccia-0.0.2`. **`main` non si tocca**: si unisce solo dopo l'ok del maintainer.
2. **Ordine.** `dev/piano.py prossimo` dice la voce da fare. Finita e verificata, `dev/piano.py fatto N.N`. Si spunta quando è verificato, non quando è scritto.
3. **A fine passo** `dev/salva.sh "titolo" "descrizione"`: prove veloci, hash, commit, caricamento. Così un'interruzione non fa perdere più di un passo.
4. **Non chiedere.** Se manca una decisione, vale la più prudente e reversibile; si annota in « Decisioni prese strada facendo ».
5. **Se una voce non riesce** dopo tre tentativi diversi, si usa il « Se non va » del passo. Se nemmeno quello basta: `dev/piano.py bloccato N.N "motivo"` e si passa alla prima voce che non ne dipende.
6. **Se finiscono i crediti** o la sessione si interrompe: alla ripresa si rilegge questo file, si guarda `git log -3` e si riparte da `dev/piano.py prossimo`. Con una partenza a ora stabilita c'è anche una sveglia di riserva, circa cinque ore dopo: se le voci sono tutte chiuse non fa nulla.
7. **Mai**: seed vere, pubblicazioni, modifiche fuori da questa cartella, etichette di versione su GitHub, `git stash`.
8. **Economia.** Niente agenti oltre a quello del passo 2. `nix flake check` per intero solo al passo 11. Le schermate si guardano a gruppi.

## Decisioni già prese

| N. | Decisione | Di chi |
| --- | --- | --- |
| 1 | Finestra normale, non a schermo intero; « Interrompi » o « Esci » su ogni pagina, più la X | Maintainer |
| 2 | Battere tasti a caso va bene, anzi meglio; « più a lungo, meglio è » per tasti e caselle | Maintainer |
| 3 | Indicatore dell'entropia stimata; la stima **non** alza la garanzia | Maintainer (1A) |
| 4 | 12 o 24 parole si sceglie solo alla fine | Maintainer (2A) |
| 5 | Controllo delle parole e prova di recupero: salta, parziale o completo | Maintainer (3B) |
| 6 | « Esci » chiude e basta: si torna al desktop o al terminale; via « Spegni » | Maintainer |
| 7 | Dadi virtuali quanti se ne vogliono, fino a 99; dadi veri senza numero fisso | Maintainer |
| 8 | Giochi facoltativi: « Fallo tu » su ognuno e « Dammi subito le parole » all'inizio | Maintainer (1A, 2A) |
| 9 | Giudizio finale: di chi ti fidi, senza livelli e senza conferme | Maintainer (3A) |
| 10 | Stile gioco da tavolo con i temi Tavolo e Scacchi, chiari e scuri; parole, protezione e recupero sobri | Maintainer |
| 11 | Spiegazione breve prima di cominciare e dietro « Perché? » | Maintainer |
| 12 | Tema di partenza: **Tavolo** scuro. Quello del menu vale per la sessione; quello fisso si scrive in `settings.toml` | Proposta non contestata |
| 13 | Il tema **non** segue il sistema: su questo PC GTK non riceve la preferenza (misurato) | Preanalisi |
| 14 | L'avviso sull'ambiente resta, con una sola conferma dentro la finestra, alla prima azione | Esecutore, da D6 |
| 15 | Voce nel menu delle applicazioni, icona e modulo NixOS da includere in una ISO | Proposta non contestata |
| 16 | L'immagine live si avvia nel programma e, uscendo, lascia nel terminale con la guida | Esecutore, dalla 6 |
| 17 | Etichette del calcolo `v2`: cambia solo la generazione, **il formato dei file resta v1** e i backup vecchi si aprono | Esecutore |
| 18 | Il corollario C13 del manifesto si adegua: la prova di recupero è proposta, non imposta | Conseguenza della 5 |
| 19 | Versione 0.0.2 | Esecutore |

## Preanalisi: cosa è stato misurato (23/12/2026)

| Domanda | Esito | Conseguenza |
| --- | --- | --- |
| I disegni sono fluidi? | 3–12 ms a fotogramma nella finestra normale; 20 ms solo « Tasti » a 1920×1080 | Va bene così. Se in macchina virtuale scatta, si disegnano una volta sola le tessere ferme |
| Il sistema dichiara chiaro o scuro? | No: `gtk-interface-color-scheme` = 0, tema `Blue-Submarine` | Decisione 13 |
| I caratteri si caricano senza installarli? | Sì, con `XDG_DATA_HOME` su una cartella di sola lettura; vale anche con `makeFontsConf` | Niente file di caratteri nel repo: arrivano da nixpkgs (Rubik, Libre Baskerville, licenza OFL) |
| La regola della stima è sensata? | 56 tasti a caso 112 bit; `asdf` ripetuto 65; un tasto solo 2; una frase 103 | Regola dell'appendice A |
| Uscendo si torna al terminale? | Sì: accesso automatico, `cage`, chiusura, poi il terminale risponde | Passo 9 |
| Il lettore dello schermo legge i nuovi temi? | Le parole sì, i numeri da 1 a 9 no | Nella prova live le parole si leggono per posizione, non per numero |
| Il PC può restare sveglio? | Sì, `systemd-inhibit` funziona da utente normale | Voce 0.2 |
| I comandi chiedono conferma? | No, la sessione è in modalità automatica | La notte non si ferma su una richiesta di permesso |
| Quando si azzera il limite di utilizzo? | Alle 00:40 (notte tra il 23 e il 24/12) | Partenza consigliata alle 00:45, con sveglia di riserva alle 05:50 |
| Spazio su disco | 116 GB liberi | Basta |

**Impatto.** Cambiano circa 25 file. Il nucleo che tocca i file (busta, strati, steganografia, ricetta) **non cambia**. Il rischio maggiore è l'interfaccia: circa 1.000 righe da riscrivere e tutte le sue prove.

## Rischi e contromisure

| Rischio | Contromisura |
| --- | --- |
| Rompere la lettura dei backup esistenti | `vectors/files.json`, `stego.json`, `kdf.json` e i file fissi non si modificano mai; le loro prove devono restare verdi a ogni passo |
| La seed da 12 e quella da 24 imparentate | `info` diverse in HKDF; prova apposita (voce 1.5) |
| Parole cambiate dopo che sono state trascritte | « Torna ai dadi » sparisce appena le parole vengono scoperte |
| Le prove leggono testi che ora sono disegnati | Il robot registra le stringhe passate a `board.write` (voce 8.1) |
| Pulsanti fuori dalla finestra su schermi piccoli | Prova a 820×600 in tutti i temi (voce 4.6) |
| L'agente per Node non parte (crediti) | « Se non va » del passo 2 |

---

## Passi

### Passo 0 — Avvio (piccolo)

- [x] **0.1** Leggere tutto questo file, `dev/piano.py stato`, `git log --oneline -3`
- [x] **0.2** Tenere sveglio il PC: `setsid nohup systemd-inhibit --what=idle:sleep --why="Ital8SeedTools 0.0.2" sleep 14h >/dev/null 2>&1 &`. Con una partenza a ora stabilita va fatto **subito**, appena il maintainer dice sì, altrimenti il PC può addormentarsi prima
- [x] **0.3** Prove di partenza verdi: `nix develop --command pytest -n 6 -W ignore`

**Se non va:** se le prove di partenza sono rosse, prima si capisce perché; nessun altro passo comincia.

### Passo 1 — Calcolo: dieci record, 12 o 24 alla fine (medio)

- [x] **1.1** `accumulator.py`: `for_seed()` senza argomenti, etichetta e messaggio dell'appendice A
- [x] **1.2** `extract.py`: `words_from_state(state, count)` con `info` e lunghezza diverse per 12 e 24
- [x] **1.3** `generation.py`: chi ha giocato (`user`, `computer`, `skipped`), suffissi delle etichette, nessun minimo, limiti nuovi, ritorno ai dadi dallo stato salvato dopo G2
- [x] **1.4** `password.py` e `assurance.py`: etichetta `F3-dadi`, lanci liberi, fiducia al posto dei livelli
- [x] **1.5** Prove riscritte (`test_generation.py`, `test_session.py`, `replay_records.py`): ordine imposto, ogni record conta, 12 e 24 indipendenti, tutto saltato, computer, ritorno ai dadi
- [x] **1.6** `dev/mutate.py` su questi moduli: ogni difetto introdotto apposta dev'essere colto

**Fatto quando** gli stessi record danno le stesse parole, e le 12 non sono contenute nelle 24.
**Se non va:** il ritorno ai dadi si può togliere (si nasconde il pulsante); il resto è obbligatorio.

### Passo 2 — Vettori nelle due implementazioni (medio)

- [x] **2.1** `SPEC.md` §2, §6.1, §6.4, §6.5, §7.1.1 e `docs/05` §4 riscritti dall'appendice A, con i valori a `PENDING`
- [x] **2.2** `own_vectors.py` e `cli/selftest.py` con i vettori GEN nuovi
- [x] **2.3** Agente separato: riceve **solo i documenti** e la cartella `crosscheck/`, aggiorna `lib.mjs` e `vectors.mjs` (testo nell'appendice D)
- [x] **2.4** Confronto; se coincidono si scrivono `vectors/gen.json` e i valori in `docs/05` con uno script. Base di partenza: `dev/vecchio_compare.py`, `dev/vecchio_write_vectors.py`, `dev/vecchio_fill_doc.py`, che contengono ancora percorsi vecchi
- [x] **2.5** `nix build .#checks.x86_64-linux.crosscheck` verde: i backup nei due sensi non devono accorgersi di nulla

**Fatto quando** non resta nessun `PENDING` e solo i vettori GEN sono cambiati.
**Se non va:** se l'agente non può partire, si modifica Node a mano leggendo solo `SPEC.md`, e in `docs/05` si scrive che per i vettori GEN le due implementazioni hanno lo stesso autore.

### Passo 3 — Stima, fiducia, comandi (piccolo)

- [x] **3.1** `estimate.py`, senza GTK, con la regola dell'appendice A; prove con i quattro casi misurati
- [x] **3.2** Testi: via « completo, intermedio, ridotto »; dentro le tre frasi dell'appendice B
- [x] **3.3** `i8st-wrap` dice di chi ti fidi e non chiede conferme; `i8st-check --vettori` aggiornato
- [x] **3.4** `settings.py`: chiave `gui.theme`, con avviso se il nome non esiste

**Fatto quando** nessun testo parla più di livelli e la stima non compare in `assurance.py`.

### Passo 4 — Base grafica (grande)

- [x] **4.1** Dal bozzetto: `gui/themes.py` (temi e CSS) e `gui/board.py` (disegni). Caratteri nel pacchetto, in sola lettura; senza caratteri il programma parte lo stesso
- [x] **4.2** `gui/table.py`: il piano di gioco e la classe delle scene
- [x] **4.3** `gui/page.py` e `gui/widgets.py`: le pagine normali stanno nello stesso pannello; i pulsanti vanno nella barra in basso
- [x] **4.4** `gui/window.py`: finestra 1010×700, minimo 820×600, passi in alto, « Tema », « Perché? », domanda di uscita dentro la barra, riga dell'ambiente
- [x] **4.5** Uscita da ogni pagina e in ogni momento, anche mentre il computer lavora: si cancellano i segreti e si chiude
- [x] **4.6** Prova che disegna ogni pagina in ogni tema a 1010×700 e a 820×600, senza errori e con tutti i pulsanti dentro la finestra

**Fatto quando** la finestra si apre, cambia tema e si chiude da qualunque punto.
**Se non va:** se a 820×600 la barra non ci sta, « Controlla » e « SeedQR » passano in un menu « Altro ».

### Passo 5 — I giochi (grande)

- [x] **5.1** Pagina iniziale con i tre percorsi e, se serve, l'avviso sull'ambiente; pagina « Come nasce la tua chiave »
- [x] **5.2** Tasti: ogni pressione e ogni rilascio, Invio e Tab compresi; si avanza solo con il mouse
- [x] **5.3** Caselle: clic, movimenti, scia
- [x] **5.4** Dadi veri (pulsanti e tasti 1–6) e virtuali (fino a 99), anche mescolati
- [x] **5.5** « Fallo tu », « Avanti » senza aver giocato, « Dammi subito le parole »
- [x] **5.6** Il percorso in `flows.py`, leggibile dall'alto in basso; `human.py` si elimina

**Fatto quando** si arriva alle parole giocando tutto, saltando tutto e facendo giocare il computer, e i record dicono come è andata.

### Passo 6 — Le parole (medio)

- [x] **6.1** Pagina sobria: 12 o 24, coperte finché non si scoprono, si ricoprono da sole dopo 120 secondi, SeedQR
- [x] **6.2** Controllo facoltativo: tre parole a caso oppure tutte
- [x] **6.3** « Torna ai dadi » solo finché le parole non sono state scoperte
- [x] **6.4** Di chi ti fidi, quanti dadi mancano, chi ha giocato ogni passo

**Fatto quando** passando da 12 a 24 e tornando indietro le parole restano le stesse di prima.

### Passo 7 — Protezione, recupero, fine (medio)

- [x] **7.1** Pagine di protezione con lo stile sobrio, stessi comportamenti di oggi
- [x] **7.2** Prova di recupero: completa (proposta), solo le 8 parole, o salta. Il programma rilegge **sempre** da solo ciò che ha costruito
- [x] **7.3** Recupero con lo stile sobrio
- [x] **7.4** Fine: « Esci » e « Un'altra operazione ». Il codice che spegne il computer si elimina
- [x] **7.5** `i8st-gen`: stessi giochi, scelta tra 12 e 24, poi le parole passano al comando successivo senza comparire

**Fatto quando** i tre percorsi arrivano in fondo senza pagine del vecchio stile.

### Passo 8 — Prove dell'interfaccia (grande)

- [x] **8.1** Il robot legge anche i testi disegnati
- [x] **8.2** Scenari: a mano; tutto saltato; « Fallo tu »; ritorno ai dadi; controllo parziale, completo e sbagliato; prova di recupero nei tre modi; file qualsiasi; recupero con e senza ricetta; seed danneggiata; memoria insufficiente; « Interrompi », « Resta qui » e X; ambiente che cambia; tutti i temi; `i8st-gen`
- [x] **8.3** Su disco solo i file scelti, come oggi
- [x] **8.4** `nix build .#checks.x86_64-linux.interface`; poi guardare le schermate e correggere i difetti, al massimo tre giri

**Fatto quando** tutti gli scenari passano nella sandbox e le schermate reggono il confronto con il bozzetto.

### Passo 9 — Un attrezzo per una ISO live (medio)

- [x] **9.1** File `.desktop` (`it.ital8.SeedTools`) e icona SVG, una tessera con cinque punti; convalida con `desktop-file-validate`
- [x] **9.2** `nixosModules.default`: `programs.ital8-seed-tools.enable` e `.users`; porta il programma, i permessi per TPM e generatore hardware, le chiavette
- [x] **9.3** `nix/live.nix` usa quel modulo; accesso automatico su tty1, programma all'avvio, poi terminale con la guida; il comando `i8st` lo riapre
- [x] **9.4** Prova `vm-live` adeguata: niente schermo intero, pulsante principale nel colore del tema, parole lette per posizione, uscita al terminale, spegnimento con `poweroff`
- [x] **9.5** `nix build .#checks.x86_64-linux.vm-live` verde

**Fatto quando** l'immagine completa il ciclo e uscendo si resta nel terminale.
**Se non va:** se 9.4 non passa in tre tentativi, si lascia il programma all'avvio com'è oggi (`services.cage`), si segna 9.3 come bloccata e si prosegue: nella ISO del maintainer conta il modulo, non questa immagine.

### Passo 10 — Documenti (medio)

- [x] **10.1** `SPEC.md` 1.4: requisiti dell'appendice C e decisioni D46–D57
- [x] **10.2** Manifesto, corollario C13: « **Prova di recupero** proposta subito dopo la creazione, completa o parziale, ed esercitazioni periodiche »
- [x] **10.3** `README.md` (uso, temi, modulo per una ISO), `docs/CHANGELOG.md` 0.0.2, `docs/ROADMAP.md`
- [x] **10.4** Via `sketch/`, `nix/sketch.nix` e gli script `dev/vecchio_*`

### Passo 11 — Chiusura (medio)

- [x] **11.1** Versione 0.0.2 in `buildinfo.py`
- [x] **11.2** Rilettura di sicurezza delle sole differenze da `main`: segreti nei messaggi, scritture su disco, uscite, appunti, tempi delle parole scoperte; più `dev/mutate.py` sui moduli nuovi
- [x] **11.3** `nix flake check` per intero, in sottofondo (circa 8 minuti)
- [x] **11.4** `nix build -o result .#live`, con il suo SHA-256
- [x] **11.5** Compilare « Cosa guardare al mattino » qui sotto, `dev/salva.sh`, messaggio finale breve al maintainer

**Fatto quando** la verifica completa è verde e il ramo `interfaccia-0.0.2` è caricato. L'unione a `main` aspetta il maintainer.

---

## Cosa guardare al mattino

**Provarla:** `nix run .` da questo ramo.

**Verificata** per intero sul commit `1e12eeb` con `nix flake check`: nucleo e comandi, i due programmi l'uno contro l'altro, 18 percorsi dell'interfaccia, hardware simulato, immagine live dall'accensione allo spegnimento. Un backup completo creato con la 0.0.1 si apre con la 0.0.2, con e senza ricetta. Immagine live dallo stesso commit, SHA-256 `fd7a8b4bb517da4241d62b667b8f8f0ecc14363294d9b472e2c8a88c545ca9ae`.

**Da decidere**, in ordine di importanza:

1. **Il manifesto chiede i dadi (C3), il programma non più.** C3 dice « almeno due fonti forti e indipendenti, di cui una fisica ed esterna al computer ». Con i giochi facoltativi il programma non la impone: dice di chi ti fidi. Il testo di C3 non è stato toccato: va bene come raccomandazione, o si riscrive?
2. **Lettori di schermo spenti (D61).** Misurato: su un desktop comune un altro programma poteva leggere le parole mentre si digitano. Il prezzo è l'accessibilità. Si torna indietro togliendo `GTK_A11Y` da `gui/__init__.py`.
3. **« Interrompi » chiude il programma**, come nel bozzetto; non riporta alla pagina iniziale.
4. **Il manifesto è cambiato in un punto, C13:** la prova di recupero è « proposta », non più imposta.
5. **Le altre scelte « da rivedere »** di `SPEC.md`: D58 (etichette `v2`), D59 (tema iniziale), D60 (movimenti dal primo clic).

**Nomi nuovi, da cambiare se non piacciono:** moduli `estimate`, `gui/themes`, `gui/board`, `gui/table`, `gui/games`, `gui/dice`, `gui/home`; chiave `gui.theme` con i valori `tavolo`, `tavolo-chiaro`, `scacchi`, `scacchi-chiaro`; opzione NixOS `programs.ital8-seed-tools`; comando `i8st` nell'immagine live.

**Non ancora verificato:** un desktop vero (le prove usano uno schermo virtuale X11 e, nell'immagine live, Wayland con `cage`), un TPM vero, chiavette vere. È la Fase 9.

## Decisioni prese strada facendo

- **Movimenti del puntatore dal primo clic.** Per raggiungere « Fallo tu » si attraversano le caselle: quei movimenti facevano risultare « ha giocato l'utente ». Indietro: togliere la condizione in `GridPage.moved`.
- **La frase sulla fiducia nomina il secondo generatore**, per esempio « (TPM) »: la specifica chiede che lo schermo dica quale è stato usato (R-G-3).
- **Pulsanti che compaiono quando servono.** « Torna ai dadi » c'è finché le parole non sono state viste; poi, al suo posto, « Controlla » e « SeedQR ». Così la barra sta anche in una finestra da 820 pixel.
- **Fingerprint accanto alle parole**, oltre che alla fine: chi non fa un backup esce da lì.
- **Domanda sull'ambiente** più corta di quella prevista: l'elenco dei motivi è già nella riga sotto.
- **Etichette della password interna** rimaste `v1`: il calcolo è lo stesso, cambia solo il nome del terzo record.
- **Documenti nell'immagine live:** solo i cinque numerati, senza piano e roadmap.

**Difetti trovati e corretti lungo la strada:** un contenitore fatto a mano poteva far cadere il programma alla chiusura di una pagina; premere « Perché? » mentre giocava il computer cancellava le tessere dell'utente; l'autoverifica non si accorgeva di una parola sbagliata nei vettori della generazione; una prova live fallita restava accesa per ore.

**Quanto sono severe le prove:** 87 difetti introdotti apposta, uno alla volta. Colti tutti, tranne uno che non cambia il risultato.

---

## Appendice A — Il calcolo, definitivo

```text
acc₀  = HMAC-SHA-256(chiave = "ital8-seed-tools/v2/init", msg = vuoto)
accᵢ  = HMAC-SHA-256(chiave = accᵢ₋₁, msg = recordᵢ)          i = 1 … 10
seed  = HKDF-Expand(PRK = acc₁₀, info = "ital8-seed-tools/v2/bip39/12", L = 16)   per 12 parole
        HKDF-Expand(PRK = acc₁₀, info = "ital8-seed-tools/v2/bip39/24", L = 32)   per 24 parole
password interna della sessione: HKDF-Expand(PRK = acc₁₀, info = "ital8-seed-tools/v1/password", L = 11), invariata
password per un contenuto già esistente: come oggi, ma il terzo record si chiama F3-dadi
```

La codifica dei record e degli elementi non cambia.

| Ordine | Etichetta | Dati |
| --- | --- | --- |
| 1 | `F1-testo` | Caratteri battuti, in ordine, UTF-8 |
| 2 | `F1-tasti` | Eventi di pressione e rilascio |
| 3 | `G1-kernel` | 32 byte e tempi |
| 4 | `F2-griglia` | 25 coppie numero, colore |
| 5 | `F2-clic` | Clic |
| 6 | `F2-moto` | Movimenti |
| 7 | `G2-hwrng`, `G2-tpm` o `G2-kernel` | 32 byte e tempi |
| 8 | `F3-dadi` | Lanci di dadi veri: valore, tempo |
| 9 | `F3-dadi-virtuali` | Lanci virtuali: valore, tempo |
| 10 | `G3-hwrng`, `G3-tpm` o `G3-kernel` | 32 byte e tempi |

- **Entrano sempre dieci record, in quest'ordine.** I record F di un gioco non giocato hanno il suffisso `-saltato` e nessun dato; quelli giocati solo dal computer hanno il suffisso `-computer` e 32 byte del kernel ciascuno. Se l'utente ha giocato anche solo una mossa, valgono le sue mosse, senza suffisso. I record 8 e 9 si decidono separatamente; « Fallo tu » nei dadi riguarda il 9.
- **Limiti:** 16 MiB per i record 2 e 6, 999 lanci veri, 99 virtuali. Nessun minimo.
- **Ritorno ai dadi:** si riparte dallo stato dopo il record 7 e si ricalcolano 8, 9 e 10, con tutti i lanci e una nuova lettura G3.
- **Dadi veri che bastano da soli:** 50 per 12 parole, 100 per 24, 35 per la password interna.

**Vettori** (`docs/05` §4). Ogni vettore ha gli stati `acc₀`…`acc₁₀`, poi entropia e parole per 12 e per 24.
- GEN-ACC-1: tutto giocato, G2 e G3 con `hwrng`; ogni record contiene i 32 byte `00 01 … 1f`.
- GEN-ACC-2: tutto saltato, G2 e G3 con `kernel`; i record F sono vuoti, i G contengono `00 01 … 1f`.
- GEN-PWD-1: password interna da `acc₁₀` di GEN-ACC-1.
- GEN-PWD-2: accumulatore ridotto con `G1-kernel`, `G2-hwrng`, `F3-dadi`, dati `00 01 … 1f`.

**Stima** (`estimate.py`), sempre e solo un incoraggiamento:
- tasto uguale al precedente, o tenuto premuto: 0 bit. Altrimenti 1 bit per il tempo, più 1 per il carattere se la coppia (tasto precedente, tasto) è comparsa al massimo due volte;
- clic su una casella diversa dalla precedente: 4 bit; sulla stessa: 1;
- movimento di almeno 2 pixel: 0,02 bit, fino a 40 in tutto;
- lancio virtuale: 1 bit.

## Appendice B — Testi definitivi

Quelli del bozzetto valgono così come sono. In più:

- **Fiducia.** « Bastano i tuoi dadi. » / « La chiave resterebbe forte anche con un generatore difettoso. » — « Ti fidi di due generatori. » / « Quello del sistema e quello del chip: dovrebbero sbagliare tutti e due. » — « Ti fidi del generatore del computer. » / « Per non dipenderne servono N lanci di dado vero. »
- **Ambiente**, alla prima azione: « Questo computer non è adatto a una seed vera: *elenco*. » Pulsanti « Torna indietro » e « Continua lo stesso ».
- **Uscita:** « Interrompere? » (« Vuoi uscire? » nelle pagine finali) / « Quello che hai fatto finora si cancella. Nessun file è stato scritto. » Se un file è già stato scritto: « I file già salvati restano. » Pulsanti « Resta qui » ed « Esci e cancella ».
- **Controllo:** « Tre parole a caso », « Tutte le parole ». Esito: « La trascrizione è giusta. » / « La parola N non coincide: ricontrolla il foglio. »
- **Prova di recupero:** « Completa: tutte le password (consigliata) », « Solo le 8 parole », « Salta ». Sotto a « Salta »: « Il programma ha già riaperto il backup da solo. Resta da sapere se hai trascritto bene le password. »
- **Fine:** « Per cancellare ogni traccia dalla memoria spegni il computer. »

## Appendice C — Requisiti di `SPEC.md` da riscrivere

R-AMB-2 (una conferma sola, nella finestra), R-AMB-7 (terminale all'uscita, modulo), R-SET-4 (`gui.theme`), R-GEN-1 (scelta alla fine), R-F1-1, R-F2-2, R-F3-1, R-F3-2 (giochi facoltativi, nessun minimo, limiti nuovi), R-ACC-2 (dieci record e suffissi), R-EST-0 (due `info`), R-EST-2 e R-EST-3 (controllo facoltativo), R-EST-4 e R-GUI-4 (niente spegnimento), R-CON-1 e R-CON-2 (di chi ti fidi, senza conferme), R-PWD-2 e R-PWD-3 (`acc₁₀`, `F3-dadi`), R-PROVA-1 (tre modi), R-GUI-1 e R-GUI-2 (finestra normale, ritorno ai dadi), tabella 6.6, tabella dei percorsi in §9, D6, D34, D40, D45. Nuovi: R-GUI-7 (temi), R-GUI-8 (spiegazione e « Perché? »), R-STIMA-1 (la stima non entra nella garanzia). Decisioni D46–D57: una riga per ognuna delle decisioni 1–11 e 15 di questo piano.

## Appendice D — Consegna per l'agente di Node

> Aggiorni l'implementazione B, in `crosscheck/`, che serve a verificare i documenti: deve nascere **solo dai documenti**. Leggi `SPEC.md` §2, §6.4, §6.5, §7.1.1 e `docs/05 Test Vectors v1.md` §3 e §4, più i file di `crosscheck/`. **Non aprire** `src/`, `tests/`, `vectors/` né altro. È cambiata solo la generazione: accumulatore, etichette, estrazione, vettori GEN. Il resto non si tocca. `vectors.mjs` deve stampare per GEN-ACC-1 e GEN-ACC-2 `{"states": [11], "entropy12", "words12", "entropy24", "words24"}`, per GEN-PWD-1 `{"okm", "words"}`, per GEN-PWD-2 `{"states": [4], "okm", "words"}`. Consegna: esito, SHA-256 dell'uscita, e ogni punto dei documenti ambiguo o incompleto, senza indovinare.

## Appendice E — Trappole già incontrate

- `pkill -f testo` uccide anche la propria shell se il comando contiene quel testo: usare `pkill -f '[t]esto'`.
- Le prove lunghe vanno in sottofondo con il registro su file, controllando ogni tanto; un comando in primo piano si ferma a 10 minuti.
- Il pacchetto e l'immagine si ricostruiscono a ogni commit, perché il commit è scritto dentro: raggruppare le modifiche prima delle prove pesanti.
- In `test_gui.py` ogni scenario gira in un processo suo e solo con `I8ST_VIRTUAL_SCREEN=1`: mai sullo schermo vero del maintainer.
- Nelle liste di GTK due clic ravvicinati evidenziano senza attivare: la scelta segue l'evidenziazione.
- GTK va importato dopo `ital8_seed_tools.gui`, che prepara l'ambiente.
- Il TPM simulato può non rispondere in tempo a PC carico: `vm-live` lo riaggancia da sola.
- Un'indicazione di successo va guardata: la prova del wallet era passata leggendo la parola nel terminale, non nella finestra.
