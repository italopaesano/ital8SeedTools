# CHANGELOG — Ital8SeedTools

> Storia delle versioni del programma. Il formato dei file ha versioni proprie: vedi la sezione 10 della [specifica del formato](03%20Format%20Specification%20v1.md).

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
