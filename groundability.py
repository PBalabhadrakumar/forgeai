import json
import re
import sys
from pathlib import Path

import llm
from rag import load_docs, make_chunks, Search


def norm(s):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s.lower()).split())


def singular(text):
    """'prices of parts' -> 'price of part' (crude plural removal, used as an extra query)."""
    return " ".join(w[:-1] if w.lower().endswith("s") and len(w) > 3 else w for w in text.split())


def schema_hits(docs):
    """For every CSV: one line with its column names, so topics like 'prices' can be grounded in the table schema."""
    out = []
    for name, text in docs.items():
        if name.lower().endswith(".csv") and text.strip():
            lines = text.splitlines()
            cols = [p.split("=")[0] for p in lines[0].split("; ")]
            out.append({"doc": name, "text": f"Table {name} has {len(lines)} rows with columns: {', '.join(cols)}."})
    return out


def gather(topic, search, k):
    seen, out = set(), []
    for q in (topic, singular(topic)):
        for h in search.find(q, k=k):
            key = (h["doc"], h["text"][:80])
            if key not in seen:
                seen.add(key)
                out.append(h)
    return out[:k + 2]


def check_topic(topic, search, schema, k=6):
    hits = gather(topic, search, k)
    # Deterministic check first: no keyword overlap at all means nothing to ground on.
    if not hits:
        return {"topic": topic, "verdict": "unsupported", "evidence": "", "source": "",
                "reason": "No document text shares any keyword with this topic."}

    hits = hits + schema
    context = "\n\n".join(f"[{h['doc']}]\n{h['text']}" for h in hits)
    p = (Path("prompts/groundability.txt").read_text(encoding="utf-8")
         .replace("<<TOPIC>>", topic).replace("<<CONTEXT>>", context))
    res = llm.chat_json(p)

    verdict = res.get("verdict", "unsupported")
    if verdict not in ("supported", "partial", "unsupported"):
        verdict = "unsupported"
    evidence = (res.get("evidence") or "").strip()
    reason = res.get("reason", "")

    # Trust but verify: the quoted evidence must really exist in the retrieved text.
    source = ""
    if verdict != "unsupported":
        if evidence and norm(evidence) in norm(context):
            source = next((h["doc"] for h in hits if norm(evidence) in norm(h["text"])), "")
        elif verdict == "supported":
            verdict, reason = "partial", "Downgraded: the model's evidence quote was not found in the documents. " + reason
        else:
            verdict, reason = "unsupported", "Downgraded: no verifiable evidence quote. " + reason
    return {"topic": topic, "verdict": verdict, "evidence": evidence if source else "",
            "source": source, "reason": reason}


def main():
    docs_folder = sys.argv[1] if len(sys.argv) > 1 else "docs"
    run_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "runs/hr_demo")
    req_path = run_dir / "requirements.json"
    req = json.loads(req_path.read_text(encoding="utf-8"))

    docs = load_docs(docs_folder)
    search = Search(make_chunks(docs, size=600))
    schema = schema_hits(docs)
    results = [check_topic(t, search, schema) for t in req["must_answer"]]

    icon = {"supported": "OK     ", "partial": "PARTIAL", "unsupported": "MISSING"}
    print("\nGROUNDABILITY REPORT")
    for r in results:
        print(f"  [{icon[r['verdict']]}] {r['topic']}  ({r['source'] or 'no source'}) - {r['reason']}")

    req["requested_must_answer"] = list(req["must_answer"])
    req["must_answer"] = [r["topic"] for r in results if r["verdict"] != "unsupported"]
    req["ungrounded"] = [r for r in results if r["verdict"] != "supported"]
    for r in results:
        if r["verdict"] == "unsupported" and r["topic"] not in req["must_refuse"]:
            req["must_refuse"].append(r["topic"])

    req_path.write_text(json.dumps(req, indent=2, ensure_ascii=False), encoding="utf-8")
    (run_dir / "groundability.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    bad = [r["topic"] for r in results if r["verdict"] == "unsupported"]
    if bad:
        print("\nWARNING: the brief asks for topics the documents cannot support:", bad)
        print("These were moved to must_refuse so the agent will not hallucinate them.")


if __name__ == "__main__":
    main()