# For dev/steganalysis.py: tools to look for what an image hides, and free photographs to look into.
{ pkgs, package }:

pkgs.mkShell {
  packages = [
    (pkgs.python3.withPackages (ps: package.dependencies ++ [ ps.numpy ps.scipy ]))
    pkgs.libjxl  # some of the photographs are JPEG XL
  ];
  env.I8ST_PHOTOS = pkgs.linkFarm "photographs" {
    elementary = pkgs.pantheon.elementary-wallpapers;
    inherit (pkgs) budgie-backgrounds mate-backgrounds;
  };
  shellHook = ''export PYTHONPATH="$PWD/src:$PWD/tests"'';
}
