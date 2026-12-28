# Ricetta del backup

Creata il 2026-12-28T08:27:03Z con ital8-seed-tools 0.0.7 (commit `unknown`).

Librerie usate, se un giorno servisse ritrovarle: `argon2-cffi 25.1.0, cryptography 50.0.2, pillow 13.0.0, py7zr 1.1.3, python 3.14.10, pyzipper 0.4.0`.

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

**L'immagine va tenuta com'è:** convertita, rimpicciolita o mandata in una chat, perde i dati.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `immagine.png`
   - Password allungata con argon2id: lanes 4, memory_kib 1048576, passes 1, version 19
   - SHA-256: `a9140a3d30ddc8a8ccc9d97149be2533aeae6085f63ec1a140e55601847edf99`
2. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `1082c2cf0b4f416082b84ef9b91dd3b71d50230f49c419576aa7bf1fbbec6b5e`
3. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `9838fe162b967e6626c19e2151ef54801beaabbd61907c1d7526c6671ec5ebcb`
4. **File protetto**: il contenuto originale.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-28T08:27:03Z","layers":[{"file":"immagine.png","kdf":"argon2id","method":"lsb-perm","method_version":2,"params":{"lanes":4,"memory_kib":1048576,"passes":1,"version":19},"sha256":"a9140a3d30ddc8a8ccc9d97149be2533aeae6085f63ec1a140e55601847edf99","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"1082c2cf0b4f416082b84ef9b91dd3b71d50230f49c419576aa7bf1fbbec6b5e","type":"envelope"},{"sha256":"9838fe162b967e6626c19e2151ef54801beaabbd61907c1d7526c6671ec5ebcb","type":"7z-inner"},{"type":"file"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","libraries":{"argon2-cffi":"25.1.0","cryptography":"50.0.2","pillow":"13.0.0","py7zr":"1.1.3","python":"3.14.10","pyzipper":"0.4.0"},"name":"ital8-seed-tools","version":"0.0.7"},"recipe":1}
```
