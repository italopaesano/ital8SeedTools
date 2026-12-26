# Ricetta del backup

Creata il 2026-12-26T15:41:08Z con ital8-seed-tools 0.0.5 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `tutto.7z`
   - SHA-256: `4e35a27d86474eb58824bbddeff8366f76d4cb34e7db71eb8402844a460cf04a`
2. **Immagine PNG con dati nascosti** (la parete): si leggono con la password della steganografia, sezione 7 della specifica del formato.
   - File: `foto.png`
   - Password allungata con argon2id: lanes 4, memory_kib 65536, passes 3, version 19
   - SHA-256: `1a1628852a43bea36330cac434616c33031fe97fec623ccaa25a190b932dfbae`
3. **Busta** (la cripta): intestazione leggibile, seguita dall'archivio interno.
   - Password allungata con argon2id: lanes 1, memory_kib 8192, passes 1, version 19
   - SHA-256: `94cc0ffdd7d806b4e39d85ded19bbad78d3d39d6065000306854dac014fd67bd`
4. **Archivio interno 7z**: si apre con la chiave ricavata dalla password della busta.
   - SHA-256: `1f9df91b50c2f98a8276ab497a69a95c1d0884d212f5232b0be3087c1656f85e`
5. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:08Z","layers":[{"file":"tutto.7z","sha256":"4e35a27d86474eb58824bbddeff8366f76d4cb34e7db71eb8402844a460cf04a","type":"7z-outer"},{"file":"foto.png","kdf":"argon2id","method":"lsb-perm","method_version":1,"params":{"lanes":4,"memory_kib":65536,"passes":3,"version":19},"sha256":"1a1628852a43bea36330cac434616c33031fe97fec623ccaa25a190b932dfbae","type":"png-lsb-perm"},{"kdf":"argon2id","params":{"lanes":1,"memory_kib":8192,"passes":1,"version":19},"sha256":"94cc0ffdd7d806b4e39d85ded19bbad78d3d39d6065000306854dac014fd67bd","type":"envelope"},{"sha256":"1f9df91b50c2f98a8276ab497a69a95c1d0884d212f5232b0be3087c1656f85e","type":"7z-inner"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.5"},"recipe":1}
```
