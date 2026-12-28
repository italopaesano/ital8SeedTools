{
  description = "Ital8SeedTools: genera, protegge e recupera seed phrase BIP39 offline";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux";
      locked = (builtins.fromJSON (builtins.readFile ./flake.lock)).nodes.nixpkgs.locked;
      pkgs = nixpkgs.legacyPackages.${system};
      package = pkgs.callPackage ./nix/package.nix {
        commit = self.rev or self.dirtyRev or "unknown";
        # Another flake can put its own nixpkgs in place of ours: then our flake.lock says nothing of what has been used.
        lockHash = if nixpkgs.narHash == locked.narHash then builtins.hashFile "sha256" ./flake.lock else "unknown";
      };
      live = import ./nix/live { inherit nixpkgs pkgs system package; };
    in
    {
      packages.${system} = {
        ital8-seed-tools = package;
        default = package;
        # Kept aside, and built only when asked for: see nix/live.
        live = live.image;
        live-test = import ./nix/live/test.nix { inherit nixpkgs pkgs package; iso = live.testing; };
      };

      # The program as one of the tools of another system, a live one above all: see the README. Without flakes there is ./default.nix.
      nixosModules.default = import ./nix/module.nix package;

      devShells.${system} = {
        default = import ./nix/shell.nix { inherit pkgs package; };
        steganalysis = import ./nix/steganalysis.nix { inherit pkgs package; };
      };

      checks.${system} = {
        # Building the package runs the whole test suite.
        inherit package;
        # The hashes of the specifications, and links that lead somewhere.
        documents = pkgs.runCommand "ital8-seed-tools-documents" { nativeBuildInputs = [ pkgs.python3 ]; } ''
          cd ${self} && sha256sum --check --strict SHA256SUMS && python dev/collegamenti.py && touch $out
        '';
        # Rules that find mistakes by reading the code (pyproject.toml).
        lint = pkgs.runCommand "ital8-seed-tools-lint" { nativeBuildInputs = [ pkgs.ruff ]; } ''
          cd ${self} && ruff check --no-cache src tests dev && touch $out
        '';
        # The versions written for people are the ones really used.
        libraries = pkgs.runCommand "ital8-seed-tools-libraries" { nativeBuildInputs = [ pkgs.python3 ]; } ''
          cd ${self} && python dev/librerie.py ${pkgs.writeText "libraries.json" (builtins.toJSON package.libraries)} | tee $out
        '';
        crosscheck = import ./nix/crosscheck.nix { inherit pkgs package; };
        interface = import ./nix/interface.nix { inherit pkgs package; };
        # Virtual machine tests: they need KVM.
        vm-hardware = import ./nix/tests/hardware.nix { inherit pkgs package; };
        vm-printing = import ./nix/tests/printing.nix { inherit pkgs package; };
        vm-inclusion = import ./nix/tests/inclusion.nix { inherit pkgs; };
      };
    };
}
