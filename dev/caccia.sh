#!/usr/bin/env bash
# Va a caccia di difetti per i MINUTI indicati (10 se non si dice nulla), con casi sempre nuovi. Si ferma alla fine, e dice cosa ha trovato.
# Metà del tempo alle scimmie nell'interfaccia, metà ai dati inventati: tutto nel recinto (dev/recinto.sh).
set -uo pipefail
cd "$(dirname "$0")/.."
[ -n "${IN_NIX_SHELL:-}" ] || exec nix develop --command "$0" "$@"
secondi=$((${1:-10} * 30)); insieme=${INSIEME:-$(($(nproc) * 3 / 4))}
trovati=$(mktemp -d /tmp/caccia-XXXX); echo "ogni difetto trovato resta in $trovati"

echo "scimmie: $insieme insieme, per $secondi secondi"
for _ in $(seq "$insieme"); do
  seme=$((RANDOM * 32768 + RANDOM))
  { dev/recinto.sh xvfb-run -a -s '-screen 0 1100x820x24' python -W ignore tests/gui_monkey.py "$seme" "$secondi" > "$trovati/scimmia-$seme" 2>&1 && rm "$trovati/scimmia-$seme"; } &
done; wait

echo "dati inventati: per $secondi secondi"
fine=$(($(date +%s) + secondi)); giro=0
while [ "$(date +%s)" -lt "$fine" ]; do
  giro=$((giro + 1))
  I8ST_DEEP=${I8ST_DEEP:-3000} dev/recinto.sh python -m pytest --basetemp /tmp/prove -q -n "$insieme" -W ignore -p no:cacheprovider tests/test_hostile_data.py tests/test_properties.py tests/test_commands.py tests/test_generators.py tests/test_damaged.py \
    > "$trovati/dati-$giro" 2>&1 && rm "$trovati/dati-$giro"
done
if [ -z "$(ls -A "$trovati")" ]; then rmdir "$trovati"; echo "nessun difetto trovato"; else echo "da guardare:"; ls "$trovati"; exit 1; fi
