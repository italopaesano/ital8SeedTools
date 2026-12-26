# Ricetta del backup

Creata il 2026-12-26T15:41:08Z con ital8-seed-tools 0.0.5 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore zip** (la botola): si apre con `7zz` e la sua password.
   - File: `scrypt.zip`
   - SHA-256: `79de14a35a7c0018fa7aa48918d9490d9d2f56968cabae4e11a039c789c8071e`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `dati.i8st`
   - Password allungata con scrypt: log2_n 10, p 1, r 8
   - SHA-256: `0442eff853e1be2f61c5ea690011b76ad2c714f301abdd2e027cbc84ce5f3f64`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `9a055e7669e6575eccddca736e5ae4d8463aff3408fbf7a33432e5b00abad005`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:08Z","layers":[{"file":"scrypt.zip","sha256":"79de14a35a7c0018fa7aa48918d9490d9d2f56968cabae4e11a039c789c8071e","type":"zip-outer"},{"file":"dati.i8st","kdf":"scrypt","params":{"log2_n":10,"p":1,"r":8},"sha256":"0442eff853e1be2f61c5ea690011b76ad2c714f301abdd2e027cbc84ce5f3f64","type":"envelope"},{"sha256":"9a055e7669e6575eccddca736e5ae4d8463aff3408fbf7a33432e5b00abad005","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.5"},"recipe":1}
```
