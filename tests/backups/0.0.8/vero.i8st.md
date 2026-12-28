# Ricetta del backup

Creata il 2026-12-28T13:12:39Z con ital8-seed-tools 0.0.8 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `vero.i8st`
   - Password allungata con argon2id: lanes 4, memory_kib 2097152, passes 1, version 19
   - SHA-256: `e9df151dc765e4ab1f9295ab904a125eeb92cba9587753967bdd8c81c47ad651`
2. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `0ebab0c15e90b9a13df899fea844e8bcb615a73c2d7ec5dedbcf40bc514942fc`
3. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-28T13:12:39Z","layers":[{"file":"vero.i8st","kdf":"argon2id","params":{"lanes":4,"memory_kib":2097152,"passes":1,"version":19},"sha256":"e9df151dc765e4ab1f9295ab904a125eeb92cba9587753967bdd8c81c47ad651","type":"envelope"},{"sha256":"0ebab0c15e90b9a13df899fea844e8bcb615a73c2d7ec5dedbcf40bc514942fc","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.8"},"recipe":1}
```
