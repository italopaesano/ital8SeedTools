# Ricetta del backup

Creata il 2026-12-26T15:40:57Z con ital8-seed-tools 0.0.3 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `tutto.7z`
   - SHA-256: `45a9cec43cdc0df9ab861b872c5c8b1d129fd5450a1d5c0041d27580b723e745`
2. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `foto.png`
   - Password allungata con argon2id: lanes 4, memory_kib 65536, passes 3, version 19
   - SHA-256: `439bcf76fb345e77553750368df875c6955e6c298ffa7a19078f4b5160413876`
3. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `57d8ff44c959edde20e5048a91a66990053f5d7647e1bb5528b04e860357f38c`
4. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `0e47a0c4238b170748c16b5c27319f50113da4654dab82429bf3378c63083ba0`
5. **`seed.json`**: le parole della seed.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:57Z","layers":[{"file":"tutto.7z","sha256":"45a9cec43cdc0df9ab861b872c5c8b1d129fd5450a1d5c0041d27580b723e745","type":"7z-outer"},{"file":"foto.png","kdf":"argon2id","method":"lsb-perm","method_version":1,"params":{"lanes":4,"memory_kib":65536,"passes":3,"version":19},"sha256":"439bcf76fb345e77553750368df875c6955e6c298ffa7a19078f4b5160413876","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"57d8ff44c959edde20e5048a91a66990053f5d7647e1bb5528b04e860357f38c","type":"envelope"},{"sha256":"0e47a0c4238b170748c16b5c27319f50113da4654dab82429bf3378c63083ba0","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.3"},"recipe":1}
```
