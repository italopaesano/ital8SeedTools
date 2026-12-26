# Ricetta del backup

Creata il 2026-12-26T15:40:48Z con ital8-seed-tools 0.0.2 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z**: si apre con `7zz` e la password del contenitore.
   - File: `tutto.7z`
   - SHA-256: `29f387e41a96fdd526886dd222001613327aef3bd0ed382b9ad9604444fe7107`
2. **Immagine PNG con dati nascosti**: si leggono con la password della steganografia (sezione 7 della specifica del formato).
   - File: `foto.png`
   - Password allungata con argon2id: lanes 4, memory_kib 65536, passes 3, version 19
   - SHA-256: `cac18289e80e146531eeae67250b4827e31ad2ed0f9d9056edd1d554e4ff6f52`
3. **Busta**: intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `04da1845c4a7a651194cfe05fe0b715fdda16d97e7ff6f6c190321f9a225d251`
4. **Archivio interno 7z**: si apre con la chiave ricavata dalla password di 8 parole.
   - SHA-256: `3d10ce82ae0837fb4a1fb93f32492d62f974f36cffd24463b491654a01361f39`
5. **`seed.json`**: le parole della seed.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:48Z","layers":[{"file":"tutto.7z","sha256":"29f387e41a96fdd526886dd222001613327aef3bd0ed382b9ad9604444fe7107","type":"7z-outer"},{"file":"foto.png","kdf":"argon2id","method":"lsb-perm","method_version":1,"params":{"lanes":4,"memory_kib":65536,"passes":3,"version":19},"sha256":"cac18289e80e146531eeae67250b4827e31ad2ed0f9d9056edd1d554e4ff6f52","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"04da1845c4a7a651194cfe05fe0b715fdda16d97e7ff6f6c190321f9a225d251","type":"envelope"},{"sha256":"3d10ce82ae0837fb4a1fb93f32492d62f974f36cffd24463b491654a01361f39","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.2"},"recipe":1}
```
