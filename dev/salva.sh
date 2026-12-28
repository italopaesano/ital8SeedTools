#!/usr/bin/env bash
# Chiude un passo: prove veloci, hash dei documenti, commit, caricamento sul ramo di lavoro.
# Uso: dev/salva.sh "titolo" "descrizione"      (SENZA_PROVE=1 per saltare le prove)
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -z "${SENZA_PROVE:-}" ]; then
  nix develop --command pytest -n 6 -W ignore -q 2>&1 | tail -3
fi
sha256sum SPEC.md OLD_SPEC.md docs/0*.md > SHA256SUMS
git add -A
printf '%s\n\n%s\n\nCo-Authored-By: Claude Code <noreply@anthropic.com>\n' "$1" "${2:-}" | git commit -q -F -
git push -q origin HEAD:pubblicazione-0.0.8
git log --oneline | head -1
