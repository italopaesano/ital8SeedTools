# Ricetta del backup

Creata il 2026-12-26T15:41:06Z con ital8-seed-tools 0.0.4 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `aperto.7z`
   - SHA-256: `6be041136fea7de4b5e48cc5238fddd122fe38c9eb80483d028849137f73c27c`
2. **Zip senza password** (il forziere, senza cripta): si apre con qualunque programma.
   - File: `contenuto.zip`
   - SHA-256: `fc88f1d7b729f9aec4deacfd5b0b90e466ae876dc70f3b02fa93e3d292da629e`
3. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:06Z","layers":[{"file":"aperto.7z","sha256":"6be041136fea7de4b5e48cc5238fddd122fe38c9eb80483d028849137f73c27c","type":"7z-outer"},{"file":"contenuto.zip","sha256":"fc88f1d7b729f9aec4deacfd5b0b90e466ae876dc70f3b02fa93e3d292da629e","type":"open-zip"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.4"},"recipe":1}
```
