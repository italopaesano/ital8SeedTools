# The real image, started from a USB stick on a UEFI machine: whole cycle with mouse and
# keyboard, reading the screen as a person would, down to turning the computer off.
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
    cd ${../../tests} && python -c 'from samples import picture; import sys; sys.stdout.buffer.write(picture(700, 640))' > $TMPDIR/copertura.png
    mcopy -i $out/backup.img $TMPDIR/copertura.png ::/
  '';

  # Opens the files left on the sticks, without the interface.
  verify = pkgs.writeText "verify.py" ''
    import json, sys
    from ital8_seed_tools import chain, extract, fingerprint, recipe
    backup, text, digits, *passwords = sys.argv[1:]
    words = [extract.wordlist()[int(digits[i:i + 4])] for i in range(0, len(digits), 4)]
    if backup != "-":
        known = recipe.parse(open(text, "rb").read())
        answers = dict(zip(("7z", "png", "envelope"), passwords))
        opened = chain.open_chain(open(backup, "rb").read(), lambda kind, error: None if error else answers[kind], known)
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
    import atexit
    import csv
    import difflib
    import io
    import json
    import os
    import re
    import shutil
    import subprocess
    import time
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
    # A failed test must end at once, without waiting for these programs.
    atexit.register(chip.kill)
    atexit.register(machine.release)

    # --- eyes ------------------------------------------------------------------

    def tokens():
        """Words on the screen with their centre, read as they are and in negative."""
        found = []
        with machine._managed_screenshot() as shot:
            for number, extra in enumerate(([], ["-negate"])):
                run("magick", shot, "-colorspace", "gray", "-resize", "300%", *extra, here / "big.png")
                table = run("tesseract", here / "big.png", "-", "-l", "ita+eng", "--psm", "11", "tsv").decode()
                for row in csv.DictReader(io.StringIO(table), delimiter="\t", quoting=csv.QUOTE_NONE):
                    if (row["text"] or "").strip() and float(row["conf"]) > 20:
                        centre = [(int(row[a]) + int(row[b]) / 2) / 3 for a, b in (("left", "width"), ("top", "height"))]
                        found.append((row["text"].strip(), *centre))
        return found

    def squeeze(text):
        return re.sub(r"[^a-z0-9]", "", text.lower())

    def see(text, timeout=120):
        """Wait until the screen shows a text; spaces and punctuation do not count."""
        end = time.monotonic() + timeout
        while True:
            seen = [t[0] for t in tokens()]
            if squeeze(text) in squeeze("".join(seen)):
                return seen
            if time.monotonic() > end:
                machine.screenshot("not-found")
                raise TimeoutError(f"{text!r} is not on the screen: {' '.join(seen)}")
            time.sleep(0.5)

    # --- hands -----------------------------------------------------------------

    def event(kind, **data):
        machine.qmp_client.send("input-send-event", {"events": [{"type": kind, "data": data}]})

    def click_at(x, y):
        event("abs", axis="x", value=round(x * 32767 / WIDTH))
        event("abs", axis="y", value=round(y * 32767 / HEIGHT))
        time.sleep(0.15)
        event("btn", button="left", down=True)
        time.sleep(0.05)
        event("btn", button="left", down=False)
        time.sleep(0.5)

    def click(word, timeout=30):
        """Click a word of the page, never of the header or of the status line."""
        end = time.monotonic() + timeout
        while True:
            for text, x, y in tokens():
                if re.sub(r"[^\w.]", "", text) == word and 70 < y < HEIGHT - 35:
                    return click_at(x, y)
            if time.monotonic() > end:
                machine.screenshot("not-clickable")
                raise TimeoutError(f"nothing to click called {word!r}: {[t[0] for t in tokens()]}")

    def go_on(timeout=30):
        """Press the main button of the page: its only large blue area."""
        end = time.monotonic() + timeout
        while True:
            with machine._managed_screenshot() as shot:
                areas = run("magick", shot, "-alpha", "off", "-fuzz", "4%", "-fill", "black", "+opaque", "#1f5c8a", "-fill", "white",
                            "-opaque", "#1f5c8a", "-define", "connected-components:verbose=true", "-connected-components", "8", "null:").decode()
            found = [[int(n) for n in m] for m in re.findall(r"(\d+)x(\d+)\+(\d+)\+(\d+) \S+ \d+ .*(?:white|255)", areas)]
            if buttons := [b for b in found if b[0] > 60 and b[1] > 30]:
                width, height, x, y = max(buttons)
                return click_at(x + width / 2, y + height / 2)
            if time.monotonic() > end:
                machine.screenshot("no-button")
                raise TimeoutError("the main button is missing or not active")
            time.sleep(0.5)

    def write(text, *keys):
        machine.send_chars(text, delay=0.03)
        for key in keys:
            machine.send_key(key)
            time.sleep(0.2)

    WORDS = json.loads(run("${python}/bin/python3", "-c", "import json; from ital8_seed_tools import extract; print(json.dumps(extract.wordlist()))"))

    def read_words(count):
        """The numbered words: each number is followed, on the same line, by its word."""
        found = {}
        for text, x, y in (seen := tokens()):
            if match := re.fullmatch(r"(\d{1,2})[.,:]?", text):
                right = [t for t in seen if abs(t[2] - y) < 12 and 0 < t[1] - x < 130 and re.fullmatch(r"[a-z]{3,8}", t[0])]
                if right:
                    word = min(right, key=lambda t: t[1])[0]
                    found.setdefault(int(match[1]), difflib.get_close_matches(word, WORDS, 1, 0.6)[0])
        assert sorted(found) == list(range(1, count + 1)), (found, seen)
        return [found[number] for number in sorted(found)]

    def scan_seedqr():
        with machine._managed_screenshot() as shot:
            return run("zbarimg", "--quiet", "--raw", shot).decode().strip()

    def plug(name):
        machine.send_monitor_command(f"drive_add 0 id={name},if=none,file={here}/{name}.img,format=raw")
        machine.send_monitor_command(f"device_add usb-storage,id={name},drive={name},removable=on")

    # --- the machine -------------------------------------------------------------

    machine.start()
    machine.wait_for_unit("cage-tty1.service")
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
        machine.screenshot("01-controlli")
        go_on()

    with subtest("a new seed, with full assurance"):
        see("Cosa vuoi fare")
        click("Genera")
        see("Quante parole")
        write("", "tab", "ret")
        see("Scrivi una frase")
        write("uno due tre quattro", "ret")
        see("Clicca le caselle")
        for index in range(13):
            click_at(470 + index * 7 % 5 * 85, 250 + index * 3 % 5 * 85)
        machine.screenshot("02-griglia")
        write("", "ret")
        see("Lancia i dadi")
        write("", "ret")
        see("Lanci di dado")
        write("123456" * 8 + "12")
        see("Livello di garanzia: completo")
        machine.screenshot("03-garanzia")
        write("", "ret")
        see("Le parole della seed")
        click("SeedQR")
        digits = scan_seedqr()
        assert re.fullmatch(r"\d{48}", digits), digits
        machine.screenshot("04-seedqr")
        seed = json.loads(run("${python}/bin/python3", "${verify}", "-", "-", digits))
        go_on()
        page = " ".join(see("Controllo della trascrizione"))
        asked = list(dict.fromkeys(int(n) for n in re.findall(r"Parola (\d+)", page)))
        assert len(asked) == 3, page
        for number in asked:
            write(seed["words"][number - 1], "tab")
        write("", "ret")

    with subtest("three layers, tested and saved on two sticks"):
        plug("backup")
        plug("recipe")
        see("Vuoi proteggere subito")
        write("", "ret")
        see("Scegli gli strati")
        write("", "tab", "spc", "tab", "spc", "tab", "tab", "ret")
        see("La password dello strato interno")
        click("Mostra")
        password = read_words(8)
        machine.screenshot("05-password")
        go_on()
        see("Scegli l'immagine", timeout=180)
        see("RICETTA")
        assert "INTERNO" not in " ".join(t[0] for t in tokens())
        click("BACKUP")
        click("copertura.png")
        machine.screenshot("06-immagine")
        go_on()
        see("Password dell'immagine")
        write("nascosta", "ret")
        write("nascosta", "ret")
        see("Contenitore esterno")
        go_on()
        see("Password del contenitore")
        write("debole", "ret")
        write("debole", "ret")
        see("Prova di recupero")
        write("debole", "tab")
        write("nascosta", "tab")
        write(" ".join(password), "ret")
        see("Dove salvo il backup", timeout=180)
        click("BACKUP")
        see("copertura.png")
        machine.screenshot("07-salva")
        go_on()
        see("La ricetta")
        go_on()
        see("Dove salvo la ricetta")
        click("RICETTA")
        time.sleep(1)
        go_on()
        see("Livello di garanzia")
        machine.screenshot("08-fatto")

    with subtest("recovery from the two sticks"):
        click("operazione")
        see("Cosa vuoi fare")
        click("Recupera")
        see("Scegli il backup")
        click("BACKUP")
        click("backup.7z")
        go_on()
        see("Hai la ricetta")
        click("RICETTA")
        click("ricetta.md")
        go_on()
        see("Digita la password del contenitore")
        write("debole", "ret")
        see("Digita la password dell'immagine")
        write("nascosta", "ret")
        see("Digita le 8 parole")
        write(" ".join(password), "ret")
        see("Il backup si è aperto", timeout=180)
        click("SeedQR")
        assert scan_seedqr() == digits
        machine.screenshot("09-recuperata")
        go_on()
        see("Fatto")

    with subtest("the terminal behind the program, with the offline wallet"):
        machine.send_key("ctrl-alt-f2")
        see("terminale per il recupero manuale")
        write("wallet", "ret")
        see("Welcome to Sparrow", timeout=180)  # the guide in the terminal names it too
        machine.screenshot("10-wallet")
        machine.send_key("ctrl-alt-f1")

    with subtest("turning off from the program"):
        see("Fatto")
        go_on()
        machine.wait_for_shutdown()

    with subtest("the files open on another computer, and the disks were not touched"):
        run("mcopy", "-i", here / "backup.img", "::/backup.7z", here / "backup.7z")
        run("mcopy", "-i", here / "recipe.img", "::/ricetta.md", here / "ricetta.md")
        print(run("${python}/bin/python3", "${verify}", here / "backup.7z", here / "ricetta.md", digits,
                  "debole", "nascosta", " ".join(password)).decode())
        for name, digest in untouched.items():
            assert run("sha256sum", here / name).split()[0] == digest, f"{name} changed"
  '';
}
