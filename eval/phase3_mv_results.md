# Retrieval eval — `phase3_mv`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.549 | 0.774 | 0.865 | 0.910 | 0.669 | 0.713 | 0.376 |
| cross_encoder | 0.564 | 0.774 | 0.872 | 0.925 | 0.688 | 0.729 | 0.415 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.413 |
| exact_citation | 15 | 0.867 | 1.000 | 1.000 | 0.922 |
| judgment | 4 | 0.750 | 1.000 | 1.000 | 0.812 |
| notification | 13 | 0.769 | 0.923 | 0.923 | 0.804 |
| paraphrased | 20 | 0.350 | 0.700 | 0.750 | 0.494 |
| semantic | 76 | 0.513 | 0.855 | 0.921 | 0.652 |

### Misses (not in top-10): 12
- [semantic] q12 exp=['Section 31'] top3=['Rule 54', 'Rule 54', 'Chapter VI are contained in the said document 1 [****]:'] « What must a tax invoice contain?
- [semantic] q54 exp=['Section 44'] top3=['section 51', 'section 52', 'section 39'] « Annual return filing requirement
- [semantic] q67 exp=['Rule 46'] top3=['Rule 47', 'Rule 47', 'Rule 53'] « Format and rules for issuing a tax invoice
- [semantic] q69 exp=['Rule 86A'] top3=['Rule 86', 'section 49', 'section 50'] « Blocking of electronic credit ledger
- [semantic] q71 exp=['Rule 8'] top3=['section 48', 'section 48', 'Instruction No. 03/2025-GST'] « Application form and procedure for registration
- [semantic] q73 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'Rule 96'] « Manner of claiming refund of tax
- [paraphrased] q94 exp=['Rule 36', 'Section 16'] top3=['Section 21', 'Section 3', 'section 50'] « Excess input tax credit was claimed in GSTR-3B compared to G
- [paraphrased] q95 exp=['Section 9'] top3=['Section 41', 'Section 7', 'Section 5'] « Reverse charge was not discharged on goods transport agency 
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['Instruction No. 0l', 'Rule 71', 'Rule 75'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q107 exp=['Section 50'] top3=['Administrative instructions for recovery of interest on net cash tax liability', 'Administrative instructions for recovery of interest on net cash tax liability', 'Section 75'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Instruction No. 0l', 'Section 43A'] « The department initiated recovery of self-assessed tax decla
- [notification] q120 exp=['src:Instruction-04-19-20'] top3=['Rule 140', 'Rule 140', 'Rule 141'] « Release of seized goods under Section 67 and Rule 140

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.407 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.950 |
| judgment | 4 | 0.750 | 0.750 | 1.000 | 0.781 |
| notification | 13 | 0.615 | 1.000 | 1.000 | 0.772 |
| paraphrased | 20 | 0.350 | 0.600 | 0.750 | 0.444 |
| semantic | 76 | 0.553 | 0.895 | 0.934 | 0.700 |

### Misses (not in top-10): 10
- [semantic] q12 exp=['Section 31'] top3=['Rule 46', 'Rule 54', 'Rule 53'] « What must a tax invoice contain?
- [semantic] q22 exp=['Section 49'] top3=['section 50', 'Section 53', 'Section 9'] « Manner of utilisation of input tax credit in the ledger
- [semantic] q54 exp=['Section 44'] top3=['section 52', 'section 51', 'section 52'] « Annual return filing requirement
- [semantic] q66 exp=['Rule 89'] top3=['section 27', 'section 50', 'Rule 96A'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q73 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'Rule 95'] « Manner of claiming refund of tax
- [paraphrased] q95 exp=['Section 9'] top3=['Section 93', 'Section 41', 'CHAPTER IV: PAYMENT OF TAX 376-376'] « Reverse charge was not discharged on goods transport agency 
- [paraphrased] q97 exp=['Rule 89'] top3=['Rule 95', 'section 55', 'Rule 91'] « The taxpayer submitted a recomputed statement for refund on 
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['section 42', 'section 52', 'Rule 71'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q102 exp=['Section 17'] top3=['section 18', 'section 74', 'section 31'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['Section 102', 'Section 101', 'Section 101'] « No opportunity of personal hearing was given before passing 
