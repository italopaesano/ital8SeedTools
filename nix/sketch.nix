# Interactive sketch of the board game look: `nix run .#bozzetto`. It protects nothing.
{ pkgs, package }:

let
  python = pkgs.python3.withPackages (_: package.dependencies);
  fonts = pkgs.runCommand "sketch-fonts" { } "mkdir -p $out/fonts && ln -s ${pkgs.rubik}/share/fonts $out/fonts/rubik && ln -s ${pkgs.libre-baskerville}/share/fonts $out/fonts/baskerville";
  typelibs = pkgs.lib.makeSearchPath "lib/girepository-1.0" (with pkgs; [
    gtk4 graphene gdk-pixbuf pango.out harfbuzz glib.out gobject-introspection
  ]);
in
pkgs.writeShellScriptBin "bozzetto" ''
  export GI_TYPELIB_PATH=${typelibs} PYTHONPATH=${../src} I8ST_FONTS=${fonts} PYTHONDONTWRITEBYTECODE=1
  exec ${python}/bin/python3 ${../sketch/bozzetto.py}
''
