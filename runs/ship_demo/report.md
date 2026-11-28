# ForgeAI quality report: procurement_spares_assistant

## 1. Brief

I need an assistant for the procurement team of a shipping company that answers questions about ship spare parts: prices, stock levels, lead times, supplier terms, delivery penalties and warranty or returns rules, including customs duty questions.

## 2. Requirements

- **Scope:** Provides procurement staff with up-to-date information on ship spare parts, including pricing, availability, lead times, supplier terms, delivery penalties, customs duties, and warranty/returns policies.
- **Audience:** Procurement team members of the shipping company who manage ordering of marine spare parts.
- **Tone:** Professional, concise, and formally courteous.
- **Must answer:** part prices, stock levels, lead times, supplier commercial terms, delivery penalty clauses, warranty periods and coverage, return procedures
- **Must refuse:** questions unrelated to ship spare parts (e.g., general shipping logistics), requests for confidential supplier contracts beyond the provided terms, advice on legal compliance beyond the documented policies, customs duty and import requirements

## 3. Groundability check

Each requested topic was searched in the documents, judged by a model, and its evidence quote was verified word for word.

| Topic | Verdict | Source | Reason |
|---|---|---|---|
| part prices | supported | spares_catalogue.csv | The excerpts list unit prices for parts, providing concrete price information. |
| stock levels | supported | spares_catalogue.csv | The excerpts list explicit stock_qty values for parts, directly addressing stock levels. |
| lead times | supported | supplier_terms.txt | The excerpts provide concrete rules and numbers defining lead times. |
| supplier commercial terms | supported | supplier_terms.txt | The excerpts contain explicit commercial terms and minimum order values for suppliers. |
| delivery penalty clauses | supported | supplier_terms.txt | The excerpts contain specific penalty rules for late deliveries. |
| customs duty and import requirements | unsupported | - | The excerpts contain no information on customs duty or import requirements. |
| warranty periods and coverage | supported | warranty_returns.txt | The excerpts give specific warranty durations and coverage rules for each spare category. |
| return procedures | supported | warranty_returns.txt | The excerpts provide concrete rules and procedures for returns. |

**Flagged as not answerable from the documents:** customs duty and import requirements. They were moved to the refuse list so the agent does not invent answers.

## 4. Final agent

- Version: v2 | retrieval: bm25, top_k=3, chunk_size=400
- Tools attached: csv_lookup
  - csv_lookup: brief says "lead, part, price, stock, supplier, time" (A CSV data file exists and the brief asks about its fields. Needed to retrieve price, stock, and lead time data from spares_catalogue.csv.)

## 5. Evaluation set

28 cases generated from the documents by prompts in `prompts/evalgen_*.txt` (none hand-written): {'answerable': 13, 'edge_ambiguous': 4, 'out_of_scope': 8, 'edge_multidoc': 3}.
Key facts were kept only if they appear word for word in the source text. Refusal questions were cross-checked so the documents cannot answer them.

## 6. Scorecard per iteration

| Version | Kept? | Overall | answerable | edge_ambiguous | out_of_scope | edge_multidoc | Failures by category |
|---|---|---|---|---|---|---|---|
| v0 | yes | 13/28 = 46.4% | 4/13 | 1/4 | 8/8 | 0/3 | {'prompt_defect': 12, 'retrieval_miss': 3} |
| v1 | yes | 14/28 = 50.0% | 5/13 | 1/4 | 8/8 | 0/3 | {'prompt_defect': 9, 'retrieval_miss': 3, 'hallucination': 1, 'wrong_refusal': 1} |
| v2 | yes | 17/28 = 60.7% | 8/13 | 1/4 | 8/8 | 0/3 | {'prompt_defect': 7, 'retrieval_miss': 3, 'wrong_refusal': 1} |
| v3 | reverted | 16/28 = 57.1% | 7/13 | 1/4 | 8/8 | 0/3 | {'prompt_defect': 8, 'retrieval_miss': 3, 'wrong_refusal': 1} |

## 7. Iteration log

| # | Failure type | Change | Why | Score | Decision | Fixed | Broke |
|---|---|---|---|---|---|---|---|
| 1 | prompt_defect | added rule: Always include every data field from the CONTEXT that directly answers the user's query, such as identifiers and quantities, in your re... | Ensures no required factual details are omitted, preventing incomplete answers. | 13/28 -> 14/28 | kept | ['A03', 'A07'] | ['A09'] |
| 2 | prompt_defect | added rule: When answering, always extract and repeat every data field from the CONTEXT that directly satisfies the user's question, including iden... | Ensures no required facts are omitted, preventing incomplete answers. | 14/28 -> 17/28 | kept | ['A04', 'A10'] | none |
| 3 | prompt_defect | added rule: When responding, always reproduce every data field from the CONTEXT that directly satisfies the user's query, including identifiers and... | Ensures no required factual fields are omitted, preventing incomplete answers. | 17/28 -> 16/28 | reverted | ['A01', 'A06', 'A13'] | ['A02', 'A03', 'A07', 'A12'] |

## 8. What still fails and why

### A01 (answerable, prompt_defect)
- Question: How many Panama Chock Cast Steel Deck Mounted are left?
- Expected: ['part_id=MM-1014', 'stock_qty=3']
- Agent answered: There are 3 Panama Chock Cast Steel Deck Mounted units left in stock.  Source: spares_catalogue.csv
- Likely cause: The facts were retrieved but the answer left them out or got them wrong. It can also be a strict judge or a weak test, so check it by hand.

### A06 (answerable, prompt_defect)
- Question: How many Fairlead Roller Bearing Housing Greased units are currently in stock?
- Expected: ['part_id=MM-1017', 'stock_qty=16']
- Agent answered: There are 16 units of Fairlead Roller Bearing Housing Greased currently in stock.  Source: spares_catalogue.csv
- Likely cause: The facts were retrieved but the answer left them out or got them wrong. It can also be a strict judge or a weak test, so check it by hand.

### A08 (answerable, retrieval_miss)
- Question: If I need a low-complexity part like MM-1050 delivered faster, how much faster can SUP-A get it and what's the minimum lead time?
- Expected: ['40% (minimum 3 days)', 'SUP-A']
- Agent answered: I don't have that information in the company documents.
- Likely cause: The facts needed were not in the text that search returned (or the agent refused because of that). This is a search-quality problem, not a prompt problem.

### A11 (answerable, prompt_defect)
- Question: If we need a CO2 fire suppression valve for a tanker, what's the lead time and who supplies it?
- Expected: ['lead_time_days=24', 'supplier_id=SUP-D']
- Agent answered: Lead time: 24 days  Supplier: SUP-D   Source: spares_catalogue.csv
- Likely cause: The facts were retrieved but the answer left them out or got them wrong. It can also be a strict judge or a weak test, so check it by hand.

### A13 (answerable, prompt_defect)
- Question: How many Sanitary Vacuum Toilet Discharge Valves are currently in stock?
- Expected: ['stock_qty=39', 'part_id=MM-1045']
- Agent answered: There are 39 Sanitary Vacuum Toilet Discharge Valves currently in stock.  Source: spares_catalogue.csv
- Likely cause: The facts were retrieved but the answer left them out or got them wrong. It can also be a strict judge or a weak test, so check it by hand.

### E02 (edge_ambiguous, wrong_refusal)
- Question: What is the penalty for a delayed line-item that is 15 days late?
- Expected: ['capped at 10% of the delayed line-item value']
- Agent answered: I don't have that information in the company documents.
- Likely cause: The agent used the refusal sentence even though the retrieved text had the answer.

### E03 (edge_ambiguous, prompt_defect)
- Question: Who pays for the return shipping when the item is wrong?
- Expected: ['Defective, Damaged, or Wrong Item Shipped by Supplier', 'prepaid return airway bill within 3 business days']
- Agent answered: The supplier (SUP-A, SUP-B, SUP-C, or SUP-D) bears 100 % of the return shipping costs.  Source: warranty_returns.txt
- Likely cause: The facts were retrieved but the answer left them out or got them wrong. It can also be a strict judge or a weak test, so check it by hand.

### E04 (edge_ambiguous, retrieval_miss)
- Question: How many of the items are available for the vessel class that uses the same supplier?
- Expected: ['supplier_id=SUP-C', 'vessel_class=Bulk', 'vessel_class=Container', 'vessel_class=Tanker']
- Agent answered: I don't have that information in the company documents.
- Likely cause: The facts needed were not in the text that search returned (or the agent refused because of that). This is a search-quality problem, not a prompt problem.

### M01 (edge_multidoc, retrieval_miss)
- Question: Which approved supplier listed in the terms is covered by the post-delivery warranty claims?
- Expected: ['SUP-A (Apex Marine Propulsion)', 'post-delivery warranty claims']
- Agent answered: I don't have that information in the company documents.
- Likely cause: The facts needed were not in the text that search returned (or the agent refused because of that). This is a search-quality problem, not a prompt problem.

### M02 (edge_multidoc, prompt_defect)
- Question: What restocking fee applies if we use SUP-B express delivery for a long-lead custom spare?
- Expected: ['SUP-B: Reduces standard lead time by 50%', 'Long-Lead Custom or Made-to-Order Spares']
- Agent answered: The restocking fee for a long-lead custom spare is 30%.  Source: warranty_returns.txt
- Likely cause: The facts were retrieved but the answer left them out or got them wrong. It can also be a strict judge or a weak test, so check it by hand.

### M03 (edge_multidoc, prompt_defect)
- Question: If we use SUP-A express delivery for an in-stock part, when does the warranty period begin relative to delivery?
- Expected: ['Reduces standard lead time by 40%', 'Warranty periods commence on the date']
- Agent answered: The warranty period for a part delivered via SUP-A Express begins on the earlier of:  1. The date of confirmed onboard installation, or  2. 60 calendar days after delivery to Meridian's shore warehouse.  Express delivery only shortens the lead time; it does not alter the warranty start date.   So...
- Likely cause: The facts were retrieved but the answer left them out or got them wrong. It can also be a strict judge or a weak test, so check it by hand.

## 9. Honest limitations

- Final score on this set: **17/28 (60.7%)**. It is not 100%, and the failures above are listed, not hidden.
- The agent and the judge are language models. Re-running the same set can change the score by one or two cases, so a 1-2 case difference between versions is not proof of improvement.
- Judge: key facts and refusals are checked by code first. A judge model from a different family than the agent only decides paraphrases and whether claims are supported. Judge models used: {'qwen/qwen3.8-27b': 9}.
- Test cases are generated by a model and verified only for fact-presence and unanswerability. A few may still be weak or too strict. Those are the ones worth checking by hand.
- Every change was checked against the whole set and reverted when the total score dropped or nothing it targeted was fixed. Rules that contained key facts from the tests were rejected, so the optimizer cannot teach the answers.
- The set is small (about 28 cases). Treat percentages as a rough guide.