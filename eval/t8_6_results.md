# Retrieval eval — `t8_6`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.481 | 0.767 | 0.850 | 0.947 | 0.645 | 0.686 | 0.186 |
| cross_encoder | 0.534 | 0.820 | 0.902 | 0.932 | 0.683 | 0.735 | 0.200 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.457 |
| exact_citation | 15 | 0.600 | 0.933 | 1.000 | 0.751 |
| judgment | 4 | 0.250 | 0.250 | 0.250 | 0.250 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.200 | 0.700 | 0.900 | 0.421 |
| semantic | 76 | 0.500 | 0.882 | 0.987 | 0.674 |

### Misses (not in top-10): 7
- [semantic] q66 exp=['Rule 89'] top3=['Nahar Industrial Enterprises Ltd v. Union of India (High Court Of Rajasthan, 2023) (cont. 2)', 'Section 21', 'Rule 37'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q102 exp=['Section 17'] top3=['Noori Travels, In re (Authority For Advance Rulings, Telangana, 2024) (cont. 2)', 'Section 16', 'Section 18'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['Ganeshi Lal and Sons v. State of U.P (High Court Of Allahabad, 2024)', 'Instruction No. 01/2023-24-GST', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [judgment] q112 exp=['src:Ashish_Tyagi'] top3=['Section 69', 'Instruction No. 02/2022-23', 'Instruction No. 01/2025-GST'] « Was the arrest and detention of the taxpayer by DGGI lawful 
- [judgment] q114 exp=['src:Sai_Auto'] top3=['OPC Assets Solutions (P.) Ltd v. State of Tripura (High Court Of Tripura, 2021)', 'Section 111', 'Section 144'] « Does non-supply of relied upon documents vitiate the adjudic
- [judgment] q115 exp=['src:Bhushan_Chandra_Deka'] top3=['Sree Gopal Rice Mill v. Union of India (High Court Of Calcutta, 2026)', 'Rule 23', 'Rule 20'] « Is a taxpayer entitled to restoration of GST registration ca
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.367 |
| exact_citation | 15 | 0.733 | 1.000 | 1.000 | 0.867 |
| judgment | 4 | 0.250 | 0.250 | 0.250 | 0.250 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.350 | 0.850 | 0.900 | 0.528 |
| semantic | 76 | 0.539 | 0.921 | 0.961 | 0.697 |

### Misses (not in top-10): 9
- [semantic] q17 exp=['Section 7'] top3=['Union of India v. Central India Machinery Manufacturing Co. Ltd (Authority For Advance Rulings, Gujarat, 2023) (cont. 7)', 'Section 20', 'Section 9'] « What is the scope of supply under GST?
- [semantic] q66 exp=['Rule 89'] top3=['Nahar Industrial Enterprises Ltd v. Union of India (High Court Of Rajasthan, 2023) (cont. 2)', 'section 49', 'Rule 37'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q71 exp=['Rule 8'] top3=['Section 25', 'Instruction No. 03/2025-GST', 'Rule 12'] « Application form and procedure for registration
- [paraphrased] q102 exp=['Section 17'] top3=['Noori Travels, In re (Authority For Advance Rulings, Telangana, 2024) (cont. 2)', 'Section 41', 'Section 16'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['Ganeshi Lal and Sons v. State of U.P (High Court Of Allahabad, 2024)', 'Section 101', 'Instruction No. 03/2022-23'] « No opportunity of personal hearing was given before passing 
- [judgment] q112 exp=['src:Ashish_Tyagi'] top3=['Instruction No. 02/2022-23', 'Instruction No. 01/2022-23', 'Section 69'] « Was the arrest and detention of the taxpayer by DGGI lawful 
- [judgment] q114 exp=['src:Sai_Auto'] top3=['OPC Assets Solutions (P.) Ltd v. State of Tripura (High Court Of Tripura, 2021)', 'Section 111', 'Section 160'] « Does non-supply of relied upon documents vitiate the adjudic
- [judgment] q115 exp=['src:Bhushan_Chandra_Deka'] top3=['Sree Gopal Rice Mill v. Union of India (High Court Of Calcutta, 2026)', 'Rule 23', 'Rule 22'] « Is a taxpayer entitled to restoration of GST registration ca
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Section 69', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg'] « Instruction on the power to arrest under Section 69 of the C
