# Retrieval eval — `phase3_bgem3_nosum`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.541 | 0.789 | 0.865 | 0.932 | 0.679 | 0.719 | 0.367 |
| cross_encoder | 0.632 | 0.842 | 0.887 | 0.932 | 0.742 | 0.774 | 0.400 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.323 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.967 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.769 | 0.923 | 0.793 |
| paraphrased | 20 | 0.300 | 0.800 | 0.800 | 0.500 |
| semantic | 76 | 0.500 | 0.855 | 0.947 | 0.657 |

### Misses (not in top-10): 9
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 40', 'Section 16'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q66 exp=['Rule 89'] top3=['section 50', 'Rule 96A', 'section 27'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q69 exp=['Rule 86A'] top3=['Rule 86', 'section 50', 'rule 86'] « Blocking of electronic credit ledger
- [semantic] q71 exp=['Rule 8'] top3=['Rule 12', 'Rule 12', 'Rule 20'] « Application form and procedure for registration
- [paraphrased] q94 exp=['Rule 36', 'Section 16'] top3=['section 42', 'Section 3', 'Rule 71'] « Excess input tax credit was claimed in GSTR-3B compared to G
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['Instruction No. 0l', 'Rule 71', 'Section 3'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q108 exp=['Section 75'] top3=['PEI Industries v. Union of India (High Court of Delhi)', 'Section 101', 'Section 104'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Instruction No. 0l', 'Instruction No. 0l'] « The department initiated recovery of self-assessed tax decla
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Section 69', 'Section 69', 'Instruction No. 01/2025-GST'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.600 | 1.000 | 1.000 | 0.717 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.950 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 1.000 | 0.855 |
| paraphrased | 20 | 0.400 | 0.650 | 0.800 | 0.504 |
| semantic | 76 | 0.592 | 0.908 | 0.934 | 0.732 |

### Misses (not in top-10): 9
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 36', 'section 31'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q10 exp=['Section 29'] top3=['Rule 20', 'Rule 22', 'Rule 23'] « Cancellation of GST registration
- [semantic] q22 exp=['Section 49'] top3=['section 50', 'section 9', 'Section 53'] « Manner of utilisation of input tax credit in the ledger
- [semantic] q54 exp=['Section 44'] top3=['section 52', 'Rule 62', 'Rule 80'] « Annual return filing requirement
- [semantic] q66 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'section 27'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q94 exp=['Rule 36', 'Section 16'] top3=['section 37', 'section 42', 'Chapter VI are contained in the said document 1 [****]:'] « Excess input tax credit was claimed in GSTR-3B compared to G
- [paraphrased] q105 exp=['Section 73'] top3=['Instruction No. 01/2022-23', 'Instruction No. 01/2022-23', 'section 49'] « Tax short paid due to clerical error was voluntarily deposit
- [paraphrased] q107 exp=['Section 50'] top3=['Administrative instructions for recovery of interest on net cash tax liability', 'Administrative instructions for recovery of interest on net cash tax liability', 'section 52'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Section 101', 'Section 113', 'Rule 133'] « No opportunity of personal hearing was given before passing 
