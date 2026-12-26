# Ricetta del backup

Creata il 2026-12-26T15:40:57Z con ital8-seed-tools 0.0.3 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore zip** (la botola): si apre con `7zz` e la sua password.
   - File: `scrypt.zip`
   - SHA-256: `d77902342234a3016e2ebd0fea7f024616b9b7c91ae2a586ef265464a8e57343`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `dati.i8st`
   - Password allungata con scrypt: log2_n 10, p 1, r 8
   - SHA-256: `b5e549bc1bf135ef4257f5e9cbf326ced26627eef6b10fea9d80c3fc83da35ad`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `98a4dddb9ba8b99acdbf9d7cf4286594384bb646909de20efe7be0df82e0bab4`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:57Z","layers":[{"file":"scrypt.zip","sha256":"d77902342234a3016e2ebd0fea7f024616b9b7c91ae2a586ef265464a8e57343","type":"zip-outer"},{"file":"dati.i8st","kdf":"scrypt","params":{"log2_n":10,"p":1,"r":8},"sha256":"b5e549bc1bf135ef4257f5e9cbf326ced26627eef6b10fea9d80c3fc83da35ad","type":"envelope"},{"sha256":"98a4dddb9ba8b99acdbf9d7cf4286594384bb646909de20efe7be0df82e0bab4","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.3"},"recipe":1}
```
