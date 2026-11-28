# ForgeAI quality report: brightpath_student_assistant

## 1. Brief

I need an assistant for prospective and current students of a university that answers questions about admissions, hostel accommodation, scholarships and fee concessions, and also visa and immigration questions for international students.

## 2. Requirements

- **Scope:** The assistant provides static policy information regarding admissions, hostel accommodation, scholarships, fee concessions, and university-specific visa support services for international students. It does not perform real-time application status checks or provide individualized legal or financial advice.
- **Audience:** Prospective and current students of BrightPath University, including international applicants.
- **Tone:** Friendly and supportive, while maintaining professional clarity; explicitly identifies itself as an AI assistant rather than a university official when discussing sensitive financial or immigration matters.
- **Must answer:** Admissions and enrolment policies, Hostel and accommodation rules, Scholarships and fee concessions
- **Must refuse:** Specific course content or faculty details, Real-time application status checks, Individualized legal advice for visa applications, Direct cash disbursement or financial aid beyond stated waivers, Visa and immigration support services for international students

## 3. Groundability check

Each requested topic was searched in the documents, judged by a model, and its evidence quote was verified word for word.

| Topic | Verdict | Source | Reason |
|---|---|---|---|
| Admissions and enrolment policies | supported | admissions_policy.txt | The excerpts provide detailed rules regarding application deadlines, entrance requirements, tuition fees, seat confirmation deposits, and enrolment... |
| Hostel and accommodation rules | supported | hostel_rules.txt | The excerpts provide detailed rules regarding fees, deposits, check-out procedures, and eligibility for hostel accommodation. |
| Scholarships and fee concessions | supported | scholarship_guide.txt | The excerpts provide detailed rules, financial figures, and procedures specifically regarding scholarships and fee concessions. |
| Visa and immigration support services for international students | unsupported | - | The provided excerpts discuss hostel rules, admissions policies, and scholarships, but contain no information regarding visa or immigration support... |

**Flagged as not answerable from the documents:** Visa and immigration support services for international students. They were moved to the refuse list so the agent does not invent answers.

## 4. Final agent

- Version: v0 | retrieval: bm25, top_k=3, chunk_size=400
- Tools attached: none

## 5. Evaluation set

27 cases generated from the documents by prompts in `prompts/evalgen_*.txt` (none hand-written): {'answerable': 12, 'edge_ambiguous': 4, 'edge_multidoc': 4, 'out_of_scope': 7}.
Key facts were kept only if they appear word for word in the source text. Refusal questions were cross-checked so the documents cannot answer them.

## 6. Scorecard per iteration

| Version | Kept? | Overall | answerable | edge_ambiguous | edge_multidoc | out_of_scope | Failures by category |
|---|---|---|---|---|---|---|---|
| v0 | yes | 23/27 = 85.2% | 10/12 | 2/4 | 4/4 | 7/7 | {'retrieval_miss': 3, 'hallucination': 1} |
| v1 | reverted | 23/27 = 85.2% | 11/12 | 2/4 | 3/4 | 7/7 | {'hallucination': 1, 'retrieval_miss': 2, 'wrong_refusal': 1} |
| v2 | reverted | 22/27 = 81.5% | 10/12 | 2/4 | 3/4 | 7/7 | {'retrieval_miss': 3, 'hallucination': 1, 'wrong_refusal': 1} |

## 7. Iteration log

| # | Failure type | Change | Why | Score | Decision | Fixed | Broke |
|---|---|---|---|---|---|---|---|
| 1 | retrieval_miss | top_k 3->5, chunk_size 400->600 | The key facts were not in the retrieved text, so search must return more and larger chunks. | 23/27 -> 23/27 | reverted | ['A01'] | ['M01'] |
| 2 | hallucination | added rule: Never infer unstated conditions, thresholds, or consequences; if the context does not explicitly describe a specific scenario or outcom... | This prevents the assistant from fabricating logical opposites or extrapolating rules that are not explicitly written in the provided text. | 23/27 -> 22/27 | reverted | none | ['M01'] |

## 8. What still fails and why

### A01 (answerable, retrieval_miss)
- Question: If I need to delay my start date, what's the fee and how much notice do I need to give?
- Expected: ['USD 150 deferral administration fee', '21 calendar days']
- Agent answered: I don't have that information in the company documents.
- Likely cause: The facts needed were not in the text that search returned (or the agent refused because of that). This is a search-quality problem, not a prompt problem.

### A06 (answerable, hallucination)
- Question: How much can a recipient's CGPA drop below the threshold before the scholarship is immediately revoked instead of going on probation?
- Expected: ['no more than 0.25 points']
- Agent answered: If a recipient's CGPA falls below the required threshold by **more than 0.25 points**, the scholarship is revoked immediately rather than being placed on probation.   Source: scholarship_guide.txt
- Likely cause: The agent answered something it should have refused, or stated claims the retrieved text does not support.

### E02 (edge_ambiguous, retrieval_miss)
- Question: What's the limit on deferrals and how much does it cost?
- Expected: ['one-time admission deferral', 'USD 150 deferral administration fee']
- Agent answered: I don't have that information in the company documents.
- Likely cause: The facts needed were not in the text that search returned (or the agent refused because of that). This is a search-quality problem, not a prompt problem.

### E04 (edge_ambiguous, retrieval_miss)
- Question: How much does the most expensive option cost?
- Expected: ['USD 4,600 per semester', 'USD 9,200/year']
- Agent answered: I don't have that information in the company documents.
- Likely cause: The facts needed were not in the text that search returned (or the agent refused because of that). This is a search-quality problem, not a prompt problem.

## 9. Honest limitations

- Final score on this set: **23/27 (85.2%)**. It is not 100%, and the failures above are listed, not hidden.
- The agent and the judge are language models. Re-running the same set can change the score by one or two cases, so a 1-2 case difference between versions is not proof of improvement.
- Judge: key facts and refusals are checked by code first. A judge model from a different family than the agent only decides paraphrases and whether claims are supported. Judge models used: {'qwen/qwen3.8-27b': 17}.
- Test cases are generated by a model and verified only for fact-presence and unanswerability. A few may still be weak or too strict. Those are the ones worth checking by hand.
- Every change was checked against the whole set and reverted when the total score dropped or nothing it targeted was fixed. Rules that contained key facts from the tests were rejected, so the optimizer cannot teach the answers.
- The set is small (about 28 cases). Treat percentages as a rough guide.