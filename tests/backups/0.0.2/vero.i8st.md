# Ricetta del backup

Creata il 2026-12-26T15:40:55Z con ital8-seed-tools 0.0.2 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Busta**: intestazione leggibile, seguita dall'archivio interno.
   - File: `vero.i8st`
   - Password allungata con argon2id: lanes 4, memory_kib 2097152, passes 1, version 19
   - SHA-256: `f9f09d109fbbe2355b3f98150d8f79c24be0c8ec97b8487626b6edd71433e892`
2. **Archivio interno 7z**: si apre con la chiave ricavata dalla password di 8 parole.
   - SHA-256: `c93d3e3d5ec532df68bc9de1ec85fbf0c6709716787fd962492dcb0922ae5f04`
3. **`seed.json`**: le parole della seed.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:55Z","layers":[{"file":"vero.i8st","kdf":"argon2id","params":{"lanes":4,"memory_kib":2097152,"passes":1,"version":19},"sha256":"f9f09d109fbbe2355b3f98150d8f79c24be0c8ec97b8487626b6edd71433e892","type":"envelope"},{"sha256":"c93d3e3d5ec532df68bc9de1ec85fbf0c6709716787fd962492dcb0922ae5f04","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.2"},"recipe":1}
```
