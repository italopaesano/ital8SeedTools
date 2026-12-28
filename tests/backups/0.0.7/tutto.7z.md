# Ricetta del backup

Creata il 2026-12-28T08:26:56Z con ital8-seed-tools 0.0.7 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `tutto.7z`
   - SHA-256: `7475112b4a767d223aa4d4dda56dbf1734e9f3863fb6013fa9b2f3330ff77898`
2. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `foto.png`
   - Password allungata con argon2id: lanes 4, memory_kib 1048576, passes 1, version 19
   - SHA-256: `9aae7a89202a49bdbe29d088cac94791af1a216ff4b00e4701d176a6a3552335`
3. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `7074f1a43f1d233e2c27ae23c65039a989d35c49535f0b8f47706b8bf9265f83`
4. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `d21bbf05338ef08ab112250ada964b3ab2d9dbbc9a4241aa028743b0ea01ac10`
5. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-28T08:26:56Z","layers":[{"file":"tutto.7z","sha256":"7475112b4a767d223aa4d4dda56dbf1734e9f3863fb6013fa9b2f3330ff77898","type":"7z-outer"},{"file":"foto.png","kdf":"argon2id","method":"lsb-perm","method_version":2,"params":{"lanes":4,"memory_kib":1048576,"passes":1,"version":19},"sha256":"9aae7a89202a49bdbe29d088cac94791af1a216ff4b00e4701d176a6a3552335","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"7074f1a43f1d233e2c27ae23c65039a989d35c49535f0b8f47706b8bf9265f83","type":"envelope"},{"sha256":"d21bbf05338ef08ab112250ada964b3ab2d9dbbc9a4241aa028743b0ea01ac10","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.7"},"recipe":1}
```
