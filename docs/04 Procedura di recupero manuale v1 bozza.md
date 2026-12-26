# Procedura di recupero manuale v1 (bozza)

Dec 19, 2026 · @Italo

Come arrivare dalla copia del backup alle parole della seed senza il programma, con strumenti standard. Si stampa e si custodisce nel kit di recupero, insieme alla copia digitale.

## Prima di iniziare

Servono quattro cose e un ambiente sicuro; senza una di esse la procedura non arriva in fondo.

- **Il backup**, cioè il file da aprire.
- **La ricetta** del backup: dice quali strati ci sono e in che ordine. Se manca, si prova la catena completa descritta qui sotto.
- **Le password**: quella debole del contenitore, quella della steganografia e quella forte dello strato interno. Sulla mappa e sul foglio si chiamano password della botola, della parete e della cripta. La ricetta dice di che tipo è quest’ultima: 8 parole, un codice di 18 caratteri, oppure una password scelta da chi ha fatto il backup.
- **Il kit di recupero**: chiavetta con il sistema live (7zz, OpenSSL 3.2 o successivo con Argon2, Python 3) e la [specifica del formato](03%20Format%20Specification%20v1.md) stampata.

* **I vettori di prova della steganografia**, stampati: sezione 7 dei [Test Vectors v1](05%20Test%20Vectors%20v1.md). Servono al passo 2 e si ricostruiscono dalla sola carta.

Ambiente: sistema live avviato dalla chiavetta, rete scollegata, dischi interni non montati. Nel sistema live di Ital8SeedTools, Ctrl+Alt+F2 apre un terminale con tutti gli strumenti; `lsblk` elenca le chiavette e `udisksctl mount -b /dev/sdX1` ne monta una, dicendo in quale cartella. Si lavora in una cartella in memoria e si evita che la shell salvi i comandi, perché il passo 4 passa la password sulla riga di comando:

```sh
unset HISTFILE
mkdir /tmp/recupero && cd /tmp/recupero
cp <percorso>/backup.7z .   # <percorso>: la cartella della chiavetta che contiene il backup
sha256sum backup.7z   # confrontare con l'hash scritto nella ricetta
```

## La catena dei file

Ogni passo toglie uno strato e produce il file del passo successivo, dall’esterno verso l’interno: contenitore, immagine, busta, archivio interno, `seed.json`. Se la ricetta indica una catena più corta, si saltano i passi degli strati assenti.

*Diagram: Dal backup alle parole, uno strato per passo (catena di recupero · 5 file, 6 passi)*

Ogni freccia è un passo della procedura; a fianco, lo strumento e la password che servono.

## Passo 1 — Contenitore esterno

Si estrae l’immagine con la password debole; `7zz` apre sia i 7z sia gli zip e chiede la password senza mostrarla.

```sh
7zz x backup.7z      # oppure: 7zz x backup.zip
```

Risultato: un’immagine PNG, per esempio `immagine.png`.

## Passo 2 — Strato steganografico

Nessuno strumento standard conosce questo metodo: lo si reimplementa leggendo la sezione 7 della specifica del formato, in un linguaggio a scelta, per esempio Python.

1. Guardare nella ricetta il numero dopo `method_version`: 2 è il metodo di oggi, sezione 7 della specifica; 1 è quello usato fino alla versione 0.0.5 del programma, sezione 7.2. Senza ricetta si prova prima il 2.
1. Scrivere il decodificatore: sale, chiave Argon2id a 1 GiB (64 MiB per il metodo 1), pezzi di 64 byte da ChaCha20, somma (XOR) dei pezzi dei valori dispari. Sono una ventina di righe di Python. La sezione 7.1 non serve: spiega solo come si nasconde.
1. **Prima di usarlo sul backup vero**, verificarlo sul vettore STEGO-5: l'immagine si costruisce dalla sua formula, cambiando i valori elencati, e deve produrre esattamente le uscite attese. Per il metodo 1 i vettori sono STEGO-1, ORDER-1 e ORDER-2, e per costruire l'immagine del primo serve anche l'operazione inversa.
1. Eseguirlo su `immagine.png` con la password della steganografia e salvare il risultato come `busta.bin`.

```sh
head -c 4 busta.bin; echo    # deve stampare I8ST
sha256sum busta.bin          # deve coincidere con l'hash della busta scritto nella ricetta
```

Se la ricetta indica un archivio al posto della busta, i primi byte sono `7z` oppure `PK`: si torna al passo 1 con quel file.

Se la ricetta dice « zip senza password », chi ha fatto il backup ha scelto di non cifrare: i primi byte sono `PK`, `7zz` apre il file senza chiedere niente e il risultato è già il contenuto. Si passa direttamente al passo 6.

```sh
7zz x busta.bin      # solo se la ricetta dice « zip senza password »
```

In ogni altro caso, se non compare `I8ST`, la password è sbagliata, l’immagine è un’altra, oppure il decodificatore ha un errore: vedi «Se qualcosa non va».

## Passo 3 — Busta

La busta è composta da firma, lunghezza dell’intestazione, intestazione JSON e archivio interno. Si legge l’intestazione a occhio e si separa l’archivio.

```sh
L=$(( 0x$(od -An -tx1 -j4 -N4 busta.bin | tr -d ' \n') ))
dd if=busta.bin bs=1 skip=8 count=$L status=none; echo   # intestazione JSON
tail -c +$(( 9 + L )) busta.bin > interno.7z
stat -c %s interno.7z    # deve valere payload_length
```

Dall’intestazione si annotano `kdf`, `params` e `salt`: servono al passo 4.

## Passo 4 — Chiave

La password forte, allungata con la funzione indicata in `kdf`, diventa la chiave del 7z interno: 64 caratteri esadecimali minuscoli. Conta ogni carattere, quindi la forma deve essere quella giusta:

- **8 parole**: minuscole, separate da un solo spazio.
- **Codice di 18 caratteri**: minuscolo, tutto attaccato, senza trattini. Non contiene mai le lettere i, l, o, u: se sul foglio se ne vede una, è un 1 o uno 0.
- **Password propria**: scritta esattamente come allora. Se è fatta solo di parole inglesi della lista BIP39, si scrive come le 8 parole.

Se una password propria contiene accenti, simboli o un apostrofo, nei comandi qui sotto si mette `hexpass:<esadecimale>` al posto di `pass:'…'`. L'esadecimale lo stampa questo comando, che chiede la password senza mostrarla:

```sh
python3 -c 'import getpass, unicodedata; print(unicodedata.normalize("NFKD", getpass.getpass()).encode().hex())'
```

Se `kdf` vale `argon2id`:

```sh
openssl kdf -keylen 32 \
  -kdfopt pass:'parola1 parola2 parola3 parola4 parola5 parola6 parola7 parola8' \
  -kdfopt hexsalt:<salt> \
  -kdfopt iter:<passes> -kdfopt memcost:<memory_kib> -kdfopt lanes:<lanes> \
  -kdfopt version:<version> \
  ARGON2ID | tr -d ':\n' | tr 'A-F' 'a-f'; echo
```

Se `kdf` vale `scrypt` (N = 2 elevato a `log2_n`, per esempio 2097152 per 21):

```sh
openssl kdf -keylen 32 \
  -kdfopt pass:'parola1 … parola8' -kdfopt hexsalt:<salt> \
  -kdfopt n:<N> -kdfopt r:<r> -kdfopt p:<p> \
  -kdfopt maxmem_bytes:4831838208 \
  SCRYPT | tr -d ':\n' | tr 'A-F' 'a-f'; echo
```

Verificato il 23/12/2026: i comandi di tutti i passi, eseguiti alla lettera su backup di prova, restituiscono un `seed.json` identico all’originale; la prova si ripete da sola a ogni versione del programma. Tre avvertenze:

- **Argon2id richiede OpenSSL 3.2 o successivo, compilato con Argon2.** OpenSSL 3.0 (per esempio quello di Ubuntu 24.04) risponde `Invalid KDF name ARGON2ID`. Per controllare: `openssl list -kdf-algorithms` deve elencare ARGON2ID. Il kit di recupero lo garantisce.
- **Non aggiungere `-kdfopt threads`**: da riga di comando fallisce; il calcolo con 4 corsie funziona comunque, in pochi secondi.
- **scrypt senza `maxmem_bytes` fallisce** con l’errore `memory limit exceeded`.

Il passo 4 passa la password sulla riga di comando: per qualche secondo è visibile nell’elenco dei processi. Sul sistema live, offline e con un solo utente, il rischio è accettato.

## Passo 5 — Archivio interno

Si apre l’archivio interno usando come password la chiave del passo 4, così com’è: 64 caratteri minuscoli, senza spazi né due punti.

```sh
7zz x interno.7z     # alla richiesta incollare la chiave
```

Risultato: `seed.json`.

## Passo 6 — Verifiche e chiusura

Si controlla che le parole siano quelle giuste, poi si spegne il sistema.

1. `cat seed.json` mostra le parole e, se presente, il fingerprint.
2. Si ripristinano le parole in un wallet offline incluso nel kit, senza passphrase: il wallet verifica il checksum BIP39 e mostra il fingerprint, che deve coincidere con quello di `seed.json` o della ricetta. Nel sistema live il comando `wallet` apre Sparrow: si chiude la presentazione, si crea un wallet con *New Wallet*, si sceglie *New or Imported Software Wallet*, poi *Mnemonic Words (BIP39)*, e si inseriscono le parole; il valore da confrontare è *Master fingerprint*.
3. Si spegne il sistema live: tutto ciò che stava in `/tmp/recupero` sparisce con la memoria.

## Se qualcosa non va

Ogni strato fallisce in modo riconoscibile; la tabella indica dove cercare.

| Sintomo | Causa probabile | Cosa fare |
| --- | --- | --- |
| `7zz` rifiuta la password al passo 1 | Password debole sbagliata o file corrotto | Ricontrollare la password; confrontare l’hash con la ricetta |
| Il risultato del passo 2 non inizia con `I8ST` | Password della steganografia sbagliata, immagine sbagliata o errore nel decodificatore | Rifare i vettori di prova della sezione 7, poi riprovare la password |
| La dimensione di `interno.7z` è diversa da `payload_length` | Busta troncata o corrotta | Usare un’altra copia del backup |
| `openssl kdf` rifiuta un’opzione | Versione di OpenSSL o nome dell’opzione | Controllare la versione (3.2 o successiva) e la sezione 5 della specifica |
| `7zz` rifiuta la chiave al passo 5 | Password forte sbagliata, parametri trascritti male, chiave con maiuscole o due punti; oppure errore nel decodificatore del passo 2, se l'hash di `busta.bin` non coincide con la ricetta | Ricontrollare l'hash della busta; poi parole, spazi e parametri; rifare il passo 4 |
| Il wallet segnala un checksum non valido | Parola trascritta male o `seed.json` corrotto | Rileggere le parole da `seed.json` |

## Decisioni e limiti di questa versione

Queste scelte sono state prese consapevolmente; i limiti restano scritti perché chi userà la procedura ne tenga conto.

- **Steganografia solo dalla specifica.** Nessun decodificatore di riferimento viene distribuito: il passo 2 si basa interamente sulla sezione 7 della specifica e sui suoi vettori di prova. È il passo più facile da sbagliare, per questo i vettori sono obbligatori prima dell’uso.
- **Supporto:** carta e copia digitale, entrambe nel kit di recupero.
- **Lingua:** italiano; i comandi sono uguali in qualunque lingua.
- **Collaudo eseguito dall’autore.** Il collaudo non mette alla prova l’ipotesi che un tecnico esterno al progetto capisca la procedura: resta un rischio, e una prova fatta da un’altra persona è consigliata appena possibile.
- **Wallet offline:** Sparrow, incluso nel sistema live. I passi descritti qui valgono per la versione 2.5.7.
