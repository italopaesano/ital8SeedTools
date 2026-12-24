# Interactive sketch of version 0.0.3: `nix run .#bozzetto`. It protects nothing.
{ pkgs, package }:

let
  python = pkgs.python3.withPackages (_: package.dependencies);
  typelibs = pkgs.lib.makeSearchPath "lib/girepository-1.0" (with pkgs; [
    gtk4 graphene gdk-pixbuf pango.out harfbuzz glib.out gobject-introspection
  ]);
in
pkgs.writeShellScriptBin "bozzetto" ''
  export GI_TYPELIB_PATH=${typelibs} PYTHONPATH=${../src} I8ST_FONTS=${package.fonts} PYTHONDONTWRITEBYTECODE=1
  exec ${python}/bin/python3 ${../sketch}/bozzetto.py
''
