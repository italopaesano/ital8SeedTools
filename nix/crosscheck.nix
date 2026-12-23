# The two implementations against each other: vectors, and backups in both directions.
{ pkgs, package }:

let
  python = pkgs.python3.withPackages (_: [ (pkgs.python3Packages.toPythonModule package) ]);
  modules = pkgs.importNpmLock.buildNodeModules { npmRoot = ../crosscheck; inherit (pkgs) nodejs; };
in
pkgs.runCommand "ital8-seed-tools-crosscheck" { nativeBuildInputs = [ python pkgs.nodejs pkgs._7zz ]; } ''
  cp -r ${../crosscheck} node && chmod -R u+w node && ln -s ${modules}/node_modules node/node_modules
  cp -r ${../tests} tests && cp -r ${../vectors} vectors && mkdir work
  cd tests && python crosscheck_files.py ../node ../work | tee $out
''
