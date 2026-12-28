# For any NixOS system, a live one above all: the program in the menu, and on the desktop if wanted; for the listed users,
# the permissions to read the hardware generators (R-AMB-6, R-AMB-10, D5, D57). An example is in `example.nix`.
package:
{ config, lib, ... }:

let
  cfg = config.programs.ital8-seed-tools;
  known = lib.filterAttrs (_: user: user.enable) config.users.users;
  missing = lib.subtractLists (lib.attrNames known) cfg.users;
in
{
  options.programs.ital8-seed-tools = {
    enable = lib.mkEnableOption "Ital8SeedTools";
    users = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      example = [ "nixos" ];
      description = "Users that can read the hardware generators; without them the program uses the kernel alone.";
    };
    desktopIcon = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = "Whether to put the program on the desktop of the same users too, besides the menu.";
    };
  };

  config = lib.mkIf cfg.enable {
    environment.systemPackages = [ package ];
    security.tpm2.enable = true; # gives /dev/tpmrm0 to the group `tss`
    services.udev.extraRules = ''
      KERNEL=="hw_random", SUBSYSTEM=="misc", GROUP="i8st-rng", MODE="0440"
    '';
    users.groups = lib.genAttrs [ "i8st-rng" "tss" ] (_: { members = cfg.users; });
    # The USB sticks for backup and recipe are mounted without being root.
    services.udisks2.enable = true;

    # Copied at every start, if it is not there: the home of a live system is new each time. The folder is ready before the first
    # login, and then its name is not translated (xdg-user-dirs). On an installed system it may already have another name, such as
    # « Scrivania »; and whoever takes the icon away finds it again: the option is meant for live systems.
    systemd.tmpfiles.rules = lib.optionals cfg.desktopIcon (lib.concatMap (name:
      let inherit (known.${name}) home group; in [
        "d ${home}/Desktop 0755 ${name} ${group} -"
        "C ${home}/Desktop/it.ital8.SeedTools.desktop 0755 ${name} ${group} - ${package}/share/applications/it.ital8.SeedTools.desktop"
      ]) (lib.intersectLists cfg.users (lib.attrNames known)));

    # A mistake here would only be seen on the running system: the chip closed, and the program that works without it.
    warnings = map (name: "programs.ital8-seed-tools.users: there is no user `${name}`, so nobody gets the permission to read the hardware generators through it") missing;
  };
}
