# Ricetta del backup

Creata il 2026-12-26T15:41:00Z con ital8-seed-tools 0.0.3 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `vero.i8st`
   - Password allungata con argon2id: lanes 4, memory_kib 2097152, passes 1, version 19
   - SHA-256: `a0aafcb48e8c6be0eb0e67c7406c172e62d48383e962aeaf70a3c495a92c23e1`
2. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `87553af99ad83dcbe79430b124f08dbf92faa9155e251d8dee763a40957f3611`
3. **`seed.json`**: le parole della seed.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:00Z","layers":[{"file":"vero.i8st","kdf":"argon2id","params":{"lanes":4,"memory_kib":2097152,"passes":1,"version":19},"sha256":"a0aafcb48e8c6be0eb0e67c7406c172e62d48383e962aeaf70a3c495a92c23e1","type":"envelope"},{"sha256":"87553af99ad83dcbe79430b124f08dbf92faa9155e251d8dee763a40957f3611","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.3"},"recipe":1}
```
