# PIANO 0.0.8 — Pronto per tutti

> Richiesta del maintainer del 28/12/2026: quattro revisioni (sicurezza, programma, prove, documentazione), poi il repository diventa pubblico con licenza GPL 3. Il programma è un attrezzo da mettere dentro un sistema live NixOS: chi fa il sistema include lui, e qui si danno istruzioni chiare. Ramo `pubblicazione-0.0.8`. `main` e la pubblicazione solo col suo ok, a revisione finita.

## Decisioni

| N. | Decisione | Di chi |
| --- | --- | --- |
| 1 | Prima versione pubblica, GPL versione 3 | Maintainer |
| 2 | La lingua è quella del sistema; inglese, se non è fra le sette | Maintainer |
| 3 | Non si entra in ital8Os né in altri sistemi: si fornisce il modulo e si spiega come usarlo. In una ISO live il programma sta nel menu e sul desktop | Maintainer |
| 4 | L'immagine avviabile propria si conserva, ferma: sta in `nix/live/`, fuori dalla verifica automatica | Maintainer; il posto da rivedere |
| 5 | La ricetta non dice più l'impronta dell'archivio aperto | Da rivedere: è una correzione di sicurezza |
| 6 | Una password propria con meno di 6 caratteri diversi si rifiuta | Da rivedere |
| 7 | Le opzioni dei comandi hanno anche un nome inglese | Da rivedere |
| 8 | Il README principale è in inglese, quello italiano gli sta accanto | Da rivedere |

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
