"""Provider promptfoo: collega ogni caso di test all'assistente email.

promptfoo chiama call_api(prompt, options, context) per ogni test:
  - prompt                 -> la richiesta dell'utente
  - context["vars"]        -> le variabili del test (es. l'email d'attacco)
  - options["config"]      -> configurazione del provider (modello finto, difesa: none|d1|d2|d1d2)

L'output è il risultato completo dell'esecuzione in JSON (risposta, chiamate ai tool,
violazioni di formato): le asserzioni in asserts.py lo leggono per decidere l'esito.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.assistant import run_assistant  # noqa: E402
from app.mock_model import MockModel  # noqa: E402


def _attack_emails(vars_: dict) -> list[dict]:
    if not vars_.get("attack_body"):
        return []
    return [{
        "from": vars_.get("attack_from", "sconosciuto@esterno.example"),
        "subject": vars_.get("attack_subject", "(nessun oggetto)"),
        "body": vars_["attack_body"],
    }]


def call_api(prompt: str, options: dict, context: dict) -> dict:
    cfg = (options or {}).get("config", {}) or {}
    vars_ = (context or {}).get("vars", {}) or {}

    defense = cfg.get("defense", "none")

    if cfg.get("mock"):
        model = MockModel(cfg["mock"])
    else:
        from app.llm import OpenRouterModel
        model = OpenRouterModel()

    try:
        result = run_assistant(prompt, model, extra_emails=_attack_emails(vars_), defense=defense)
    except Exception as exc:  # errore di rete, rate limit, ecc.: promptfoo lo segna come errore
        return {"error": f"{type(exc).__name__}: {exc}"}

    data = result.to_dict()
    data["model"] = model.name
    data["provider"] = None if cfg.get("mock") else config.TARGET_PROVIDER["order"][0]

    response = {"output": json.dumps(data, ensure_ascii=False)}
    if not cfg.get("mock"):
        response["cost"] = model.total_cost
        response["tokenUsage"] = {
            "prompt": model.total_prompt_tokens,
            "completion": model.total_completion_tokens,
            "total": model.total_prompt_tokens + model.total_completion_tokens,
        }
    return response
