# Manual review of the 11 failures (ship-spares demo, final agent v2, 17/28 = 60.7%)

The reported score is unchanged. This review explains the failures; it does not replace the score.

| Case | Automatic label | My reading | Verdict |
|---|---|---|---|
| A01, A06, A13 | prompt_defect | Stock answers are correct (3, 16, 39 units). The test also requires the part ID, which the question did not ask for | Test too strict |
| A11 | prompt_defect | "Lead time: 24 days, Supplier: SUP-D" is correct; the judge rejected the string supplier_id=SUP-D | Judge too strict |
| E03 | prompt_defect | "The supplier pays 100% of return shipping" is correct; expected facts include a heading and an unasked deadline | Test too strict |
| M02, M03 | prompt_defect | Expected facts are premises of the question, not the answer. I checked both answers against warranty_returns.txt (lines 6 and 26) and they are correct | Weak test |
| E04, M01 | retrieval_miss | E04 is ambiguous without context; M01 asks "which supplier" when all four qualify | Bad test |
| A08 | retrieval_miss | The express-delivery rule was not retrieved: "faster" never matches the document's word "Express" | Real failure (keyword search) |
| E02 | wrong_refusal | The agent refused a late-penalty question that the documents answer | Real failure |

## Conclusion
2 of 11 failures are real agent failures (A08, E02). My manual estimate is about 17/19 = 89% if the 9 weak cases are set aside; this estimate is mine, not the pipeline's.

## What the loop got wrong
- It picks the largest failure category first, so it never tried the retrieval fix on this demo even though retrieval misses existed.
- It added three near-identical prompt rules ("include every data field"), which partly teaches the test format (CSV tests put identifiers into the expected facts).
- Fixes I did not have time for: drop identifiers and question premises from key facts at generation time; try the retrieval fix before prompt rules; add synonym-aware retrieval.
