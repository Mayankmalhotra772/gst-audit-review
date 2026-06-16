# Retrieval eval — `t8_full_vec`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.323 | 0.767 | 0.857 | 0.925 | 0.556 | 0.626 | 0.188 |
| cross_encoder | 0.338 | 0.789 | 0.902 | 0.925 | 0.571 | 0.652 | 0.198 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 0.800 | 1.000 | 0.425 |
| exact_citation | 15 | 0.133 | 0.933 | 1.000 | 0.507 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.692 | 0.923 | 0.923 | 0.795 |
| paraphrased | 20 | 0.150 | 0.600 | 0.750 | 0.338 |
| semantic | 76 | 0.316 | 0.895 | 0.947 | 0.568 |

### Misses (not in top-10): 10
- [semantic] q10 exp=['Section 29'] top3=['[2024] 165 taxmann.com 350 (High Court Of Delhi, 2024) (cont. 1)', 'Rule 20', 'CHAPTER VI: REGISTRATION 35–42'] « Cancellation of GST registration
- [semantic] q17 exp=['Section 7'] top3=['Columbia Asia Hospitals (P.) Ltd, In re (Appellate Authority For Advance Ruling, Karnataka, 2018) (cont. 15)', 'Rule 35', 'Section 6'] « What is the scope of supply under GST?
- [semantic] q66 exp=['Rule 89'] top3=['Nahar Industrial Enterprises Ltd v. Union of India (High Court Of Rajasthan, 2023) (cont. 4)', 'Section 21', 'Rule 37'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q71 exp=['Rule 8'] top3=['Hari Enterprises v. Union of India (High Court Of Gujarat, 2024) (cont. 10)', 'Rule 12', 'Rule 14'] « Application form and procedure for registration
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['Ambika Stores v. Deputy State Tax Officer-I (High Court Of Madras, 2024) (cont. 2)', 'Section 51', 'Instruction No. 0l'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q102 exp=['Section 17'] top3=['A.M. Motors, In re (Authority For Advance Rulings, Kerala, 2018) (cont. 1)', 'Section 16', 'Section 18'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q107 exp=['Section 50'] top3=['Vandana Global Ltd v. Principal Commissioner Central GST Central Excise (High Court Of Chhattisgarh, 2026)', 'Administrative instructions for recovery of interest on net cash tax liability', 'section 67'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['J.N. Sons v. State of UP (High Court Of Allahabad, 2024) (cont. 2)', 'Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Ganeshi Lal and Sons v. State of U.P (High Court Of Allahabad, 2024)'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q109 exp=['Section 65'] top3=['Reckitt Benckiser (India) (P.) Ltd v. State of Tamil Nadu (High Court Of Madras, 2026) (cont. 2)', 'Section 73', 'Rule 74'] « The taxpayer seeks dropping of audit observations after payi
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Instruction No. 02/2022-23', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.340 |
| exact_citation | 15 | 0.200 | 1.000 | 1.000 | 0.583 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.692 | 0.923 | 0.923 | 0.795 |
| paraphrased | 20 | 0.150 | 0.700 | 0.750 | 0.358 |
| semantic | 76 | 0.342 | 0.921 | 0.947 | 0.579 |

### Misses (not in top-10): 10
- [semantic] q10 exp=['Section 29'] top3=['[2024] 165 taxmann.com 350 (High Court Of Delhi, 2024) (cont. 1)', 'Rule 20', 'Rule 22'] « Cancellation of GST registration
- [semantic] q17 exp=['Section 7'] top3=['Columbia Asia Hospitals (P.) Ltd, In re (Appellate Authority For Advance Ruling, Karnataka, 2018) (cont. 15)', 'Rule 35', 'Section 20'] « What is the scope of supply under GST?
- [semantic] q66 exp=['Rule 89'] top3=['Nahar Industrial Enterprises Ltd v. Union of India (High Court Of Rajasthan, 2023) (cont. 4)', 'section 49', 'Rule 37'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q71 exp=['Rule 8'] top3=['Hari Enterprises v. Union of India (High Court Of Gujarat, 2024) (cont. 10)', 'Rule 12', 'Rule 14'] « Application form and procedure for registration
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['Ambika Stores v. Deputy State Tax Officer-I (High Court Of Madras, 2024) (cont. 2)', 'Rule 78', 'Instruction No. 0l'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q102 exp=['Section 17'] top3=['A.M. Motors, In re (Authority For Advance Rulings, Kerala, 2018) (cont. 1)', 'Section 16', 'Section 41'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q107 exp=['Section 50'] top3=['Vandana Global Ltd v. Principal Commissioner Central GST Central Excise (High Court Of Chhattisgarh, 2026)', 'Administrative instructions for recovery of interest on net cash tax liability', 'Rule 85'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['J.N. Sons v. State of UP (High Court Of Allahabad, 2024) (cont. 2)', 'Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Ganeshi Lal and Sons v. State of U.P (High Court Of Allahabad, 2024)'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q109 exp=['Section 65'] top3=['Reckitt Benckiser (India) (P.) Ltd v. State of Tamil Nadu (High Court Of Madras, 2026) (cont. 2)', 'Section 73', 'section 38'] « The taxpayer seeks dropping of audit observations after payi
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Instruction No. 02/2022-23', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C
