# Manual review of the 3 remaining failures (HR demo, final agent v1, 26/29)

I read each failing case by hand. The automatic report labels them by category, but my reading differs for two of them.

| Case | Automatic label | My reading | Verdict |
|---|---|---|---|
| A09 | prompt_defect | The agent correctly says S3 staff must log arrival and departure in the HRIS portal. The expected fact "Grades S1 through S4" says who is covered, and the answer does not repeat it. | Test too strict; answer is correct |
| E02 | retrieval_miss | The question says "my own car" and "reimbursement rate", while the policy says "personal vehicle" and "reimbursed". Keyword (BM25) search matches exact words and does not stem or understand synonyms, so nothing matches and the agent refuses. | Real agent failure: vocabulary mismatch (no stemming, no semantic search) |
| M04 | retrieval_miss | The expected facts are capitalised section headings, which are not real facts. The agent's answer about travel lead times is reasonable. | Weak generated test |

## Conclusion
Only 1 of 3 failures (E02) is a real agent failure. The cause is keyword-only retrieval. A fix I did not have time for: add embedding search or rewrite the query before retrieval. The other 2 come from the generated tests, so the true accuracy is probably a little higher than 89.7%.
