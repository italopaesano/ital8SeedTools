# Ricetta del backup

Creata il 2026-12-26T15:40:38Z con ital8-seed-tools 0.0.1 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore zip**: si apre con `7zz` e la password del contenitore.
   - File: `scrypt.zip`
   - SHA-256: `34b4268a85ab2a6cc2fc6caadbc60f5430646ab9c4ee99b0074b3d098618c5bf`
2. **Busta**: intestazione leggibile, seguita dall'archivio interno.
   - File: `dati.i8st`
   - Password allungata con scrypt: log2_n 10, p 1, r 8
   - SHA-256: `8b857d592605ba4ef66b2ea57450908296072af5a6496b7a8a07b000bee2567b`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password di 8 parole.
   - SHA-256: `edd04f24a447793a85ae26cbac83742328bd6a99df47c6547275d931b3f1aa67`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:40:38Z","layers":[{"file":"scrypt.zip","sha256":"34b4268a85ab2a6cc2fc6caadbc60f5430646ab9c4ee99b0074b3d098618c5bf","type":"zip-outer"},{"file":"dati.i8st","kdf":"scrypt","params":{"log2_n":10,"p":1,"r":8},"sha256":"8b857d592605ba4ef66b2ea57450908296072af5a6496b7a8a07b000bee2567b","type":"envelope"},{"sha256":"edd04f24a447793a85ae26cbac83742328bd6a99df47c6547275d931b3f1aa67","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.1"},"recipe":1}
```
