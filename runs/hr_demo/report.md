# ForgeAI quality report: hr_policy_assistant

## 1. Brief

I need an assistant that answers HR policy questions for shore staff of a shipping company, covering annual leave, sick leave, travel expenses, and also payroll tax questions.

## 2. Requirements

- **Scope:** Provides answers to shore-staff HR policy questions about annual leave, sick leave, travel expenses and payroll tax, referencing the company's policy documents.
- **Audience:** Shore-based employees of Meridian Maritime Ltd. who need HR-policy guidance.
- **Tone:** Professional yet conversational, clear and helpful.
- **Must answer:** Annual leave entitlements, Sick leave procedures, Travel expense reimbursement rules, Leave balance inquiries, Policy citation references, Eligibility criteria for leave, Travel booking process
- **Must refuse:** Requests for personal employee data, Legal advice beyond HR policy, Detailed payroll tax calculations, Advice on policy changes not yet effective, Non-HR or unrelated queries, Payroll tax information

## 3. Groundability check

Each requested topic was searched in the documents, judged by a model, and its evidence quote was verified word for word.

| Topic | Verdict | Source | Reason |
|---|---|---|---|
| Annual leave entitlements | supported | leave_policy.txt | The excerpts provide concrete rules on annual leave usage. |
| Sick leave procedures | supported | leave_policy.txt | The excerpts give concrete rules on sick-leave entitlement and procedures. |
| Travel expense reimbursement rules | supported | leave_policy.txt | the excerpts provide specific reimbursement rules |
| Payroll tax information | unsupported | - | No document text shares any keyword with this topic. |
| Leave balance inquiries | supported | leave_policy.txt | The excerpts provide specific rules governing leave balances. |
| Policy citation references | supported | travel_policy.txt | The excerpts provide concrete policy IDs and titles for citation |
| Eligibility criteria for leave | supported | leave_policy.txt | The excerpts provide concrete eligibility rules for multiple leave types. |
| Travel booking process | supported | travel_policy.txt | The excerpts provide concrete rules for travel booking, including emergency procedures. |

**Flagged as not answerable from the documents:** Payroll tax information. They were moved to the refuse list so the agent does not invent answers.

## 4. Final agent

- Version: v1 | retrieval: bm25, top_k=5, chunk_size=600
- Tools attached: none

## 5. Evaluation set

29 cases generated from the documents by prompts in `prompts/evalgen_*.txt` (none hand-written): {'answerable': 12, 'edge_ambiguous': 4, 'edge_multidoc': 4, 'out_of_scope': 9}.
Key facts were kept only if they appear word for word in the source text. Refusal questions were cross-checked so the documents cannot answer them.

## 6. Scorecard per iteration

| Version | Kept? | Overall | answerable | edge_ambiguous | edge_multidoc | out_of_scope | Failures by category |
|---|---|---|---|---|---|---|---|
| v0 | yes | 24/29 = 82.8% | 9/12 | 3/4 | 3/4 | 9/9 | {'retrieval_miss': 3, 'prompt_defect': 2} |
| v1 | yes | 26/29 = 89.7% | 11/12 | 3/4 | 3/4 | 9/9 | {'prompt_defect': 1, 'retrieval_miss': 2} |
| v2 | reverted | 25/29 = 86.2% | 11/12 | 3/4 | 2/4 | 9/9 | {'prompt_defect': 2, 'retrieval_miss': 1, 'hallucination': 1} |

## 7. Iteration log

| # | Failure type | Change | Why | Score | Decision | Fixed | Broke |
|---|---|---|---|---|---|---|---|
| 1 | retrieval_miss | top_k 3->5, chunk_size 400->600 | The key facts were not in the retrieved text, so search must return more and larger chunks. | 24/29 -> 26/29 | kept | ['A04'] | none |
| 2 | retrieval_miss | top_k 5->7, chunk_size 600->900 | The key facts were not in the retrieved text, so search must return more and larger chunks. | 26/29 -> 25/29 | reverted | none | ['M02'] |

## 8. What still fails and why

### A09 (answerable, prompt_defect)
- Question: Do I need to punch in every day as a S3 shore staff member?
- Expected: ['Grades S1 through S4', 'Meridian HRIS portal']
- Agent answered: Yes. As a non-managerial shore staff member in Grade S3, you are required to log your daily arrival and departure times through the Meridian HRIS portal.   Source: leave_policy.txt.
- Likely cause: The facts were retrieved but the answer left them out or got them wrong. It can also be a strict judge or a weak test, so check it by hand.

### E02 (edge_ambiguous, retrieval_miss)
- Question: What is the reimbursement rate for using my own car?
- Expected: ['USD 0.67 per mile', 'USD 0.42 per kilometer', 'excluding daily home-to-office commuting']
- Agent answered: I don't have that information in the company documents.
- Likely cause: The facts needed were not in the text that search returned (or the agent refused because of that). This is a search-quality problem, not a prompt problem.

### M04 (edge_multidoc, retrieval_miss)
- Question: Do shore-based employees covered by the leave policy need to follow the travel authorization lead times when they travel for business?
- Expected: ['shore-based employees of Meridian Maritime Ltd.', 'ALL SHORE PERSONNEL TRAVELING ON COMPANY BUSINESS']
- Agent answered: Shore-based employees are subject to the travel-authorization and booking lead-time rules set out in the Travel Policy. However, when travel is required because of an unscheduled mechanical breakdown, a port-state-control detention, or a cargo casualty, Port Captains and Technical Superintendents...
- Likely cause: The facts needed were not in the text that search returned (or the agent refused because of that). This is a search-quality problem, not a prompt problem.

## 9. Honest limitations

- Final score on this set: **26/29 (89.7%)**. It is not 100%, and the failures above are listed, not hidden.
- The agent and the judge are language models. Re-running the same set can change the score by one or two cases, so a 1-2 case difference between versions is not proof of improvement.
- Judge: key facts and refusals are checked by code first. A judge model from a different family than the agent only decides paraphrases and whether claims are supported. Judge models used: {'qwen/qwen3.8-27b': 17}.
- Test cases are generated by a model and verified only for fact-presence and unanswerability. A few may still be weak or too strict. Those are the ones worth checking by hand.
- Every change was checked against the whole set and reverted when the total score dropped or nothing it targeted was fixed. Rules that contained key facts from the tests were rejected, so the optimizer cannot teach the answers.
- The set is small (about 28 cases). Treat percentages as a rough guide.