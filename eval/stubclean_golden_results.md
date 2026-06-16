# Retrieval eval — `stubclean_golden`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.549 | 0.774 | 0.865 | 0.947 | 0.685 | 0.721 | 0.188 |
| cross_encoder | 0.617 | 0.827 | 0.925 | 0.962 | 0.740 | 0.783 | 0.205 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 0.800 | 1.000 | 0.450 |
| exact_citation | 15 | 0.733 | 0.933 | 1.000 | 0.817 |
| judgment | 4 | 0.750 | 0.750 | 0.750 | 0.750 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.200 | 0.700 | 0.900 | 0.395 |
| semantic | 76 | 0.566 | 0.895 | 0.961 | 0.713 |

### Misses (not in top-10): 7
- [semantic] q17 exp=['Section 7'] top3=['[2018] 100 taxmann.com 501 (AAR)', 'Section 20', 'Section 9'] « What is the scope of supply under GST?
- [semantic] q66 exp=['Rule 89'] top3=['[2023] 155 taxmann.com 218 (Delhi)', 'Section 21', 'Rule 143'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q71 exp=['Rule 8'] top3=['Rule 12', 'Rule 14', 'Section 17'] « Application form and procedure for registration
- [paraphrased] q102 exp=['Section 17'] top3=['Section 16', 'Section 140', 'Section 18'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['[2024] 166 taxmann.com 194 (Allahabad)', 'Section 101', 'Rule 152'] « No opportunity of personal hearing was given before passing 
- [judgment] q114 exp=['src:Sai_Auto'] top3=['[2025] 181 taxmann.com 218 (Madhya Pradesh)', 'Section 144', 'Section 111'] « Does non-supply of relied upon documents vitiate the adjudic
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.533 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.967 |
| judgment | 4 | 0.750 | 0.750 | 0.750 | 0.750 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.250 | 0.800 | 0.900 | 0.439 |
| semantic | 76 | 0.632 | 0.947 | 0.987 | 0.763 |

### Misses (not in top-10): 5
- [semantic] q66 exp=['Rule 89'] top3=['[2023] 155 taxmann.com 218 (Delhi)', 'section 27', 'section 49'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q102 exp=['Section 17'] top3=['Section 140', 'section 18', 'Section 171'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['[2024] 166 taxmann.com 194 (Allahabad)', 'Section 101', 'Section 63'] « No opportunity of personal hearing was given before passing 
- [judgment] q114 exp=['src:Sai_Auto'] top3=['[2025] 181 taxmann.com 218 (Madhya Pradesh)', 'Section 111', 'Section 161'] « Does non-supply of relied upon documents vitiate the adjudic
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Instruction No. 02/2022-23', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C
