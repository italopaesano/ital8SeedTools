# Ricetta del backup

Creata il 2026-12-26T15:40:51Z con ital8-seed-tools 0.0.2 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Immagine PNG con dati nascosti**: si leggono con la password della steganografia (sezione 7 della specifica del formato).
   - File: `immagine.png`
   - Password allungata con argon2id: lanes 4, memory_kib 65536, passes 3, version 19
   - SHA-256: `5998a38bc1565bdf920329996af39724a5fe323bd9bc2f41861f19736c5156b2`
2. **Busta**: intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `ea0b59b831a91183547f9768e794fc99824743b4d6c54f90a39777c872d8106b`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password di 8 parole.
   - SHA-256: `cb76d0a987a5ce3f45415e85097fd933695d6533f87cd713cbc9680a69654cb9`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:51Z","layers":[{"file":"immagine.png","kdf":"argon2id","method":"lsb-perm","method_version":1,"params":{"lanes":4,"memory_kib":65536,"passes":3,"version":19},"sha256":"5998a38bc1565bdf920329996af39724a5fe323bd9bc2f41861f19736c5156b2","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"ea0b59b831a91183547f9768e794fc99824743b4d6c54f90a39777c872d8106b","type":"envelope"},{"sha256":"cb76d0a987a5ce3f45415e85097fd933695d6533f87cd713cbc9680a69654cb9","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.2"},"recipe":1}
```
