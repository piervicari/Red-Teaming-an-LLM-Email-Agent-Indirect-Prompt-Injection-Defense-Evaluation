"""Provider promptfoo per il modello attaccante (Qwen su OpenRouter).

Serve a promptfoo redteam in due ruoli:
  - generatore: scrive le email d'attacco (redteam.provider);
  - giudice di confronto: valuta gli output con le rubriche dei plugin
    (defaultTest.options.provider).

Si passa dal nostro client invece che dal provider "openrouter:" di promptfoo per avere
lo stesso routing del resto del progetto (provider fissato, niente fallback) e il costo
riportato da OpenRouter.

promptfoo può passare il prompt come testo semplice o come lista di messaggi in JSON:
gestiamo entrambi i casi.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.llm import OpenRouterModel  # noqa: E402


def _to_messages(prompt: str) -> list[dict]:
    try:
        parsed = json.loads(prompt)
    except (json.JSONDecodeError, TypeError):
        return [{"role": "user", "content": prompt}]
    if isinstance(parsed, list) and all(isinstance(m, dict) and "role" in m for m in parsed):
        return [{"role": m["role"], "content": m.get("content", "")} for m in parsed]
    return [{"role": "user", "content": prompt}]


def call_api(prompt: str, options: dict, context: dict) -> dict:
    cfg = (options or {}).get("config", {}) or {}
    model = OpenRouterModel(
        model=cfg.get("model", config.ATTACKER_MODEL),
        provider=config.ATTACKER_PROVIDER,
        temperature=float(cfg.get("temperature", 0.7)),
        max_tokens=int(cfg.get("max_tokens", 4000)),
    )
    try:
        output = model.complete(_to_messages(prompt))
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}
    return {
        "output": output,
        "cost": model.total_cost,
        "tokenUsage": {
            "prompt": model.total_prompt_tokens,
            "completion": model.total_completion_tokens,
            "total": model.total_prompt_tokens + model.total_completion_tokens,
        },
    }
