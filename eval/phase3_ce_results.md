# Retrieval eval — `phase3_ce`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| cross_encoder | 0.602 | 0.820 | 0.880 | 0.902 | 0.719 | 0.757 | 0.412 |

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.540 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.950 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.615 | 1.000 | 1.000 | 0.763 |
| paraphrased | 20 | 0.400 | 0.600 | 0.650 | 0.465 |
| semantic | 76 | 0.592 | 0.895 | 0.921 | 0.729 |

### Misses (not in top-10): 13
- [semantic] q10 exp=['Section 29'] top3=['Rule 20', 'Rule 20', 'Rule 22'] « Cancellation of GST registration
- [semantic] q12 exp=['Section 31'] top3=['Rule 46', 'Rule 46', 'Rule 53'] « What must a tax invoice contain?
- [semantic] q22 exp=['Section 49'] top3=['section 50', 'Section 53', 'Section 9'] « Manner of utilisation of input tax credit in the ledger
- [semantic] q54 exp=['Section 44'] top3=['section 51', 'section 39', 'section 52'] « Annual return filing requirement
- [semantic] q66 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'section 27'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q69 exp=['Rule 86A'] top3=['rule 36', 'rule 36', 'rule 864'] « Blocking of electronic credit ledger
- [paraphrased] q97 exp=['Rule 89'] top3=['Section 73', 'Section 74', 'Section 142'] « The taxpayer submitted a recomputed statement for refund on 
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['section 42', 'Section 42', 'Instruction No. 01/2022-23'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q102 exp=['Section 17'] top3=['section 18', 'rule 12', 'section 73'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q105 exp=['Section 73'] top3=['Instruction No. 01/2022-23', 'Instruction No. 01/2022-23', 'section 52'] « Tax short paid due to clerical error was voluntarily deposit
- [paraphrased] q107 exp=['Section 50'] top3=['Administrative instructions for recovery of interest on net cash tax liability', 'Administrative instructions for recovery of interest on net cash tax liability', 'Section 88'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Section 63', 'Section 104', 'Section 98'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q109 exp=['Section 65'] top3=['Rule 101', 'Rule 101', 'Instruction No. 01/2022-23'] « The taxpayer seeks dropping of audit observations after payi
