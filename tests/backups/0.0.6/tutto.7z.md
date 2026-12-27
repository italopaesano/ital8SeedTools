# Ricetta del backup

Creata il 2026-12-27T20:18:20Z con ital8-seed-tools 0.0.6 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `tutto.7z`
   - SHA-256: `55259ef6c619aa1cb74b05a59292f7de9db030402178d7c4ccc7bcbf684f2764`
2. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `foto.png`
   - Password allungata con argon2id: lanes 4, memory_kib 1048576, passes 1, version 19
   - SHA-256: `1165d52cf4cc7d3dbfae3ad69f6e07118b1b06d569b1f57849064caa1c1c25de`
3. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `1ca717f3e3c30143c843ff124131e14d5b84730ea441a28513e1c4315ab91ba1`
4. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `1edc64809da3564b71e700dc843ac974672fbe3146c218e7e9718afdebc6ae42`
5. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-27T20:18:20Z","layers":[{"file":"tutto.7z","sha256":"55259ef6c619aa1cb74b05a59292f7de9db030402178d7c4ccc7bcbf684f2764","type":"7z-outer"},{"file":"foto.png","kdf":"argon2id","method":"lsb-perm","method_version":2,"params":{"lanes":4,"memory_kib":1048576,"passes":1,"version":19},"sha256":"1165d52cf4cc7d3dbfae3ad69f6e07118b1b06d569b1f57849064caa1c1c25de","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"1ca717f3e3c30143c843ff124131e14d5b84730ea441a28513e1c4315ab91ba1","type":"envelope"},{"sha256":"1edc64809da3564b71e700dc843ac974672fbe3146c218e7e9718afdebc6ae42","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.6"},"recipe":1}
```
