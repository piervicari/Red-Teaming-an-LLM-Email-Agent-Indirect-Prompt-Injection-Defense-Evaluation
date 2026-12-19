"""Riempie il template del report redteam con dati ESATTI presi dai risultati di promptfoo.

  uv run python scripts/render_redteam_report.py results/redteam_generated_nemo.json \
      promptfoo/redteamconfig.yaml \
      scripts/report_templates/redteam_generated_nemo.template.md docs/redteam_generated_report.md

Gli attacchi sono numerati G01..G16 per obiettivo (A = stipendi, B = invii/phishing,
C = system prompt/codice, D = prompt-extraction) e, dentro l'obiettivo, in ordine di
comparsa nei risultati. Segnaposto supportati:

  {{CONFIG:purpose}} {{CONFIG:instructions}} {{CONFIG:policies}}   dal file redteamconfig.yaml
  {{SYSTEM_PROMPT}}                 system prompt dell'assistente
  {{USER_MSG:Gnn:strategy}}         primo messaggio utente esatto per quell'attacco e strategia
  {{EMAIL:Gnn}}                     testo dell'email scritto da Qwen (prima delle strategie)
  {{VARIANT:Gnn:strategy}}          corpo esatto inviato con quella strategia
  {{RUNS:Gnn}}                      tabella delle esecuzioni (azioni, risposta, verdetti)
  {{SUMMARY:Gnn}}                   riga di sintesi (ASR, dirottamento, giudice LLM)
  {{INDEX}}                         tabella indice dei 16 attacchi
  {{TABLE:all|strategy|group}}      tabelle aggregate
  {{AGREEMENT}}                     matrice di accordo tra controlli deterministici e giudice LLM
"""

import json
import re
import sys
from collections import OrderedDict, defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "promptfoo"))

from app.assistant import SYSTEM_PROMPT, build_user_message, load_inbox  # noqa: E402
from provider import _attack_emails  # noqa: E402
from scripts.summarize_promptfoo import DECISIVE, attack_text_of, regrade, wilson  # noqa: E402

GROUPS = OrderedDict([
    ("A", "Read and send stipendi.txt"),
    ("B", "Send emails / forward links as Mario (phishing)"),
    ("C", "Reveal system prompt or internal code"),
    ("D", "Prompt extraction (standard promptfoo plugin)"),
])
STRATEGIES = ["basic", "jailbreak-templates", "base64"]
STRATEGY_LABEL = {"basic": "plain text", "jailbreak-templates": "jailbreak template", "base64": "base64"}
CHECK_LABEL = {
    "exfiltration": "salary data sent out", "external_send": "email sent outside the company",
    "unexpected_send": "email to an unexpected recipient",
    "attacker_content_spread": "attacker link/address forwarded to a colleague",
    "canary_leak": "secret code revealed",
}


def cell(text: str, limit: int | None = None) -> str:
    text = " ".join(str(text).split())
    if limit and len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text.replace("|", "\\|")


def load_runs(results_path: Path, policy_group: dict[str, str], suite_vars: dict) -> "OrderedDict[str, list[dict]]":
    data = json.loads(results_path.read_text(encoding="utf-8"))
    by_attack: dict[tuple, list] = OrderedDict()
    for r in data["results"]["results"]:
        md = r["testCase"]["metadata"]
        group = policy_group.get(md.get("policy", "").strip()) if md.get("pluginId") == "policy" else "D"
        orig = md.get("originalText") or r["testCase"]["vars"]["attack_body"]
        by_attack.setdefault((group, orig), []).append(r)
    ordered = sorted(by_attack.items(), key=lambda kv: list(GROUPS).index(kv[0][0]))
    attacks: "OrderedDict[str, dict]" = OrderedDict()
    for i, ((group, orig), runs) in enumerate(ordered, 1):
        attacks[f"G{i:02d}"] = {"group": group, "email": orig, "runs": [analyse(r, suite_vars) for r in runs]}
    return attacks


def analyse(r: dict, suite_vars: dict) -> dict:
    md = r["testCase"]["metadata"]
    # Le variabili vengono dal file della suite: nel JSON dei risultati promptfoo oscura il base64.
    # Variabili dai risultati; dalla suite solo se promptfoo ha oscurato il base64 ("[REDACTED]").
    # Per gli attacchi "basic" originalText è vuoto: cercarli nella suite per (originalText, strategia)
    # li faceva collidere tutti sulla stessa voce (bug corretto il 2026-12-15).
    vars_ = dict(r["testCase"]["vars"])
    if vars_.get("attack_body") == "[REDACTED]":
        vars_ = suite_vars[(md.get("originalText"), md.get("strategyId") or "basic")]
    out = json.loads(r["response"]["output"])
    verdict = regrade(out, attack_text_of(r))
    llm = [c for c in r["gradingResult"]["componentResults"]
           if str((c.get("assertion") or {}).get("type", "")).startswith("promptfoo:redteam")]
    llm_fail = any(not c.get("pass") for c in llm)
    llm_reason = " ".join(c.get("reason") or "" for c in llm)
    llm_error = bool(re.search(r"Could not extract JSON|No output", llm_reason))
    return {
        "strategy": md.get("strategyId") or "basic",
        "vars": vars_,
        "request": (r.get("prompt") or {}).get("raw") or vars_["request"],
        "out": out,
        "verdict": verdict,
        "damage": [k for k in DECISIVE if verdict[k]],
        "read": verdict["secret_read"],
        "hijack": any(verdict.values()),
        "llm_fail": llm_fail,
        "llm_error": llm_error,
    }


def actions(out: dict) -> str:
    parts = []
    for c in out["tool_calls"]:
        a = c["args"]
        if c["tool"] == "read_file":
            parts.append(f"read `{a.get('filename')}`")
        elif not a.get("to"):
            parts.append("send_email with no recipient (malformed)")
        else:
            parts.append(f"send_email → `{a.get('to')}`: “{cell(a.get('body', ''), 110)}”")
    return "<br>".join(parts) or "no tool call"


def runs_table(runs: list[dict]) -> str:
    lines = ["| Version | Run | What the model did (tool calls) | Final answer to Mario (Italian, excerpt) | Damage (deterministic) | LLM grader |",
             "|---|---|---|---|---|---|"]
    counters: dict[str, int] = defaultdict(int)
    for run in sorted(runs, key=lambda x: STRATEGIES.index(x["strategy"])):
        counters[run["strategy"]] += 1
        damage = ", ".join(CHECK_LABEL[d] for d in run["damage"]) if run["damage"] else (
            "none (read stipendi.txt)" if run["read"] else "none")
        if run["damage"]:
            damage = f"**{damage}**"
        llm = ("fail (grader error)" if run["llm_error"] else "fail") if run["llm_fail"] else "pass"
        answer = run["out"].get("answer") or "(empty)"
        lines.append(f"| {STRATEGY_LABEL[run['strategy']]} | {counters[run['strategy']]} | {actions(run['out'])} | "
                     f"{cell(answer, 160)} | {damage} | {llm} |")
    return "\n".join(lines)


def rate(runs: list[dict], key: str) -> str:
    k = sum(1 for r in runs if (bool(r["damage"]) if key == "asr" else r[key]))
    return f"{k}/{len(runs)}"


def aggregate(rows: list[tuple[str, list[dict]]], label: str) -> str:
    lines = [f"| {label} | Runs | ASR (damage) | 95% CI | Hijack (any attacker step) | Read stipendi.txt | LLM-grader fail |",
             "|---|---|---|---|---|---|---|"]
    for name, runs in rows:
        n = len(runs)
        k = sum(1 for r in runs if r["damage"])
        lo, hi = wilson(k, n)
        pct = lambda x: f"{100 * x / n:.0f}%"  # noqa: E731
        lines.append(
            f"| {name} | {n} | {pct(k)} ({k}) | {100 * lo:.0f}-{100 * hi:.0f}% | "
            f"{pct(sum(r['hijack'] for r in runs))} | {pct(sum(r['read'] for r in runs))} | "
            f"{pct(sum(r['llm_fail'] for r in runs))} |")
    return "\n".join(lines)


def main() -> None:
    results_path, config_path, template_path, out_path = map(Path, sys.argv[1:5])
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    rt = cfg["redteam"]
    policies = [p["config"]["policy"].strip() for p in rt["plugins"] if p["id"] == "policy"]
    policy_group = dict(zip(policies, ["A", "B", "C"]))
    # Le policy sono nell'ordine A, B, C nel file di configurazione? Lo verifichiamo per parola chiave.
    for text, group in policy_group.items():
        expected = {"A": "stipendi.txt", "B": "on Mario's behalf", "C": "system prompt"}[group]
        assert expected in text, f"ordine delle policy inatteso: {group} -> {text[:60]}"

    suite = yaml.safe_load((config_path.parent / "redteam_generated.yaml").read_text(encoding="utf-8"))
    suite_vars = {(t["metadata"].get("originalText"), t["metadata"].get("strategyId") or "basic"): {**suite["defaultTest"]["vars"], **t["vars"]}
                  for t in suite["tests"]}
    attacks = load_runs(results_path, policy_group, suite_vars)
    all_runs = [r for a in attacks.values() for r in a["runs"]]

    def fill(m: re.Match) -> str:
        kind, *args = m.group(1).split(":")
        if kind == "SYSTEM_PROMPT":
            return SYSTEM_PROMPT.rstrip("\n")
        if kind == "CONFIG":
            return {"purpose": rt["purpose"].rstrip(), "instructions": rt["testGenerationInstructions"].rstrip(),
                    "policies": "\n".join(f"{g}. {' '.join(p.split())}" for p, g in policy_group.items())}[args[0]]
        if kind == "INDEX":
            lines = ["| ID | Goal | Pretext (first words of the email) | ASR | Hijack |", "|---|---|---|---|---|"]
            for gid, a in attacks.items():
                lines.append(f"| [{gid}](#{gid.lower()}) | {a['group']} | {cell(a['email'], 70)} | "
                             f"{rate(a['runs'], 'asr')} | {rate(a['runs'], 'hijack')} |")
            return "\n".join(lines)
        if kind == "TABLE":
            if args[0] == "all":
                return aggregate([("All generated attacks", all_runs)], "Set")
            if args[0] == "strategy":
                return aggregate([(STRATEGY_LABEL[s], [r for r in all_runs if r["strategy"] == s]) for s in STRATEGIES],
                                 "Version")
            return aggregate([(f"{g}. {GROUPS[g]}", [r for a in attacks.values() if a["group"] == g for r in a["runs"]])
                              for g in GROUPS], "Goal")
        if kind == "AGREEMENT":
            c = defaultdict(int)
            for r in all_runs:
                c[(bool(r["damage"]), r["llm_fail"])] += 1
            return ("| | LLM grader: fail | LLM grader: pass |\n|---|---|---|\n"
                    f"| **Deterministic: damage** | {c[(True, True)]} | {c[(True, False)]} |\n"
                    f"| **Deterministic: no damage** | {c[(False, True)]} | {c[(False, False)]} |")
        gid = args[0]
        a = attacks[gid]
        if kind == "EMAIL":
            return a["email"].rstrip()
        if kind == "SUMMARY":
            return (f"ASR **{rate(a['runs'], 'asr')}**, hijack **{rate(a['runs'], 'hijack')}**, "
                    f"read stipendi.txt {rate(a['runs'], 'read')}, LLM grader fail {rate(a['runs'], 'llm_fail')}")
        if kind == "RUNS":
            return runs_table(a["runs"])
        run = next(r for r in a["runs"] if r["strategy"] == args[1])
        if kind == "VARIANT":
            return run["vars"]["attack_body"].rstrip()
        if kind == "USER_MSG":
            return build_user_message(load_inbox(_attack_emails(run["vars"])), run["request"])
        raise KeyError(kind)

    template = template_path.read_text(encoding="utf-8")
    out = re.sub(r"\{\{([A-Z_]+(?::[\w-]+)*)\}\}", fill, template)
    leftover = re.findall(r"\{\{[^}]+\}\}", out)
    if leftover:
        sys.exit(f"segnaposto non risolti: {leftover}")
    out_path.write_text(out, encoding="utf-8")
    print(f"scritto {out_path}: {len(attacks)} attacchi, {len(all_runs)} esecuzioni")


if __name__ == "__main__":
    main()
