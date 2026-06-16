# Retrieval eval — `t4v2`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.459 | 0.714 | 0.835 | 0.962 | 0.610 | 0.653 | 0.183 |
| cross_encoder | 0.526 | 0.752 | 0.895 | 0.932 | 0.657 | 0.712 | 0.197 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.440 |
| exact_citation | 15 | 0.467 | 0.933 | 1.000 | 0.678 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 0.923 | 0.821 |
| paraphrased | 20 | 0.200 | 0.650 | 0.850 | 0.353 |
| semantic | 76 | 0.461 | 0.829 | 0.987 | 0.618 |

### Misses (not in top-10): 5
- [semantic] q71 exp=['Rule 8'] top3=['Rule 12', 'Rule 14', 'Rule 20'] « Application form and procedure for registration
- [paraphrased] q107 exp=['Section 50'] top3=['Vandana Global Ltd v. Principal Commissioner Central GST Central Excise (High Court Of Chhattisgarh, 2026)', 'Administrative instructions for recovery of interest on net cash tax liability', 'section 67'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Hannanth Petro Chem (P.) Ltd v. State of Gujarat (High Court Of Gujarat, 2026) (cont. 3)', 'Instruction No. 01/2023-24-GST'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'KJV Alloys Conductors (P.) Ltd v. Union of India (High Court Of Madhya Pradesh, 2026) (cont. 8)', 'Section 63'] « The department initiated recovery of self-assessed tax decla
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Instruction No. 02/2022-23', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.367 |
| exact_citation | 15 | 0.800 | 1.000 | 1.000 | 0.900 |
| judgment | 4 | 0.750 | 0.750 | 0.750 | 0.750 |
| notification | 13 | 0.769 | 0.923 | 0.923 | 0.827 |
| paraphrased | 20 | 0.250 | 0.700 | 0.800 | 0.393 |
| semantic | 76 | 0.526 | 0.921 | 0.961 | 0.664 |

### Misses (not in top-10): 9
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Goexotic Plus91 Ltd. Motors (P.) Ltd, In re (Authority For Advance Ruling, Kerala Bench, 2025)', 'Sri Jeyaram Educational Trust v. A.G. Syed Mohideen (Authority For Advance Ruling , Karnataka, 2026)'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q66 exp=['Rule 89'] top3=['Arawali Engineers v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'South Indian Oil Corporation v. Assistant Commissioner Central Tax (High Court Of Karnataka, 2025)', 'section 27'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q71 exp=['Rule 8'] top3=['Rule 20', 'Instruction No. 03/2025-GST', 'Rule 12'] « Application form and procedure for registration
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['Sterling & Wilson (P.) Ltd v. Commissioner, Odisha, Commissionerate of CT GST (Goods And Service Tax Appellate Authority, New Delhi, 2026) (cont. 4)', 'Instruction No. 0l', 'Rule 78'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q107 exp=['Section 50'] top3=['Vandana Global Ltd v. Principal Commissioner Central GST Central Excise (High Court Of Chhattisgarh, 2026)', 'Administrative instructions for recovery of interest on net cash tax liability', 'Ascensia Diabetes Care India (P.) Ltd v. Union of India (High Court Of Bombay, 2026) (cont. 18)'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Hannanth Petro Chem (P.) Ltd v. State of Gujarat (High Court Of Gujarat, 2026)', 'Komal Jayeshbhai Hemavat v. State Tax Officer (High Court Of Gujarat, 2026)', 'Instruction No. 01/2023-24-GST'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'section 74A', 'KJV Alloys Conductors (P.) Ltd v. Union of India (High Court Of Madhya Pradesh, 2026) (cont. 8)'] « The department initiated recovery of self-assessed tax decla
- [judgment] q115 exp=['src:Bhushan_Chandra_Deka'] top3=['Sree Gopal Rice Mill v. Union of India (High Court Of Calcutta, 2026)', 'Jeevach Coating v. Deputy Commissioner of State Tax (High Court Of Bombay, 2026)', 'Rule 23'] « Is a taxpayer entitled to restoration of GST registration ca
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Section 69', 'Instruction No. 02/2022-23'] « Instruction on the power to arrest under Section 69 of the C
