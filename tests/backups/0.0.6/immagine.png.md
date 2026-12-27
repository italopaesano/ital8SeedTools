# Ricetta del backup

Creata il 2026-12-27T20:18:26Z con ital8-seed-tools 0.0.6 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

**L'immagine va tenuta com'è:** convertita, rimpicciolita o mandata in una chat, perde i dati.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `immagine.png`
   - Password allungata con argon2id: lanes 4, memory_kib 1048576, passes 1, version 19
   - SHA-256: `0d9999a2a17221dab186c2bc915c481bf66bfacbb7127b2e184dcbfad364fd0c`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `bea2e19a1d6b6ad9803c78f115e8371e1f2d963c3c25d86f6c521a0888408277`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `2bf292f409ec4b631074be619f7b0f709a40c9facc34eb14ba05373150108bd7`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-27T20:18:26Z","layers":[{"file":"immagine.png","kdf":"argon2id","method":"lsb-perm","method_version":2,"params":{"lanes":4,"memory_kib":1048576,"passes":1,"version":19},"sha256":"0d9999a2a17221dab186c2bc915c481bf66bfacbb7127b2e184dcbfad364fd0c","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"bea2e19a1d6b6ad9803c78f115e8371e1f2d963c3c25d86f6c521a0888408277","type":"envelope"},{"sha256":"2bf292f409ec4b631074be619f7b0f709a40c9facc34eb14ba05373150108bd7","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.6"},"recipe":1}
```
