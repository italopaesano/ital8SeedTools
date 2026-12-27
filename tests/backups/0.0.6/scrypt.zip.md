# Ricetta del backup

Creata il 2026-12-27T20:18:21Z con ital8-seed-tools 0.0.6 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore zip** (la botola): si apre con `7zz` e la sua password.
   - File: `scrypt.zip`
   - SHA-256: `9c48d1e9cfb14dc46264bc2833d204b25a805a3e00a3857d12b03fc552b32845`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `dati.i8st`
   - Password allungata con scrypt: log2_n 10, p 1, r 8
   - SHA-256: `e1a7de6fe8f9fe8cfaeca0d56eaddcaadbbfb999e0573a4323574238245fc47b`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `f789847f91c9b564196c6cb76f1a8110f59e27d7395b6edb90cd50abbe46620f`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-27T20:18:21Z","layers":[{"file":"scrypt.zip","sha256":"9c48d1e9cfb14dc46264bc2833d204b25a805a3e00a3857d12b03fc552b32845","type":"zip-outer"},{"file":"dati.i8st","kdf":"scrypt","params":{"log2_n":10,"p":1,"r":8},"sha256":"e1a7de6fe8f9fe8cfaeca0d56eaddcaadbbfb999e0573a4323574238245fc47b","type":"envelope"},{"sha256":"f789847f91c9b564196c6cb76f1a8110f59e27d7395b6edb90cd50abbe46620f","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.6"},"recipe":1}
```
