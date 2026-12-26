# Sources, environment checks and USB sticks on a real kernel, with a simulated TPM.
{ pkgs, package }:

let
  python = pkgs.python3.withPackages (_: [ (pkgs.python3Packages.toPythonModule package) ]);
  probe = pkgs.writeText "probe.py" ''
    import json, sys
    from ital8_seed_tools.seed import sources
    from ital8_seed_tools.system import envcheck
    preferred = sys.argv[1] if len(sys.argv) > 1 else sources.detect()
    reading = sources.read_hardware(preferred)
    print(json.dumps({"detected": sources.detect(), "used": reading.source, "bytes": len(reading.data),
                      "checks": {c.name: [c.ok, c.detail] for c in envcheck.run()}}))
  '';
  sticks = pkgs.writeText "sticks.py" ''
    import os, time
    from ital8_seed_tools.system import envcheck, outfile
    from ital8_seed_tools.gui import removable
    while not (found := removable.sticks()):
        time.sleep(1)
    [stick] = found
    folder = removable.mount(stick)
    outfile.create(folder + "/prova", b"dati")
    disks = [c.detail for c in envcheck.run() if c.name == "disks"][0]
    removable.unmount(stick)
    print(stick.label, folder, os.path.ismount(folder), folder in disks, file=open("/run/probe/result", "w"))
  '';
  session = pkgs.writeShellScript "session" ''
    export GI_TYPELIB_PATH=${pkgs.lib.makeSearchPath "lib/girepository-1.0" [ pkgs.gtk4 pkgs.glib.out pkgs.gobject-introspection pkgs.pango.out ]}
    ${python}/bin/python3 ${sticks} 2> /run/probe/errors || echo failed > /run/probe/result
    sleep infinity
  '';
  image = pkgs.runCommand "stick.img" { nativeBuildInputs = [ pkgs.dosfstools ]; } ''
    truncate -s 64M $out && mkfs.vfat -n BACKUP $out
  '';
in
pkgs.testers.runNixOSTest {
  name = "ital8-seed-tools-hardware";

  nodes.machine = {
    imports = [ (import ../module.nix package) ];
    programs.ital8-seed-tools = { enable = true; users = [ "anna" ]; };
    virtualisation = { tpm.enable = true; emptyDiskImages = [ 64 ]; };
    users.users.anna.isNormalUser = true;
    users.users.bruno.isNormalUser = true;
    systemd.tmpfiles.rules = [ "d /run/probe 0777" ];
    services.cage = {
      enable = true;
      user = "anna";
      program = "${session}";
      environment = { WLR_RENDERER = "pixman"; WLR_LIBINPUT_NO_DEVICES = "1"; };
    };
  };

  testScript = ''
    import json
    import shutil

    def probe(user, preferred=""):
        return json.loads(machine.succeed(f"su {user} -c '${python}/bin/python3 ${probe} {preferred}'"))

    machine.wait_for_unit("multi-user.target")
    current = "/sys/class/misc/hw_random/rng_current"

    with subtest("the generator registered in the kernel comes first"):
        assert probe("anna")["used"] == "hwrng", probe("anna")
    with subtest("without permissions only the kernel is left"):
        result = probe("bruno")
        assert (result["detected"], result["used"]) == ("kernel", "kernel"), result
        assert result["checks"]["chip-denied"] == [False, ""], result  # it is there, but closed to him
    with subtest("without a registered generator the TPM is read directly"):
        machine.succeed(f"echo none > {current}")
        result = probe("anna")
        assert (result["detected"], result["used"], result["bytes"]) == ("tpm", "tpm", 32), result
        assert result["checks"]["chip"][0] is True, result  # as with AMD processors: one way is enough
    with subtest("a source that fails while reading leaves the place to the next"):
        assert probe("anna", "hwrng")["used"] == "tpm"
        machine.succeed("chmod 000 /dev/tpmrm0")
        assert probe("anna", "hwrng")["used"] == "kernel"
    with subtest("the command that the program suggests really opens the chip to a user"):
        machine.succeed("chmod 660 /dev/tpmrm0")
        assert probe("bruno")["detected"] == "kernel"
        machine.succeed("${pkgs.acl}/bin/setfacl -m u:bruno:rw /dev/tpmrm0")
        result = probe("bruno")
        assert (result["detected"], result["used"], result["checks"]["chip"][0]) == ("tpm", "tpm", True), result

    with subtest("network"):
        assert probe("anna")["checks"]["network"][0] is False
        machine.succeed("systemctl stop dhcpcd || true; for i in /sys/class/net/*; do ip link set $(basename $i) down || true; done")
        assert probe("anna")["checks"]["network"] == [True, ""]
    with subtest("swap"):
        assert probe("anna")["checks"]["swap"][0] is True
        machine.succeed("dd if=/dev/zero of=/swapfile bs=1M count=8 && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile")
        assert probe("anna")["checks"]["swap"] == [False, "/swapfile"]
        machine.succeed("swapoff /swapfile")
    with subtest("internal disks"):
        machine.succeed("mkfs.ext4 -L INTERNO /dev/vdb && mkdir /interno && mount /dev/vdb /interno")
        assert "/interno" in probe("anna")["checks"]["disks"][1]
        machine.succeed("umount /interno")
        assert "/interno" not in probe("anna")["checks"]["disks"][1]

    with subtest("a USB stick is mounted, written and unmounted by a normal user"):
        shutil.copy("${image}", machine.state_dir / "stick.img")
        (machine.state_dir / "stick.img").chmod(0o600)
        machine.send_monitor_command(f"drive_add 0 id=stick,if=none,file={machine.state_dir}/stick.img,format=raw")
        machine.send_monitor_command("device_add usb-storage,id=stick,drive=stick,removable=on")
        machine.wait_until_succeeds("test -s /run/probe/result", timeout=240)
        result = machine.succeed("cat /run/probe/result /run/probe/errors").split()
        assert result == ["BACKUP", "/run/media/anna/BACKUP", "False", "False"], result
  '';
}
