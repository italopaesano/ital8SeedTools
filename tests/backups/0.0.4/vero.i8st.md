# Ricetta del backup

Creata il 2026-12-26T15:41:06Z con ital8-seed-tools 0.0.4 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `vero.i8st`
   - Password allungata con argon2id: lanes 4, memory_kib 2097152, passes 1, version 19
   - SHA-256: `ab98913af679eae36e50d56473a6ff30bb348e3bf480b93a46d3eebb1bc36934`
2. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `4ae038419927dd6fcae45bf5117df6124936369c5a73b67a6e355231c123e12a`
3. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:06Z","layers":[{"file":"vero.i8st","kdf":"argon2id","params":{"lanes":4,"memory_kib":2097152,"passes":1,"version":19},"sha256":"ab98913af679eae36e50d56473a6ff30bb348e3bf480b93a46d3eebb1bc36934","type":"envelope"},{"sha256":"4ae038419927dd6fcae45bf5117df6124936369c5a73b67a6e355231c123e12a","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.4"},"recipe":1}
```
