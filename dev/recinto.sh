#!/usr/bin/env bash
# Esegue un comando in un recinto: vede solo il Nix store e questo progetto, in sola lettura, e una casa vuota.
# Niente rete, niente chiavette, niente dischi, niente servizi: qualunque cosa faccia, il computer vero non se ne accorge.
# Uso, dentro `nix develop`: dev/recinto.sh COMANDO...        (I8ST_SHOTS: cartella vera dove lasciare le schermate)
set -euo pipefail
cd "$(dirname "$0")/.."
legami=(--ro-bind /nix/store /nix/store --ro-bind "$PWD" /progetto)
if [ -n "${I8ST_SHOTS:-}" ]; then
  mkdir -p "$I8ST_SHOTS"
  legami+=(--bind "$I8ST_SHOTS" /schermate --setenv I8ST_SHOTS /schermate)
fi
exec bwrap --unshare-all --die-with-parent --new-session --clearenv \
  --setenv PATH "$PATH" --setenv HOME /casa --setenv PYTHONPATH /progetto/src --setenv PYTHONDONTWRITEBYTECODE 1 \
  --setenv GI_TYPELIB_PATH "${GI_TYPELIB_PATH:-}" --setenv XDG_DATA_DIRS "${XDG_DATA_DIRS:-}" --setenv BIP39_VECTORS "${BIP39_VECTORS:-}" \
  --setenv I8ST_FONTS "${I8ST_FONTS:-}" --setenv I8ST_FONTS_CONF "${I8ST_FONTS_CONF:-}" --setenv FONTCONFIG_FILE "${I8ST_FONTS_CONF:-}" \
  --setenv I8ST_VIRTUAL_SCREEN 1 --setenv I8ST_DEEP "${I8ST_DEEP:-}" --setenv CUPS_SERVER localhost:1 --setenv LANG C.UTF-8 --setenv TERM xterm \
  --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --dir /casa --dir /etc --symlink "$(readlink -f "$(command -v sh)")" /bin/sh \
  "${legami[@]}" --chdir /progetto "$@"
