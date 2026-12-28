# Ricetta del backup

Creata il 2026-12-28T13:12:23Z con ital8-seed-tools 0.0.8 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore zip** (la botola): si apre con `7zz` e la sua password.
   - File: `scrypt.zip`
   - SHA-256: `4ba991defff00e40a4126d0c8970bcb919a8fc8ba10e42158e973d6c83d58fb1`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `dati.i8st`
   - Password allungata con scrypt: log2_n 10, p 1, r 8
   - SHA-256: `55f7e043a5ea4458f426838462a58d50a3b12a28ccddacd848115d3f5d48948f`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `b447c2ec82845b96edac626802dd66d19feb350de05715a36b81f4b2a9d10e22`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-28T13:12:23Z","layers":[{"file":"scrypt.zip","sha256":"4ba991defff00e40a4126d0c8970bcb919a8fc8ba10e42158e973d6c83d58fb1","type":"zip-outer"},{"file":"dati.i8st","kdf":"scrypt","params":{"log2_n":10,"p":1,"r":8},"sha256":"55f7e043a5ea4458f426838462a58d50a3b12a28ccddacd848115d3f5d48948f","type":"envelope"},{"sha256":"b447c2ec82845b96edac626802dd66d19feb350de05715a36b81f4b2a9d10e22","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.8"},"recipe":1}
```
