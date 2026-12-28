# PIANO 0.0.8 — Pronto per tutti

> Richiesta del maintainer del 28/12/2026: quattro revisioni (sicurezza, programma, prove, documentazione), poi il repository diventa pubblico con licenza GPL 3. Il programma è un attrezzo da mettere dentro un sistema live NixOS: chi fa il sistema include lui, e qui si danno istruzioni chiare. Ramo `pubblicazione-0.0.8`. `main` e la pubblicazione solo col suo ok, a revisione finita.

## Decisioni

| N. | Decisione | Di chi |
| --- | --- | --- |
| 1 | Prima versione pubblica, GPL versione 3 | Maintainer |
| 2 | La lingua è quella del sistema; inglese, se non è fra le sette | Maintainer |
| 3 | Non si entra nei sistemi degli altri: si fornisce il modulo e si spiega come usarlo. In una ISO live il programma sta nel menu e sul desktop | Maintainer |
| 4 | L'immagine avviabile propria si conserva, ferma: sta in `nix/live/`, fuori dalla verifica automatica | Maintainer; il posto da rivedere |
| 5 | La ricetta non dice più l'impronta dell'archivio aperto | Da rivedere: è una correzione di sicurezza |
| 6 | Una password propria con meno di 6 caratteri diversi si rifiuta | Da rivedere |
| 7 | Le opzioni dei comandi hanno anche un nome inglese | Da rivedere |
| 8 | Il README principale è in inglese, quello italiano gli sta accanto | Da rivedere |
| 9 | `SECURITY.md` manda le segnalazioni riservate alla pagina di GitHub, non a un indirizzo di posta | Da rivedere |

## Revisione A — Sicurezza

Letti riga per riga generazione, cifratura, steganografia, comandi, salvataggio e percorsi della finestra, e confrontati con la specifica.

**Nessun difetto** nel modo in cui nascono le parole e la password, nella cifratura, nella steganografia.

| Trovato | Che cosa poteva succedere | Rimedio |
| --- | --- | --- |
| La ricetta di un backup **senza cripta** conteneva l'impronta di uno zip in chiaro | Chi trovava solo la ricetta poteva provare contenuti finché l'impronta coincideva: un PIN usciva subito. Una seed no, ha troppe possibilità | L'impronta non si scrive più |
| Dopo il salvataggio si forzava sul dispositivo il file, non la cartella che ne contiene il nome | Una chiavetta tolta nell'istante sbagliato poteva avere i dati e non il nome | Si forza anche la cartella, e un errore lì conta come salvataggio fallito |
| `i8st-wrap --parametro` accettava valori leggeri in silenzio | Con una password propria, provarle costava molto meno | Un avviso |
| Una password propria come `aaaaaaaaaaaaaa` passava | Cade subito | Si rifiuta |
| Un disco interno con ZFS non si vedeva fra quelli montati | Il controllo diceva « tutto a posto » a torto | Ora si vede |
| La swap compressa in memoria (zram), comune nei sistemi live, faceva scattare l'avviso | Falso allarme: gli avvisi inutili insegnano a ignorarli | Conta solo se dietro c'è un disco |
| Chi usciva a metà lasciava montate le chiavette | I dati erano già salvi, ma non lo si sapeva | Si smontano all'uscita |

**Rischio che resta, dichiarato in `SECURITY.md`:** per mostrare in piccolo le immagini di una chiavetta il programma le apre mentre può avere in mano la seed. I due lettori ammessi, PNG e JPEG, sono di Pillow: un difetto lì sarebbe grave.

## Revisione B — Programma

| Trovato | Rimedio |
| --- | --- |
| Il programma partiva sempre in italiano, qualunque fosse il sistema | Segue la lingua del sistema; inglese, se non è fra le sette |
| Le opzioni dei comandi erano solo in italiano | Hanno anche un nome inglese; quelle italiane restano |
| Il modulo portava il programma nel menu, non sul desktop | Opzione `desktopIcon` |
| Un nome sbagliato in `users` lasciava chiuso il chip senza dire niente | Un avviso mentre si costruisce |
| Per chi non usa i flake non c'era una strada pronta | `default.nix`, che dà programma e modulo |
| La regola sulle password ripetitive era scritta due volte, nei comandi e nella finestra | Una sola |
| La verifica automatica passava metà del tempo sull'immagine propria, che è ferma | Fuori dalla verifica, si prova a richiesta |

## Revisione C — Prove

Lette tutte, una per una. Le prove del nucleo passano sul 98 % delle righe; il resto è ciò che non può succedere, o che provano quelle della finestra.

| Trovato | Rimedio |
| --- | --- |
| Nessuna prova metteva il programma dentro il sistema di un altro, come è fatto per essere usato | `vm-inclusion`: MATE, tedesco, senza flake né dischi; dal desktop, nel menu, col chip, a rete spenta |
| Nella finestra, il rifiuto di una password ripetitiva non aveva una prova | Aggiunta |
| Le opzioni inglesi non avevano una prova | Un percorso intero con quelle |
| Rotto apposta il codice cambiato in questa versione, 970 guasti uno per volta: 6 veri buchi, fra cui la ricetta di un'immagine con un metodo sconosciuto e la lunghezza minima esatta delle password | Quattro prove nuove. Gli altri guasti rimasti non cambiano niente che si veda |

## Revisione D — Documentazione

| Trovato | Rimedio |
| --- | --- |
| Le istruzioni per includere il programma stavano a metà README, solo con i flake | Sono la prima cosa, in due forme, e quella senza flake è la stessa che si prova |
| README solo in italiano, senza un'immagine | In inglese e in italiano, con quattro immagini |
| Nessuna indicazione per chi trova un difetto di sicurezza | `SECURITY.md` |
| Le frasi « finché il progetto è privato » | Tolte |
| La specifica non diceva le novità della 0.0.8, e la tabella delle impostazioni era spezzata | Corrette: D93–D100 |
| La procedura manuale dava per scontata la nostra immagine live | Vale per qualunque sistema live, e dice cosa deve esserci |

## Rifiniture chieste dal maintainer

- [x] **28/12/2026** Con la domanda « Questo computer non è adatto a una seed vera » aperta, i pulsanti del riquadro grande sembravano vivi ma non rispondevano (misurato: nessuno dei quattro). Fra cinque proposte ha scelto la quinta: la domanda in mezzo alla finestra, il resto spento, rosso scuro e una scossa se si clicca altrove (`gui/question.py`). Vale per ogni domanda, anche « Interrompere? ». Nel riquadro c'è anche il motivo, che segue il cavo: non era nella proposta

## Pubblicazione

- [x] Tutte e quattro le revisioni, e la rifinitura chiesta
- [x] Storia controllata per intero: nessun indirizzo, chiave, nome di computer o cartella personale
- [x] Ok del maintainer per `main` e per il repository pubblico, 28/12/2026
- [x] Backup della 0.0.8 in `tests/backups`, fatti dal commit `0f6d613`
- [x] Verifica completa (`nix flake check`) sullo stesso commit
