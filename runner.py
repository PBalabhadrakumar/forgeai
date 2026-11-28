import csv
import json
import os
import sys
from pathlib import Path

import llm
import tools as toolbox
from rag import load_docs, make_chunks, Search

AGENT_MODEL = os.getenv("FORGE_AGENT_MODEL", "openai/gpt-oss-20b")   # small open model; override with the env var
MAX_TOOL_STEPS = 3


class Agent:
    def __init__(self, definition, model=None):
        self.d = definition
        self.model = model or AGENT_MODEL
        docs = load_docs(self.d["doc_folder"])
        self.search = Search(make_chunks(docs, size=self.d.get("chunk_size", 400)))
        self.ctx = {"docs_folder": self.d["doc_folder"]}
        self.csv_info = ""
        for p in sorted(Path(self.d["doc_folder"]).glob("*.csv")):
            with open(p, newline="", encoding="utf-8-sig") as f:
                self.csv_info += f"CSV file '{p.name}' has columns: {', '.join(next(csv.reader(f)))}\n"

    @classmethod
    def load(cls, path, model=None):
        return cls(json.loads(Path(path).read_text(encoding="utf-8")), model)

    def _system(self):
        s = self.d["system_prompt"]
        names = [t["name"] for t in self.d.get("tools", [])]
        if names:
            lines = "\n".join(f"- {n}: {toolbox.REGISTRY[n]['description']}" for n in names)
            s += ("\n\nTOOLS you may use:\n" + lines +
                  '\nTo use a tool, reply with ONLY this JSON and nothing else: '
                  '{"tool": "<name>", "args": {...}}. You will then receive the result. '
                  "Otherwise answer normally.")
        if "csv_lookup" in names:
            s += ("\n" + self.csv_info +
                  'csv_lookup args: {"file": "<csv file name>", "column": "<column name>", "value": "<text to match>"}')
        return s

    def ask(self, question):
        hits = self.search.find(question, k=self.d.get("top_k", 3))
        context = "\n\n".join(f"[{h['doc']}]\n{h['text']}" for h in hits) or "(no relevant excerpts found)"
        prompt = f"CONTEXT:\n{context}\n\nQUESTION: {question}"
        tool_calls = []
        answer = ""
        for _ in range(MAX_TOOL_STEPS + 1):
            answer = llm.chat(prompt, system=self._system(), model=self.model, temperature=0.1).strip()
            req = self._tool_request(answer)
            if not req or len(tool_calls) >= MAX_TOOL_STEPS:
                break
            try:
                result = toolbox.REGISTRY[req["tool"]]["fn"](req.get("args", {}), self.ctx)
            except Exception as e:
                result = f"Tool error: {e}"
            tool_calls.append({"tool": req["tool"], "args": req.get("args", {}), "result": result})
            prompt += (f"\n\nTOOL RESULT ({req['tool']}): {result}\n"
                       "Now answer the question in plain text. Do not call any tool again.")
        return {"question": question, "answer": answer,
                "retrieved": [{"doc": h["doc"], "text": h["text"]} for h in hits],
                "tool_calls": tool_calls}

    def _tool_request(self, text):
        allowed = {t["name"] for t in self.d.get("tools", [])}
        if not allowed or not text.startswith("{"):
            return None
        try:
            req = llm.extract_json(text)
        except Exception:
            return None
        name = req.get("tool") or req.get("name")           # accept both formats
        args = req.get("args", req.get("arguments", {}))
        if name in allowed and isinstance(args, dict):
            return {"tool": name, "args": args}
        return None


def main():
    if len(sys.argv) < 2:
        print("Usage: python runner.py runs/hr_demo/agent_final.json")
        return
    agent = Agent.load(sys.argv[1])
    print(f"Agent '{agent.d['name']}' v{agent.d.get('version', 0)} ready. "
          f"Tools: {[t['name'] for t in agent.d.get('tools', [])] or 'none'}. Type 'exit' to quit.\n")
    while True:
        q = input("You: ").strip()
        if q.lower() in ("exit", "quit", ""):
            break
        r = agent.ask(q)
        print("Agent:", r["answer"])
        print("   (retrieved from:", sorted({h["doc"] for h in r["retrieved"]}) or "nothing", ")\n")


if __name__ == "__main__":
    main()