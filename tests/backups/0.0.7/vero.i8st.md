# Ricetta del backup

Creata il 2026-12-28T08:27:05Z con ital8-seed-tools 0.0.7 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `vero.i8st`
   - Password allungata con argon2id: lanes 4, memory_kib 2097152, passes 1, version 19
   - SHA-256: `70bb7109b9d8730bbb8830d50628d6369f55df41db60cb968758d0eb92667c01`
2. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `a12b9ab9d2f52cfa26e69f7f4d5bc532fa08abe188817e40ee8c1c37dbc62ebf`
3. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-28T08:27:05Z","layers":[{"file":"vero.i8st","kdf":"argon2id","params":{"lanes":4,"memory_kib":2097152,"passes":1,"version":19},"sha256":"70bb7109b9d8730bbb8830d50628d6369f55df41db60cb968758d0eb92667c01","type":"envelope"},{"sha256":"a12b9ab9d2f52cfa26e69f7f4d5bc532fa08abe188817e40ee8c1c37dbc62ebf","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.7"},"recipe":1}
```
