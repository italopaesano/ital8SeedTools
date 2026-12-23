# Ital8SeedTools

Genera, mostra, protegge, nasconde e recupera seed phrase BIP39 di 12 o 24 parole, con strumenti che funzionano offline e un formato leggibile anche senza il programma.

**In sviluppo: non usarlo con una seed vera.** Lo stato delle fasi è in [`docs/ROADMAP.md`](docs/ROADMAP.md).

## Documenti

| File | Contenuto | Lingua |
| --- | --- | --- |
| `SPEC.md` | Specifiche del programma, versione 1.2 (bozza): base dell'implementazione, decisioni D1–D43 | Italiano |
| `OLD_SPEC.md` | Specifiche v0, superate da `SPEC.md`, conservate come storia | Italiano |
| `docs/01 Manifesto Parte I - Le Basi.md` | Principi della generazione, corollari C1–C8 | Italiano |
| `docs/02 Manifesto Parte II - Cifratura occultamento e recupero.md` | Modello di minaccia, strati, recuperabilità, corollari C9–C18 | Italiano |
| `docs/03 Format Specification v1 draft.md` | Formato dei file byte per byte | Inglese |
| `docs/04 Procedura di recupero manuale v1 bozza.md` | Recupero senza il programma | Italiano |
| `docs/05 Test Vectors v1 draft.md` | Vettori di prova | Inglese |
| `docs/ROADMAP.md` | Fasi dell'implementazione e loro stato | Italiano |
| `SHA256SUMS` | Hash SHA-256 di specifiche e allegati, verificabili con `sha256sum -c SHA256SUMS` | — |

Ordine di lettura: manifesto (01, 02), poi `SPEC.md`; formato, procedura e vettori come allegati tecnici.

La versione principale dei documenti è questo repository. I diagrammi delle prime stesure online compaiono qui solo come didascalia (righe *Diagram: …*).

## Storico dei documenti

| Versione | Contenuto |
| --- | --- |
| v1.0 | Prima stesura di `SPEC.md`; nome Ital8SeedTools applicato a tutti i documenti |
| v1.1 | Scelte di dettaglio confermate (D30–D34) |
| v1.2 | Decisioni nate dalle prove sulle librerie vere (D35–D43); il repository diventa la versione principale |
