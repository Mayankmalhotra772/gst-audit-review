# Retrieval eval — `t1_rule86a`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.594 | 0.797 | 0.872 | 0.947 | 0.712 | 0.745 | 0.373 |
| cross_encoder | 0.617 | 0.842 | 0.872 | 0.917 | 0.731 | 0.763 | 0.408 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.373 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.967 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.846 | 0.923 | 0.799 |
| paraphrased | 20 | 0.400 | 0.700 | 0.850 | 0.539 |
| semantic | 76 | 0.566 | 0.882 | 0.961 | 0.700 |

### Misses (not in top-10): 7
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 40', 'Rule 36'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q66 exp=['Rule 89'] top3=['section 50', 'Rule 96A', 'Section 54'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q71 exp=['Rule 8'] top3=['Rule 12', 'Rule 12', 'Rule 20'] « Application form and procedure for registration
- [paraphrased] q107 exp=['Section 50'] top3=['Administrative instructions for recovery of interest on net cash tax liability', 'Administrative instructions for recovery of interest on net cash tax liability', 'section 52'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['PEI Industries v. Union of India (High Court of Delhi)', 'Sai Auto Mobiles v. Commissioner Central Goods Service Tax and Central Excise (High Court of Allahabad)', 'Sai Auto Mobiles v. Commissioner Central Goods Service Tax and Central Excise (High Court of Allahabad)'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Instruction No. 0l', 'Instruction No. 0l'] « The department initiated recovery of self-assessed tax decla
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Section 69', 'Section 69', 'section 46'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.600 | 1.000 | 1.000 | 0.717 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.950 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 1.000 | 0.855 |
| paraphrased | 20 | 0.400 | 0.550 | 0.700 | 0.486 |
| semantic | 76 | 0.566 | 0.908 | 0.934 | 0.719 |

### Misses (not in top-10): 11
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 36', 'Rule 40'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q10 exp=['Section 29'] top3=['Rule 20', 'Rule 22', 'Rule 23'] « Cancellation of GST registration
- [semantic] q22 exp=['Section 49'] top3=['section 50', 'section 9', 'Section 53'] « Manner of utilisation of input tax credit in the ledger
- [semantic] q54 exp=['Section 44'] top3=['section 52', 'Rule 62', 'Rule 80'] « Annual return filing requirement
- [semantic] q66 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'section 27'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q94 exp=['Rule 36', 'Section 16'] top3=['section 37', 'Section 155', 'section 42'] « Excess input tax credit was claimed in GSTR-3B compared to G
- [paraphrased] q102 exp=['Section 17'] top3=['section 18', 'Section 41', 'Section 43A'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q105 exp=['Section 73'] top3=['Instruction No. 01/2022-23', 'Instruction No. 01/2022-23', 'section 49'] « Tax short paid due to clerical error was voluntarily deposit
- [paraphrased] q107 exp=['Section 50'] top3=['Administrative instructions for recovery of interest on net cash tax liability', 'Administrative instructions for recovery of interest on net cash tax liability', 'section 52'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Rule 109B', 'section 50', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q109 exp=['Section 65'] top3=['Instruction No. 01/2022-23', 'Rule 101', 'Instruction No. 01/2022-23'] « The taxpayer seeks dropping of audit observations after payi
