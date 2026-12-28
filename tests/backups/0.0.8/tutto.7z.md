# Ricetta del backup

Creata il 2026-12-28T13:12:22Z con ital8-seed-tools 0.0.8 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `tutto.7z`
   - SHA-256: `52e68f49ddf366aee995f4b17be4cda13b04ce719a017132d003e9c8366e5d35`
2. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `foto.png`
   - Password allungata con argon2id: lanes 4, memory_kib 1048576, passes 1, version 19
   - SHA-256: `6aadcb88f4acfe0e18b6d221a7dcd20d8db799ef4132ed62e824e2b8ddf96cc6`
3. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `4600219881bef93ccd78bea83c52e8651aea851f73d289086e3db07d31cd3f73`
4. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `ca2ec568c92c6278fe0ba8c7b6450bf01e410a64b6f8f186a80032568dd13cc5`
5. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-28T13:12:22Z","layers":[{"file":"tutto.7z","sha256":"52e68f49ddf366aee995f4b17be4cda13b04ce719a017132d003e9c8366e5d35","type":"7z-outer"},{"file":"foto.png","kdf":"argon2id","method":"lsb-perm","method_version":2,"params":{"lanes":4,"memory_kib":1048576,"passes":1,"version":19},"sha256":"6aadcb88f4acfe0e18b6d221a7dcd20d8db799ef4132ed62e824e2b8ddf96cc6","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"4600219881bef93ccd78bea83c52e8651aea851f73d289086e3db07d31cd3f73","type":"envelope"},{"sha256":"ca2ec568c92c6278fe0ba8c7b6450bf01e410a64b6f8f186a80032568dd13cc5","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.8"},"recipe":1}
```
