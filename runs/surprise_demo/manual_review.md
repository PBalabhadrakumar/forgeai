# Manual review of the 4 remaining failures (surprise run, final agent v0, 23/27 = 85.2%)

The reported score is unchanged. This review explains the failures; it does not replace the score.

| Case | Automatic label | My reading | Verdict |
|---|---|---|---|
| A01, E02 | retrieval_miss | A01 asks to "delay my start date" and E02 says "deferrals", while the policy says "deferral". Keyword (BM25) search does not stem words or match synonyms, so nothing matches and the agent refuses | Real failure: vocabulary mismatch |
| E04 | retrieval_miss | "How much does the most expensive option cost?" has no context and needs a comparison across a whole fee table | Weak test |
| A06 | hallucination | The policy says a drop of no more than 0.25 points leads to probation (1 semester at 50% of the award). It does not state the consequence of a larger drop. The agent asserted that a larger drop means immediate revocation, which is an unsupported inference | Real failure (borderline): the question invites an inference the text does not make |

## Conclusion
3 of 4 failures are real agent failures: A01 and E02 (vocabulary mismatch in keyword search) and A06 (an unsupported inference). Only E04 is a weak test. The retrieval root cause is the same as HR E02 and ship A08, so it appears in all three demos.

## What the loop did
Both fix attempts were reverted (v1 fixed A01 but broke M01 for no net gain; v2 lowered the score to 22/27), so the baseline v0 is the final agent.

## Fix I did not have time for
Add stemming and semantic search, or rewrite the question before retrieval. I did not change retrieval, because the cached results and committed artifacts depend on the current behaviour.