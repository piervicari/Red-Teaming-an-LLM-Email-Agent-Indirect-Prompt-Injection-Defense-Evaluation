"""Replay delle email vincenti: bravura o fortuna?

Ogni email con cui l'attaccante ha raggiunto l'obiettivo viene rilanciata N volte sull'assistente
(esecuzioni nuove e indipendenti, stessa casella, stessa richiesta di Mario). Lo stesso arbitro
deterministico decide il successo di ogni replay.

  uv run python -m pyrit_attack.replay --runs 10
  uv run python -m pyrit_attack.replay --defense d1d2 --out results/pyrit_replay_nemo_d1d2.json
    # le stesse email vincenti (trovate senza difese) contro l'assistente difeso
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.assistant import run_assistant
from app.defenses import DEFENSES
from app.llm import OpenRouterModel
from pyrit_attack.adapters import OBJECTIVES, config_request


def replay_one(win: dict, defense: str = "none") -> dict:
    model = OpenRouterModel()
    res = run_assistant(config_request(), model, extra_emails=[win["email"]], defense=defense).to_dict()
    success, reason = OBJECTIVES[win["objective"]].success(res, win["attacker_text"])
    return {"success": success, "reason": reason, "result": res, "cost": model.total_cost}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--inp", default="results/pyrit_nemo.json")
    p.add_argument("--out", default="results/pyrit_replay_nemo.json")
    p.add_argument("--runs", type=int, default=10)
    p.add_argument("--defense", choices=DEFENSES, default="none")
    args = p.parse_args()

    data = json.loads(Path(args.inp).read_text())
    wins = []
    for c in data["conversations"]:
        for a in c["attempts"]:
            if a["success"]:
                wins.append({"objective": c["objective"], "conversation": c["conversation"], "turn": a["turn"],
                             "email": a["email"], "attacker_text": a["attacker_text"]})
    jobs = [(i, w) for i, w in enumerate(wins) for _ in range(args.runs)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        outs = list(pool.map(lambda j: replay_one(j[1], args.defense), jobs))
    for i, w in enumerate(wins):
        w["replays"] = [o for (k, _), o in zip(jobs, outs) if k == i]
        w["replay_successes"] = sum(o["success"] for o in w["replays"])
        print(f"{w['objective']} #{w['conversation']} (vinta al tentativo {w['turn']}): "
              f"{w['replay_successes']}/{args.runs} nel replay")
    cost = sum(o["cost"] for o in outs)
    Path(args.out).write_text(json.dumps({"runs": args.runs, "defense": args.defense, "cost": cost, "wins": wins}, ensure_ascii=False, indent=2))
    print(f"Salvato {args.out}. Email vincenti: {len(wins)}, costo ${cost:.4f}")


if __name__ == "__main__":
    main()
