# Come controllare questo programma

Un programma che crea chiavi segrete non va creduto sulla parola. Questa guida dice cosa leggere, in che ordine e cosa cercare. Serve saper leggere un po' di Python. Per rifare il conto, invece, basta copiare quattro comandi.

## Cosa promette

**Ogni fonte di casualità può rafforzare la chiave o lasciarla com'era, mai indebolirla.** Vale anche per una fonte rotta, ripetuta o costruita da un malintenzionato.

## Perché è vero

Le fonti si mettono in fila, intere, una dopo l'altra. La fila può solo allungarsi.

```text
kernel ‖ chip ‖ tasti ‖ dadi ‖ chip   →   una funzione standard (HKDF)   →   parole
```

Chi non conosce i tuoi dadi non conosce la fila. Indovinare la fila è quindi difficile almeno quanto indovinare i dadi, qualunque cosa siano le altre fonti. Non serve essere crittografi, e non serve fidarsi di una formula.

La fila si riduce una volta sola, alla fine, con HKDF (RFC 5869): uno standard pubblico, che si trova in quasi ogni libreria crittografica. Lì c'è l'unica ipotesi, comune a tutta la crittografia di oggi: che SHA-256 sia solido. E lì c'è il tetto: la chiave contiene al massimo 256 bit, quindi oltre quel punto le fonti nuove non aggiungono, ma coprono i difetti delle altre.

## Cosa leggere

Tutto ciò che decide la seed sta in [`src/ital8_seed_tools/seed/`](src/ital8_seed_tools/seed/): meno di 600 righe. In quest'ordine:

| | File | Cosa fa | Cosa cercare |
| --- | --- | --- | --- |
| 1 | `pool.py` | La fila, e la sua riduzione finale | `add` mette in fondo e basta. Nessuna riga toglie, accorcia o sostituisce. La fila si svuota solo dopo aver calcolato la chiave |
| 2 | `records.py` | Cosa contiene ogni pezzo della fila | Ogni valore entra intero, con il suo momento |
| 3 | `sources.py` | Da dove vengono i numeri | `os.getrandom` e il chip, senza modifiche. Nessun altro generatore |
| 4 | `tpm.py` | La domanda fatta al chip TPM | 12 byte di domanda, e la risposta controllata |
| 5 | `generation.py` | L'ordine dei passi | Ogni passo chiama `add`. Un passo fallito a metà blocca tutto |
| 6 | `extract.py` | Dalla chiave alle parole | Una sola chiamata a `draw`, poi la libreria BIP39 |
| 7 | `password.py` | La password della cripta | Nasce dalla stessa fila, per uno scopo diverso: non dice nulla delle parole |
| 8 | `assurance.py` | La frase « di chi ti stai fidando » | È solo un conteggio: non entra nella chiave |

Quei file usano solo la cartella `base/`: errori, testi, cancellazione dei segreti. Le finestre stanno in `gui/` e non contengono crittografia: raccolgono tasti e lanci, e li consegnano a `generation.py`.

Perché niente esca di nascosto, nel codice non c'è alcuna funzione di rete, nessun altro programma viene avviato, e un solo file scrive su disco: `system/outfile.py`. Una prova lo controlla. Solo la mappa, se la stampi, passa al sistema di stampa: non contiene segreti.

## Rifare il conto senza il programma

Bastano una shell e `openssl`, versione 3. L'esempio usa fonti finte e pubbliche, tutte uguali: è il vettore GEN-ACC-1 dei [vettori di prova](docs/05%20Test%20Vectors%20v1.md).

```sh
numeri=$(seq 0 31 | xargs printf '%02x')
record() { printf '%02x%s%016x%s' "${#1}" "$(printf %s "$1" | od -An -tx1 | tr -d ' \n')" "$((${#2} / 2))" "$2"; }
fila=$(for nome in G1-kernel G2-hwrng F1-testo F1-tasti F3-dadi F3-dadi-virtuali G3-hwrng; do record "$nome" "$numeri"; done)
openssl kdf -keylen 32 -kdfopt digest:SHA256 -kdfopt "hexkey:$fila" -kdfopt salt:ital8-seed-tools/v4/seed -kdfopt info:ital8-seed-tools/v4/bip39/24 HKDF
```

Deve uscire:

```text
F2:66:E6:B8:84:19:F8:6A:96:BD:1E:56:15:F9:13:65:73:4C:21:7C:56:F0:35:AC:3A:31:16:18:2C:F8:E5:45
```

Sono i 32 byte da cui nascono le 24 parole `venue damp purchase …`, che qualunque programma BIP39 ricava da lì. Cambiando una sola cifra di un solo pezzo il risultato cambia tutto.

## Le prove automatiche

```sh
nix develop
pytest tests/test_pool.py tests/test_architecture.py tests/test_checking_guide.py
```

| Cosa controllano | Come |
| --- | --- |
| Ogni byte di ogni fonte conta | Se ne cambia uno alla volta, tutti, e il risultato è sempre diverso |
| Basta una fonte buona | Tutte le altre vuote: il risultato cambia comunque con lei sola |
| La fila cresce soltanto | A ogni passo di una sessione, ciò che c'era prima è ancora lì, uguale |
| È davvero HKDF | Coincide con i valori della RFC, con la libreria `cryptography` e con `openssl` |
| Niente esce di nascosto | Si legge il codice: nessuna rete, nessun altro programma, un solo file che scrive |
| Nessuno tocca la fila di nascosto | Si legge il codice: solo `pool.py` la usa, e solo per aggiungere, leggere e cancellare alla fine |
| `seed/` non dipende da altro | Si leggono gli import di ogni file |

E chi controlla le prove? `python dev/mutate.py dev/seed_faults.py` mette nel codice 29 guasti, uno alla volta, per esempio una fonte dimenticata o tagliata: le prove devono accorgersi di tutti.

`nix flake check` esegue tutto il resto. Tra le altre cose confronta il programma con una [seconda implementazione](crosscheck/), scritta in un altro linguaggio.

## Il programma che usi è questo?

`ital8-seed-tools --version` dice da quale commit è stato costruito. Chi non si fida di un file già pronto se lo costruisce da sé, da quello stesso commit, con `nix build`. Il risultato è sempre lo stesso, byte per byte: `nix build --rebuild` lo costruisce un'altra volta e confronta.

## Cosa questa guida non dimostra

- **Il computer.** Se è compromesso vede tutto, anche il programma migliore. Per questo c'è l'immagine live, senza rete.
- **Il chip e il kernel.** Il firmware del chip è chiuso. Il programma non può dire se i suoi numeri sono buoni: può solo fare in modo che non bastino a rovinare gli altri. Una fonte che conoscesse già tutte le altre potrebbe provare a pilotare il risultato: per questo conviene aggiungere dadi veri, che nessun generatore conosce.
- **Le librerie.** `mnemonic`, `cryptography`, `argon2-cffi`, `py7zr`, `Pillow` e GTK sono scritte da altri, e fissate a una versione precisa da `flake.lock`.
- **Una revisione indipendente.** Finora nessun altro ha controllato questo codice.
