# End-to-end scorecard

set=/Users/mayankmalhotra/Developer/thesis/gst-audit-review/eval/e2e_eval.json  n=3  elapsed=29s

| Metric | Target | Result | Pass |
|--------|--------|--------|------|
| MRR | > 0.75 | 0.333 | ✗ |
| TopK@5 | > 0.85 | 0.333 | ✗ |
| Accuracy | > 0.80 | 0.000 | ✗ |
| Recall@5 | > 0.85 | 0.333 | ✗ |
| Faithfulness | > 0.90 | 0.278 | ✗ |

Auxiliary (not gated):
- AnswerRelevance(addresses_issue): 1.000
- StrictAccuracy(addresses AND cites): 0.000
