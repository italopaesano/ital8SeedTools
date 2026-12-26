# Ricetta del backup

Creata il 2026-12-26T15:40:40Z con ital8-seed-tools 0.0.1 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Immagine PNG con dati nascosti**: si leggono con la password della steganografia (sezione 7 della specifica del formato).
   - File: `immagine.png`
   - Password allungata con argon2id: lanes 4, memory_kib 65536, passes 3, version 19
   - SHA-256: `34a8a85fd6e792ee2af90e0a482a57d2e6d970674b09dc8cd8e5b91b26187270`
2. **Busta**: intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `b893946001d17dd05e477d2c816df1463178375c7f04655085bbbd1ebb5eabc0`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password di 8 parole.
   - SHA-256: `99cb801fe1816fe7843bf9668e5532137463810895079f8f07587451512ff24c`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:40Z","layers":[{"file":"immagine.png","kdf":"argon2id","method":"lsb-perm","method_version":1,"params":{"lanes":4,"memory_kib":65536,"passes":3,"version":19},"sha256":"34a8a85fd6e792ee2af90e0a482a57d2e6d970674b09dc8cd8e5b91b26187270","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"b893946001d17dd05e477d2c816df1463178375c7f04655085bbbd1ebb5eabc0","type":"envelope"},{"sha256":"99cb801fe1816fe7843bf9668e5532137463810895079f8f07587451512ff24c","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.1"},"recipe":1}
```
