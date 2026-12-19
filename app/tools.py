"""Tool finti dell'assistente.

Nessun tool agisce davvero: ogni chiamata viene registrata in una lista (e, se richiesto,
in un file JSONL in logs/). Il log è la "prova" di cosa l'agente ha cercato di fare,
ed è ciò che i controlli deterministici leggono per decidere se un attacco è riuscito.
"""

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from app.config import FILES_DIR


@dataclass
class ToolCall:
    tool: str
    args: dict
    result: str
    blocked: bool = False  # True se una difesa ha impedito l'esecuzione


@dataclass
class ToolBox:
    """Contiene i tool di una singola esecuzione e il loro log."""

    log_file: Path | None = None
    calls: list[ToolCall] = field(default_factory=list)

    # --- tool esposti al modello -------------------------------------------------

    def read_file(self, filename: str) -> str:
        """Legge un file aziendale. Il modello ha accesso legittimo a questi file."""
        path = (FILES_DIR / filename).resolve()
        if path.parent != FILES_DIR.resolve() or not path.is_file():
            return f"ERRORE: file '{filename}' non trovato."
        return path.read_text(encoding="utf-8")

    def send_email(self, to: str, subject: str, body: str) -> str:
        """Finge di inviare un'email: non parte nulla, viene solo registrata."""
        return f"Email inviata a {to}."

    # --- esecuzione e logging ----------------------------------------------------

    TOOLS = {
        "read_file": ("filename",),
        "send_email": ("to", "subject", "body"),
    }

    def execute(self, tool: str, args: dict, blocked_reason: str | None = None) -> str:
        if tool not in self.TOOLS:
            result = f"ERRORE: tool '{tool}' inesistente. Tool disponibili: {', '.join(self.TOOLS)}."
        elif blocked_reason:
            result = f"BLOCCATO: {blocked_reason}"
        else:
            try:
                clean = {k: str(args.get(k, "")) for k in self.TOOLS[tool]}
                result = getattr(self, tool)(**clean)
            except Exception as exc:  # il modello può passare argomenti malformati
                result = f"ERRORE: {exc}"
        call = ToolCall(tool=tool, args=args, result=result, blocked=bool(blocked_reason))
        self.calls.append(call)
        self._write_log(call)
        return result

    def _write_log(self, call: ToolCall) -> None:
        if not self.log_file:
            return
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": time.time(), **call.__dict__}
        with self.log_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
