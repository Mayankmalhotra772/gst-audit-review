# Retrieval eval — `phase3_bgem3`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.526 | 0.805 | 0.887 | 0.955 | 0.674 | 0.721 | 0.377 |
| cross_encoder | 0.632 | 0.835 | 0.872 | 0.940 | 0.739 | 0.767 | 0.402 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.413 |
| exact_citation | 15 | 0.733 | 1.000 | 1.000 | 0.847 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 1.000 | 0.824 |
| paraphrased | 20 | 0.350 | 0.800 | 0.850 | 0.512 |
| semantic | 76 | 0.487 | 0.868 | 0.961 | 0.657 |

### Misses (not in top-10): 6
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 40', 'section 18'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q66 exp=['Rule 89'] top3=['Section 54', 'section 50', 'Section 54'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q69 exp=['Rule 86A'] top3=['Rule 86', 'section 50', 'section 49'] « Blocking of electronic credit ledger
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['Instruction No. 0l', 'Rule 71', 'Rule 75'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q108 exp=['Section 75'] top3=['PEI Industries v. Union of India (High Court of Delhi)', 'Section 104', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Instruction No. 0l', 'section 74A'] « The department initiated recovery of self-assessed tax decla

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.600 | 1.000 | 1.000 | 0.717 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.950 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 1.000 | 0.854 |
| paraphrased | 20 | 0.400 | 0.600 | 0.850 | 0.507 |
| semantic | 76 | 0.592 | 0.895 | 0.934 | 0.727 |

### Misses (not in top-10): 8
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 36', 'section 31'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q10 exp=['Section 29'] top3=['Rule 20', 'Rule 22', 'Rule 23'] « Cancellation of GST registration
- [semantic] q22 exp=['Section 49'] top3=['section 50', 'section 9', 'Section 53'] « Manner of utilisation of input tax credit in the ledger
- [semantic] q54 exp=['Section 44'] top3=['section 52', 'Rule 62', 'Rule 80'] « Annual return filing requirement
- [semantic] q66 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'section 27'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q107 exp=['Section 50'] top3=['Administrative instructions for recovery of interest on net cash tax liability', 'Administrative instructions for recovery of interest on net cash tax liability', 'section 52'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Rule 109B', 'section 50', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q109 exp=['Section 65'] top3=['Instruction No. 01/2022-23', 'Rule 101', 'Rule 101'] « The taxpayer seeks dropping of audit observations after payi
