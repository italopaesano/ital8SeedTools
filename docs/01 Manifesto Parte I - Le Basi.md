# Manifesto — Parte I: Le Basi

Dec 17, 2026 · @Italo · rivisto il 26/12/2026: l’accumulatore è una fila, ridotta una volta sola

## Scopo e ambito

Questo manifesto fissa i principi da cui deve discendere ogni riga di codice del progetto: prima i principi, poi lo script. Un passaggio che non si giustifica con un principio scritto qui non entra nel codice.

La Parte I, Le Basi, riguarda solo la generazione della chiave: ottenere 256 bit imprevedibili e codificarli in 24 parole BIP39. Cifratura e conservazione delle chiavi saranno trattate in parti successive.

I principi di questa parte valgono anche per le successive: nessun passaggio a valle deve ridurre ciò che la generazione garantisce.

## Il principio fondamentale: l’entropia non deve mai diminuire

**Ogni passaggio della procedura deve conservare o aumentare l’entropia accumulata fino a quel punto, mai ridurla.** Solo così il cedimento di una singola parte non compromette il risultato.

Da questo principio discende la regola operativa: **ogni passaggio deve portare un ingresso nuovo e indipendente**. Un passaggio che si limita a trasformare ciò che ha ricevuto non aggiunge nulla.

La garanzia che ne deriva: il risultato ha almeno l’entropia della fonte migliore, fino al tetto di 256 bit. Una fonte debole aggiunta non toglie nulla; una sola fonte forte basta a coprire le altre.

## Definizioni

I termini usati nel manifesto hanno il significato seguente.

| Termine | Significato |
| --- | --- |
| Entropia | Misura dell’imprevedibilità di un processo, in bit: n bit equivalgono a 2^n esiti equiprobabili. È una proprietà del processo che genera i dati, non dei dati. |
| CSPRNG | Generatore pseudocasuale crittograficamente sicuro: le sue uscite non sono prevedibili nemmeno conoscendo quelle precedenti. |
| getrandom() | Chiamata di sistema Linux che restituisce byte dal CSPRNG del kernel. Si blocca finché il generatore non è inizializzato. |
| Fonte indipendente | Fonte di casualità il cui esito non dipende dalle altre fonti e non è osservabile dall’attaccante. |
| Funzione di hash (H) | Funzione deterministica che trasforma un ingresso qualsiasi in un’uscita di lunghezza fissa; SHA-256 produce 32 byte. |
| HMAC, HKDF | HMAC è un hash con chiave. HKDF (RFC 5869) è la costruzione standard, basata su HMAC, per concentrare entropia sparsa in pochi byte uniformi. |
| Accumulatore | Fila di tutte le fonti, una dopo l’altra, ciascuna intera. Può solo allungarsi; una volta sola, alla fine, diventa una chiave. |
| BIP39 | Standard che codifica da 128 a 256 bit, più un checksum, in 12–24 parole scelte da una lista di 2048. |
| Checksum | Bit di controllo che rilevano errori di trascrizione. Non dicono nulla sulla qualità della casualità. |
| Test vector | Coppie entropia/frase pubblicate con lo standard, usate per verificare che un’implementazione sia corretta. |
| Fingerprint | Identificativo breve della chiave master, usato per confrontare due ripristini della stessa frase. |

## Accumulare, non trasformare

Una funzione deterministica non può creare informazione che non riceve: applicata a un valore, ne conserva al massimo l’entropia. È la disuguaglianza di elaborazione dei dati. Dieci hash in serie, anche di algoritmi diversi, lasciano l’entropia di partenza, o pochissimo meno.

Entropia nuova entra solo da ingressi nuovi. La costruzione corretta è quindi un accumulatore: ogni fonte si aggiunge in fondo a una fila, intera, e non si tocca più. Solo alla fine la fila intera passa per una funzione di hash.

```text
S1 = getrandom(), 32 byte
S2 = ≥ 99 lanci di dado
S3 = tempi tra i tasti
S4 = frasi dell'utente

fila   = S1 ‖ S2 ‖ S3 ‖ S4
uscita = HKDF(etichetta, fila) → 32 byte → BIP39 → 24 parole
```

Il simbolo ‖ indica la concatenazione: due blocchi di byte messi uno dopo l’altro. La garanzia si dimostra in una riga: chi non conosce una delle fonti non conosce la fila, quindi indovinare la fila è difficile almeno quanto indovinare la sua parte più difficile. Vale anche per fonti rotte, ripetute o dipendenti l’una dall’altra, e l’ordine non conta. Un hash dopo ogni fonte, invece, sarebbe una riduzione in più da verificare a ogni passo.

*Diagram: Solo un ingresso nuovo aggiunge entropia (trasformare contro accumulare · stessi passaggi, ingressi diversi)*

In alto ogni hash trasforma soltanto, e l’entropia resta quella di X. In basso ogni passaggio porta una fonte nuova: il risultato regge anche se tutte le fonti tranne una sono deboli.

## Le premesse di validità

La garanzia del principio vale solo se tre premesse sono rispettate. Se ne cade una, cade la garanzia.

1. **Indipendenza.** Le fonti non devono dipendere l’una dall’altra né essere osservabili dall’attaccante. Due generatori partiti dallo stesso stato iniziale contano come uno solo.
2. **Codifica non ambigua.** Ogni fonte entra con un’etichetta e la sua lunghezza in byte. Senza, ingressi diversi possono diventare la stessa sequenza: “ab” + “c” e “a” + “bc” danno entrambi “abc”.
3. **Hash solido.** Si usa HMAC-SHA-256 o HKDF. L’ipotesi è che SHA-256 non abbia debolezze strutturali. Si può coprire anche questo rischio facendo lo XOR delle uscite di due hash diversi, per esempio SHA-256 e SHA3, ma è il punto meno probabile a cedere.

Il rispetto delle premesse si dimostra nel codice, non si presume: a ogni premessa deve corrispondere un controllo verificabile.

## Il tetto dei 256 bit

Una frase BIP39 di 24 parole codifica esattamente 256 bit di entropia più 8 bit di checksum: oltre questo tetto non c’è nulla da aggiungere. Le chiavi Bitcoin ed Ethereum, basate sulla curva secp256k1, offrono comunque circa 128 bit di sicurezza.

Dodici parole (128 bit) sono già fuori dalla portata della forza bruta. Ventiquattro parole aggiungono margine, per esempio contro futuri attacchi quantistici alla ricerca esaustiva.

Il numero di parole non protegge da una fonte difettosa: se l’entropia reale è di 32 bit, resta di 32 bit anche in 24 parole. Superato il tetto, quindi, l’obiettivo non è più aggiungere entropia, ma ridurre i punti in cui si perde o viene osservata.

## Le fonti e il loro ruolo

Servono almeno due fonti forti e indipendenti, di cui una fisica ed esterna al computer. Le fonti deboli si aggiungono, ma non ne sostituiscono mai una forte.

| Fonte | Natura | Contributo atteso | Ruolo |
| --- | --- | --- | --- |
| getrandom() del kernel, 32 byte | CSPRNG alimentato da rumore hardware | 256 bit, se il generatore è sano | Fonte primaria |
| Lanci di dado, almeno 99 | Fisica, indipendente dal computer | Circa 256 bit (99 lanci ≈ 255,9 bit) | Copre un kernel difettoso o manomesso |
| Tempi tra i tasti, in nanosecondi | Fisica, misurata dal computer | Pochi bit per tasto | Fonte minore |
| Frasi scritte dall’utente | Scelta umana | Circa 1 bit per carattere, spesso meno | Fonte minore |

I dadi comuni non sono progettati per essere crittograficamente sicuri: meglio dadi da casinò. Con l’accumulatore il loro eventuale sbilanciamento non peggiora nulla, finché il kernel è sano.

Il testo inventato da una persona è più prevedibile di quanto sembri: i brainwallet, wallet la cui chiave deriva da una frase scelta dall’utente, sono stati svuotati proprio così. Nessuna fonte va conservata dopo l’uso: una fonte conservata smette di essere segreta e perde il suo contributo.

## Cosa nessuna catena può compensare

L’accumulatore protegge da fonti deboli, non da tre punti singoli di fallimento. Questi vanno ridotti con altri mezzi, descritti nei corollari.

- **La macchina.** Se è compromessa, vede tutte le fonti e il risultato. Combinare fonti non protegge dall’essere osservati.
- **Il codice del combinatore.** Un bug, come una fonte sovrascritta o un buffer vuoto, annulla tutto. Ogni passaggio in più è codice in più da sbagliare.
- **La non misurabilità.** Nessun test sull’uscita può dire quanta entropia contiene: l’uscita di un generatore con seme noto supera tutti i test statistici. La garanzia viene solo dalla costruzione, mai da una verifica a posteriori.

## Errori che distruggono l’entropia

Ogni errore di questo elenco riduce l’entropia o la rende osservabile, e viola quindi il principio fondamentale.

- Usare generatori non crittografici: `Math.random`, il modulo `random` di Python, Mersenne Twister.
- Rigenerare finché la frase “piace”: è una selezione e riduce lo spazio delle possibilità.
- Scegliere le parole a mano, o usare come chiave l’hash di una frase inventata.
- Passare segreti come argomenti da riga di comando: finiscono nella history della shell e nell’elenco dei processi.
- Troncare, sostituire o riformattare le fonti nell’accumulatore prima dell’estrazione finale. Troncare l’uscita finale alla lunghezza richiesta da BIP39 è invece sicuro.

I casi reali confermano che il punto debole è quasi sempre una singola fonte difettosa, cioè proprio ciò che l’accumulatore copre.

| Periodo | Caso | Cosa è successo | Lezione |
| --- | --- | --- | --- |
| 2026 | Coldcard Mk2/Mk3 | Seed generati con circa 40 bit di entropia stimata; aggiornare il firmware non ripara un seed già creato | Il difetto segue la frase, non il dispositivo |
| 2023 | Milk Sad (Libbitcoin Explorer 3.x) | Il generatore Mersenne Twister limitava l’entropia interna a 32 bit, qualunque fosse l’impostazione | Il numero di parole non conta se la fonte è debole |
| 2020–2021 | Cake Wallet | Alcune versioni hanno creato wallet Bitcoin estremamente deboli | Importare altrove una frase debole non la rende sicura |

## Corollari di progettazione

Dai principi precedenti discendono le regole che lo script dovrà rispettare.

1. **Codice corto e leggibile.** Ogni riga deve poter essere verificata da chi lo usa.
2. **Macchina offline ed effimera.** Sistema live da USB, per esempio NixOS, con le dipendenze già incluse; rete scollegata, tutto in RAM, spegnimento alla fine.
3. **Almeno due fonti forti e indipendenti**, di cui una fisica ed esterna al computer.
4. **Un solo meccanismo di combinazione**: l’accumulatore, con codifica non ambigua di ogni fonte.
5. **Libreria auditata solo per la conversione da entropia a parole**, per esempio @scure/bip39 in Node o python-mnemonic in Python.
6. **Segreti solo da input standard o dal terminale di controllo**, mai da argomenti, e mai scritti su disco.
7. **Verifica in due passi**: i test vector ufficiali, poi il ripristino in una seconda implementazione indipendente, confrontando fingerprint e primo indirizzo.
8. **Passphrase BIP39 facoltativa** come secondo fattore. Non aumenta l’entropia del seed, ma aggiunge un segreto che non sta sul foglio.

## Riferimenti

- [Milksad – Cake Wallet Vulnerability PSA](https://git.distrust.co/milksad/website-public/src/branch/main-public/_posts/2024-02-13-research-update-6.md)
- [Milk Sad – Libbitcoin Explorer 3.x](https://github.com/demining/Milk-Sad-vulnerability-in-the-Libbitcoin-Explorer-3.x)
- [CryptoSlate – Coldcard, dadi ed entropia](https://cryptoslate.com/no-dice-your-hardware-bitcoin-wallet-is-probably-not-as-secure-as-you-thought-it-was/)
- [Decrypt – Coldcard exploit explained](https://decrypt.co/374916/coldcard-bitcoin-exploit-explained-entropy-keys-bits?amp=1)
- [scure-bip39 – README](https://raw.githubusercontent.com/paulmillr/scure-bip39/HEAD/README.md)
- [python-mnemonic – implementazione di riferimento BIP39](https://github.com/Raymondwong99/python-mnemonic)
