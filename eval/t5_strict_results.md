# Retrieval eval — `t5_strict`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.444 | 0.707 | 0.842 | 0.947 | 0.596 | 0.646 | 0.185 |
| cross_encoder | 0.504 | 0.722 | 0.835 | 0.947 | 0.644 | 0.680 | 0.180 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.433 |
| exact_citation | 15 | 0.533 | 1.000 | 1.000 | 0.733 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 0.923 | 0.821 |
| paraphrased | 20 | 0.150 | 0.650 | 0.750 | 0.305 |
| semantic | 76 | 0.434 | 0.829 | 0.987 | 0.597 |

### Misses (not in top-10): 7
- [semantic] q71 exp=['Rule 8'] top3=['Rule 12', 'Impact Inc v. State of Assam (High Court Of Gauhati, 2026) (cont. 4)', 'Rule 19'] « Application form and procedure for registration
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['United Constructions v. Assistant Commissioner of Central Tax (High Court Of Karnataka, 2026) (cont. 1)', 'Sri Saru Pharma v. Assistant Commissioner (ST), Coimbatore (High Court Of Madras, 2025) (cont. 2)', 'Instruction No. 0l'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q107 exp=['Section 50'] top3=['Vandana Global Ltd v. Principal Commissioner Central GST Central Excise (High Court Of Chhattisgarh, 2026)', 'Administrative instructions for recovery of interest on net cash tax liability', 'Sona Enterprises v. State of A.P (High Court Of Andhra Pradesh, 2026)'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Hannanth Petro Chem (P.) Ltd v. State of Gujarat (High Court Of Gujarat, 2026) (cont. 3)', 'Instruction No. 01/2023-24-GST'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q109 exp=['Section 65'] top3=['Reckitt Benckiser (India) (P.) Ltd v. State of Tamil Nadu (High Court Of Madras, 2026) (cont. 2)', 'section 38', 'Tvl Greenline Cocopeat v. Assistant Commissioner (High Court Of Madras, 2026) (cont. 2)'] « The taxpayer seeks dropping of audit observations after payi
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'KJV Alloys Conductors (P.) Ltd v. Union of India (High Court Of Madhya Pradesh, 2026) (cont. 8)', 'section 74A'] « The department initiated recovery of self-assessed tax decla
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Instruction No. 02/2022-23', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.400 | 1.000 | 1.000 | 0.617 |
| exact_citation | 15 | 0.867 | 1.000 | 1.000 | 0.917 |
| judgment | 4 | 0.750 | 0.750 | 0.750 | 0.750 |
| notification | 13 | 0.769 | 0.846 | 0.923 | 0.821 |
| paraphrased | 20 | 0.250 | 0.450 | 0.800 | 0.353 |
| semantic | 76 | 0.447 | 0.895 | 0.987 | 0.633 |

### Misses (not in top-10): 7
- [semantic] q66 exp=['Rule 89'] top3=['Arawali Engineers v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'South Indian Oil Corporation v. Assistant Commissioner Central Tax (High Court Of Karnataka, 2025)', 'section 27'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q97 exp=['Rule 89'] top3=['Arawali Engineers v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'AWL Agri Business Ltd v. Joint Commissioner (High Court Of Andhra Pradesh, 2026)', 'Rule 82'] « The taxpayer submitted a recomputed statement for refund on 
- [paraphrased] q105 exp=['Section 73'] top3=['Instruction No. 01/2022-23', 'section 49', 'Periyasamy Karthikeyan v. State Tax Officer (High Court Of Madras, 2026)'] « Tax short paid due to clerical error was voluntarily deposit
- [paraphrased] q108 exp=['Section 75'] top3=['Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Ashutosh Kumar Singh v. Union of India (High Court Of Madhya Pradesh, 2026) (cont. 2)', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Section 13', 'Section 78'] « The department initiated recovery of self-assessed tax decla
- [judgment] q115 exp=['src:Bhushan_Chandra_Deka'] top3=['Jeevach Coating v. Deputy Commissioner of State Tax (High Court Of Bombay, 2026)', 'Sama Yangfo v. Union of India (High Court Of Gauhati, 2026)', 'Rule 23'] « Is a taxpayer entitled to restoration of GST registration ca
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Dheeraj Gupta v. State of Madhya Pradesh (High Court Of Madhya Pradesh, 2026) (cont. 10)'] « Instruction on the power to arrest under Section 69 of the C
