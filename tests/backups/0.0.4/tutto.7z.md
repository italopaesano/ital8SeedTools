# Ricetta del backup

Creata il 2026-12-26T15:41:03Z con ital8-seed-tools 0.0.4 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `tutto.7z`
   - SHA-256: `12e2d751f7762afda5be5075d90cee01772672c5927f4425c195db19d5155414`
2. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `foto.png`
   - Password allungata con argon2id: lanes 4, memory_kib 65536, passes 3, version 19
   - SHA-256: `ea356020b60ee0d453e85813328fa5dc36e0224de11b3c94295060ad0c4349c6`
3. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `7096d91f19226934b430ca34a1d7b8553b15ef71da61b4d4845fa290e30fab7d`
4. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `d536ead5ab5e86be70713fd0ceb1fee2616d4647bd2207dce6506236b737db65`
5. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:03Z","layers":[{"file":"tutto.7z","sha256":"12e2d751f7762afda5be5075d90cee01772672c5927f4425c195db19d5155414","type":"7z-outer"},{"file":"foto.png","kdf":"argon2id","method":"lsb-perm","method_version":1,"params":{"lanes":4,"memory_kib":65536,"passes":3,"version":19},"sha256":"ea356020b60ee0d453e85813328fa5dc36e0224de11b3c94295060ad0c4349c6","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"7096d91f19226934b430ca34a1d7b8553b15ef71da61b4d4845fa290e30fab7d","type":"envelope"},{"sha256":"d536ead5ab5e86be70713fd0ceb1fee2616d4647bd2207dce6506236b737db65","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.4"},"recipe":1}
```
