# Ricetta del backup

Creata il 2026-12-26T15:41:11Z con ital8-seed-tools 0.0.5 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `vero.i8st`
   - Password allungata con argon2id: lanes 4, memory_kib 2097152, passes 1, version 19
   - SHA-256: `143d303f87ff81bf61054227588ebd8878184d8d50efbf59c4b96287383d9be1`
2. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `6ea397cc5d3fb3afd827bc99a31b5c7c7ec36d662f6877df3b4242675571cc54`
3. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:11Z","layers":[{"file":"vero.i8st","kdf":"argon2id","params":{"lanes":4,"memory_kib":2097152,"passes":1,"version":19},"sha256":"143d303f87ff81bf61054227588ebd8878184d8d50efbf59c4b96287383d9be1","type":"envelope"},{"sha256":"6ea397cc5d3fb3afd827bc99a31b5c7c7ec36d662f6877df3b4242675571cc54","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.5"},"recipe":1}
```
