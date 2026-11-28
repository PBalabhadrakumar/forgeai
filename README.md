# ForgeAI: the agent that builds agents

ForgeAI takes a one-paragraph brief and a folder of documents, then builds a working document-grounded agent. It interviews the requester, checks that the documents can support the request, writes the agent definition, generates its own tests, judges the results, fixes failures in up to 3 targeted iterations, and ends with an honest quality report.

Everything runs on small open models through the Groq API (`openai/gpt-oss-120b` builds, `qwen/qwen3.8-27b` judges, and the generated agents run on `openai/gpt-oss-20b` by default; the model for the agents is set with the environment variable `FORGE_AGENT_MODEL`, and the HR demo used `openai/gpt-oss-120b` for this because the daily token limit of the 20b model was used up).

## Quick start

```bash
pip install -r requirements.txt
# put your key in a file named .env :   GROQ_API_KEY=your_key_here

# run the whole factory, unattended, on any brief + folder of documents
python forge.py docs runs/hr_demo --brief-file briefs/hr.txt --auto

# chat with the agent it produced
python runner.py runs/hr_demo/agent_final.json
```
Without `--auto` the factory asks the requester up to 5 clarifying questions in the terminal.

## Pipeline

| # | Stage | File | What it does |
|---|---|---|---|
| 1 | Intake interviewer | `intake.py` | Reads brief + document previews, asks at most 5 questions, writes `requirements.json` (scope, audience, tone, must-answer, must-refuse) |
| 2 | Groundability guard | `groundability.py` | Searches the documents for every requested topic; a model decides supported / partial / unsupported, and its evidence quote must exist word for word in the documents. Unsupported topics move to the refuse list |
| 3 | Agent generator | `generate.py` | Writes `agent_v0.json`: system prompt, chunking and retrieval settings, tools, output contract. Tools are validated in code against the brief and the documents |
| 4 | Eval generator | `evalgen.py` | Builds 25+ test cases from the documents: answerable, ambiguous, multi-document, out-of-scope. Prompts are in `prompts/evalgen_*.txt` |
| 5 | Judge | `judge.py` | Deterministic checks first, then a judge model from a different family |
| 6 | Critic-optimizer | `optimize.py` | Classifies each failure, applies one targeted fix, re-runs, keeps the change only if the score really rises. Max 3 iterations, all logged |
| 7 | Report | `report.py` | Writes `report.md`: scorecard per iteration, change log, what still fails and why |
| 8 | Runner | `runner.py` | Generic chat runner that loads any agent definition |

`tools.py` is the tool registry: `csv_lookup`, `calculator`, `weather` (open-meteo, no key), `current_date`.

## How the judge is defended

- Refusals and key facts are checked by code first (exact refusal sentence, numbers must match exactly).
- The judge model only decides two things: paraphrased facts and whether every claim is supported by the retrieved text.
- The judge is a different model family from the agent (self-preference).
- Answers are scored one at a time, never side by side (position bias), and the rubric says length does not matter (verbosity bias).

## How generated tests are kept honest

- A key fact is kept only if it appears word for word in the source text.
- Refusal questions are cross-checked: if the documents can answer them, they are dropped.
- Questions that say "this policy" or "the document" are rejected.

## How the optimizer is kept honest

| Failure type | Targeted fix |
|---|---|
| retrieval miss | change `top_k` and chunk size (prompt untouched) |
| prompt defect / wrong refusal / hallucination | add one short general rule to the system prompt |

A new rule is rejected if it contains any key fact from the tests, so the optimizer cannot teach the answers. A change is kept only if the total score goes up, and every iteration is logged in `iterations.jsonl`.

## Demo runs (committed in full)

| Demo | Documents | Tools chosen | Score v0 -> final | Flagged as unsupported |
|---|---|---|---|---|
| HR policy assistant | 3 HR policy documents | none | 24/29 (82.8%) -> 26/29 (89.7%) | payroll tax |
| Ship-spares procurement | catalogue CSV + 2 supplier documents | csv_lookup | 13/28 (46.4%) -> 17/28 (60.7%) | customs duty, currency conversion |
| Student services (unseen-brief test) | 3 university documents | none | 23/27 (85.2%) -> 23/27 (85.2%); both fixes reverted | visa and immigration |

Each folder under `runs/` holds: `requirements.json`, `groundability.json`, `agent_v0..vN.json`, `agent_final.json`, `evals.json`, `results_v*.json`, `iterations.jsonl`, `scorecard.json`, `report.md`.

Documents were synthesised with an LLM. The synthesis prompts are in `prompts/doc_synthesis/`.

## Known limits

- Scores move by one or two cases between identical runs, so small gains are not proof.
- The test sets are small (about 25-30 cases) and model-written, so a few cases can be weak or too strict.
- Retrieval is keyword-based (BM25). Questions phrased with none of the document's words can miss.
- The HR run completed 2 of the 3 allowed iterations (v1 kept, v2 reverted): the free-tier daily token limit stopped the third.
- Of the 3 cases that still fail, a manual review (`runs/hr_demo/manual_review.md`) found only 1 real agent failure (E02, a vocabulary mismatch that keyword search cannot bridge); the other 2 come from weak generated tests.
- Ship demo: of the 11 remaining failures, a manual review (`runs/ship_demo/manual_review.md`) found only 2 real agent failures; the other 9 come from weak tests or a strict judge. The optimizer also never tried the retrieval fix there, because it picks the largest failure category first.
- Keyword search without stemming or synonyms causes most of the real failures across the three runs; see the manual_review.md file in each run folder.
- For the surprise run, the builder model was qwen/qwen3.8-27b instead of gpt-oss-120b, because the daily token limit of the 120b model was used up.
- Hosted demo: [[link, if any]] | Demo video: https://drive.google.com/file/d/17nWgP50CXVwUR62EIV7fQ90xLT_j2gkj/view?usp=sharing

## Repo layout

```
forge.py  intake.py  groundability.py  generate.py  evalgen.py
judge.py  evaluate.py  optimize.py  report.py  runner.py
llm.py  rag.py  tools.py
prompts/   briefs/   docs/   docs_ship/   runs/
```