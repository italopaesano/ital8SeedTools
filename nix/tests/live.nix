# The real image, started from a USB stick on a UEFI machine: whole cycle with mouse and
# keyboard, reading the screen as a person would, down to the terminal and the last command.
{ nixpkgs, pkgs, package, iso, memory ? 4096 }:

let
  inherit (pkgs) lib;
  python = pkgs.python3.withPackages (_: [ (pkgs.python3Packages.toPythonModule package) ]);
  tools = lib.makeBinPath [ pkgs.imagemagick pkgs.zbar pkgs.mtools pkgs.swtpm (pkgs.tesseract.override { enableLanguages = [ "ita" "eng" ]; }) ];

  # A disk with data and one with swap: neither may be touched.
  disks = pkgs.runCommand "disks" { nativeBuildInputs = [ pkgs.e2fsprogs pkgs.dosfstools pkgs.mtools pkgs.util-linux python ]; } ''
    mkdir $out && cd $out
    truncate -s 64M internal.img swap.img backup.img recipe.img
    mkfs.ext4 -q -L INTERNO internal.img
    mkswap -L SWAPINTERNA swap.img
    mkfs.vfat -n BACKUP backup.img
    mkfs.vfat -n RICETTA recipe.img
    cd ${../../tests} && python -c 'from samples import photograph; import sys; sys.stdout.buffer.write(photograph())' > $TMPDIR/copertura.png
    mcopy -i $out/backup.img $TMPDIR/copertura.png ::/
  '';

  # Opens the files left on the sticks, without the interface.
  verify = pkgs.writeText "verify.py" ''
    import json, sys
    from ital8_seed_tools.layers import fingerprint, opening, recipe
    from ital8_seed_tools.seed import extract
    backup, text, digits, *passwords = sys.argv[1:]
    words = [extract.wordlist()[int(digits[i:i + 4])] for i in range(0, len(digits), 4)]
    if backup != "-":
        known = recipe.parse(open(text, "rb").read())
        answers = dict(zip(("7z", "png", "envelope"), passwords))
        opened = opening.whole(open(backup, "rb").read(), lambda kind, error: None if error else answers[kind], known)
        assert opened.seed.words == words, "the backup holds other words"
    print(json.dumps({"words": words, "fingerprint": fingerprint.of_words(words)}))
  '';

  qemu = (import "${nixpkgs}/nixos/lib/qemu-common.nix" { inherit lib; inherit (pkgs) stdenv; }).qemuBinary pkgs.qemu_test;
  start = lib.concatStringsSep " " [
    qemu "-m ${toString memory} -smp 4 -vga std"
    "-drive if=pflash,format=raw,unit=0,readonly=on,file=${pkgs.OVMF.firmware}"
    "-drive if=pflash,format=raw,unit=1,readonly=on,file=${pkgs.OVMF.variables}"
    "-device qemu-xhci -device usb-tablet -device virtio-rng-pci"
    "-drive id=live,if=none,format=raw,readonly=on,file=$(echo ${iso}/iso/*.iso) -device usb-storage,drive=live,removable=on"
    "-drive if=virtio,format=raw,file=$TMPDIR/internal.img -drive if=virtio,format=raw,file=$TMPDIR/swap.img"
    "-netdev user,id=net0 -device virtio-net-pci,netdev=net0"
    "-chardev socket,id=tpm,path=$TMPDIR/tpm/socket -tpmdev emulator,id=tpm0,chardev=tpm -device tpm-tis,tpmdev=tpm0"
  ];
in
pkgs.testers.runNixOSTest {
  name = "ital8-seed-tools-live";
  nodes = { };
  skipTypeCheck = true; # the driver declares only text arguments for the events sent to QEMU
  testScript = ''
    import csv
    import difflib
    import io
    import json
    import os
    import re
    import shutil
    import subprocess
    import threading
    import time
    import unicodedata
    from pathlib import Path

    os.environ["PATH"] += ":${tools}"
    os.environ["OMP_THREAD_LIMIT"] = "1"  # reading the screen must not slow the machine down
    WIDTH, HEIGHT = 1280, 800
    machine = create_machine("${start}")
    here = Path(machine.state_dir)  # the same folder that the command line of QEMU calls $TMPDIR

    def run(*arguments):
        return subprocess.run([str(a) for a in arguments], check=True, capture_output=True).stdout

    for image in Path("${disks}").iterdir():
        shutil.copy(image, here)
        (here / image.name).chmod(0o600)
    untouched = {name: run("sha256sum", here / name).split()[0] for name in ("internal.img", "swap.img")}
    (here / "tpm").mkdir()
    chip = subprocess.Popen(["swtpm", "socket", "--tpm2", "--tpmstate", f"dir={here}/tpm", "--ctrl", f"type=unixio,path={here}/tpm/socket", "--terminate"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def when_over():
        """A failed test must end at once: Python would wait for the machine, which nobody turns off."""
        threading.main_thread().join()
        chip.kill()
        machine.release()

    threading.Thread(target=when_over, daemon=True).start()

    # --- eyes ------------------------------------------------------------------

    def tokens(scale=3):
        """Words on the screen with their centre, read as they are, in negative, and once more the strip at the bottom."""
        found = []
        # A pointer resting on a button spoils the reading of everything around it: away with it.
        event("abs", axis="x", value=32700)
        event("abs", axis="y", value=32700)
        time.sleep(0.2)
        with machine._managed_screenshot() as shot:
            for top, extra in ((0, []), (0, ["-negate"]), (690, [])):
                run("magick", shot, "-crop", f"{WIDTH}x{HEIGHT - top}+0+{top}", "+repage", "-colorspace", "gray", "-resize", f"{round(100 * scale)}%", *extra, here / "big.png")
                table = run("tesseract", here / "big.png", "-", "-l", "ita+eng", "--psm", "11", "tsv").decode()
                for row in csv.DictReader(io.StringIO(table), delimiter="\t", quoting=csv.QUOTE_NONE):
                    if (row["text"] or "").strip() and float(row["conf"]) > 20:
                        x, y = ((int(row[a]) + int(row[b]) / 2) / scale for a, b in (("left", "width"), ("top", "height")))
                        found.append((row["text"].strip(), x, top + y))
        return found

    def squeeze(text):
        """Letters and digits only, without the accents, and the same sign for those that are often confused."""
        plain = re.sub(r"[^a-z0-9|]", "", unicodedata.normalize("NFKD", text.lower()))
        return plain.translate(str.maketrans("1l|0", "iiio"))

    def shows(seen, text):
        """One character may be misread: the exact texts are checked by the interface tests."""
        wanted, found = squeeze(text), squeeze("".join(seen))
        close = lambda start: difflib.SequenceMatcher(None, wanted, found[start:start + len(wanted)]).ratio() > 0.92
        return wanted in found or any(close(start) for start in range(len(found) - len(wanted) + 1))

    def see(text, timeout=120):
        """Wait until the screen shows a text; spaces and punctuation do not count."""
        end = time.monotonic() + timeout
        while True:
            seen = [t[0] for t in tokens()]
            if shows(seen, text):
                return seen
            if time.monotonic() > end:
                machine.screenshot("not-found")
                raise TimeoutError(f"{text!r} is not on the screen: {' '.join(seen)}")
            time.sleep(0.5)

    # --- hands -----------------------------------------------------------------

    def event(kind, **data):
        machine.qmp_client.send("input-send-event", {"events": [{"type": kind, "data": data}]})

    def click_at(x, y):
        # The tablet is silent when it is already there, but a program that has just started does not know where.
        for shift in (6, 0):
            event("abs", axis="x", value=round((x + shift) * 32767 / WIDTH))
            event("abs", axis="y", value=round((y + shift) * 32767 / HEIGHT))
            time.sleep(0.1)
        event("btn", button="left", down=True)
        time.sleep(0.05)
        event("btn", button="left", down=False)
        time.sleep(0.5)

    def click(*words, timeout=30, top=70, bottom=HEIGHT - 35):
        """Click any of these words, of the page or of the bar, never of the header or of the line at the bottom; `top` and `bottom` leave out the rest."""
        end = time.monotonic() + timeout
        while True:
            for text, x, y in tokens():
                if re.sub(r"[^\w.]", "", text) in words and top < y < bottom:
                    return click_at(x, y)
            if time.monotonic() > end:
                machine.screenshot("not-clickable")
                raise TimeoutError(f"nothing to click called {words}: {[t[0] for t in tokens()]}")

    BAR = 700  # the buttons are below this line
    MAIN, STOP = "#b88f3c", "#8a4640"  # colours of the theme « Scacchi chiaro »

    def press(colour, timeout=30):
        """Press the only large area of this colour in the bar: its text is hard to read."""
        end = time.monotonic() + timeout
        while True:
            with machine._managed_screenshot() as shot:
                areas = run("magick", shot, "-alpha", "off", "-crop", f"{WIDTH}x{HEIGHT - BAR}+0+{BAR}", "+repage", "-fuzz", "8%",
                            "-fill", "black", "+opaque", colour, "-fill", "white", "-opaque", colour,
                            "-define", "connected-components:verbose=true", "-connected-components", "8", "null:").decode()
            found = [[int(n) for n in m] for m in re.findall(r"(\d+)x(\d+)\+(\d+)\+(\d+) \S+ \d+ .*(?:white|255)", areas)]
            if buttons := [b for b in found if b[0] > 50 and b[1] > 25]:
                width, height, x, y = max(buttons)
                return click_at(x + width / 2, BAR + y + height / 2)
            if time.monotonic() > end:
                machine.screenshot("no-button")
                raise TimeoutError(f"no button of colour {colour}, or not active")
            time.sleep(0.5)

    def go_on():
        press(MAIN)

    # The board of 960 x 540 is scaled to the space between the header and the bar.
    TOP, SCALE = 51, 1.2185
    LEFT = (WIDTH - 960 * SCALE) / 2

    def on_board(x, y):
        return LEFT + x * SCALE, TOP + y * SCALE

    def write(text, *keys):
        machine.send_chars(text, delay=0.03)
        for key in keys:
            machine.send_key(key)
            time.sleep(0.2)

    WORDS = json.loads(run("${python}/bin/python3", "-c", "import json; from ital8_seed_tools.seed import extract; print(json.dumps(extract.wordlist()))"))

    def read_words(count):
        """The words by position, column after column: single digits cannot be read reliably."""
        columns = {8: 2, 24: 4}[count]
        left, top = on_board(48, 150)
        width, bottom = 864 * SCALE / columns, on_board(0, 500)[1]
        found = []
        for scale in (3, 2.4, 4, 2, 3.5):  # a word can be missed: it is looked for again, larger or smaller, before the countdown ends
            for text, x, y in tokens(scale):
                if re.fullmatch(r"[a-z]{3,8}", text) and top < y < bottom and x > left:
                    close = difflib.get_close_matches(text, WORDS, 1, 0.6)
                    if close and not any(abs(x - a) < 40 and abs(y - b) < 20 for a, b, _ in found):  # read twice
                        found.append((x, y, close[0]))
            if len(found) >= count:
                break
        found.sort(key=lambda word: (int((word[0] - left) / width), word[1]))
        assert len(found) == count, found
        return [word for _, _, word in found]

    def scan_code():
        with machine._managed_screenshot() as shot:
            return run("zbarimg", "--quiet", "--raw", shot).decode().strip()

    def plug(name):
        machine.send_monitor_command(f"drive_add 0 id={name},if=none,file={here}/{name}.img,format=raw")
        machine.send_monitor_command(f"device_add usb-storage,id={name},drive={name},removable=on")

    # --- the machine -------------------------------------------------------------

    machine.start()
    machine.wait_for_unit("multi-user.target")
    if machine.execute("test -e /dev/tpmrm0")[0] != 0:
        # On a busy computer the simulated chip can be slower than its driver tolerates.
        print("NOTE: the simulated TPM did not answer in time, connecting it again")
        machine.succeed("echo MSFT0101:00 > /sys/bus/platform/drivers/tpm_tis/bind")

    with subtest("nothing of this computer is used"):
        machine.fail("swapon --show | grep .")
        machine.fail("findmnt --list --noheadings --output SOURCE | grep '^/dev/vd'")
        assert machine.succeed("cat /sys/class/net/e*/operstate").split() == ["down"]
        machine.fail("modprobe iwlwifi")
        machine.fail("modprobe btusb")
        machine.fail("su i8st -c 'sudo true'")
        machine.fail("su i8st -c 'udisksctl mount --no-user-interaction -b /dev/vda'")

    with subtest("the kit works without the program"):
        machine.succeed("su i8st -c 'openssl list -kdf-algorithms | grep ARGON2ID && 7zz i > /dev/null'")
        machine.succeed("su i8st -c 'python3 -c \"import argon2, cryptography, PIL\"'")
        assert machine.succeed("ls /home/i8st/documenti").count(".md") >= 5
        print(machine.succeed("su i8st -c 'i8st-check --vettori'"))
        print("LEVEL available memory:", machine.succeed("free -m"))

    with subtest("every check passes"):
        see("tutti i controlli superati")
        machine.screenshot("01-inizio")

    with subtest("by sea: a new seed, with enough real dice"):
        click("Genera")
        see("mai più debole")
        machine.screenshot("02-scopo")
        go_on()
        see("Due viaggi, due mappe")
        go_on()
        see("quando pesca lo decidi tu")  # the computer draws by itself, its simulated chip only when told to
        go_on()
        see("Hanno pescato in due")
        machine.screenshot("03-mare")
        go_on()
        see("Batti i tasti a caso")
        write("gatto verde slkdj wqoei zmxnc", "ret", "tab")
        machine.screenshot("04-tasti")
        go_on()
        see("Prossima tappa")
        go_on()
        see("Lancia i dadi")
        write("123456" * 16 + "1234")
        see("100 lanci: bastano")
        machine.screenshot("05-dadi")
        go_on()
        see("Le tappe sono finite")
        go_on()

    with subtest("the crossroads: the words are there, and can be checked"):
        see("Bastano i tuoi dadi")
        see("Tastiera: tu · Dadi: tu")
        machine.screenshot("06-bivio")
        click_at(*on_board(300, 166))  # the sign on the left
        see("Le tue parole")
        click("parole", top=BAR)
        see("Si copre da solo")
        machine.screenshot("07-parole")
        shown = read_words(24)
        click("QR", "OR", top=BAR)
        click("numeri", top=BAR - 150, bottom=BAR)
        see("su quattro cifre")
        digits = scan_code()
        assert re.fullmatch(r"\d{96}", digits), digits
        seed = json.loads(run("${python}/bin/python3", "${verify}", "-", "-", digits))
        assert shown == seed["words"], (shown, seed["words"])
        see("Coperto")  # by itself, after a few seconds
        click("QR", "OR", top=BAR)
        click("parole", top=BAR - 150, bottom=BAR)
        see("separate da spazi")
        assert scan_code() == " ".join(seed["words"])
        see("Coperto")  # by itself, after a few seconds
        click("Controlla")
        click("Tutte")
        see("Controllo della trascrizione")
        for word in shown:
            write(word, "ret")
        see("La trascrizione è giusta")
        click("bivio")
        see("hai già guardate")

    with subtest("under the ground: three doors, a file and a map, on two sticks"):
        plug("backup")
        plug("recipe")
        go_on()
        see("Progetta il nascondiglio")
        see("Tre password da scrivere")  # all the doors are already chosen
        machine.screenshot("08-progetto")
        go_on()
        see("Si comincia dal fondo")
        go_on()
        see("Con cosa chiudi la cripta")
        click("consigliata")
        see("La password della cripta")
        click("Scopri")
        see("Si copre da solo")
        password = read_words(8)
        machine.screenshot("09-password")
        go_on()
        see("Il pozzo si è richiuso", timeout=180)
        go_on()
        see("Scegli l'immagine")
        see("RICETTA")
        assert "INTERNO" not in " ".join(t[0] for t in tokens())
        click("BACKUP")
        click("copertura.png")
        machine.screenshot("10-immagine")
        go_on()
        see("Password della parete")
        write("nascosta", "ret")
        write("nascosta", "ret")
        see("Quasi in superficie")
        go_on()
        see("Che botola")
        go_on()
        see("Password della botola")
        write("debole", "ret")
        write("debole", "ret")
        see("Il nascondiglio è finito")
        machine.screenshot("11-nascondiglio")
        go_on()
        see("Dove salvo il file")
        click("BACKUP")
        see("copertura.png")
        go_on()
        see("proprio sopra il tesoro")
        go_on()
        see("Cosa può dire la mappa")
        go_on()
        see("La tua mappa del tesoro")
        see("Qui non c'è una stampante")  # there is no printing system, on purpose: the sheet is saved
        machine.screenshot("12-mappa")
        go_on()
        see("Dove salvo la mappa")
        click("RICETTA")
        time.sleep(1)
        go_on()
        see("Il tesoro è nascosto")

    def dig_up(picture):
        """From the open air to the chest, with the passwords read from the paper."""
        see("Si rifà la strada al contrario")
        go_on()
        see("È un archivio 7z")
        write("debole", "ret")
        see("La porta si è aperta")
        go_on()
        see("Dietro questa immagine")
        write("nascosta", "ret")
        see("La porta si è aperta")
        machine.screenshot(picture)
        go_on()
        see("quella vera")
        write(" ".join(password), "ret")
        see("il forziere è davanti a te", timeout=180)
        go_on()
        see("Il ritorno è riuscito")
        click("QR", "OR", top=BAR)
        click("numeri", top=BAR - 150, bottom=BAR)
        see("su quattro cifre")
        assert scan_code() == digits
        go_on()
        see("Fingerprint della seed, da annotare")

    with subtest("the way back, at once"):
        click("prenderlo")
        dig_up("13-ritorno")
        # A mistaken character is a fault of the reader: the exact text is checked by the interface tests.
        alike = lambda text: difflib.SequenceMatcher(None, text.lower(), seed["fingerprint"]).ratio()
        assert max(alike(token[0]) for token in tokens()) >= 0.75, seed["fingerprint"]
        machine.screenshot("14-fatto")

    with subtest("the way back another day, from the two sticks"):
        go_on()
        see("Cosa vuoi fare")
        click("Recupera")
        see("Scegli il backup")
        click("BACKUP")
        click("backup.7z", "7z")
        go_on()
        see("Hai la mappa del tesoro")
        click("RICETTA")
        click("ricetta.md", "md")  # the name, or what is written on the icon
        go_on()
        dig_up("15-un-altro-giorno")

    with subtest("the same recipe becomes a letter, on another sheet"):
        go_on()
        see("Cosa vuoi fare")
        click("Stampa")
        see("Scegli la ricetta")
        click("RICETTA")
        click("ricetta.md", "md")  # the name, or what is written on the icon
        go_on()
        see("La tua mappa del tesoro")
        click("Lettera")
        click("Letter")  # the other sizes are too short to be read; the name of the file will tell
        time.sleep(1)
        go_on()
        see("Dove salvo il PDF")
        click("RICETTA")
        time.sleep(1)
        go_on()
        see("Salvato")
        machine.screenshot("16-lettera")
        click("Torna")
        see("Cosa vuoi fare")

    with subtest("another terminal, with the offline wallet, while the program is open"):
        machine.send_key("ctrl-alt-f2")
        see("riapre il programma")
        write("wallet", "ret")
        see("Welcome to Sparrow", timeout=180)  # the guide in the terminal names it too
        machine.screenshot("17-wallet")
        machine.send_key("ctrl-alt-f1")
        see("Cosa vuoi fare")

    with subtest("leaving the program leads to the terminal, and back"):
        press(STOP)
        see("riapre il programma")
        machine.screenshot("18-terminale")
        write("i8st", "ret")
        see("Cosa vuoi fare")
        press(STOP)
        see("riapre il programma")
        write("poweroff", "ret")
        machine.wait_for_shutdown()

    with subtest("the files open on another computer, and the disks were not touched"):
        run("mcopy", "-i", here / "backup.img", "::/backup.7z", here / "backup.7z")
        run("mcopy", "-i", here / "recipe.img", "::/ricetta.md", here / "ricetta.md")
        run("mcopy", "-i", here / "recipe.img", "::/ricetta.pdf", here / "ricetta.pdf")
        run("mcopy", "-i", here / "recipe.img", "::/ricetta-lettera-letter.pdf", here / "lettera.pdf")
        for name in ("ricetta.pdf", "lettera.pdf"):
            assert (here / name).read_bytes().startswith(b"%PDF")
        print(run("${python}/bin/python3", "${verify}", here / "backup.7z", here / "ricetta.md", digits,
                  "debole", "nascosta", " ".join(password)).decode())
        for name, digest in untouched.items():
            assert run("sha256sum", here / name).split()[0] == digest, f"{name} changed"
  '';
}
