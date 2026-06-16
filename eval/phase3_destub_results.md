# Retrieval eval — `phase3_destub`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.534 | 0.759 | 0.850 | 0.917 | 0.667 | 0.706 | 0.377 |
| cross_encoder | 0.541 | 0.789 | 0.872 | 0.925 | 0.679 | 0.722 | 0.391 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 0.600 | 1.000 | 0.433 |
| exact_citation | 15 | 0.800 | 1.000 | 1.000 | 0.889 |
| judgment | 4 | 0.750 | 1.000 | 1.000 | 0.812 |
| notification | 13 | 0.769 | 0.923 | 1.000 | 0.813 |
| paraphrased | 20 | 0.300 | 0.650 | 0.700 | 0.441 |
| semantic | 76 | 0.513 | 0.868 | 0.934 | 0.665 |

### Misses (not in top-10): 11
- [semantic] q54 exp=['Section 44'] top3=['section 51', 'section 52', 'section 39'] « Annual return filing requirement
- [semantic] q66 exp=['Rule 89'] top3=['Section 54', 'Rule 96A', 'Section 54'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q69 exp=['Rule 86A'] top3=['Rule 86', 'Rule 86', 'Instruction No. 01/2023-GST'] « Blocking of electronic credit ledger
- [semantic] q71 exp=['Rule 8'] top3=['Rule 12', 'Instruction No. 03/2025-GST', 'Rule 12'] « Application form and procedure for registration
- [semantic] q73 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'Section 55'] « Manner of claiming refund of tax
- [paraphrased] q94 exp=['Rule 36', 'Section 16'] top3=['section 73', 'section 50', 'section 42'] « Excess input tax credit was claimed in GSTR-3B compared to G
- [paraphrased] q95 exp=['Section 9'] top3=['Section 7', 'CHAPTER XI: REFUNDS 67–71', 'CHAPTER V: INSPECTION, SEARCH SEIZURE AND ARREST 377-377'] « Reverse charge was not discharged on goods transport agency 
- [paraphrased] q97 exp=['Rule 89'] top3=['Rule 91', 'Section 142', 'Section 73'] « The taxpayer submitted a recomputed statement for refund on 
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['Rule 71', 'Rule 75', 'section 42'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q108 exp=['Section 75'] top3=['Section 113', 'Section 63', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Instruction No. 0l', 'Instruction No. 0l'] « The department initiated recovery of self-assessed tax decla

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.300 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.950 |
| judgment | 4 | 0.750 | 0.750 | 1.000 | 0.792 |
| notification | 13 | 0.615 | 1.000 | 1.000 | 0.772 |
| paraphrased | 20 | 0.300 | 0.550 | 0.750 | 0.398 |
| semantic | 76 | 0.539 | 0.908 | 0.934 | 0.703 |

### Misses (not in top-10): 10
- [semantic] q12 exp=['Section 31'] top3=['Rule 46', 'Rule 54', 'Rule 53'] « What must a tax invoice contain?
- [semantic] q22 exp=['Section 49'] top3=['section 50', 'Section 53', 'Section 9'] « Manner of utilisation of input tax credit in the ledger
- [semantic] q54 exp=['Section 44'] top3=['section 52', 'section 51', 'section 52'] « Annual return filing requirement
- [semantic] q66 exp=['Rule 89'] top3=['section 27', 'section 50', 'Rule 96A'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q73 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'Rule 95'] « Manner of claiming refund of tax
- [paraphrased] q94 exp=['Rule 36', 'Section 16'] top3=['Section 42', 'section 42', 'section 50'] « Excess input tax credit was claimed in GSTR-3B compared to G
- [paraphrased] q97 exp=['Rule 89'] top3=['Rule 95', 'section 55', 'Rule 91'] « The taxpayer submitted a recomputed statement for refund on 
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['section 42', 'Section 61', 'Rule 71'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q102 exp=['Section 17'] top3=['section 18', 'Section 41', 'section 31'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['Section 102', 'Section 101', 'Section 101'] « No opportunity of personal hearing was given before passing 
