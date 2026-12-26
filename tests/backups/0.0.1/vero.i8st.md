# Ricetta del backup

Creata il 2026-12-26T15:40:45Z con ital8-seed-tools 0.0.1 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Busta**: intestazione leggibile, seguita dall'archivio interno.
   - File: `vero.i8st`
   - Password allungata con argon2id: lanes 4, memory_kib 2097152, passes 1, version 19
   - SHA-256: `8c45dee25c8dd20ca297506330861f0933a5f109b26928ac2486f95e10c4b4ed`
2. **Archivio interno 7z**: si apre con la chiave ricavata dalla password di 8 parole.
   - SHA-256: `bc5a6e6e4e358496c6419669d913fa361bb17efdeab27beab31a029dfcd45423`
3. **`seed.json`**: le parole della seed.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:45Z","layers":[{"file":"vero.i8st","kdf":"argon2id","params":{"lanes":4,"memory_kib":2097152,"passes":1,"version":19},"sha256":"8c45dee25c8dd20ca297506330861f0933a5f109b26928ac2486f95e10c4b4ed","type":"envelope"},{"sha256":"bc5a6e6e4e358496c6419669d913fa361bb17efdeab27beab31a029dfcd45423","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.1"},"recipe":1}
```
