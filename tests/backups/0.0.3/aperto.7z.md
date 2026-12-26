# Ricetta del backup

Creata il 2026-12-26T15:41:01Z con ital8-seed-tools 0.0.3 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `aperto.7z`
   - SHA-256: `1b0a3f642b59883303b9fcb0f24cf71e5429b3a1ab2d31fb1fa399649332caff`
2. **Zip senza password** (il forziere, senza cripta): si apre con qualunque programma.
   - File: `contenuto.zip`
   - SHA-256: `0cb795ec2f4710e970d5a37a56c5c78f38ab2f23361f4de292fc1d0cdb428853`
3. **`seed.json`**: le parole della seed.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:01Z","layers":[{"file":"aperto.7z","sha256":"1b0a3f642b59883303b9fcb0f24cf71e5429b3a1ab2d31fb1fa399649332caff","type":"7z-outer"},{"file":"contenuto.zip","sha256":"0cb795ec2f4710e970d5a37a56c5c78f38ab2f23361f4de292fc1d0cdb428853","type":"open-zip"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.3"},"recipe":1}
```
