# Retrieval eval — `bge_rerank_golden`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.541 | 0.767 | 0.865 | 0.962 | 0.679 | 0.715 | 0.189 |
| cross_encoder | 0.571 | 0.805 | 0.902 | 0.955 | 0.706 | 0.750 | 0.198 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 0.800 | 1.000 | 0.435 |
| exact_citation | 15 | 0.800 | 0.933 | 1.000 | 0.865 |
| judgment | 4 | 0.750 | 0.750 | 0.750 | 0.750 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.200 | 0.700 | 0.900 | 0.393 |
| semantic | 76 | 0.539 | 0.895 | 0.987 | 0.694 |

### Misses (not in top-10): 5
- [semantic] q66 exp=['Rule 89'] top3=['[2023] 155 taxmann.com 218 (Delhi)', 'Section 21', 'Rule 37'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q102 exp=['Section 17'] top3=['Section 16', 'Section 18', 'Section 140'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['[2024] 166 taxmann.com 194 (Allahabad)', 'Instruction No. 01/2023-24-GST', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [judgment] q114 exp=['src:Sai_Auto'] top3=['[2025] 181 taxmann.com 218 (Madhya Pradesh)', 'Section 111', 'Section 144'] « Does non-supply of relied upon documents vitiate the adjudic
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.473 |
| exact_citation | 15 | 0.867 | 1.000 | 1.000 | 0.913 |
| judgment | 4 | 0.750 | 0.750 | 0.750 | 0.750 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.150 | 0.750 | 0.900 | 0.396 |
| semantic | 76 | 0.592 | 0.921 | 0.974 | 0.730 |

### Misses (not in top-10): 6
- [semantic] q17 exp=['Section 7'] top3=['[2018] 100 taxmann.com 501 (AAR)', 'Section 20', 'Rule 35'] « What is the scope of supply under GST?
- [semantic] q66 exp=['Rule 89'] top3=['[2023] 155 taxmann.com 218 (Delhi)', 'section 49', 'section 27'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q102 exp=['Section 17'] top3=['Section 140', 'Section 41', 'rule 12'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['[2024] 166 taxmann.com 194 (Allahabad)', 'Section 101', 'Instruction No. 03/2022-23'] « No opportunity of personal hearing was given before passing 
- [judgment] q114 exp=['src:Sai_Auto'] top3=['[2025] 181 taxmann.com 218 (Madhya Pradesh)', 'Section 111', 'Section 160'] « Does non-supply of relied upon documents vitiate the adjudic
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Instruction No. 02/2022-23', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C
