# Ricetta del backup

Creata il 2026-12-26T15:40:58Z con ital8-seed-tools 0.0.3 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `immagine.png`
   - Password allungata con argon2id: lanes 4, memory_kib 65536, passes 3, version 19
   - SHA-256: `0840342903b8ccb542ee7812a3f3cf15502e1942910f9384c5eca323b7797386`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `c5c9f0e030d87b4866a894e7329814823da4d24acef414598681c5223ae73b9c`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `869ca5c8ca3634d9109c7fd7767715018abd89e16a4c532620154670c9e8942a`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:58Z","layers":[{"file":"immagine.png","kdf":"argon2id","method":"lsb-perm","method_version":1,"params":{"lanes":4,"memory_kib":65536,"passes":3,"version":19},"sha256":"0840342903b8ccb542ee7812a3f3cf15502e1942910f9384c5eca323b7797386","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"c5c9f0e030d87b4866a894e7329814823da4d24acef414598681c5223ae73b9c","type":"envelope"},{"sha256":"869ca5c8ca3634d9109c7fd7767715018abd89e16a4c532620154670c9e8942a","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.3"},"recipe":1}
```
