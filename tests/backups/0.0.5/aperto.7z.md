# Ricetta del backup

Creata il 2026-12-26T15:41:11Z con ital8-seed-tools 0.0.5 (commit `unknown`).

Questa ricetta dice com'è fatto il backup. Non contiene password né indizi. **Va custodita separata dal backup:** trovata insieme, svela che l'immagine nasconde qualcosa.

Luogo del backup: `nel cassetto`

## Strati, dall'esterno verso l'interno

1. **Contenitore 7z** (la botola): si apre con `7zz` e la sua password.
   - File: `aperto.7z`
   - SHA-256: `b58daf2e4c35de7b3b80ad5063e408ead57284af20ea5f2598e53047933180e5`
2. **Zip senza password** (il forziere, senza cripta): si apre con qualunque programma.
   - File: `contenuto.zip`
   - SHA-256: `98f24b8349531155d00d7a7078f32571a3062b3962f20f26f27bb4f02d7c3471`
3. **`seed.json`**: il tesoro fatto di parole.

## Dati per il programma

```ital8-seed-tools-recipe
{"created":"2026-12-26T15:41:11Z","layers":[{"file":"aperto.7z","sha256":"b58daf2e4c35de7b3b80ad5063e408ead57284af20ea5f2598e53047933180e5","type":"7z-outer"},{"file":"contenuto.zip","sha256":"98f24b8349531155d00d7a7078f32571a3062b3962f20f26f27bb4f02d7c3471","type":"open-zip"},{"type":"seed-json"}],"location":"nel cassetto","program":{"commit":"unknown","flake_lock_sha256":"unknown","name":"ital8-seed-tools","version":"0.0.5"},"recipe":1}
```
