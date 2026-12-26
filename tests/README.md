# Le prove

Servono a due cose: accorgersi subito se una modifica rompe qualcosa che funzionava, e scovare difetti che nessuno ha ancora visto.

## Come si lanciano

| Quando | Comando, dentro `nix develop` | Quanto dura |
| --- | --- | --- |
| A ogni modifica | `pytest -n 12` | un minuto |
| Se tocca l'interfaccia | `dev/interfaccia.sh`, oppure `dev/interfaccia.sh NOME` per una sola | quattro minuti |
| Prima di unire a `main` | `nix flake check` | venti minuti, con le macchine virtuali |
| A caccia di difetti | `dev/caccia.sh MINUTI` | quanto si vuole |

**Le prove dell'interfaccia girano solo in un recinto** (`dev/recinto.sh`), dove il computer vero non esiste: niente casa, dischi, chiavette, servizi né rete. Una di loro apre ogni cartella, salva dove capita ed espelle dischi: fuori dal recinto si rifiuta di partire.

## Contro le regressioni

| File | Cosa protegge |
| --- | --- |
| `test_old_backups.py`, `backups/` | I backup fatti da ogni versione, con il programma di allora: devono aprirsi per sempre. A ogni versione nuova si aggiungono con `dev/old_backups.py` |
| `test_own_vectors.py`, `test_official_vectors.py` | I valori accettati da due implementazioni, e quelli pubblicati dagli standard |
| `test_pool.py`, `test_generators.py`, `test_generation.py`, `test_session.py` | Come nasce una seed: la fila può solo allungarsi, ogni byte conta, il caso non ha preferenze |
| `test_layers.py`, `test_chain.py`, `test_stego.py` | Come si nasconde e si riapre |
| `test_cli.py`, `test_manual_procedure.py`, `test_checking_guide.py` | I comandi veri su un terminale, e i documenti eseguiti alla lettera |
| `test_architecture.py` | Le regole che si controllano leggendo il codice |
| `gui_scenarios.py`, `test_gui.py` | I percorsi dell'interfaccia, con tasti e clic veri |

## Contro i difetti che nessuno ha ancora visto

| File | Come cerca |
| --- | --- |
| `test_properties.py` | Ciò che deve valere sempre: Hypothesis inventa contenuti, nomi e password, e riduce al minimo il caso che fallisce |
| `test_hostile_data.py`, `test_damaged.py` | File rovinati o costruiti ad arte: sempre un errore del programma, in poco tempo, e niente che comandi il terminale |
| `test_failures.py` | Disco pieno, chiavetta tolta, chip che smette: a ogni singola chiamata del sistema |
| `test_surroundings.py`, `test_limits.py` | Altre lingue, orologi e variabili; troppo grande, troppo piccolo, senza memoria |
| `test_commands.py` | I comandi con qualunque opzione, file e risposta |
| `gui_monkey.py` | Qualcuno che preme tutto a caso, mentre chiavette e dischi spariscono |

In una costruzione i casi inventati sono sempre gli stessi, perché non fallisca per sfortuna. `dev/caccia.sh` ne inventa ogni volta di nuovi, e molti di più.

## Chi controlla le prove

`python dev/mutate_all.py seed` rompe il codice da solo, una cosa per volta, in ogni riga, e dice quali guasti nessuna prova vede. Ognuno è un buco nelle prove, oppure una modifica che non cambia niente: va guardato da una persona.

`python dev/mutate.py dev/seed_faults.py` mette invece 29 guasti scelti a mano in ciò che crea le seed: devono essere visti tutti.
