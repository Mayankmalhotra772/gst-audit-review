# Retrieval eval — `t9`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.541 | 0.752 | 0.827 | 0.955 | 0.672 | 0.698 | 0.180 |
| cross_encoder | 0.564 | 0.759 | 0.872 | 0.955 | 0.687 | 0.724 | 0.192 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.457 |
| exact_citation | 15 | 0.733 | 0.933 | 1.000 | 0.829 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.200 | 0.500 | 0.850 | 0.351 |
| semantic | 76 | 0.539 | 0.855 | 0.974 | 0.686 |

### Misses (not in top-10): 6
- [semantic] q17 exp=['Section 7'] top3=['Columbia Asia Hospitals (P.) Ltd, In re (Appellate Authority For Advance Ruling, Karnataka, 2018) (cont. 15)', 'Dream Road Technologies (P.) Ltd, In re (Authority For Advance Rulings, Haryana, 2023) (cont. 3)', 'Union of India v. Central India Machinery Manufacturing Co. Ltd (Authority For Advance Rulings, Gujarat, 2023) (cont. 7)'] « What is the scope of supply under GST?
- [semantic] q66 exp=['Rule 89'] top3=['Nahar Industrial Enterprises Ltd v. Union of India (High Court Of Rajasthan, 2023) (cont. 4)', 'Saurabh Aggarwal v. Commissioner, CGST (High Court Of Delhi, 2023) (cont. 1)', 'ITD Cemindia JV v. Joint Commissioner of Commercial Taxes (Appeals )-5 (High Court Of Karnataka, 2025)'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['Ambika Stores v. Deputy State Tax Officer-I (High Court Of Madras, 2024) (cont. 2)', 'Exim Ink Co v. Deputy State Tax Officer-I (High Court Of Madras, 2024)', 'Sanghvi Metal Corporation v. Union of India (High Court Of Gujarat, 2025)'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q102 exp=['Section 17'] top3=['Section 16', 'Section 18', 'Section 140'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['J.N. Sons v. State of UP (High Court Of Allahabad, 2024) (cont. 2)', 'Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Ganeshi Lal and Sons v. State of U.P (High Court Of Allahabad, 2024)'] « No opportunity of personal hearing was given before passing 
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.333 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.950 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.200 | 0.650 | 0.850 | 0.363 |
| semantic | 76 | 0.553 | 0.882 | 0.974 | 0.693 |

### Misses (not in top-10): 6
- [semantic] q17 exp=['Section 7'] top3=['Columbia Asia Hospitals (P.) Ltd, In re (Appellate Authority For Advance Ruling, Karnataka, 2018) (cont. 15)', 'Paaragiri Balaraman Nagarajeswaran, In re (Authority For Advance Ruling, Tamilnadu, 2025)', 'Maharashtra State Electricity Transmission Company Ltd, In re (Authority For Advance Ruling, Maharashtra, 2025) (cont. 1)'] « What is the scope of supply under GST?
- [semantic] q66 exp=['Rule 89'] top3=['Nahar Industrial Enterprises Ltd v. Union of India (High Court Of Rajasthan, 2023) (cont. 4)', 'A R Sulphonates (P.) Ltd v. Union of India (High Court Of Bombay, 2025)', 'Ramcharan Food Industries (P.) Ltd v. Assistant Commissioner (High Court Of Andhra Pradesh, 2025) (cont. 1)'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['Ambika Stores v. Deputy State Tax Officer-I (High Court Of Madras, 2024) (cont. 2)', 'Tvl. SEWA TOJI Electronics v. Deputy Sales Tax Officer, Coimbatore (High Court Of Madras, 2024)', 'Tvl. KRV Super Market v. Government of India (High Court Of Madras, 2024)'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q102 exp=['Section 17'] top3=['Section 41', 'Section 16', 'Rule 36'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['J.N. Sons v. State of UP (High Court Of Allahabad, 2024) (cont. 2)', 'Ganeshi Lal and Sons v. State of U.P (High Court Of Allahabad, 2024)', 'RB Jethanand Kishan Chand and Sons v. State of U.P (High Court Of Allahabad, 2024)'] « No opportunity of personal hearing was given before passing 
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C
