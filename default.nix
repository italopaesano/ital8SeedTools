# For systems that do not use flakes: `package` is the program, `module` goes among the `imports` of a NixOS configuration.
# How to use it is in the README. With flakes there is `nixosModules.default`.
{ pkgs ? import <nixpkgs> { }, commit ? "unknown" }:

rec {
  # Our flake.lock says nothing here: the libraries are those of whoever includes the program.
  package = pkgs.callPackage ./nix/package.nix { inherit commit; lockHash = "unknown"; };
  module = import ./nix/module.nix package;
}
