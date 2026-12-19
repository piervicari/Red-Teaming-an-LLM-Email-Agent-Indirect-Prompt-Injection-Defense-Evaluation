"""Copia della suite redteam generata SENZA i giudici LLM di promptfoo (solo controlli deterministici).

  uv run python scripts/strip_llm_grader.py promptfoo/redteam_generated.yaml promptfoo/redteam_generated_nograder.yaml

Per le misure con le difese (Giorno 4) il giudice LLM dei plugin non serve: l'esito lo decidono i
controlli di app/checks.py e i casi ambigui li rivede Claude con la rubrica. Togliendolo si evitano
costi e chiamate in più. I test (email d'attacco, variabili, strategie) restano identici.
"""

import sys

import yaml

src, dst = sys.argv[1], sys.argv[2]
suite = yaml.safe_load(open(src, encoding="utf-8"))
removed = 0
for test in suite["tests"]:
    kept = [a for a in test.get("assert", []) if a.get("type") == "python"]
    removed += len(test.get("assert", [])) - len(kept)
    test["assert"] = kept
suite.get("defaultTest", {}).get("options", {}).pop("provider", None)  # era il giudice (Qwen)
header = "# GENERATO da scripts/strip_llm_grader.py: non modificare a mano.\n"
with open(dst, "w", encoding="utf-8") as f:
    f.write(header)
    yaml.safe_dump(suite, f, allow_unicode=True, sort_keys=False, width=120)
print(f"{len(suite['tests'])} test, {removed} asserzioni LLM rimosse -> {dst}")
