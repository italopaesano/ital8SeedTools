# Le prove

Servono a due cose: accorgersi subito se una modifica rompe qualcosa che funzionava, e scovare difetti che nessuno ha ancora visto.

## Come si lanciano

Nel terminale, dalla cartella del progetto. Serve solo Nix: il resto arriva da solo.

```sh
nix develop                      # apre l'ambiente con tutti gli attrezzi; si esce con « exit »
pytest -n 12                     # le prove del programma: circa tre minuti
dev/interfaccia.sh               # le prove della finestra: meno di dieci minuti
dev/interfaccia.sh two_codes     # una sola prova della finestra, per nome
```

Alla fine `pytest` mostra una fila di puntini e `[100%]`; `dev/interfaccia.sh` scrive « passate 53 su 53 ». Se qualcosa non va compare `FAILED` con il nome della prova e il motivo.

| Quando | Comando, dentro `nix develop` | Quanto dura |
| --- | --- | --- |
| A ogni modifica | `pytest -n 12` | tre minuti |
| Una prova sola, o un gruppo | `pytest tests/test_stego.py`, oppure `pytest -k mixing` | secondi |
| Se tocca l'interfaccia | `dev/interfaccia.sh` | meno di dieci minuti |
| Prima di unire a `main` | `nix flake check` | mezz'ora, con le macchine virtuali |
| Se tocca il modulo, o le istruzioni per includerlo | `nix build -L .#checks.x86_64-linux.vm-inclusion` | due minuti, più il pacchetto |
| Se tocca l'immagine avviabile, che è ferma | `nix build -L .#live-test` | un quarto d'ora |
| A caccia di difetti | `dev/caccia.sh MINUTI` | quanto si vuole |
| Se cambia come si nasconde in un'immagine | `nix develop .#steganalysis --command python dev/steganalysis.py` | un quarto d'ora |

Il programma installato ha anche un controllo suo, che non chiede niente di tutto questo: `i8st-check --vettori` rifà i valori ufficiali e quelli del progetto.

**Le prove dell'interfaccia girano solo in un recinto** (`dev/recinto.sh`), dove il computer vero non esiste: niente casa, dischi, chiavette, servizi né rete. Una di loro apre ogni cartella, salva dove capita ed espelle dischi: fuori dal recinto si rifiuta di partire.

## Contro le regressioni

| File | Cosa protegge |
| --- | --- |
| `test_old_backups.py`, `backups/` | I backup fatti da ogni versione, con il programma di allora: devono aprirsi per sempre (tranne le immagini fino alla 0.0.5, tolte per scelta). A ogni versione nuova si aggiungono con `dev/old_backups.py` |
| `test_own_vectors.py`, `test_official_vectors.py` | I valori accettati da due implementazioni, e quelli pubblicati dagli standard |
| `test_pool.py`, `test_generators.py`, `test_generation.py`, `test_session.py` | Come nasce una seed: la fila può solo allungarsi, ogni byte conta, il caso non ha preferenze |
| `test_layers.py`, `test_chain.py`, `test_stego.py` | Come si nasconde e si riapre, e che l'immagine non tradisca il segreto |
| `test_mixing.py` | Che le fonti si mescolino davvero: un bit che cambia in entrata ne cambia metà in uscita |
| `test_cli.py`, `test_manual_procedure.py`, `test_checking_guide.py` | I comandi veri su un terminale, e i documenti eseguiti alla lettera |
| `test_architecture.py` | Le regole che si controllano leggendo il codice |
| `gui_scenarios.py`, `test_gui.py` | I percorsi dell'interfaccia, con tasti e clic veri |
| `nix/tests/` | In macchina virtuale: dentro il sistema live di un altro (`inclusion.nix`), con chip e chiavette (`hardware.nix`), con una stampante (`printing.nix`) |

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

## Qualcuno può accorgersi che l'immagine nasconde qualcosa?

`dev/steganalysis.py` fa la parte di chi cerca. Prende fotografie vere, ne fa copie con e senza un segreto, e le mostra a cinque « occhi » presi dalla letteratura: i punti che stonano in una zona uniforme, due statistiche sui bit, i valori che un JPEG non può dare, e un riconoscitore che prima studia altre fotografie. Li prova anche sul metodo dei manuali, usato fino alla 0.0.5: un occhio che non vede quello non dimostra niente quando non vede quello nuovo.

Un riconoscitore più bravo di questi può esistere. Per questo non basta provare: che un'immagine col segreto e una senza escano con la stessa probabilità è dimostrato nella [specifica del formato](../docs/03%20Format%20Specification%20v1.md), sezione 7.1.

## Le lingue

`python dev/lingue.py` controlla in un secondo che una traduzione abbia gli stessi testi e gli stessi valori da riempire dell'italiano, e in francese mette gli spazi che non vanno a capo. Le prove della finestra aprono poi ogni pagina e ogni foglio in ogni lingua (`every_page_in_every_language`, `sheets_in_every_language`), e dicono in una volta sola tutto quello che non ci sta. Che cosa dicono le frasi, e se suonano bene, lo può dire solo chi parla la lingua.

## Chi controlla le prove

`python dev/mutate_all.py seed` rompe il codice da solo, una cosa per volta, in ogni riga, e dice quali guasti nessuna prova vede. Ognuno è un buco nelle prove, oppure una modifica che non cambia niente: va guardato da una persona.

`python dev/mutate.py dev/seed_faults.py` mette invece 29 guasti scelti a mano in ciò che crea le seed: devono essere visti tutti.
