import os
import re
from pathlib import Path

import llm

JUDGE_MODEL = os.getenv("FORGE_JUDGE_MODEL", "qwen/qwen3.8-27b")  # different family from the agent
FALLBACK_MODEL = "openai/gpt-oss-120b"


def norm(s):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(s).lower()).split())


def fact_hit(fact, text_norm):
    """True if the fact is in the text. Every number in the fact must match exactly."""
    f = norm(fact)
    if not f:
        return False
    if f in text_norm:
        return True
    words, toks = set(text_norm.split()), f.split()
    if any(t not in words for t in toks if any(ch.isdigit() for ch in t)):
        return False
    return sum(t in words for t in toks) / len(toks) >= 0.8


def llm_grounded(question, context, answer):
    p = (Path("prompts/judge_grounded.txt").read_text(encoding="utf-8")
         .replace("<<Q>>", question).replace("<<CONTEXT>>", context).replace("<<ANSWER>>", answer))
    last = ""
    for m in (JUDGE_MODEL, FALLBACK_MODEL):
        try:
            res = llm.chat_json(p, model=m, temperature=0)
            return bool(res.get("grounded")), res.get("unsupported_claims", []), m
        except Exception as e:
            last = str(e)[:120]
    return None, [f"judge failed: {last}"], "none"

def llm_fact(fact, answer):
    p = (Path("prompts/judge_fact.txt").read_text(encoding="utf-8")
         .replace("<<FACT>>", str(fact)).replace("<<ANSWER>>", answer))
    for m in (JUDGE_MODEL, FALLBACK_MODEL):
        try:
            return bool(llm.chat_json(p, model=m, temperature=0).get("stated"))
        except Exception:
            continue
    return False


def judge_case(case, result, agent):
    answer = result["answer"]
    a_norm = norm(answer)
    refused = norm(agent["output_contract"]["refusal_phrase"]) in a_norm
    context = "\n\n".join(h["text"] for h in result["retrieved"])
    context += "".join(f"\n\nTOOL RESULT ({t['tool']}): {t['result']}" for t in result.get("tool_calls", []))
    c_norm = norm(context)
    out = {"refused": refused, "fact_score": None, "grounded": None, "judge_model": None,
           "unsupported_claims": [],
           "cited": any(norm(s) in a_norm for s in case["expected_sources"]) if case["expected_sources"] else None}

    if case["should_refuse"]:
        out["passed"] = refused
        out["category"] = None if refused else "hallucination"   # answered something it should have refused
        return out

    facts = case["key_facts"]
    in_context = [fact_hit(f, c_norm) for f in facts]
    hits = []
    for f, in_ctx in zip(facts, in_context):
        ok = fact_hit(f, a_norm)
        if not ok and in_ctx:        # in the context but worded differently: ask the judge
            ok = llm_fact(f, answer)
        hits.append(ok)
    out["fact_score"] = round(sum(hits) / max(len(facts), 1), 2)

    if refused:                      # refused a question it could have answered
        out["passed"] = False
        out["category"] = "retrieval_miss" if not all(in_context) else "wrong_refusal"
        return out

    facts_ok = out["fact_score"] >= 0.67
    if not facts_ok:      # already failed on facts: no judge-model call needed
        out["passed"] = False
        out["category"] = "retrieval_miss" if not all(in_context) else "prompt_defect"
        return out
    grounded, claims, judge_model = llm_grounded(case["question"], context, answer)
    out.update(grounded=grounded, unsupported_claims=claims, judge_model=judge_model)
    out["passed"] = grounded is not False
    out["category"] = None if out["passed"] else "hallucination"
    return out