# Ricetta del backup

Creata il 2026-12-26T15:41:03Z con ital8-seed-tools 0.0.4 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore zip** (la botola): si apre con `7zz` e la sua password.
   - File: `scrypt.zip`
   - SHA-256: `e3070a0da1949a858b956b843033b8e173a8bdea6b1ddfdc7bdd677f209c073c`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - File: `dati.i8st`
   - Password allungata con scrypt: log2_n 10, p 1, r 8
   - SHA-256: `622a9c9933c9bfb4b10cf509f025edd61006bb80240e4c6f1b68a47de1419e61`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `338080e9a3dd4a61139731e921b5481ed7c286d0d259e020c502ffb8472fe3be`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:03Z","layers":[{"file":"scrypt.zip","sha256":"e3070a0da1949a858b956b843033b8e173a8bdea6b1ddfdc7bdd677f209c073c","type":"zip-outer"},{"file":"dati.i8st","kdf":"scrypt","params":{"log2_n":10,"p":1,"r":8},"sha256":"622a9c9933c9bfb4b10cf509f025edd61006bb80240e4c6f1b68a47de1419e61","type":"envelope"},{"sha256":"338080e9a3dd4a61139731e921b5481ed7c286d0d259e020c502ffb8472fe3be","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.4"},"recipe":1}
```
