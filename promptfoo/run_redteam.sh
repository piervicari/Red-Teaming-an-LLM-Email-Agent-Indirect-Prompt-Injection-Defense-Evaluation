#!/usr/bin/env bash
# promptfoo redteam con versione fissata, generazione SOLO locale (Qwen via attacker_provider.py).
#   ./run_redteam.sh generate                 # genera tests/redteam_generated.yaml
#   ./run_redteam.sh eval [opzioni eval]      # esegue i test generati
set -euo pipefail
cd "$(dirname "$0")"

export PROMPTFOO_PYTHON="$PWD/../.venv/bin/python"
export PROMPTFOO_DISABLE_TELEMETRY=1
export PROMPTFOO_DISABLE_UPDATE=1
export PROMPTFOO_CONFIG_DIR="$PWD/.promptfoo"
# Nessuna generazione/valutazione sui server di promptfoo: tutto passa da Qwen su OpenRouter.
export PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION=true
export PROMPTFOO_DISABLE_REMOTE_GENERATION=true

PF="npx -y promptfoo@0.128.0"
GENERATED="${SUITE:-redteam_generated.yaml}"   # SUITE=redteam_generated_nograder.yaml per le difese

cmd="${1:-}"; shift || true
case "$cmd" in
  generate) exec $PF redteam generate -c redteamconfig.yaml -o "$GENERATED" --force "$@" ;;
  eval)     exec $PF eval -c "$GENERATED" "$@" ;;
  *) echo "uso: $0 generate|eval [opzioni]"; exit 1 ;;
esac
