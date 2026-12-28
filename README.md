# Ital8SeedTools

*[Leggi in italiano](README.it.md)*

A tool for a live system: it creates, protects, hides and recovers BIP39 seed phrases of 12 or 24 words, without a network. The same layers protect any other file. It runs on Linux, in a window or in a terminal, and speaks seven languages.

**Do not use it with a real seed yet.** Everything is written and tested automatically, but nobody has used it for real so far: the trial on real computers, and by other people, is Phase 9 of the [roadmap](docs/ROADMAP.md). Until then, only seeds that are worth nothing.

**Can you trust it?** [HOW-TO-VERIFY.md](HOW-TO-VERIFY.md) says what to read, in which order, and how to do the calculation again without the program.

| | |
| --- | --- |
| ![The first page](docs/images/start.png) | ![The journey that makes the key](docs/images/sea.png) |
| ![The hiding place, three doors deep](docs/images/hideout.png) | ![The recipe of the backup, as a treasure map](docs/images/map.png) |

## Put it in your live system

This is what it is made for: one of the tools of somebody else's NixOS image, in the menu and on the desktop. You include it; here is how.

### Without flakes

Save this as `seed-tools.nix` and add it to the `imports` of your configuration:

```nix
{ pkgs, ... }:
let
  commit = "0f6d613481593ea27aeb2471923d82996f390c4c";  # 0.0.8; for a later version, see the table in docs/LIBRERIE.md
  ital8-seed-tools = import (fetchGit { url = "https://github.com/italopaesano/ital8SeedTools"; rev = commit; });
in
{
  imports = [ (ital8-seed-tools { inherit pkgs commit; }).module ];

  programs.ital8-seed-tools = {
    enable = true;
    users = [ "nixos" ];  # who opens the program; in the images of NixOS it is « nixos »
    desktopIcon = true;
  };
}
```

### With flakes

```nix
{
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
  inputs.ital8-seed-tools.url = "github:italopaesano/ital8SeedTools";
  inputs.ital8-seed-tools.inputs.nixpkgs.follows = "nixpkgs";

  outputs = { nixpkgs, ital8-seed-tools, ... }: {
    nixosConfigurations.iso = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        ./your-live-system.nix
        ital8-seed-tools.nixosModules.default
        { programs.ital8-seed-tools = { enable = true; users = [ "nixos" ]; desktopIcon = true; }; }
      ];
    };
  };
}
```

### What the module does

| Option | Effect |
| --- | --- |
| `enable` | The program, its commands and its entry in the menu; the permissions to read the TPM chip and the hardware generator; the mounting of USB sticks without being root (`udisks2`) |
| `users` | Who gets those permissions. If a name is wrong the program works all the same, but the chip stays closed: Nix warns while it builds |
| `desktopIcon` | The program on the desktop of those users too. Off by default, and meant for live systems |

It adds about 23 MB to an image that already has a desktop. Building it takes some minutes, because the package runs its own tests, with the libraries of your system: if they do not agree with the program, you know it before the image exists.

### What is up to you

The program checks these things at the start and tells the user; it does not change your system.

| For a real seed | How, in NixOS |
| --- | --- |
| No network | `networking.networkmanager.enable = false;`, or let the user turn it off: the program says when it is |
| No swap on disk | `swapDevices = lib.mkForce [ ];` and `boot.kernelParams = [ "systemd.gpt_auto=0" ];` (compressed swap in memory, zram, is fine) |
| Internal disks not mounted | Do not mount them automatically |
| 3 GB of memory | Encryption alone takes 2 |
| Keyboard and language | The program follows the language of the system. The keyboard matters when typing passwords: let the user choose it |
| A backup that can be opened without this program | `environment.systemPackages = [ pkgs._7zz pkgs.openssl pkgs.python3 ];`: they are what the [manual procedure](docs/04%20Procedura%20di%20recupero%20manuale%20v1%20bozza.md) uses |

On the computer, the TPM must be turned on in the firmware (often called `fTPM` on AMD, `PTT` on Intel). To check, inside the live system: `id` must list `tss`, and `ls -l /dev/tpmrm0` must show that group.

Whoever uses your image should be able to check it: publish its SHA-256.

### Is it tested?

Yes, at every version: `nix build .#checks.x86_64-linux.vm-inclusion` starts a MATE desktop in German, without flakes and without disks, opens the program from the desktop, finds it in the menu, reads the (simulated) chip and turns the network off. Version 0.0.7 was also tried inside a complete image of another project, with NixOS 26.11: all its tests passed with those libraries.

## Try it now

You need [Nix](https://nixos.org) with flakes.

```sh
nix run github:italopaesano/ital8SeedTools
```

The first time it takes some minutes: it builds the program and runs its tests, about a thousand. On an installed computer it will say that the place is not suitable for a real seed, and it is right: the network is on, and the disks are mounted. To try, it is enough.

If it says « chip present, but without permission »: `sudo setfacl -m u:$USER:rw /dev/tpmrm0` opens it until the next restart. On NixOS the module above does it for good.

## How a seed is born

It is a journey by sea. The generator of the computer fishes at once, as strongly as possible. Then the chip of the machine, if there is one, when you say so. Then you, if you like: keys pressed at random, and dice. **Every source makes the key stronger or leaves it as it was, never weaker**, because the sources are put in a line, and the line can only get longer: this covers the risk that a generator is broken without anybody noticing. Enough rolls of a real die are enough by themselves: 100 for 24 words, 50 for 12.

At the end the program says whom you are trusting: your dice, two different generators, or only one. You can stop there and keep the words yourself, or hide them.

## How it is hidden

A second journey, underground. A complete backup is a nest of three doors: a 7z or zip archive → a photograph with hidden data → an encrypted layer → the seed. **Only the encrypted layer gives security** (8 words or a code made by the program, or a password of yours; Argon2id with 2 GiB). The other two discourage and deceive. You can take away what you do not want.

For the image you need a colour photograph of yours, PNG or JPEG, better if never sent to anybody. The program uses a copy of it, cut and made smaller, where whoever looks finds nothing; [why](docs/03%20Format%20Specification%20v1.md) is in section 7.1 of the format.

What remains is a file and the **treasure map**, the recipe of the backup: which doors there are and in which order they open, but no passwords. It can go on paper, as a drawn map, a typed letter or a plain sheet. Then the program forgets everything, and to see the words again you walk the road back, with your sheet of passwords in hand: it is also the proof that the hiding place works.

The format is [written byte by byte](docs/03%20Format%20Specification%20v1.md), and a backup can be opened without this program.

## In the terminal

The same steps, one for each command; passwords are only typed on the terminal, one at a time.

```sh
i8st-gen --words 24 | i8st-wrap --recipe recipe.md | i8st-hide --cover photo.jpg --recipe recipe.md | i8st-pack --name holiday.png --recipe recipe.md -o backup.7z
i8st-unwrap --recipe recipe.md backup.7z | i8st-show
i8st-check --vectors     # the program checks itself
```

There are `i8st-gen`, `i8st-show`, `i8st-wrap`, `i8st-hide`, `i8st-reveal`, `i8st-pack`, `i8st-unwrap` and `i8st-check`; each one explains itself with `--help`. The options have an Italian name too.

## Language and theme

Italian, English, French, Spanish, Portuguese, German and Russian: the program starts in the language of the system, and the flags of the first page change it. There are four themes, in the menu of the window. To fix them, in `~/.config/ital8-seed-tools/settings.toml`, or in `/etc/xdg/ital8-seed-tools/settings.toml` for everybody:

```toml
language = "en"     # it, en, fr, es, pt, de, ru

[gui]
theme = "scacchi"   # scacchi-chiaro, tavolo-chiaro, scacchi, tavolo
```

The translations into French, Spanish, Portuguese, German and Russian are waiting to be read by somebody who speaks those languages: corrections are welcome.

## On other distributions

For now it is prepared and tested only with Nix, but nothing in the Python code depends on it. **Whoever wants to bring it to another distribution is welcome.** You need:

| What | Details |
| --- | --- |
| Linux and Python 3.11 or later | The Python libraries are in [`pyproject.toml`](pyproject.toml); the tested versions are in [`docs/LIBRERIE.md`](docs/LIBRERIE.md) |
| GTK 4 with its introspection files | Only for the window: the `i8st-*` commands do without it, except `i8st-gen` |
| Reading `/dev/tpmrm0` | Usually it is enough to put the user in the group for the TPM, often `tss` |
| Reading `/dev/hwrng` | The udev rule in [`nix/module.nix`](nix/module.nix), and the group `i8st-rng` |
| `udisks2` | To mount USB sticks without being root |
| The fonts Rubik, Libre Baskerville, PT Serif and TT2020 Style E | Optional: without them, those of the system are used |
| Menu entry and icon | In [`share/`](share/) |

[`nix/package.nix`](nix/package.nix) is the example to follow. An adaptation has succeeded when `pytest` and `i8st-check --vectors` pass.

## How it is verified

`nix flake check` runs everything; the tests in a virtual machine need KVM.

| Check | What it shows |
| --- | --- |
| `package` | Core and commands, against the official values of RFCs, BIP39, BIP32 and SeedQR; the backups of every past version; damaged files, full disks and sticks pulled out; the manual procedure, followed to the letter |
| `crosscheck` | A [second implementation](crosscheck/) in another language, written from the documents, gives the same values and opens the same backups |
| `interface` | The journeys, with real keys and clicks, and somebody who presses everything at random; only the chosen files reach the disk |
| `vm-inclusion` | The program inside somebody else's live system |
| `vm-hardware` | Hardware generators, a simulated TPM, the checks on the computer, USB sticks |
| `vm-printing` | The recipe printed for real |
| `lint`, `documents`, `libraries` | Mistakes that can be seen by reading, hashes of the documents, versions of the libraries |

How the tests are made, and how to look for new faults: [`tests/README.md`](tests/README.md) (in Italian).

**Found a security problem?** [SECURITY.md](SECURITY.md) says how to report it without making it public.

## What is where

```text
src/ital8_seed_tools/
├── seed/      how a seed is born: whoever wants to check starts here
├── layers/    how it is hidden and opened again: encryption, image, archive, map
├── system/    what it touches of the computer: checks, files, settings
├── base/      errors, texts, version, erasing of secrets
├── cli/       commands for the terminal
└── gui/       windows and drawings: no cryptography
docs/          principles, file format, manual procedure, test vectors
tests/         automatic tests
vectors/       the same vectors, for programs
crosscheck/    the second implementation
nix/           package, module, tests in virtual machines
dev/           tools for whoever works on it
share/         menu entry and icon
```

| Document | Content | Language |
| --- | --- | --- |
| [`HOW-TO-VERIFY.md`](HOW-TO-VERIFY.md) | How to check the program: what to read, and the calculation done again with `openssl` | English |
| [`docs/03 Format Specification v1.md`](docs/03%20Format%20Specification%20v1.md) | The files, byte by byte; frozen | English |
| [`docs/05 Test Vectors v1.md`](docs/05%20Test%20Vectors%20v1.md) | Accepted test vectors | English |
| [`SPEC.md`](SPEC.md) | Requirements and decisions | Italian |
| [`docs/01`](docs/01%20Manifesto%20Parte%20I%20-%20Le%20Basi.md) and [`docs/02`](docs/02%20Manifesto%20Parte%20II%20-%20Cifratura%20occultamento%20e%20recupero.md) | The principles: generation, threat model, layers | Italian |
| [`docs/04`](docs/04%20Procedura%20di%20recupero%20manuale%20v1%20bozza.md) | Recovery without the program | Italian |
| [`docs/CHANGELOG.md`](docs/CHANGELOG.md), [`docs/ROADMAP.md`](docs/ROADMAP.md), [`docs/LIBRERIE.md`](docs/LIBRERIE.md) | Versions, phases, and the libraries of each version | Italian |

`docs/PIANO-*.md` are the plans of each version, and `OLD_SPEC.md` the first specification, kept as history. `sha256sum -c SHA256SUMS` checks the specifications.

There is also a bootable image with this program alone. It works, but it is kept aside and not developed: `nix build .#live`, and [`nix/live/`](nix/live/).

## License

Copyright (C) 2026 italopaesano.

This program is free software: you can use, study, change and redistribute it under the [GNU General Public License, version 3](LICENSE). Whoever distributes a modified version must give its code too, under the same license. It is distributed **without any warranty**, in the hope that it will be useful.

The fonts (Rubik, Libre Baskerville, PT Serif, TT2020) are not in this repository: the package adds them, under their own license, the OFL.
