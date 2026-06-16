# Retrieval eval — `t5_nojudg`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.511 | 0.774 | 0.850 | 0.940 | 0.654 | 0.694 | 0.186 |
| cross_encoder | 0.594 | 0.789 | 0.842 | 0.925 | 0.707 | 0.733 | 0.188 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.440 |
| exact_citation | 15 | 0.667 | 1.000 | 1.000 | 0.802 |
| judgment | 4 | 0.000 | 0.000 | 0.000 | 0.000 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.250 | 0.750 | 0.900 | 0.471 |
| semantic | 76 | 0.539 | 0.868 | 0.987 | 0.681 |

### Misses (not in top-10): 8
- [semantic] q71 exp=['Rule 8'] top3=['Rule 12', 'Rule 14', 'Rule 20'] « Application form and procedure for registration
- [paraphrased] q108 exp=['Section 75'] top3=['Instruction No. 01/2023-24-GST', 'Section 101', 'Section 113'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Section 63', 'Section 73'] « The department initiated recovery of self-assessed tax decla
- [judgment] q112 exp=['src:Ashish_Tyagi'] top3=['Instruction No. 02/2022-23', 'Instruction No. 01/2025-GST', 'Section 69'] « Was the arrest and detention of the taxpayer by DGGI lawful 
- [judgment] q113 exp=['src:PEI_Industries'] top3=['Rule 74', 'Section 75', 'section 73'] « Can an order under Section 74 be challenged citing exonerati
- [judgment] q114 exp=['src:Sai_Auto'] top3=['Section 111', 'Section 144', 'Section 160'] « Does non-supply of relied upon documents vitiate the adjudic
- [judgment] q115 exp=['src:Bhushan_Chandra_Deka'] top3=['Rule 23', 'Rule 22', 'Rule 21'] « Is a taxpayer entitled to restoration of GST registration ca
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Section 69', 'Instruction No. 01/2025-GST'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.567 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.950 |
| judgment | 4 | 0.000 | 0.000 | 0.000 | 0.000 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.865 |
| paraphrased | 20 | 0.450 | 0.550 | 0.850 | 0.510 |
| semantic | 76 | 0.579 | 0.908 | 0.974 | 0.730 |

### Misses (not in top-10): 10
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 36', 'Rule 40'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q66 exp=['Rule 89'] top3=['section 27', 'section 49', 'Section 54'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q97 exp=['Rule 89'] top3=['Rule 95', 'section 55', 'section 2'] « The taxpayer submitted a recomputed statement for refund on 
- [paraphrased] q107 exp=['Section 50'] top3=['Administrative instructions for recovery of interest on net cash tax liability', 'Section 43A', 'section 42'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Section 113', 'Section 101', 'Instruction No. 01/2023-24-GST'] « No opportunity of personal hearing was given before passing 
- [judgment] q112 exp=['src:Ashish_Tyagi'] top3=['Instruction No. 01/2022-23', 'Instruction No. 02/2022-23', 'Instruction No. 03/2022-23'] « Was the arrest and detention of the taxpayer by DGGI lawful 
- [judgment] q113 exp=['src:PEI_Industries'] top3=['section 74A', 'section 73', 'Section 129'] « Can an order under Section 74 be challenged citing exonerati
- [judgment] q114 exp=['src:Sai_Auto'] top3=['Section 111', 'Section 161', 'Section 160'] « Does non-supply of relied upon documents vitiate the adjudic
- [judgment] q115 exp=['src:Bhushan_Chandra_Deka'] top3=['Rule 23', 'Rule 22', 'section 39'] « Is a taxpayer entitled to restoration of GST registration ca
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Section 69', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg'] « Instruction on the power to arrest under Section 69 of the C
