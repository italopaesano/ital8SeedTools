# A bootable image of our own, with this program alone. Kept as it is, and not developed (R-AMB-7): the program is meant to be one of
# the tools of somebody else's live system, see `../module.nix`. It still builds, and its test still runs, when asked for:
#
#   nix build .#live         the image
#   nix build .#live-test    the image started, used from the beginning to the end, and turned off; it needs KVM
#
# `testing` adds the hooks of the NixOS test driver.
{ nixpkgs, pkgs, system, package }:

let
  build = extraModules: (nixpkgs.lib.nixosSystem {
    inherit system;
    specialArgs = { inherit package; };
    modules = [ ./system.nix ] ++ extraModules;
  }).config.system.build.isoImage;
  iso = build [ ];
in
{
  inherit iso;
  testing = build [ "${nixpkgs}/nixos/modules/testing/test-instrumentation.nix" ];
  image = pkgs.runCommand "ital8-seed-tools-live-${package.version}" { } ''
    mkdir $out && cd $out
    ln -s ${iso}/iso/*.iso .
    sha256sum *.iso > SHA256SUMS
  '';
}
