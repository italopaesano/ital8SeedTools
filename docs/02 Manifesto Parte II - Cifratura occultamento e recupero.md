# Manifesto — Parte II: Cifratura, occultamento e recupero

Dec 18, 2026 · @Italo

La Parte II stabilisce i principi per proteggere una seed già generata, nasconderla e recuperarla, anche a distanza di anni. Prosegue la [Parte I: Le Basi](01%20Manifesto%20Parte%20I%20-%20Le%20Basi.md) e ne continua la numerazione dei corollari.

## Modello di minaccia

La minaccia principale è il furto del dato: qualcuno ottiene una copia del file e la attacca offline, senza limiti di tentativi. La minaccia speculare è la perdita: una password dimenticata, un file corrotto, uno strumento non più disponibile. Le due tirano in direzioni opposte: ogni strato aggiunto ostacola il furto, ma aggiunge anche un modo di perdere la seed.

Le esclusioni scritte non sono una debolezza: segnano il confine entro cui le garanzie valgono. Una minaccia non scritta è un’ipotesi nascosta.

### Beni

La seed, le password dei tre strati, i file di backup e l’ambiente di generazione e recupero, cioè la chiavetta live e il kit.

### Attaccanti

| Attaccante | Risorse | Trattamento | Mitigazioni |
| --- | --- | --- | --- |
| Curioso o vandalo | Nessuna | Dentro | Contenitore esterno, inganno |
| Ladro opportunista | Strumenti automatici, dizionari di password | Dentro | Strato interno |
| Attaccante mirato offline | Risorse da stato, GPU, conoscenza del programma, anni di tempo | Dentro | Strato interno: 8 parole (88 bit), Argon2id a 2 GiB |
| Catena di fornitura | Dipendenza o pacchetto compromesso | Parziale | `flake.lock`, verifica incrociata con `7zz`, revisione del codice |
| Manomissione fisica | Accesso a chiavetta o macchina prima dell’uso | Parziale | Hash dell’immagine verificato prima di ogni uso, chiavetta custodita |
| Osservatore | Persona o telecamera durante la visualizzazione | Parziale | Scomparsa automatica, stanza privata |
| Malware sulla macchina | Software ostile sul sistema installato | Parziale | Macchina dedicata e offline, avvio solo dalla chiavetta, dischi interni non montati, chiavetta protetta da scrittura, nessuna periferica aggiuntiva |
| Coercizione fisica | Minaccia alla persona | Fuori dalla v0 | Da rivalutare con la passphrase BIP39 e un wallet esca |
| Crittoanalisi futura o quantistica | Nuovi algoritmi o hardware | Fuori | Ricifratura entro l’orizzonte |

### Minacce di perdita

Password dimenticata, file corrotto o perso, strumento non più disponibile, recupero da parte di altri: tutte dentro l’ambito, coperte dal principio di recuperabilità.

### Ipotesi

- L’hardware non è compromesso, firmware compreso.
- L’immagine live, di chiunque sia, è costruita da sorgenti fissati e verificata prima dell’uso.
- L’ambiente fisico è privato durante generazione e visualizzazione.
- Almeno una fonte forte della Parte I è sana.
- AES-256, SHA-256, Argon2id e scrypt non sono violati.

### Esclusioni

Coercizione fisica, firmware compromesso (UEFI/BIOS), impianti hardware, crittoanalisi futura o quantistica oltre l’orizzonte.

### Orizzonte e calibrazione

La protezione deve reggere 10 anni contro un attaccante con risorse da stato. Con un tentativo al secondo per server, per via dei 2 GiB di Argon2id, e un milione di server, una password di 6 parole (66 bit) richiederebbe in media circa un milione di anni; le 8 parole previste (88 bit) aggiungono un fattore di circa 4 milioni.

Il margine copre indebolimenti della KDF e hardware più veloce, ma vale per le conoscenze di oggi: entro i 10 anni la seed si ricifra con parametri rivalutati (C17).

## Il principio: gli strati si sommano, non si moltiplicano

Nella generazione ogni fonte in più moltiplica il lavoro dell’attaccante. Negli strati cifrati no: uno strato che rivela quando la password è giusta si attacca da solo, e archivi, immagini e intestazioni lo rivelano tutti, tramite firme del formato e controlli di integrità.

Il lavoro totale è quindi la somma degli strati, non il prodotto. Tre password da 40 bit valgono circa 41,6 bit; una sola password da 120 bit vale 120 bit.

Da qui la regola: **un solo strato porta la riservatezza, con tutta l’entropia disponibile**. Gli altri strati esistono per altri ruoli e non si contano come sicurezza.

## I ruoli degli strati

Ogni strato dichiara il proprio ruolo e il proprio credito. Solo lo strato interno porta riservatezza; gli altri due hanno compiti diversi e credito zero.

*Diagram: Una matrioska, un solo strato che conta (la matrioska · tre strati, uno solo con credito)*

L’intestazione resta fuori dallo strato interno perché serve a toglierlo: contiene parametri e sale, che non sono segreti.

| Strato | Ruolo | Protegge da | Credito |
| --- | --- | --- | --- |
| Contenitore esterno: 7z o zip, password debole | Deterrenza e trasporto | Vandalismo casuale, ricompressione dell’immagine | 0 |
| Immagine PNG con steganografia | Inganno: chi apre vede una foto | Chi non sospetta | 0 |
| Strato interno: 7z AES-256, password allungata con Argon2id o scrypt | Riservatezza | Furto mirato, attacco offline | Pari all’entropia della password |

Si può anche rinunciare allo strato interno. Allora il backup è solo nascosto, e il suo credito è zero: il programma lo permette, lo sconsiglia e lo dice, perché chi sceglie deve sapere che cosa perde (C10).

La steganografia nasconde un dato dentro un altro, qui nei pixel di un’immagine. Per il principio di Kerckhoffs il metodo si considera noto all’attaccante, e la sicurezza deve stare solo nelle password: il progetto deve reggere anche se l’attaccante conosce tutta la struttura. Per la steganografia vuol dire che nemmeno chi conosce il metodo deve poter dire, senza la password, se un’immagine nasconde qualcosa. Il credito resta zero: è un ostacolo in più, non una protezione.

## La password, anello debole

La seed ha 128 o 256 bit; una password scelta a mano ne ha molti meno. La riservatezza dell’intero sistema vale quanto la password dello strato interno.

- La password si genera con lo stesso accumulatore della Parte I, come sequenza di parole BIP39 inglesi: ogni parola vale 11 bit, quindi 8 parole valgono 88 bit. In alternativa, un codice di 18 caratteri: 5 bit l’uno, 90 in tutto.
- Chi vuole può sceglierne una propria, più facile da ricordare. Ma quanto è prevedibile una password inventata non lo misura nessun programma: si può chiedere una lunghezza minima e dire la verità, non dare una garanzia.
- Parole inglesi minuscole sono solo caratteri ASCII: nessuna ambiguità di codifica tra tastiere e sistemi diversi.
- La funzione di derivazione della chiave (KDF), che trasforma la password nella chiave di cifratura, è memory-hard: ogni tentativo richiede molta memoria, e una GPU non può eseguirne migliaia in parallelo.
- La KDF memory-hard è un margine nel caso la password risulti più debole del previsto, non un sostituto di una password robusta.

Ogni strato ha la sua password, e usarne una uguale in più strati resta una scelta dell’utente. La conseguenza va però scritta: se la password debole del contenitore coincide con quella dello strato interno, chi indovina la prima ha anche la seconda, e lo strato che porta la riservatezza cade insieme a quello che serve solo da deterrente.

## Il principio speculare: recuperabilità

Una seed protetta ma non recuperabile è persa. Ogni strato deve poter essere tolto anche dopo anni, su un’altra macchina, da chi conosce solo le password.

- **Recupero senza il programma.** La seed deve essere recuperabile con strumenti standard e una procedura scritta: il programma è una comodità, la garanzia è la procedura.
- **Parametri espliciti.** I parametri non sono segreti: vanno scritti per intero nelle intestazioni, mai lasciati ai valori predefiniti di una libreria, che possono cambiare.
- **Prove di recupero.** Una protezione mai provata non è una protezione: il recupero si prova subito dopo la creazione e si ripete periodicamente.

* **Ricetta del backup.** Lo strato steganografico non può dichiarare di esistere, quindi ogni backup ha una ricetta: un file che descrive la catena degli strati, con versioni e parametri, senza password né indizi. Va custodita separata dal backup, perché trovata insieme annulla l’inganno, ma non lo strato interno.

## Flessibilità e varianza

Lo strumento è una cassetta di comandi piccoli e componibili, non un flusso unico. Ognuno può generare soltanto, cifrare soltanto, nascondere in più modi o comporre una matrioska completa.

Un flusso variabile rende la struttura meno prevedibile, ma per il principio di Kerckhoffs è un ostacolo, non sicurezza: il suo credito è zero.

Le intestazioni autodescrittive aiutano il recupero e, in teoria, anche l’attaccante. La tensione si risolve perché ogni intestazione diventa leggibile solo dopo aver tolto lo strato che la contiene: chi la legge ha già superato quello strato.

## Versionamento e riproducibilità

Ogni file prodotto deve poter essere ricondotto alla versione esatta del programma che lo ha creato.

- Ogni intestazione registra la versione del formato e quella del programma, con il commit del codice sorgente.
- Il flake Nix e il suo file di blocco, `flake.lock`, fissano le versioni di ogni dipendenza: lo stesso ambiente si ricostruisce anche dopo anni.
- La versione del formato cambia solo quando cambia la struttura dei dati, e un programma nuovo deve continuare a leggere i formati vecchi.
- Il file di blocco protegge già dai cambiamenti incompatibili, sia per le librerie sia per i programmi esterni. Le librerie usate dentro il programma hanno un vantaggio diverso: le password non passano mai a un processo esterno, dove sarebbero visibili nell’elenco dei processi (C6). Il loro rischio è la manutenzione di progetti più piccoli dello strumento di riferimento; lo copre la verifica incrociata con quest’ultimo, che garantisce anche che il formato resti standard.

## Corollari della Parte II

La numerazione prosegue quella della Parte I (C1–C8).

- **C9. Un solo strato porta la riservatezza**, con una password ad alta entropia e una KDF memory-hard.
- **C10. Ogni strato dichiara ruolo e credito**; gli strati a credito zero non si contano come sicurezza.
- **C11. Recupero senza il programma**: strumenti standard, procedura scritta e vettori di prova.
- **C12. Parametri sempre espliciti** nelle intestazioni, mai impliciti.
- **C13. Prova di recupero** proposta subito dopo la creazione, sui file appena scritti e con le password lette dal foglio, ed esercitazioni periodiche.
- **C14. Password della cifratura generata con l’accumulatore**, come 8 parole BIP39 inglesi o come codice di 18 caratteri. In alternativa scelta dall’utente, di almeno 14 caratteri e con l’avviso che la sua forza non si può misurare. Mai passata sulla riga di comando.
- **C15. Ogni uscita porta la versione** del formato e del programma, con il commit del codice sorgente.
- **C16. Strumenti piccoli e componibili**: la varianza è un ostacolo, non sicurezza.

* **C17. Orizzonte di 10 anni**: entro questo termine la seed si ricifra con parametri rivalutati.

- **C18. Ogni backup ha una ricetta**, senza segreti, custodita separata dal backup.

## Riferimenti

- [Manifesto — Parte I: Le Basi](01%20Manifesto%20Parte%20I%20-%20Le%20Basi.md)
- [OpenJDK JEP – Argon2 e resistenza alle GPU](https://openjdk.org/jeps/8377081)
- [OpenSSL – EVP\_KDF-ARGON2](https://docs.openssl.org/3.2/man7/EVP_KDF-ARGON2/)
- [7-Zip – derivazione della chiave](https://sourceforge.net/p/sevenzip/support-requests/646)
- [py7zr – documentazione API](https://py7zr.readthedocs.io/en/latest/api.html)
- [bkcrack – attacco a ZipCrypto](https://github.com/kimci86/bkcrack)
