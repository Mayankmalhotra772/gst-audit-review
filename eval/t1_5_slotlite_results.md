# Retrieval eval — `t1_5_slotlite`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.594 | 0.820 | 0.895 | 0.940 | 0.718 | 0.757 | 0.195 |
| cross_encoder | 0.617 | 0.857 | 0.895 | 0.932 | 0.740 | 0.776 | 0.195 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.400 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.967 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.846 | 0.846 | 0.795 |
| paraphrased | 20 | 0.400 | 0.800 | 0.850 | 0.543 |
| semantic | 76 | 0.566 | 0.895 | 0.961 | 0.708 |

### Misses (not in top-10): 8
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 40', 'Rule 36'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q66 exp=['Rule 89'] top3=['section 50', 'Rule 96A', 'Section 54'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q71 exp=['Rule 8'] top3=['Rule 12', 'Rule 20', 'Instruction No. 03/2025-GST'] « Application form and procedure for registration
- [paraphrased] q107 exp=['Section 50'] top3=['Administrative instructions for recovery of interest on net cash tax liability', 'section 52', 'Section 43A'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['PEI Industries v. Union of India (High Court of Delhi)', 'Sai Auto Mobiles v. Commissioner Central Goods Service Tax and Central Excise (High Court of Allahabad)', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'section 74A', 'CHAPTER XV: DEMANDS AND RECOVERY 81–91'] « The department initiated recovery of self-assessed tax decla
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Section 69', 'section 46', 'Instruction No. 01/2025-GST'] « Instruction on the power to arrest under Section 69 of the C
- [notification] q119 exp=['src:Instructuon-No-02-2022-23-INV'] top3=['Instruction No. 01/2025-GST', 'Section 69', 'Ashish Tyagi v. Director General of GST Intelligence (High Court of Allahabad)'] « Conditions precedent and procedure for arrest under GST

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.600 | 1.000 | 1.000 | 0.733 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.950 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 0.923 | 0.846 |
| paraphrased | 20 | 0.400 | 0.600 | 0.850 | 0.505 |
| semantic | 76 | 0.566 | 0.934 | 0.934 | 0.729 |

### Misses (not in top-10): 9
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 36', 'Rule 40'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q10 exp=['Section 29'] top3=['Rule 20', 'Rule 22', 'Rule 23'] « Cancellation of GST registration
- [semantic] q22 exp=['Section 49'] top3=['section 50', 'section 9', 'Section 53'] « Manner of utilisation of input tax credit in the ledger
- [semantic] q54 exp=['Section 44'] top3=['section 52', 'Rule 62', 'Rule 80'] « Annual return filing requirement
- [semantic] q66 exp=['Rule 89'] top3=['Section 54', 'section 27', 'Rule 96A'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q94 exp=['Rule 36', 'Section 16'] top3=['section 37', 'Section 155', 'section 42'] « Excess input tax credit was claimed in GSTR-3B compared to G
- [paraphrased] q102 exp=['Section 17'] top3=['section 18', 'Section 41', 'Section 43A'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['Rule 109B', 'section 50', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [notification] q119 exp=['src:Instructuon-No-02-2022-23-INV'] top3=['Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Instruction No. 01/2025-GST', 'Section 69'] « Conditions precedent and procedure for arrest under GST
