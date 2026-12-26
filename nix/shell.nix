{ pkgs, package }:

# Everything needed to run the sources directly: PYTHONPATH points to the working tree.
pkgs.mkShell {
  packages = [
    (pkgs.python3.withPackages (ps: package.dependencies ++ [ ps.pytest ps.pytest-xdist ps.pytest-timeout ps.pytest-randomly ps.hypothesis ps.coverage ]))
    pkgs._7zz
    pkgs.ruff
    pkgs.bubblewrap
    pkgs.pyright
    pkgs.nodejs
    pkgs.openssl
    pkgs.strace
    # Interface: type libraries of GTK, and a virtual screen to try it without a desktop.
    pkgs.gobject-introspection
    pkgs.gtk4
    pkgs.xvfb-run
    pkgs.xdotool
    pkgs.imagemagick
    pkgs.poppler-utils  # to read the printed sheets back
    pkgs.zbar  # and the QR codes on the screen
  ];
  env = {
    inherit (package) BIP39_VECTORS;
    I8ST_FONTS = package.fonts;
    I8ST_FONTS_CONF = package.fontsConf;
  };
  shellHook = ''
    export PYTHONPATH="$PWD/src"
    export PYTHONDONTWRITEBYTECODE=1
  '';
}
