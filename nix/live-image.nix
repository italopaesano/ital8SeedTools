# Builds the live system into an ISO file. `testing` adds the hooks of the NixOS test driver.
{ nixpkgs, pkgs, system, package }:

let
  build = extraModules: (nixpkgs.lib.nixosSystem {
    inherit system;
    specialArgs = { inherit package; };
    modules = [ ./live.nix ] ++ extraModules;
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
