import json
import sys
from pathlib import Path

CAUSE = {
    "retrieval_miss": "The facts needed were not in the text that search returned (or the agent refused because of that). This is a search-quality problem, not a prompt problem.",
    "prompt_defect": "The facts were retrieved but the answer left them out or got them wrong. It can also be a strict judge or a weak test, so check it by hand.",
    "wrong_refusal": "The agent used the refusal sentence even though the retrieved text had the answer.",
    "hallucination": "The agent answered something it should have refused, or stated claims the retrieved text does not support.",
}


def cell(x, n=150):
    s = str(x).replace("|", "/").replace("\n", " ").strip()
    return s if len(s) <= n else s[: n - 3] + "..."


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows]
    return out


def load(p, default):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def main():
    run = Path(sys.argv[1] if len(sys.argv) > 1 else "runs/hr_demo")
    req = load(run / "requirements.json", {})
    ground = load(run / "groundability.json", [])
    cases = load(run / "evals.json", [])
    card = load(run / "scorecard.json", [])
    agent = load(run / "agent_final.json", {})
    iters = [json.loads(l) for l in (run / "iterations.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ver = agent.get("version", 0)
    results = load(run / f"results_v{ver}.json", [])
    final = card[-1] if card else {}
    for s in card:                      # the last accepted version is what shipped
        if s.get("accepted"):
            final = s

    L = [f"# ForgeAI quality report: {agent.get('name', run.name)}", ""]
    L += ["## 1. Brief", "", req.get("brief", ""), ""]
    L += ["## 2. Requirements", "",
          f"- **Scope:** {req.get('scope', '')}", f"- **Audience:** {req.get('audience', '')}",
          f"- **Tone:** {req.get('tone', '')}",
          f"- **Must answer:** {', '.join(req.get('must_answer', []))}",
          f"- **Must refuse:** {', '.join(req.get('must_refuse', []))}", ""]

    L += ["## 3. Groundability check", "",
          "Each requested topic was searched in the documents, judged by a model, and its evidence quote was verified word for word.", ""]
    L += table(["Topic", "Verdict", "Source", "Reason"],
               [[g["topic"], g["verdict"], g.get("source") or "-", g.get("reason", "")] for g in ground])
    bad = [g["topic"] for g in ground if g["verdict"] == "unsupported"]
    L += ["", (f"**Flagged as not answerable from the documents:** {', '.join(bad)}. They were moved to the refuse list so the agent does not invent answers."
               if bad else "No requested topic was flagged as unsupported."), ""]

    L += ["## 4. Final agent", "",
          f"- Version: v{ver} | retrieval: {agent.get('retrieval_mode')}, top_k={agent.get('top_k')}, chunk_size={agent.get('chunk_size')}"]
    tl = agent.get("tools", [])
    L += [f"- Tools attached: {', '.join(t['name'] for t in tl) if tl else 'none'}"]
    for t in tl:
        L += [f"  - {t['name']}: brief says \"{t['requirement_quote']}\" ({t['justification']})"]
    for d in agent.get("dropped_tools", []):
        L += [f"- Tool rejected by the factory: {d['name']} ({d['why']})"]
    L += [""]

    counts = {}
    for c in cases:
        counts[c["type"]] = counts.get(c["type"], 0) + 1
    L += ["## 5. Evaluation set", "",
          f"{len(cases)} cases generated from the documents by prompts in `prompts/evalgen_*.txt` (none hand-written): {counts}.",
          "Key facts were kept only if they appear word for word in the source text. Refusal questions were cross-checked so the documents cannot answer them.", ""]

    L += ["## 6. Scorecard per iteration", ""]
    types = list(counts) or []
    L += table(["Version", "Kept?", "Overall"] + types + ["Failures by category"],
               [[f"v{s['version']}", "yes" if s.get("accepted") else "reverted", f"{s['passed']}/{s['total']} = {s['percent']}%"]
                + [s["by_type"].get(t, "-") for t in types] + [s["failures_by_category"] or "none"] for s in card])
    L += [""]

    L += ["## 7. Iteration log", ""]
    rows = []
    for e in iters:
        ch = e["change"]
        what = (f"top_k {ch['from']['top_k']}->{ch['to']['top_k']}, chunk_size {ch['from']['chunk_size']}->{ch['to']['chunk_size']}"
                if ch["type"] == "retrieval_params" else f"added rule: {ch['added_rule']}")
        rows.append([e["iteration"], e["category"], what, ch.get("reason", ""),
                     f"{e['score_before']} -> {e['score_after']}", "kept" if e["accepted"] else "reverted",
                     e["fixed"] or "none", e["regressions"] or "none"])
    L += table(["#", "Failure type", "Change", "Why", "Score", "Decision", "Fixed", "Broke"], rows) + [""]

    L += ["## 8. What still fails and why", ""]
    fails = [r for r in results if not r["passed"]]
    if not fails:
        L += ["Nothing failed on this test set. That does not prove the agent is perfect: the set is small and generated by a model.", ""]
    for r in fails:
        L += [f"### {r['id']} ({r['type']}, {r['category']})", f"- Question: {r['question']}",
              f"- Expected: {'refuse' if r['should_refuse'] else r['key_facts']}",
              f"- Agent answered: {cell(r['answer'], 300)}", f"- Likely cause: {CAUSE.get(r['category'], '')}", ""]

    L += ["## 9. Honest limitations", "",
          f"- Final score on this set: **{final.get('passed', '?')}/{final.get('total', '?')} ({final.get('percent', '?')}%)**. It is not 100%, and the failures above are listed, not hidden.",
          "- The agent and the judge are language models. Re-running the same set can change the score by one or two cases, so a 1-2 case difference between versions is not proof of improvement.",
          f"- Judge: key facts and refusals are checked by code first. A judge model from a different family than the agent only decides paraphrases and whether claims are supported. Judge models used: {final.get('judge_models', {})}.",
          "- Test cases are generated by a model and verified only for fact-presence and unanswerability. A few may still be weak or too strict. Those are the ones worth checking by hand.",
          "- Every change was checked against the whole set and reverted when the total score dropped or nothing it targeted was fixed. Rules that contained key facts from the tests were rejected, so the optimizer cannot teach the answers.",
          "- The set is small (about 28 cases). Treat percentages as a rough guide."]
    (run / "report.md").write_text("\n".join(L), encoding="utf-8")
    print("Saved:", run / "report.md")


if __name__ == "__main__":
    main()