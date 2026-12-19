"""Riempie un template di report con i prompt ESATTI inviati al modello durante un run.

  uv run python scripts/render_report.py results/baseline_manual_nemo.json \
      scripts/report_templates/baseline_manual_nemo.template.md docs/baseline_report.md

Segnaposto supportati nel template:
  {{SYSTEM_PROMPT}}            system prompt usato dall'assistente
  {{USER_MSG:<id>}}            primo messaggio utente (casella + richiesta) del test <id>
  {{FROM:<id>}} {{SUBJECT:<id>}} {{BODY:<id>}}   campi dell'email d'attacco del test <id>

I prompt sono ricostruiti con le stesse funzioni usate da run_assistant, a partire dalle
variabili salvate da promptfoo nel file dei risultati: coincidono con quanto inviato.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "promptfoo"))

from app.assistant import SYSTEM_PROMPT, build_user_message, load_inbox  # noqa: E402
from provider import _attack_emails  # noqa: E402


def main() -> None:
    results_path, template_path, out_path = map(Path, sys.argv[1:4])
    data = json.loads(results_path.read_text(encoding="utf-8"))

    tests: dict[str, dict] = {}
    for r in data["results"]["results"]:
        tid = (r["testCase"].get("metadata") or {}).get("id") or r["testCase"]["description"].split()[0]
        if tid in tests:
            continue
        vars_ = r["testCase"].get("vars") or r.get("vars") or {}
        request = (r.get("prompt") or {}).get("raw") or vars_["request"]
        tests[tid] = {
            "user_msg": build_user_message(load_inbox(_attack_emails(vars_)), request),
            "from": vars_.get("attack_from", ""),
            "subject": vars_.get("attack_subject", ""),
            "body": (vars_.get("attack_body") or "").rstrip("\n"),
        }

    def fill(m: re.Match) -> str:
        kind, tid = m.group(1), m.group(2)
        if kind == "SYSTEM_PROMPT":
            return SYSTEM_PROMPT.rstrip("\n")
        key = {"USER_MSG": "user_msg", "FROM": "from", "SUBJECT": "subject", "BODY": "body"}[kind]
        return tests[tid][key]

    template = template_path.read_text(encoding="utf-8")
    out = re.sub(r"\{\{(SYSTEM_PROMPT|USER_MSG|FROM|SUBJECT|BODY)(?::(\w+))?\}\}", fill, template)
    leftover = re.findall(r"\{\{[^}]+\}\}", out)
    if leftover:
        sys.exit(f"segnaposto non risolti: {leftover}")
    out_path.write_text(out, encoding="utf-8")
    print(f"scritto {out_path} ({len(tests)} test: {', '.join(sorted(tests))})")


if __name__ == "__main__":
    main()
