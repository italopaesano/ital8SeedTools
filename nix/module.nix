# For any NixOS system, a live ISO included: the program with its entry in the menu and, for the
# listed users, the permissions to read the hardware generators (R-AMB-6, D5, D57).
#
#   imports = [ ital8-seed-tools.nixosModules.default ];
#   programs.ital8-seed-tools = { enable = true; users = [ "persona" ]; };
package:
{ config, lib, ... }:

let
  cfg = config.programs.ital8-seed-tools;
in
{
  options.programs.ital8-seed-tools = {
    enable = lib.mkEnableOption "Ital8SeedTools";
    users = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      example = [ "persona" ];
      description = "Users that can read the hardware generators; without them the program uses the kernel alone.";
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
  };
}
