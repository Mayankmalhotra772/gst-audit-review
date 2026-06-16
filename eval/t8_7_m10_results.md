# Retrieval eval — `t8_7_m10`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.541 | 0.774 | 0.857 | 0.955 | 0.680 | 0.714 | 0.188 |
| cross_encoder | 0.579 | 0.789 | 0.902 | 0.955 | 0.703 | 0.747 | 0.200 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.457 |
| exact_citation | 15 | 0.733 | 0.933 | 1.000 | 0.829 |
| judgment | 4 | 0.500 | 0.500 | 0.500 | 0.500 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.250 | 0.700 | 0.900 | 0.447 |
| semantic | 76 | 0.553 | 0.882 | 0.987 | 0.701 |

### Misses (not in top-10): 6
- [semantic] q66 exp=['Rule 89'] top3=['Section 21', 'Rule 37', 'section 49'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q102 exp=['Section 17'] top3=['Section 16', 'Section 18', 'Section 140'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['J.N. Sons v. State of UP (High Court Of Allahabad, 2024) (cont. 2)', 'Instruction No. 01/2023-24-GST', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [judgment] q113 exp=['src:PEI_Industries'] top3=['Rule 74', 'Section 75', 'section 54'] « Can an order under Section 74 be challenged citing exonerati
- [judgment] q115 exp=['src:Bhushan_Chandra_Deka'] top3=['Rule 23', 'Rule 20', 'Rule 22'] « Is a taxpayer entitled to restoration of GST registration ca
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.333 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.950 |
| judgment | 4 | 0.500 | 0.500 | 0.500 | 0.500 |
| notification | 13 | 0.846 | 0.923 | 0.923 | 0.885 |
| paraphrased | 20 | 0.350 | 0.850 | 0.900 | 0.513 |
| semantic | 76 | 0.566 | 0.908 | 0.987 | 0.708 |

### Misses (not in top-10): 6
- [semantic] q66 exp=['Rule 89'] top3=['section 49', 'section 27', 'section 50'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q102 exp=['Section 17'] top3=['Section 41', 'Section 16', 'Rule 36'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['J.N. Sons v. State of UP (High Court Of Allahabad, 2024) (cont. 2)', 'Section 101', 'Instruction No. 03/2022-23'] « No opportunity of personal hearing was given before passing 
- [judgment] q113 exp=['src:PEI_Industries'] top3=['Section 75', 'section 74A', 'section 161'] « Can an order under Section 74 be challenged citing exonerati
- [judgment] q115 exp=['src:Bhushan_Chandra_Deka'] top3=['Rule 23', 'Rule 22', 'Rule 20'] « Is a taxpayer entitled to restoration of GST registration ca
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C
