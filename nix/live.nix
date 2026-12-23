# Live system for generation and recovery (§4.4): starts straight into the program,
# with no network, no swap and no internal disk. Everything it writes stays in memory.
{ lib, pkgs, modulesPath, package, ... }:

let
  user = "i8st";
  keyboard = "it";

  # Tools for the manual procedure: it must work without the program (C11).
  python = pkgs.python3.withPackages (ps: [ ps.argon2-cffi ps.cryptography ps.pillow ]);
  wallet = pkgs.writeShellScriptBin "wallet" ''
    exec ${lib.getExe pkgs.cage} -s -- ${lib.getExe pkgs.sparrow}
  '';
  guide = ''

    Ital8SeedTools: terminale per il recupero manuale.

      documenti/         procedura di recupero, specifica del formato, vettori di prova
      7zz, openssl, python3 (con argon2, cryptography e pillow)
      i8st-show, i8st-wrap, i8st-unwrap, …   comandi del programma (--help)
      udisksctl mount -b /dev/sdX1           monta una chiavetta
      wallet             wallet offline (Sparrow), per controllare parole e fingerprint

    Ctrl+Alt+F1 torna al programma. « poweroff » spegne e cancella la memoria.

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
    ./modules/hardware-access.nix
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
  # USB sticks are mounted only on request; UDisks refuses internal disks to a normal user.
  services.udisks2.enable = true;

  # --- one normal user, no way to become root -------------------------------
  users = {
    mutableUsers = false;
    allowNoPasswordLogin = true;
    users.${user} = { isNormalUser = true; extraGroups = [ "i8st-rng" "tss" ]; };
  };
  security.sudo.enable = false;

  # --- the program, and a terminal behind it --------------------------------
  services.cage = {
    enable = true;
    inherit user;
    program = lib.getExe package;
    extraArguments = [ "-s" ]; # Ctrl+Alt+F2 opens the terminal
    environment = { WLR_RENDERER = "pixman"; XKB_DEFAULT_LAYOUT = keyboard; };
  };
  systemd.services.cage-tty1.serviceConfig.Restart = "always";
  services.getty = { autologinUser = user; helpLine = ""; };
  users.motd = guide;

  environment = {
    systemPackages = [ package pkgs._7zz pkgs.openssl python wallet ];
    etc."xdg/ital8-seed-tools/settings.toml".text = ''
      [stego]
      min_pixels = 0
    '';
    etc."ital8-seed-tools/documenti".source = lib.fileset.toSource {
      root = ../docs;
      fileset = lib.fileset.fileFilter (file: file.hasExt "md") ../docs;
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
