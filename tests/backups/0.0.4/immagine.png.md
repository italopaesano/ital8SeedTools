# Ricetta del backup

Creata il 2026-12-26T15:41:04Z con ital8-seed-tools 0.0.4 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `immagine.png`
   - Password allungata con argon2id: lanes 4, memory_kib 65536, passes 3, version 19
   - SHA-256: `3fe0ff958678c9ad5a957ffcd496b5839f33feabcb471dc188077d26b9568a3a`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `b3b3997c9bcec6353e284ecf5501e42921b8e2ea25308353d3acf634f5999e6f`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `1c0724447e76f29915547a5cdd6d094c1cd005e311f0dc0fc82d3d911fc1c89d`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:04Z","layers":[{"file":"immagine.png","kdf":"argon2id","method":"lsb-perm","method_version":1,"params":{"lanes":4,"memory_kib":65536,"passes":3,"version":19},"sha256":"3fe0ff958678c9ad5a957ffcd496b5839f33feabcb471dc188077d26b9568a3a","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"b3b3997c9bcec6353e284ecf5501e42921b8e2ea25308353d3acf634f5999e6f","type":"envelope"},{"sha256":"1c0724447e76f29915547a5cdd6d094c1cd005e311f0dc0fc82d3d911fc1c89d","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.4"},"recipe":1}
```
