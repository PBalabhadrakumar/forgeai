import json
import sys

ver = sys.argv[1] if len(sys.argv) > 1 else "runs/hr_demo/results_v0.json"
for r in json.load(open(ver, encoding="utf-8")):
    if not r["passed"]:
        print(f"\n{r['id']} [{r['category']}] {r['question']}")
        print("  expected facts:", r["key_facts"], "| should refuse:", r["should_refuse"])
        print("  answer:", r["answer"][:300].replace("\n", " "))