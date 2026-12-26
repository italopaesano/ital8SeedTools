# Ricetta del backup

Creata il 2026-12-26T15:41:09Z con ital8-seed-tools 0.0.5 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

**L'immagine va tenuta com'è:** convertita, rimpicciolita o mandata in una chat, perde i dati.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `immagine.png`
   - Password allungata con argon2id: lanes 4, memory_kib 65536, passes 3, version 19
   - SHA-256: `cf83addae0450826654d205d7839483f6fdd9472feb41ebd153406fad7e265ed`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `9aaa439c59156535e85b5079e1682dc54c535b851a72f161efd5c3e59f87d4f6`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `71248ac230587a6384339f193f125839447cfd7334f1943303e526383c23bc9b`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:09Z","layers":[{"file":"immagine.png","kdf":"argon2id","method":"lsb-perm","method_version":1,"params":{"lanes":4,"memory_kib":65536,"passes":3,"version":19},"sha256":"cf83addae0450826654d205d7839483f6fdd9472feb41ebd153406fad7e265ed","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"9aaa439c59156535e85b5079e1682dc54c535b851a72f161efd5c3e59f87d4f6","type":"envelope"},{"sha256":"71248ac230587a6384339f193f125839447cfd7334f1943303e526383c23bc9b","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.5"},"recipe":1}
```
