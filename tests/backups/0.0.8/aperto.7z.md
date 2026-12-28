# Ricetta del backup

Creata il 2026-12-28T13:12:40Z con ital8-seed-tools 0.0.8 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `aperto.7z`
   - SHA-256: `2c62c31cd0ad36bae66f51f8b84e6389209c17a52966e8582581fa26f3928d2a`
2. **Zip senza password** (il forziere, senza cripta): si apre con qualunque programma.
   - File: `contenuto.zip`
3. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-28T13:12:40Z","layers":[{"file":"aperto.7z","sha256":"2c62c31cd0ad36bae66f51f8b84e6389209c17a52966e8582581fa26f3928d2a","type":"7z-outer"},{"file":"contenuto.zip","type":"open-zip"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.8"},"recipe":1}
```
