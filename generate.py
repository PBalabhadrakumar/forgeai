import json
import re
import sys
from pathlib import Path

import llm
import tools
from rag import load_docs

REFUSAL = llm.clean("I don't have that information in the company documents.")
GENERIC_COLS = {"id", "usd", "qty", "no", "num"}


def _n(s):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(s).lower()).split())


def _stem(w):
    return w[:-1] if w.endswith("s") and len(w) > 3 else w


def quote_in_brief(quote, brief):
    """Quote must appear in the brief, ignoring case, punctuation and spacing (80% of words if multi-word)."""
    q, b = _n(quote), _n(brief)
    if not q:
        return False
    if q in b:
        return True
    toks, words = q.split(), set(b.split())
    return len(toks) >= 2 and sum(w in words for w in toks) / len(toks) >= 0.8


def csv_columns(docs):
    """Word stems from the column names of every CSV in the folder."""
    cols = set()
    for name, text in docs.items():
        if name.lower().endswith(".csv") and text.strip():
            for part in text.splitlines()[0].split("; "):
                key = part.split("=")[0].lower()
                cols |= {_stem(t) for t in re.findall(r"[a-z]+", key)} - GENERIC_COLS
    return cols


def validate_tools(chosen, req, docs):
    """Deterministic guard: only keep tools that exist, make sense, and are justified by the brief."""
    kept, dropped = [], []
    cols = csv_columns(docs)
    brief_tokens = {_stem(t) for t in re.findall(r"[a-z]+", req["brief"].lower())}
    for t in chosen or []:
        name = t.get("name")
        quote = (t.get("requirement_quote") or "").strip()
        if name not in tools.REGISTRY:
            dropped.append({"name": name, "why": "not in registry"})
        elif name == "csv_lookup":
            overlap = sorted(brief_tokens & cols)
            if not cols:
                dropped.append({"name": name, "why": "no CSV document in the folder"})
            elif not overlap:
                dropped.append({"name": name, "why": "brief does not mention any column of the CSV",
                                "model_quote": quote})
            else:
                kept.append({"name": name, "requirement_quote": ", ".join(overlap),
                             "justification": "A CSV data file exists and the brief asks about its fields. "
                                              + t.get("justification", "")})
        elif not quote_in_brief(quote, req["brief"]):
            dropped.append({"name": name, "why": "requirement_quote not found in the brief", "model_quote": quote})
        else:
            kept.append({"name": name, "requirement_quote": quote,
                         "justification": t.get("justification", "")})
    return kept, dropped


def main():
    docs_folder = sys.argv[1] if len(sys.argv) > 1 else "docs"
    run_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "runs/hr_demo")
    req = json.loads((run_dir / "requirements.json").read_text(encoding="utf-8"))
    docs = load_docs(docs_folder)

    req_view = {k: req[k] for k in ("scope", "audience", "tone", "must_answer", "must_refuse")}
    req_view["scope"] = "Answers questions about: " + "; ".join(req["must_answer"])
    docs_view = "\n".join(f"- {n}: {t[:150].strip()!r}..." for n, t in docs.items())
    tools_view = "\n".join(f"- {n}: {v['description']}" for n, v in tools.REGISTRY.items())
    p = (Path("prompts/generate_agent.txt").read_text(encoding="utf-8")
         .replace("<<BRIEF>>", req["brief"])
         .replace("<<REQ>>", json.dumps(req_view, indent=2))
         .replace("<<DOCS>>", docs_view)
         .replace("<<TOOLS>>", tools_view))
    out = llm.chat_json(p)

    # clean invisible characters, insert the exact refusal sentence, repair any damaged copy of it
    system_prompt = llm.clean(out["system_prompt"]).strip().replace("[[REFUSAL]]", REFUSAL)
    system_prompt = re.sub(r"I\s*don['’]?\s*t\s*have\s*that\s*information\s*in\s*the\s*company\s*documents\.*",
                           lambda m: REFUSAL, system_prompt, flags=re.I)
    if REFUSAL not in system_prompt:  # enforce the output contract in code
        system_prompt += f"\n\nWhen you cannot answer from CONTEXT, reply exactly: {REFUSAL}"
    kept, dropped = validate_tools(out.get("tools"), req, docs)

    agent = {
        "name": out.get("agent_name", "agent"),
        "version": 0,
        "system_prompt": system_prompt,
        "chunk_size": 400,
        "top_k": 3,
        "retrieval_mode": "bm25",
        "tools": kept,
        "output_contract": {"format": "short answer, then 'Source: <file name>'", "refusal_phrase": REFUSAL},
        "doc_folder": docs_folder,
        "dropped_tools": dropped,
    }
    path = run_dir / "agent_v0.json"
    path.write_text(json.dumps(agent, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved:", path)
    print("\nTOOLS ATTACHED:", [t["name"] for t in kept] or "none")
    print("TOOLS REJECTED:", dropped or "none")
    print("\nSYSTEM PROMPT:\n" + system_prompt)


if __name__ == "__main__":
    main()