# Retrieval eval — `t8_5`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.293 | 0.744 | 0.872 | 0.955 | 0.536 | 0.613 | 0.191 |
| cross_encoder | 0.308 | 0.737 | 0.917 | 0.962 | 0.553 | 0.641 | 0.203 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.407 |
| exact_citation | 15 | 0.133 | 0.933 | 0.933 | 0.511 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.615 | 0.923 | 0.923 | 0.756 |
| paraphrased | 20 | 0.150 | 0.700 | 0.900 | 0.349 |
| semantic | 76 | 0.276 | 0.882 | 0.974 | 0.537 |

### Misses (not in top-10): 6
- [semantic] q66 exp=['Rule 89'] top3=['Nahar Industrial Enterprises Ltd v. Union of India (High Court Of Rajasthan, 2023) (cont. 4)', 'Section 21', 'Rule 37'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q71 exp=['Rule 8'] top3=['Hari Enterprises v. Union of India (High Court Of Gujarat, 2024) (cont. 10)', 'Rule 12', 'Rule 14'] « Application form and procedure for registration
- [exact_citation] q86 exp=['Section 2'] top3=['Fomento Resorts & Hotels Ltd v. Union of India (High Court Of Bombay, 2024) (cont. 11)', 'Instruction No. 02/2021-22', 'Rule 7'] « Section 2
- [paraphrased] q102 exp=['Section 17'] top3=['Noori Travels, In re (Authority For Advance Rulings, Telangana, 2024) (cont. 2)', 'Section 16', 'Section 18'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['J.N. Sons v. State of UP (High Court Of Allahabad, 2024) (cont. 2)', 'Instruction No. 01/2023-24-GST', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.300 |
| exact_citation | 15 | 0.267 | 1.000 | 1.000 | 0.613 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.615 | 0.923 | 0.923 | 0.756 |
| paraphrased | 20 | 0.150 | 0.850 | 0.900 | 0.380 |
| semantic | 76 | 0.289 | 0.908 | 0.974 | 0.546 |

### Misses (not in top-10): 5
- [semantic] q17 exp=['Section 7'] top3=['Columbia Asia Hospitals (P.) Ltd, In re (Appellate Authority For Advance Ruling, Karnataka, 2018) (cont. 15)', 'Section 20', 'Rule 35'] « What is the scope of supply under GST?
- [semantic] q66 exp=['Rule 89'] top3=['Nahar Industrial Enterprises Ltd v. Union of India (High Court Of Rajasthan, 2023) (cont. 4)', 'section 49', 'section 27'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q102 exp=['Section 17'] top3=['Noori Travels, In re (Authority For Advance Rulings, Telangana, 2024) (cont. 2)', 'Section 41', 'Section 16'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['J.N. Sons v. State of UP (High Court Of Allahabad, 2024) (cont. 2)', 'Section 101', 'Instruction No. 03/2022-23'] « No opportunity of personal hearing was given before passing 
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C
