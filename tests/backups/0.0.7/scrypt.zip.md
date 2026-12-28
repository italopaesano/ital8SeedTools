# Ricetta del backup

Creata il 2026-12-28T08:26:57Z con ital8-seed-tools 0.0.7 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore zip** (la botola): si apre con `7zz` e la sua password.
   - File: `scrypt.zip`
   - SHA-256: `74c2b28c405fb0b4eeceb4002ab0cf96f785f2af8cdb594c6e6929b3f3051002`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `dati.i8st`
   - Password allungata con scrypt: log2_n 10, p 1, r 8
   - SHA-256: `06d5fc582fa8c137f0ff1f9b12e9fbda1d70b7b703c87a6d93d6329da691ef61`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `ac117d913a0a3ab76c965e1f46e59033d6c72e3c09c465997b69f285c814d9f1`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-28T08:26:57Z","layers":[{"file":"scrypt.zip","sha256":"74c2b28c405fb0b4eeceb4002ab0cf96f785f2af8cdb594c6e6929b3f3051002","type":"zip-outer"},{"file":"dati.i8st","kdf":"scrypt","params":{"log2_n":10,"p":1,"r":8},"sha256":"06d5fc582fa8c137f0ff1f9b12e9fbda1d70b7b703c87a6d93d6329da691ef61","type":"envelope"},{"sha256":"ac117d913a0a3ab76c965e1f46e59033d6c72e3c09c465997b69f285c814d9f1","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.7"},"recipe":1}
```
