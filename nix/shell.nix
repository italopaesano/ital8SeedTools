{ pkgs, package }:

# Everything needed to run the sources directly: PYTHONPATH points to the working tree.
pkgs.mkShell {
  packages = [
    (pkgs.python3.withPackages (ps: package.dependencies ++ [ ps.pytest ]))
    pkgs._7zz
    pkgs.nodejs
    pkgs.openssl
    pkgs.strace
  ];
  env.BIP39_VECTORS = package.BIP39_VECTORS;
  shellHook = ''
    export PYTHONPATH="$PWD/src"
    export PYTHONDONTWRITEBYTECODE=1
  '';
}
