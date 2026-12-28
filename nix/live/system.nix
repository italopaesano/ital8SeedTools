# Live system for generation and recovery (§4.4): starts straight into the program, and leaves it
# to a terminal. No network, no swap, no internal disk: everything it writes stays in memory.
{ lib, pkgs, modulesPath, package, ... }:

let
  user = "i8st";
  keyboard = "it";

  # Tools for the manual procedure: it must work without the program (C11).
  python = pkgs.python3.withPackages (ps: [ ps.argon2-cffi ps.cryptography ps.pillow ]);
  # Without a desktop, `cage` gives the whole screen to one program and ends with it. Ctrl+Alt+F2
  # opens another terminal in the meantime.
  alone = name: program: pkgs.writeShellScriptBin name "exec ${lib.getExe pkgs.cage} -s -- ${lib.getExe program}";
  guide = pkgs.writeText "guide" ''

    Ital8SeedTools

      i8st               riapre il programma
      wallet             wallet offline (Sparrow), per controllare parole e fingerprint
      poweroff           spegne il computer e cancella la memoria

    Per il recupero manuale, senza il programma:

      documenti/         procedura di recupero, specifica del formato, vettori di prova
      7zz, openssl, python3 (con argon2, cryptography e pillow)
      i8st-show, i8st-wrap, i8st-unwrap, …   comandi del programma (--help)
      udisksctl mount -b /dev/sdX1           monta una chiavetta

  '';

  # Without its firmware a graphics card can leave the screen black. None for the radios.
  graphicsFirmware = pkgs.runCommand "graphics-firmware" { } ''
    mkdir -p $out/lib/firmware && cd ${pkgs.linux-firmware}/lib/firmware
    cp -a amdgpu radeon i915 xe nvidia $out/lib/firmware/
  '';
in
{
  imports = [
    "${modulesPath}/installer/cd-dvd/iso-image.nix"
    "${modulesPath}/profiles/all-hardware.nix"
    (import ../module.nix package)
  ];

  image.baseName = lib.mkForce "ital8-seed-tools-${package.version}-live";
  isoImage = {
    volumeID = "I8ST_LIVE";
    makeEfiBootable = true;
    makeUsbBootable = true;
    squashfsCompression = "zstd -Xcompression-level 15";
    appendToMenuLabel = " - Ital8SeedTools";
  };
  boot.loader.timeout = lib.mkForce 3;

  # --- nothing leaves the machine -------------------------------------------
  networking = {
    hostName = "i8st";
    useDHCP = false;
    wireless.enable = false;
  };
  services.timesyncd.enable = false;
  # Not even when another module asks for them: no Wi-Fi and no Bluetooth driver can load.
  boot.extraModprobeConfig = lib.concatMapStrings (module: "install ${module} ${pkgs.coreutils}/bin/false\n") [
    "cfg80211" "mac80211" "bluetooth"
  ];

  hardware.enableRedistributableFirmware = lib.mkForce false;
  hardware.firmware = lib.mkForce [ graphicsFirmware ];

  # --- nothing stays on the machine -----------------------------------------
  swapDevices = lib.mkForce [ ];
  boot.kernelParams = [
    "systemd.gpt_auto=0" # no partition or swap found on the disks is ever activated
    "noresume"
    "init_on_alloc=1" # memory is cleared when it is given and when it is returned
    "init_on_free=1"
    "quiet"
  ];
  systemd.coredump.enable = false;
  systemd.targets = lib.genAttrs [ "sleep" "suspend" "hibernate" "hybrid-sleep" ] (_: { enable = false; });

  # --- one normal user, no way to become root -------------------------------
  users = {
    mutableUsers = false;
    allowNoPasswordLogin = true;
    users.${user}.isNormalUser = true;
  };
  security.sudo.enable = false;

  # --- the program first, then a terminal -----------------------------------
  # USB sticks are mounted only on request; UDisks refuses internal disks to a normal user.
  programs.ital8-seed-tools = { enable = true; users = [ user ]; };
  services.getty = { autologinUser = user; helpLine = ""; };
  users.motdFile = guide;
  hardware.graphics.enable = true;
  security.polkit.enable = true;

  environment = {
    systemPackages = [ pkgs._7zz pkgs.openssl python (alone "i8st" package) (alone "wallet" pkgs.sparrow) ];
    sessionVariables = { WLR_RENDERER = "pixman"; XKB_DEFAULT_LAYOUT = keyboard; };
    # At the first login the program starts by itself; closing it leads to the terminal (D51).
    loginShellInit = ''
      if [ "$(tty)" = /dev/tty1 ] && [ -z "$I8ST_STARTED" ]; then
        export I8ST_STARTED=1 I8ST_LOG="$XDG_RUNTIME_DIR/i8st.log"
        if i8st 2> "$I8ST_LOG"; then clear; cat ${guide}
        else clear; cat ${guide}; echo "  Il programma si è chiuso con un errore: vedi $I8ST_LOG"; fi
      fi
    '';
    etc."xdg/ital8-seed-tools/settings.toml".text = ''
      [stego]
      min_pixels = 0
    '';
    etc."ital8-seed-tools/documenti".source = lib.fileset.toSource {
      root = ../../docs;
      fileset = lib.fileset.fileFilter (file: file.hasExt "md" && lib.hasPrefix "0" file.name) ../../docs;
    };
    # The shell of the manual procedure must not keep the commands (step 4).
    variables.HISTFILE = "";
  };
  systemd.tmpfiles.rules = [ "L /home/${user}/documenti - - - - /etc/ital8-seed-tools/documenti" ];

  i18n.defaultLocale = "it_IT.UTF-8";
  console.keyMap = keyboard;
  fonts.packages = [ pkgs.dejavu_fonts ];

  # --- a smaller system -------------------------------------------------------
  nix.enable = false;
  system.switch.enable = false;
  documentation.enable = false;
  programs.command-not-found.enable = false;
  boot.enableContainers = false;
  xdg.portal.enable = lib.mkForce false;

  system.stateVersion = "26.11";
}
