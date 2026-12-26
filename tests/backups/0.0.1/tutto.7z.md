# Ricetta del backup

Creata il 2026-12-26T15:40:37Z con ital8-seed-tools 0.0.1 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z**: si apre con `7zz` e la password del contenitore.
   - File: `tutto.7z`
   - SHA-256: `5254e4fa25b8075cf451857e19555fb87e6a99e2eadd0c692fccd14c813fcddc`
2. **Immagine PNG con dati nascosti**: si leggono con la password della steganografia (sezione 7 della specifica del formato).
   - File: `foto.png`
   - Password allungata con argon2id: lanes 4, memory_kib 65536, passes 3, version 19
   - SHA-256: `e056961e2576f71ff009ba71ee6cc4d15939a87e7b8a7649272ce3cefda95fed`
3. **Busta**: intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `472ade829f14ccf5af93bdca9292e4be799db05649937ebfae79568b6e15bf03`
4. **Archivio interno 7z**: si apre con la chiave ricavata dalla password di 8 parole.
   - SHA-256: `8a837f40160ad090107b388a8ea9dda076f53a07c9e24ea9733d3a14893dbde3`
5. **`seed.json`**: le parole della seed.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:37Z","layers":[{"file":"tutto.7z","sha256":"5254e4fa25b8075cf451857e19555fb87e6a99e2eadd0c692fccd14c813fcddc","type":"7z-outer"},{"file":"foto.png","kdf":"argon2id","method":"lsb-perm","method_version":1,"params":{"lanes":4,"memory_kib":65536,"passes":3,"version":19},"sha256":"e056961e2576f71ff009ba71ee6cc4d15939a87e7b8a7649272ce3cefda95fed","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"472ade829f14ccf5af93bdca9292e4be799db05649937ebfae79568b6e15bf03","type":"envelope"},{"sha256":"8a837f40160ad090107b388a8ea9dda076f53a07c9e24ea9733d3a14893dbde3","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.1"},"recipe":1}
```
