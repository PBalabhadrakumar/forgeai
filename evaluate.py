import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import judge
import llm
from runner import Agent

CACHE = Path(".cache")


def _key(agent, c):
    d = {k: agent.d.get(k) for k in ("system_prompt", "chunk_size", "top_k", "retrieval_mode", "tools", "doc_folder")}
    s = json.dumps([d, agent.model, judge.JUDGE_MODEL, c["id"], c["question"], c["key_facts"], c["should_refuse"]],
                   sort_keys=True)
    return hashlib.sha1(s.encode("utf-8")).hexdigest()


def run_eval(agent_def, cases, verbose=True):
    CACHE.mkdir(exist_ok=True)
    agent = Agent(agent_def)
    results, reused = [], 0
    for c in cases:
        f = CACHE / (_key(agent, c) + ".json")
        if f.exists():
            row = json.loads(f.read_text(encoding="utf-8"))
            reused += 1
        else:
            r = agent.ask(c["question"])
            j = judge.judge_case(c, r, agent.d)
            row = {**c, "answer": r["answer"],
                   "retrieved_docs": sorted({h["doc"] for h in r["retrieved"]}),
                   "context": "\n\n".join(h["text"] for h in r["retrieved"]), **j}
            if j.get("judge_model") != "none":      # never cache a case where the judge itself failed
                f.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
        results.append(row)
        if verbose:
            print(f"{c['id']}  {'PASS' if row['passed'] else 'FAIL'}  {row['category'] or ''}")
    print(f"  ({reused}/{len(cases)} answers reused from cache | tokens used in this process: {dict(llm.TOKENS)})",
          flush=True)
    return results


def summarize(results):
    by = {}
    for r in results:
        a = by.setdefault(r["type"], [0, 0])
        a[0] += int(r["passed"])
        a[1] += 1
    passed = sum(int(r["passed"]) for r in results)
    return {"passed": passed, "total": len(results),
            "percent": round(100 * passed / len(results), 1),
            "by_type": {t: f"{a}/{b}" for t, (a, b) in by.items()},
            "failures_by_category": dict(Counter(r["category"] for r in results if not r["passed"])),
            "judge_models": dict(Counter(r["judge_model"] for r in results if r["judge_model"]))}


def print_scorecard(ver, s):
    print("\nSCORECARD", ver)
    for t, v in s["by_type"].items():
        print(f"  {t:15s} {v}")
    print(f"  OVERALL         {s['passed']}/{s['total']} = {s['percent']}%")
    print("  Failures by category:", s["failures_by_category"])
    print("  Judge models used:", s["judge_models"])


def main():
    run_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "runs/hr_demo")
    ver = sys.argv[2] if len(sys.argv) > 2 else "v0"
    agent_def = json.loads((run_dir / f"agent_{ver}.json").read_text(encoding="utf-8"))
    cases = json.loads((run_dir / "evals.json").read_text(encoding="utf-8"))
    results = run_eval(agent_def, cases)
    print_scorecard(ver, summarize(results))
    out = run_dir / f"results_{ver}.json"
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved:", out)


if __name__ == "__main__":
    main()