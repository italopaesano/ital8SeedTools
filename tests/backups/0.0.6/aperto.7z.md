# Ricetta del backup

Creata il 2026-12-27T20:18:29Z con ital8-seed-tools 0.0.6 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `aperto.7z`
   - SHA-256: `b348aa62fb7f2f79ce9d9d418dd937830cf8b9d277d343ee6c60a2553dfedaac`
2. **Zip senza password** (il forziere, senza cripta): si apre con qualunque programma.
   - File: `contenuto.zip`
   - SHA-256: `3e63fb34c0a7a66355067117f462fc3b6d2cf7d7e7ae831d1b2625109e175bf8`
3. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-27T20:18:29Z","layers":[{"file":"aperto.7z","sha256":"b348aa62fb7f2f79ce9d9d418dd937830cf8b9d277d343ee6c60a2553dfedaac","type":"7z-outer"},{"file":"contenuto.zip","sha256":"3e63fb34c0a7a66355067117f462fc3b6d2cf7d7e7ae831d1b2625109e175bf8","type":"open-zip"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.6"},"recipe":1}
```
