# Security

*In italiano più sotto.*

## Reporting a problem

Please do not open a public issue for something that could help to steal or to lose a seed. Use **Security → Report a vulnerability** on the [page of the project](https://github.com/italopaesano/ital8SeedTools/security/advisories/new): only the maintainer sees it. Say which version (`ital8-seed-tools --version`), what happens, and how to repeat it. **Never send a real seed, a real password or a real backup**, not even there.

For everything else an ordinary issue is fine.

## Which versions

Only the latest one is corrected. The program is not yet recommended for a real seed: see the [roadmap](docs/ROADMAP.md).

## What it defends from, and what it does not

The full list is in the [threat model](docs/02%20Manifesto%20Parte%20II%20-%20Cifratura%20occultamento%20e%20recupero.md) (in Italian). In short:

- **Defended:** whoever gets a copy of the backup, with years of time and very many computers, as long as the password of the encrypted layer is one made by the program. A generator that is broken, as long as one of the others is good.
- **Not defended:** a computer that is already compromised, firmware included; somebody who watches while you read the words; somebody who threatens you.

These limits are known, and are not mistakes to report:

- Python cannot erase every copy of a text from memory: the real protection is to turn the live system off.
- The outer archive and the image give no security, only deterrence. Without the encrypted layer the backup is only hidden, and the program says so.
- The pictures on a USB stick are opened, to show them small, while the program may hold the seed. The two decoders that are allowed, PNG and JPEG, belong to Pillow: a fault there, with a picture made on purpose, would be serious. Use sticks of yours.
- Nobody but its author has reviewed the code.

---

## In italiano

**Per segnalare un problema** che potrebbe aiutare a rubare o a perdere una seed non aprire una segnalazione pubblica: usa **Security → Report a vulnerability** sulla [pagina del progetto](https://github.com/italopaesano/ital8SeedTools/security/advisories/new), che vede solo chi lo mantiene. Scrivi la versione (`ital8-seed-tools --version`), cosa succede e come ripeterlo. **Non mandare mai una seed, una password o un backup veri**, nemmeno lì. Per tutto il resto va bene una segnalazione normale.

**Si corregge solo l'ultima versione.** Il programma non è ancora consigliato per una seed vera.

**Limiti conosciuti, che non sono errori da segnalare:**

- Python non può cancellare dalla memoria ogni copia di un testo: la protezione vera è spegnere il sistema live.
- L'archivio esterno e l'immagine non danno sicurezza, scoraggiano soltanto. Senza lo strato cifrato il backup è solo nascosto, e il programma lo dice.
- Le immagini su una chiavetta si aprono, per mostrarle in piccolo, mentre il programma può avere in mano la seed. I due lettori ammessi, PNG e JPEG, sono di Pillow: un difetto lì, con un'immagine fatta apposta, sarebbe grave. Usa chiavette tue.
- Nessuno, oltre a chi l'ha scritto, ha controllato il codice.
