#!/usr/bin/env bash
# Le prove dell'interfaccia, su schermi virtuali e nel recinto (dev/recinto.sh): non toccano né lo schermo né i dischi veri.
# Uso: dev/interfaccia.sh [NOMI...]     senza nomi: tutte, a gruppi insieme. Le schermate restano in $I8ST_SHOTS, se c'è.
set -uo pipefail
cd "$(dirname "$0")/.."
[ -n "${IN_NIX_SHELL:-}" ] || exec nix develop --command "$0" "$@"
prova() { dev/recinto.sh xvfb-run -a -s '-screen 0 1100x820x24' python -m pytest -p no:cacheprovider -p no:randomly -W ignore -q --basetemp /tmp/prove tests/test_gui.py -k "$1" 2>&1; }
if [ $# -gt 0 ]; then
  prova "$(printf ' or %s' "$@" | cut -c5-)"
  exit
fi
esiti=$(mktemp -d); trap 'rm -rf "$esiti"' EXIT
mapfile -t nomi < <(python - <<'PY'
import sys; sys.path.insert(0, "tests")
from test_gui import MONKEYS, NAMES
print("\n".join([*(f"test_scenario[{n}]" for n in NAMES), *(f"test_monkey[{n}]" for n in MONKEYS)]))
PY
)
for nome in "${nomi[@]}"; do
  while [ "$(jobs -rp | wc -l)" -ge "${INSIEME:-8}" ]; do wait -n || true; done
  { prova "$nome" > "$esiti/$nome" 2>&1; true; } &
done
wait
cd "$esiti"; passate=$(grep -l "100%" -- * | xargs -d '\n' grep -L "^FAILED" | wc -l)
for nome in *; do if ! grep -q "100%" "$nome" || grep -q "^FAILED" "$nome"; then echo "=== $nome"; grep -vE "ontconfig|MESA|Widget reports" "$nome" | tail -25; fi; done
echo "passate $passate su ${#nomi[@]}"; [ "$passate" -eq "${#nomi[@]}" ]
