# Retrieval eval — `phase3`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.541 | 0.767 | 0.880 | 0.947 | 0.675 | 0.719 | 0.402 |
| cross_encoder | 0.632 | 0.774 | 0.835 | 0.880 | 0.715 | 0.740 | 0.362 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.457 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.967 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.846 | 0.846 | 0.923 | 0.856 |
| paraphrased | 20 | 0.200 | 0.750 | 0.850 | 0.402 |
| semantic | 76 | 0.500 | 0.882 | 0.961 | 0.655 |

### Misses (not in top-10): 7
- [semantic] q10 exp=['Section 29'] top3=['Rule 20', 'Rule 20', 'CHAPTER VI: REGISTRATION 35–42'] « Cancellation of GST registration
- [semantic] q66 exp=['Rule 89'] top3=['section 27', 'Section 54', 'Section 54'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q71 exp=['Rule 8'] top3=['CHAPTER VI: REGISTRATION 35–42', 'Instruction No. 03/2025-GST', 'Rule 20'] « Application form and procedure for registration
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['section 42', 'Rule 71', 'section 39'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q108 exp=['Section 75'] top3=['Section 98', 'Section 63', 'Section 98'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Instruction No. 0l', 'Section 78'] « The department initiated recovery of self-assessed tax decla
- [notification] q120 exp=['src:Instruction-04-19-20'] top3=['section 67', 'Rule 140', 'Rule 140'] « Release of seized goods under Section 67 and Rule 140

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.800 | 1.000 | 1.000 | 0.850 |
| exact_citation | 15 | 0.933 | 0.933 | 0.933 | 0.933 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.615 | 0.923 | 1.000 | 0.742 |
| paraphrased | 20 | 0.350 | 0.550 | 0.600 | 0.435 |
| semantic | 76 | 0.618 | 0.855 | 0.908 | 0.717 |

### Misses (not in top-10): 16
- [semantic] q10 exp=['Section 29'] top3=['Rule 21', 'Rule 22', 'Rule 23'] « Cancellation of GST registration
- [semantic] q31 exp=['Section 65'] top3=['CHAPTER XIII: AUDIT 75–76', 'Instruction No. 01/2020-21', 'Instruction No. 03/2022-23'] « Audit by tax authorities
- [semantic] q34 exp=['Section 69'] top3=['Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Section 70', 'section 46'] « Power to arrest a person under GST
- [semantic] q54 exp=['Section 44'] top3=['section 52', 'Rule 80', 'section 51'] « Annual return filing requirement
- [semantic] q66 exp=['Rule 89'] top3=['Rule 96A', 'Section 16', 'Section 54'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q69 exp=['Rule 86A'] top3=['rule 36', 'rule 36', 'rule 86'] « Blocking of electronic credit ledger
- [semantic] q73 exp=['Rule 89'] top3=['Section 53', 'Section 54', 'Section 54'] « Manner of claiming refund of tax
- [exact_citation] q89 exp=['Rule 86A'] top3=['rule 86', 'rule 864', 'Rule 86'] « Rule 86A
- [paraphrased] q97 exp=['Rule 89'] top3=['Rule 90', 'Section 142', 'Section 74'] « The taxpayer submitted a recomputed statement for refund on 
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['Section 42', 'section 42', 'Instruction No. 01/2022-23'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q102 exp=['Section 17'] top3=['section 18', 'section 73', 'rule 12'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q105 exp=['Section 73'] top3=['Instruction No. 01/2022-23', 'Section 49A', 'section 47'] « Tax short paid due to clerical error was voluntarily deposit
- [paraphrased] q107 exp=['Section 50'] top3=['Administrative instructions for recovery of interest on net cash tax liability', 'Administrative instructions for recovery of interest on net cash tax liability', 'Section 88'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Section 104', 'Section 63', 'Rule 133'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q109 exp=['Section 65'] top3=['Rule 101', 'Rule 102', 'Section 66'] « The taxpayer seeks dropping of audit observations after payi
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 01/2022-23', 'Section 78', 'section 83'] « The department initiated recovery of self-assessed tax decla
