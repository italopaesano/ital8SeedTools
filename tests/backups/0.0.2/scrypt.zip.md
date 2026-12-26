# Ricetta del backup

Creata il 2026-12-26T15:40:49Z con ital8-seed-tools 0.0.2 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore zip**: si apre con `7zz` e la password del contenitore.
   - File: `scrypt.zip`
   - SHA-256: `ef1f520e7a3d61c262981fa1c0a85198d0e738549e1b30f049559ed016c7ff92`
2. **Busta**: intestazione leggibile, seguita dall'archivio interno.
   - File: `dati.i8st`
   - Password allungata con scrypt: log2_n 10, p 1, r 8
   - SHA-256: `f0dafbf543160395b33f65cc851d658c06b63c06ab20be697f0dc30f804211a1`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password di 8 parole.
   - SHA-256: `8949f48d1e4c7ba09ccd7d05a2083d4a9198f07770a8b1509f27d0a4016483bb`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:49Z","layers":[{"file":"scrypt.zip","sha256":"ef1f520e7a3d61c262981fa1c0a85198d0e738549e1b30f049559ed016c7ff92","type":"zip-outer"},{"file":"dati.i8st","kdf":"scrypt","params":{"log2_n":10,"p":1,"r":8},"sha256":"f0dafbf543160395b33f65cc851d658c06b63c06ab20be697f0dc30f804211a1","type":"envelope"},{"sha256":"8949f48d1e4c7ba09ccd7d05a2083d4a9198f07770a8b1509f27d0a4016483bb","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.2"},"recipe":1}
```
