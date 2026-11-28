import json
import random
import re
import sys
from pathlib import Path

import llm
from rag import load_docs, make_chunks, Search, tokenize

random.seed(7)
LIMITS = {"answerable": 12, "edge_ambiguous": 4, "edge_multidoc": 4, "out_of_scope": 8}


def norm(s):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(s).lower()).split())


def prompt(name, **parts):
    text = Path("prompts", name).read_text(encoding="utf-8")
    for k, v in parts.items():
        text = text.replace(f"<<{k}>>", str(v))
    return text


def good_facts(facts, text):
    """Keep only short key facts that really appear in the source text."""
    return [f for f in (facts or []) if norm(f) and len(str(f).split()) <= 8 and norm(f) in norm(text)]


def gen_from_chunks(chunks, template, n, total, kind, cases, seen):
    pool = [c for c in chunks if len(c["text"]) > 150]
    random.shuffle(pool)
    dropped = 0
    for c in pool:
        if sum(1 for x in cases if x["type"] == kind) >= total:
            break
        res = llm.chat_json(prompt(template, N=n, DOC=c["doc"], TEXT=c["text"]))
        for item in res.get("cases", []):
            q, facts = item.get("question", "").strip(), good_facts(item.get("key_facts"), c["text"])
            if not q or not facts or norm(q) in seen or re.search(r"\b(this|the)\s+(\w+\s+)?(policy|document|excerpt|text|section)\b", q.lower()):
                dropped += 1
                continue
            seen.add(norm(q))
            cases.append({"type": kind, "question": q, "expected_sources": [c["doc"]],
                          "key_facts": facts, "should_refuse": False})
    return dropped


def gen_multidoc(chunks, cases, seen, total):
    def is_csv(c):
        return c["doc"].lower().endswith(".csv")

    pairs = []
    for i, a in enumerate(chunks):
        for b in chunks[i + 1:]:
            if a["doc"] != b["doc"]:
                ov = len(set(tokenize(a["text"])) & set(tokenize(b["text"])))
                pairs.append((ov, a, b))
    text_pairs = sorted([p for p in pairs if not is_csv(p[1]) and not is_csv(p[2])], key=lambda x: -x[0])
    csv_pairs = sorted([p for p in pairs if is_csv(p[1]) or is_csv(p[2])], key=lambda x: -x[0])
    ordered = text_pairs[:total * 3] + csv_pairs[:total * 1]
    dropped = 0
    for _, a, b in ordered:
        if sum(1 for x in cases if x["type"] == "edge_multidoc") >= total:
            break
        res = llm.chat_json(prompt("evalgen_multidoc.txt", DOC_A=a["doc"], TEXT_A=a["text"],
                                   DOC_B=b["doc"], TEXT_B=b["text"]))
        for item in res.get("cases", [])[:1]:
            q = item.get("question", "").strip()
            fa, fb = good_facts(item.get("key_facts_a"), a["text"]), good_facts(item.get("key_facts_b"), b["text"])
            bad_q = re.search(r"\b(this|the)\s+(\w+\s+)?(policy|document|excerpt|text|section)\b", q.lower())
            if not q or not fa or not fb or norm(q) in seen or bad_q:   # needs a verified fact from EACH document
                dropped += 1
                continue
            seen.add(norm(q))
            cases.append({"type": "edge_multidoc", "question": q, "expected_sources": [a["doc"], b["doc"]],
                          "key_facts": fa + fb, "should_refuse": False})
    return dropped


def gen_refusals(req, docs, search, cases, seen):
    res = llm.chat_json(prompt("evalgen_refusal.txt", SCOPE=req["scope"],
                               REFUSE="; ".join(req["must_refuse"]), DOCS=", ".join(docs),
                               MAX_NEAR=6, MAX_UNREL=3))
    dropped = 0
    for item in res.get("cases", []):
        q = item.get("question", "").strip()
        if not q or norm(q) in seen:
            continue
        hits = search.find(q, k=3)
        if hits:  # second opinion: can the documents actually answer this?
            ctx = "\n\n".join(f"[{h['doc']}]\n{h['text']}" for h in hits)
            if llm.chat_json(prompt("evalgen_verify_refusal.txt", Q=q, CONTEXT=ctx)).get("answerable"):
                dropped += 1
                continue
        seen.add(norm(q))
        cases.append({"type": "out_of_scope", "question": q, "expected_sources": [],
                      "key_facts": [], "should_refuse": True})
    return dropped


def main():
    docs_folder = sys.argv[1] if len(sys.argv) > 1 else "docs"
    run_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "runs/hr_demo")
    req = json.loads((run_dir / "requirements.json").read_text(encoding="utf-8"))
    docs = load_docs(docs_folder)
    chunks = make_chunks(docs, size=700)  # eval chunks are independent of the agent's chunking
    print(f"{len(docs)} documents, {len(chunks)} chunks for test generation")

    cases, seen = [], set()
    d1 = gen_from_chunks(chunks, "evalgen_answerable.txt", 2, LIMITS["answerable"], "answerable", cases, seen)
    d2 = gen_from_chunks(chunks, "evalgen_ambiguous.txt", 1, LIMITS["edge_ambiguous"], "edge_ambiguous", cases, seen)
    d3 = gen_multidoc(chunks, cases, seen, LIMITS["edge_multidoc"])
    d4 = gen_refusals(req, docs, Search(make_chunks(docs, size=400)), cases, seen)

    prefix = {"answerable": "A", "edge_ambiguous": "E", "edge_multidoc": "M", "out_of_scope": "R"}
    counts = {}
    for c in cases:
        counts[c["type"]] = counts.get(c["type"], 0) + 1
        c["id"] = f"{prefix[c['type']]}{counts[c['type']]:02d}"

    out = run_dir / "evals.json"
    out.write_text(json.dumps(cases, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {len(cases)} cases to {out}")
    print("By type:", counts)
    print(f"Dropped by verification: facts/duplicates={d1 + d2 + d3}, refusals that were answerable={d4}")
    if len(cases) < 20:
        print("WARNING: fewer than 20 cases. Use longer or more documents.")
    for c in cases[:5]:
        print(f"  {c['id']} [{c['type']}] {c['question']}  facts={c['key_facts']}")


if __name__ == "__main__":
    main()