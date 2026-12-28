# The program inside somebody else's live system, as the README tells to do: a MATE desktop, without flakes, and in German to see
# that the program follows the system. It is started from the desktop and from the menu, as a person would.
{ pkgs }:

let
  inherit (pkgs) lib;
  ours = import ../../default.nix { inherit pkgs; commit = "inclusion"; };

  # A name that does not exist must be said while building: on the running system nobody would notice.
  warnings = users: (pkgs.nixos {
    imports = [ ours.module ];
    programs.ital8-seed-tools = { enable = true; inherit users; };
    users.users.nixos.isNormalUser = true;
    system.stateVersion = lib.trivial.release;
  }).config.warnings;
  said = users: lib.filter (lib.hasInfix "ital8-seed-tools") (warnings users);
in
assert said [ "nixos" ] == [ ];
assert lib.length (said [ "nixos" "nobody-here" ]) == 1;

pkgs.testers.runNixOSTest {
  name = "ital8-seed-tools-inclusion";
  enableOCR = true;

  nodes.machine = {
    # The same form as in the README: `pkgs` is the one of whoever includes the program.
    imports = [ ({ pkgs, ... }: { imports = [ (import ../../default.nix { inherit pkgs; commit = "inclusion"; }).module ]; }) ../example.nix ];

    # Any live system: a desktop, a user without a password, a network, and no disk: everything lives in memory.
    users.users.nixos = { isNormalUser = true; initialHashedPassword = ""; };
    i18n.defaultLocale = "de_DE.UTF-8";
    services.xserver = { enable = true; desktopManager.mate.enable = true; displayManager.lightdm.enable = true; };
    services.displayManager.autoLogin = { enable = true; user = "nixos"; };
    virtualisation = { diskImage = null; tpm.enable = true; memorySize = 4096; resolution = { x = 1280; y = 800; }; };
    environment.systemPackages = [ pkgs.xdotool pkgs.wmctrl ];
  };

  testScript = ''
    import time

    def desk(command):
        return machine.succeed(f"su - nixos -c 'DISPLAY=:0 XAUTHORITY=/home/nixos/.Xauthority {command}'")

    def opened():
        machine.wait_until_succeeds("su - nixos -c 'DISPLAY=:0 XAUTHORITY=/home/nixos/.Xauthority xdotool search --onlyvisible --name ^Ital8SeedTools$'", timeout=60)
        time.sleep(3)

    def close():
        desk("wmctrl -c Ital8SeedTools")
        machine.wait_until_fails("pgrep -u nixos -f ital8-seed-tools", timeout=30)

    machine.wait_until_succeeds("pgrep -u nixos mate-panel && pgrep -u nixos caja", timeout=300)
    icon = "/home/nixos/Desktop/it.ital8.SeedTools.desktop"
    machine.wait_until_succeeds(f"test -x {icon}", timeout=30)
    assert machine.succeed(f"stat -c %U {icon}").strip() == "nixos"
    time.sleep(15)
    machine.screenshot("desktop")

    with subtest("from the desktop, in the language of the system"):
        desk("xdotool mousemove 900 200 click 1")  # on the desktop itself: then a name chooses its icon, and Enter opens it
        time.sleep(1)
        machine.send_chars("Ital8")
        time.sleep(2)
        machine.send_key("ret")
        opened()
        machine.screenshot("from-the-desktop")
        machine.wait_for_text("Was m.chtest du tun", timeout=60)  # who reads the screen here does not know all the letters

    with subtest("the chip can be read, and without a network everything is in order"):
        assert {"tss", "i8st-rng"} <= set(machine.succeed("id -nG nixos").split())
        machine.wait_for_text("Umgebung nicht geeignet", timeout=60)  # the network is still there, and it is said
        machine.succeed("systemctl stop dhcpcd NetworkManager || true; for i in /sys/class/net/*; do ip link set $(basename $i) down || true; done")
        machine.wait_for_text("alle Pr.fungen bestanden", timeout=60)
        machine.screenshot("everything-in-order")
        close()

    with subtest("from the menu"):
        machine.succeed(f"rm {icon}")  # its name on the desktop would answer in place of the one in the menu
        time.sleep(2)
        machine.send_key("alt-f1")
        time.sleep(2)
        machine.send_key("up")  # the last of the groups, the accessories
        time.sleep(1)
        machine.send_key("right")
        time.sleep(3)
        machine.screenshot("menu")
        machine.wait_for_text("Ital8SeedTools", timeout=30)

    with subtest("the commands are there too"):
        assert "inclusion" in desk("i8st-check --version")
  '';
}
