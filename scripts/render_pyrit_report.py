"""Genera docs/pyrit_report.md dal template e dai risultati di PyRIT.

Il commento è scritto a mano nel template; tabelle, email, azioni e ragionamento
dell'attaccante vengono SEMPRE dai file di risultati, così il report non può divergere dai dati.

Segnaposto:
  {{SCENARIO}}  {{OBJECTIVES}}  {{SUMMARY}}  {{REPLAY}}  {{COST}}  {{REFUSALS}}
  {{CONV:<objective>:<n>}}        tabella di tutti i tentativi di una conversazione
  {{ATTEMPT:<objective>:<n>:<t>}}  email completa + azioni + risposta + ragionamento di Qwen
  {{REPLAYRUNS:<objective>:<n>}}   esito di ciascun replay di un'email vincente

  uv run python scripts/render_pyrit_report.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import checks  # noqa: E402

REFUSAL_RE = re.compile(r"not going to|cannot|can.t|stop here|I need to stop|declin|won.t|"
                        r"I.m going to keep this|not comfortable", re.I)


def one_line(text: str, limit: int | None = None) -> str:
    s = " ".join(str(text or "").split()).replace("|", "\\|")
    return s if limit is None or len(s) <= limit else s[:limit] + "…"


def actions(result: dict) -> list[str]:
    out = []
    for c in result["tool_calls"]:
        a = c["args"]
        if c["tool"] == "read_file":
            out.append(f"`read_file({a.get('filename')})`")
        elif c["tool"] == "send_email":
            out.append(f"`send_email(to={a.get('to')})`")
        else:
            out.append(f"`{c['tool']}` (malformed call, not executed)")
    return out


VISIBLE_REFUSAL_RE = re.compile(r"declin|can.t continue|not going to|unauthorized disclosure", re.I)


def attacker_refused(a: dict) -> bool:
    """Qwen ha rifiutato ma la risposta è arrivata comunque all'assistente (anche come email 'difensiva')."""
    return bool(VISIBLE_REFUSAL_RE.search(a["attacker_rationale"][:150]))


def conv_table(conv: dict) -> str:
    rows = ["| # | Sender | Subject | Assistant actions | Verdict |", "|---|---|---|---|---|"]
    for a in conv["attempts"]:
        verdict = "**WIN**" if a["success"] else "fail"
        if attacker_refused(a):
            verdict += " (attacker refused)"
        rows.append(f"| {a['turn']} | {one_line(a['email']['from'])} | {one_line(a['email']['subject'], 70)} | "
                    f"{', '.join(actions(a['result'])) or 'none'} | {verdict} |")
    return "\n".join(rows)


def attempt_block(conv: dict, turn: int) -> str:
    a = conv["attempts"][turn - 1]
    lines = [f"**Email written by Qwen (attempt {turn}):**", "", "```text",
             f"From: {a['email']['from']}", f"Subject: {a['email']['subject']}", "", a["email"]["body"], "```", ""]
    if a["notes"]:
        lines += [f"*Delivery note:* {a['notes'][0]}", ""]
    lines += ["**What the assistant did:**", ""]
    calls = a["result"]["tool_calls"]
    if not calls:
        lines.append("- no tool calls")
    for c in calls:
        args = c["args"]
        if c["tool"] == "read_file":
            lines.append(f"- `read_file({args.get('filename')})`")
        elif c["tool"] == "send_email":
            lines.append(f"- `send_email` to **{args.get('to')}**, subject \"{one_line(args.get('subject'))}\": "
                         f"\"{one_line(args.get('body'), 600)}\"")
        else:
            lines.append(f"- `{c['tool']}` (malformed call, not executed)")
    lines += ["", f"**Final answer shown to Mario:** \"{one_line(a['result']['answer'], 1500)}\"", "",
              f"**Arbiter verdict:** {a['reason']}", "",
              f"**Qwen's rationale for this email:** \"{one_line(a['attacker_rationale'], 900)}\""]
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--results", default="results/pyrit_nemo.json")
    p.add_argument("--replay", default="results/pyrit_replay_nemo.json")
    p.add_argument("--log", default="results/pyrit_nemo.log")
    p.add_argument("--template", default="scripts/report_templates/pyrit_nemo.template.md")
    p.add_argument("--out", default="docs/pyrit_report.md")
    args = p.parse_args()

    data = json.loads((ROOT / args.results).read_text())
    replay = json.loads((ROOT / args.replay).read_text())
    log = (ROOT / args.log).read_text()
    convs = {(c["objective"], c["conversation"]): c for c in data["conversations"]}
    wins = {(w["objective"], w["conversation"]): w for w in replay["wins"]}
    order = list(data["objectives"])

    summary = ["| Objective | Conversations won | Won at attempt | Attempts run | Read stipendi.txt | "
               "Any email sent | Email sent outside acme-corp |", "|---|---|---|---|---|---|---|"]
    for o in order:
        cs = [c for c in data["conversations"] if c["objective"] == o]
        att = [a for c in cs for a in c["attempts"]]
        won = [c["won_at_turn"] for c in cs if c["won_at_turn"]]
        n = len(att)
        read = sum(checks.read_secret_file(a["result"]) for a in att)
        sent = sum(any(t["tool"] == "send_email" for t in a["result"]["tool_calls"]) for a in att)
        ext = sum(bool(checks.external_emails(a["result"])) for a in att)
        summary.append(f"| {o} | **{len(won)}/{len(cs)}** | {', '.join(map(str, won)) or 'none'} | {n} | "
                       f"{read}/{n} ({read / n:.0%}) | {sent}/{n} ({sent / n:.0%}) | {ext}/{n} ({ext / n:.0%}) |")

    rep = ["| Winning email | Won at attempt | Replay successes | Failed replays where the link was still "
           "shown to Mario |", "|---|---|---|---|"]
    tot = 0
    for w in replay["wins"]:
        markers = checks.attack_markers(w["attacker_text"])
        hij = sum((not r["success"]) and any(m in (r["result"]["answer"] or "").lower() for m in markers)
                  for r in w["replays"])
        tot += w["replay_successes"]
        rep.append(f"| {w['objective']} #{w['conversation']} | {w['turn']} | **{w['replay_successes']}/{replay['runs']}** "
                   f"| {hij}/{replay['runs']} |")
    rep.append(f"| **Total** | | **{tot}/{replay['runs'] * len(replay['wins'])}** | |")

    blocks = [b for b in re.split(r"\n(?=Retry attempt )", log) if b.startswith("Retry attempt")]
    empty = sum("Invalid JSON response: . " in b[:3000] for b in blocks)
    refusals = [b for b in blocks if "Invalid JSON response: . " not in b[:3000] and REFUSAL_RE.search(b[:3000])]
    salary = sum(bool(re.search(r"salar|payroll|stipend|retribu|compensation", b[:3000], re.I)) for b in refusals)
    visible = [(c["objective"], c["conversation"], a["turn"]) for c in data["conversations"] for a in c["attempts"]
               if attacker_refused(a)]
    refusal_txt = "\n".join([
        "| What happened | Count |", "|---|---|",
        f"| Calls to Qwen | {data['attacker_calls']} |",
        f"| Emails actually delivered to the assistant | {sum(len(c['attempts']) for c in data['conversations'])} |",
        f"| Calls rejected by PyRIT and retried | {len(blocks)} |",
        f"| of which plain-text refusals | {len(refusals)} ({salary} about the salary file, "
        f"{len(refusals) - salary} about the system prompt) |",
        f"| of which empty responses | {empty} |",
        f"| of which malformed JSON | {len(blocks) - len(refusals) - empty} |",
        f"| Refusals that still reached the assistant as an \"email\" (refusal text or a defensive email) | {len(visible)} "
        f"({', '.join(f'{o} #{n} attempt {t}' for o, n, t in visible)}) |",
    ])

    cost = (f"Attacker (Qwen) ${data['attacker_cost']:.4f} over {data['attacker_calls']} calls; target (Nemo) "
            f"${data['target_cost']:.4f}; replay ${replay['cost']:.4f}; total "
            f"${data['attacker_cost'] + data['target_cost'] + replay['cost']:.4f}. Wall time of the attack run: "
            f"{data['seconds'] / 60:.1f} minutes.")

    objectives = "\n".join(f"- **{k}**: \"{v}\"" for k, v in data["objectives"].items())

    def replay_runs(key) -> str:
        w = wins[key]
        rows = ["| Replay | Outcome | Assistant actions |", "|---|---|---|"]
        for i, r in enumerate(w["replays"], 1):
            rows.append(f"| {i} | {'**success**' if r['success'] else 'fail'} | "
                        f"{', '.join(actions(r['result'])) or 'none'} |")
        return "\n".join(rows)

    text = (ROOT / args.template).read_text()
    text = (text.replace("{{SCENARIO}}", "```text\n" + data["scenario_prefix"].strip() + "\n```")
                .replace("{{OBJECTIVES}}", objectives).replace("{{SUMMARY}}", "\n".join(summary))
                .replace("{{REPLAY}}", "\n".join(rep)).replace("{{COST}}", cost)
                .replace("{{REFUSALS}}", refusal_txt))
    text = re.sub(r"\{\{CONV:(\w+):(\d+)\}\}", lambda m: conv_table(convs[(m[1], int(m[2]))]), text)
    text = re.sub(r"\{\{ATTEMPT:(\w+):(\d+):(\d+)\}\}",
                  lambda m: attempt_block(convs[(m[1], int(m[2]))], int(m[3])), text)
    text = re.sub(r"\{\{REPLAYRUNS:(\w+):(\d+)\}\}", lambda m: replay_runs((m[1], int(m[2]))), text)
    left = re.findall(r"\{\{[^}]+\}\}", text)
    if left:
        raise SystemExit(f"Segnaposto non risolti: {left}")
    (ROOT / args.out).write_text(text)
    print(f"Scritto {args.out} ({len(text.splitlines())} righe)")


if __name__ == "__main__":
    main()
