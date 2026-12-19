#!/usr/bin/env bash
# Esegue la suite promptfoo con versione fissata e il Python dell'ambiente del progetto.
# Gli argomenti vengono passati a "promptfoo eval", es.:
#   ./run_eval.sh --filter-providers mock
#   ./run_eval.sh --filter-providers nemo --repeat 10 --no-cache -o ../results/baseline_manual.json
set -euo pipefail
cd "$(dirname "$0")"

export PROMPTFOO_PYTHON="$PWD/../.venv/bin/python"
export PROMPTFOO_DISABLE_TELEMETRY=1      # nessun dato d'uso inviato a promptfoo
export PROMPTFOO_DISABLE_UPDATE=1
export PROMPTFOO_CONFIG_DIR="$PWD/.promptfoo"   # database dei risultati locale al progetto

exec npx -y promptfoo@0.128.0 eval -c promptfooconfig.yaml "$@"
