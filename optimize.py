import copy
import json
import sys
import os
from collections import Counter
from pathlib import Path

import judge
import llm
from evaluate import run_eval, summarize, print_scorecard
from judge import norm

MAX_ITERS = int(os.getenv("FORGE_MAX_ITERS", "3"))
ORDER = ["retrieval_miss", "wrong_refusal", "hallucination", "prompt_defect"]
MEANING = {
    "wrong_refusal": "The assistant replied with the refusal sentence even though the CONTEXT contained what was needed.",
    "hallucination": "The assistant stated things the CONTEXT does not support, or answered a question it should have refused.",
    "prompt_defect": "The CONTEXT contained the needed facts, but the assistant's answer left them out or got them wrong.",
}


def save(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def leaks(rule, cases):
    """Anti-cheating: a rule may not contain a key fact from the test set."""
    rn = norm(rule)
    for c in cases:
        for f in c["key_facts"]:
            if len(norm(f)) >= 4 and norm(f) in rn:
                return f
    return None


def examples_text(group):
    out = []
    for r in group[:4]:
        block = f"Question: {r['question']}\nAssistant answer: {r['answer'][:400]}"
        if r["should_refuse"]:
            block += "\nThis question should have been REFUSED because the documents cannot answer it."
        else:
            block += f"\nContext the assistant had: {r.get('context', '')[:700]}"
            missing = [f for f in r["key_facts"] if not judge.fact_hit(f, norm(r["answer"]))]
            if missing:
                block += f"\nDetails missing from the answer: {missing}"
            if r.get("unsupported_claims"):
                block += f"\nUnsupported claims: {r['unsupported_claims']}"
        out.append(block)
    return "\n\n".join(out)


def fix_retrieval(agent, group):
    new = copy.deepcopy(agent)
    new["top_k"] = min(agent.get("top_k", 3) + 2, 8)
    new["chunk_size"] = min(int(agent.get("chunk_size", 400) * 1.5), 1200)
    if (new["top_k"], new["chunk_size"]) == (agent.get("top_k", 3), agent.get("chunk_size", 400)):
        return None, None
    return new, {"type": "retrieval_params",
                 "from": {"top_k": agent.get("top_k", 3), "chunk_size": agent.get("chunk_size", 400)},
                 "to": {"top_k": new["top_k"], "chunk_size": new["chunk_size"]},
                 "reason": "The key facts were not in the retrieved text, so search must return more and larger chunks."}


def fix_prompt(cat, agent, group, cases):
    base = (Path("prompts/optimizer_patch.txt").read_text(encoding="utf-8")
            .replace("<<PROMPT>>", agent["system_prompt"]).replace("<<CATEGORY>>", cat)
            .replace("<<MEANING>>", MEANING[cat]).replace("<<EXAMPLES>>", examples_text(group)))
    feedback = ""
    for _ in range(3):
        res = llm.chat_json(base + feedback, temperature=0.3)
        rule = llm.clean(res.get("rule", "")).strip()
        if not rule or len(rule.split()) > 50:
            feedback = "\n\nYour last rule was empty or too long. Maximum 40 words."
        elif leaks(rule, cases):
            feedback = f'\n\nYour last rule mentioned "{leaks(rule, cases)}", which is specific to the examples. Write a general rule.'
        elif norm(rule) in norm(agent["system_prompt"]):
            feedback = "\n\nThat rule is already in the prompt. Write a different one."
        else:
            new = copy.deepcopy(agent)
            sp = agent["system_prompt"]
            if "ADDITIONAL RULES:" not in sp:
                sp += "\n\nADDITIONAL RULES:"
            new["system_prompt"] = sp + "\n- " + rule
            return new, {"type": "system_prompt_rule", "added_rule": rule, "reason": res.get("reason", "")}
    return None, None


def apply_fix(cat, agent, group, cases):
    return fix_retrieval(agent, group) if cat == "retrieval_miss" else fix_prompt(cat, agent, group, cases)


def describe(ch):
    if ch["type"] == "retrieval_params":
        return f"top_k {ch['from']['top_k']}->{ch['to']['top_k']}, chunk_size {ch['from']['chunk_size']}->{ch['to']['chunk_size']}"
    return f'added rule: "{ch["added_rule"]}"'


def main():
    run_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "runs/hr_demo")
    cases = json.loads((run_dir / "evals.json").read_text(encoding="utf-8"))
    agent = json.loads((run_dir / "agent_v0.json").read_text(encoding="utf-8"))
    log_path = run_dir / "iterations.jsonl"
    log_path.write_text("", encoding="utf-8")

    print("Baseline run (v0), takes a few minutes...")
    results = run_eval(agent, cases, verbose=False)
    save(run_dir / "results_v0.json", results)
    summaries = [{"version": 0, "accepted": True, **summarize(results)}]
    print_scorecard("v0", summaries[0])

    tried = set()
    for it in range(1, MAX_ITERS + 1):
        fails = [r for r in results if not r["passed"]]
        if not fails:
            print("\nNo failures left.")
            break
        counts = Counter(r["category"] for r in fails)
        new_agent, change, cat, group = None, None, None, []
        for c in sorted(counts, key=lambda x: (-counts[x], ORDER.index(x))):
            if c in tried:
                continue
            g = [r for r in fails if r["category"] == c]
            na, ch = apply_fix(c, agent, g, cases)
            if na:
                new_agent, change, cat, group = na, ch, c, g
                break
        if not new_agent:
            print("\nNo further targeted fix available. Stopping.")
            break

        new_agent["version"] = it
        print(f"\nIteration {it}: fixing {cat} ({len(group)} failures): {describe(change)}")
        new_results = run_eval(new_agent, cases, verbose=False)
        before = sum(int(r["passed"]) for r in results)
        after = sum(int(r["passed"]) for r in new_results)
        was = {r["id"] for r in results if r["passed"]}
        now = {r["id"] for r in new_results if r["passed"]}
        fixed = [r["id"] for r in group if r["id"] in now]
        regress = sorted(was - now)
        accepted = after > before   # require a net gain; one-case swings are noise

        entry = {"iteration": it, "category": cat, "failures_addressed": [r["id"] for r in group],
                 "change": change, "score_before": f"{before}/{len(results)}",
                 "score_after": f"{after}/{len(new_results)}", "fixed": fixed,
                 "regressions": regress, "accepted": accepted}
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        save(run_dir / f"agent_v{it}.json", new_agent)
        save(run_dir / f"results_v{it}.json", new_results)
        summaries.append({"version": it, "accepted": accepted, **summarize(new_results)})
        print_scorecard(f"v{it}", summaries[-1])
        print(f"  -> {'ACCEPTED' if accepted else 'REVERTED'}: fixed {fixed or 'none'}, regressions {regress or 'none'}")

        if accepted:
            agent, results = new_agent, new_results
        else:
            tried.add(cat)

    save(run_dir / "agent_final.json", agent)
    save(run_dir / "scorecard.json", summaries)
    final = sum(int(r["passed"]) for r in results)
    print("\nITERATION LOG")
    for line in log_path.read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        print(f"  iter {e['iteration']} | {e['category']:14s} | {e['score_before']} -> {e['score_after']} | "
              f"{'ACCEPTED' if e['accepted'] else 'REVERTED'} | fixed {e['fixed']} | regressions {e['regressions']}")
    print(f"\nFINAL: agent_final.json = v{agent['version']}, score {final}/{len(results)}")
    print("Saved: iterations.jsonl, scorecard.json, agent_final.json, results_v*.json")


if __name__ == "__main__":
    main()