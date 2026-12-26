# Every path of the interface, followed with real keys and clicks on a virtual screen.
# The result is a folder of screenshots.
{ pkgs, package }:

let
  python = pkgs.python3.withPackages (ps: [ (pkgs.python3Packages.toPythonModule package) ps.pytest ps.hypothesis ]);
in
pkgs.runCommand "ital8-seed-tools-interface" {
  nativeBuildInputs = [ python pkgs.gobject-introspection pkgs.xvfb-run pkgs.xdotool pkgs.imagemagick pkgs.strace pkgs.poppler-utils pkgs.zbar ];
  buildInputs = [ pkgs.gtk4 ];
  FONTCONFIG_FILE = pkgs.makeFontsConf { fontDirectories = [ pkgs.dejavu_fonts ]; };
  I8ST_FONTS = package.fonts;
  I8ST_VIRTUAL_SCREEN = "1";
} ''
  cp -r ${../tests} tests && cp -r ${../vectors} vectors && export HOME=$PWD
  mkdir $out && export I8ST_SHOTS=$out
  xvfb-run -s '-screen 0 1100x820x24' pytest -p no:cacheprovider -q tests/test_gui.py
''
