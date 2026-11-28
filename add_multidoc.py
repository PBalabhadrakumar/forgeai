import json
import sys
from collections import Counter
from pathlib import Path

import llm
from evalgen import norm, prompt
from rag import load_docs, make_chunks, tokenize

MAX_CALLS = 12
TARGET = 3


def good(facts, text, maxw=30):
    return [f for f in (facts or []) if norm(f) and len(str(f).split()) <= maxw and norm(f) in norm(text)]


docs_folder, run_dir = sys.argv[1], Path(sys.argv[2])
path = run_dir / "evals.json"
cases = json.loads(path.read_text(encoding="utf-8"))
seen = {norm(c["question"]) for c in cases}
chunks = make_chunks(load_docs(docs_folder), size=700)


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
ordered = text_pairs[:MAX_CALLS - 3] + csv_pairs[:3]

reasons, shown, made = Counter(), 0, 0
for _, a, b in ordered:
    if made >= TARGET:
        break
    res = llm.chat_json(prompt("evalgen_multidoc.txt", DOC_A=a["doc"], TEXT_A=a["text"],
                               DOC_B=b["doc"], TEXT_B=b["text"]))
    items = res.get("cases", [])
    if not items:
        reasons["model returned no case"] += 1
        continue
    item = items[0]
    q = item.get("question", "").strip()
    fa, fb = good(item.get("key_facts_a"), a["text"]), good(item.get("key_facts_b"), b["text"])
    why = None
    if not q:
        why = "no question"
    elif not fa:
        why = "facts from A not found in text A"
    elif not fb:
        why = "facts from B not found in text B"
    elif norm(q) in seen:
        why = "duplicate question"
    if why:
        reasons[why] += 1
        if shown < 3:
            shown += 1
            print("  rejected:", why, "|", json.dumps(item, ensure_ascii=False)[:350])
        continue
    seen.add(norm(q))
    made += 1
    cases.append({"type": "edge_multidoc", "question": q, "expected_sources": [a["doc"], b["doc"]],
                  "key_facts": fa + fb, "should_refuse": False})

k = 0
for c in cases:
    if c["type"] == "edge_multidoc":
        k += 1
        c["id"] = f"M{k:02d}"
path.write_text(json.dumps(cases, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"edge_multidoc cases now: {k} | total cases: {len(cases)} | rejected: {dict(reasons)}")
for c in cases:
    if c["type"] == "edge_multidoc":
        print(" ", c["id"], c["question"], c["key_facts"])