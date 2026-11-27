import argparse
import json
import sys
from pathlib import Path

import llm
from rag import load_docs


def prompt(name, **parts):
    text = Path("prompts", name).read_text(encoding="utf-8")
    for key, val in parts.items():
        text = text.replace(f"<<{key}>>", val)
    return text


def digest(docs, chars=600):
    return "\n\n".join(f"### {n}\n{t[:chars]}" for n, t in docs.items())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docs", nargs="?", default="docs")
    ap.add_argument("run_dir", nargs="?", default="runs/demo1")
    ap.add_argument("--brief-file")
    ap.add_argument("--brief")
    ap.add_argument("--auto", action="store_true", help="do not ask the requester; use sensible defaults")
    a = ap.parse_args()

    out_dir = Path(a.run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    docs = load_docs(a.docs)
    if not docs:
        sys.exit(f"No documents found in {a.docs}")
    print("Documents found:", list(docs))

    if a.brief_file:
        brief = Path(a.brief_file).read_text(encoding="utf-8").strip()
    elif a.brief:
        brief = a.brief.strip()
    else:
        brief = input("\nPaste the one-paragraph brief:\n> ").strip()
    (out_dir / "brief.txt").write_text(brief, encoding="utf-8")
    print("\nBRIEF:", brief)
    d = digest(docs)

    qs = llm.chat_json(prompt("intake_questions.txt", BRIEF=brief, DOCS=d))["questions"][:5]
    qa = []
    print("\nClarifying questions (max 5):")
    for i, q in enumerate(qs, 1):
        if a.auto:
            ans = "(requester not available: choose a sensible default)"
            print(f"{i}. {q}\n   -> auto: default chosen by the factory")
        else:
            ans = input(f"\n{i}. {q}\n> ").strip() or "(no answer)"
        qa.append({"q": q, "a": ans})

    qa_text = "\n".join(f"Q: {x['q']}\nA: {x['a']}" for x in qa)
    req = llm.chat_json(prompt("intake_requirements.txt", BRIEF=brief, QA=qa_text, DOCS=d))
    for key in ("scope", "audience", "tone"):
        assert isinstance(req.get(key), str) and req[key].strip(), f"missing {key}"
    for key in ("must_answer", "must_refuse"):
        assert isinstance(req.get(key), list), f"missing {key}"

    req["brief"] = brief
    req["clarifications"] = qa
    (out_dir / "requirements.json").write_text(json.dumps(req, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nSaved:", out_dir / "requirements.json")
    print(json.dumps({k: req[k] for k in ("scope", "audience", "tone", "must_answer", "must_refuse")},
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()