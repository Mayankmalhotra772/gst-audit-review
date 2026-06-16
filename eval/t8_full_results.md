# Retrieval eval — `t8_full`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.398 | 0.782 | 0.872 | 0.955 | 0.603 | 0.663 | 0.191 |
| cross_encoder | 0.459 | 0.820 | 0.917 | 0.955 | 0.645 | 0.710 | 0.203 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.407 |
| exact_citation | 15 | 0.267 | 0.933 | 1.000 | 0.584 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 0.923 | 0.846 |
| paraphrased | 20 | 0.150 | 0.650 | 0.850 | 0.375 |
| semantic | 76 | 0.408 | 0.895 | 0.974 | 0.617 |

### Misses (not in top-10): 6
- [semantic] q10 exp=['Section 29'] top3=['Rule 20', 'Rule 23', 'Rule 22'] « Cancellation of GST registration
- [semantic] q66 exp=['Rule 89'] top3=['South Indian Oil Corporation v. Assistant Commissioner Central Tax (High Court Of Karnataka, 2025)', 'Section 21', 'Rule 37'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q102 exp=['Section 17'] top3=['Goexotic Plus91 Ltd. Motors (P.) Ltd, In re (Authority For Advance Ruling, Kerala Bench, 2025) (cont. 2)', 'Section 16', 'Section 18'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Instruction No. 01/2023-24-GST', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q109 exp=['Section 65'] top3=['Reckitt Benckiser (India) (P.) Ltd v. State of Tamil Nadu (High Court Of Madras, 2026) (cont. 2)', 'Section 73', 'Rule 73'] « The taxpayer seeks dropping of audit observations after payi
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 1.000 | 1.000 | 0.367 |
| exact_citation | 15 | 0.400 | 1.000 | 1.000 | 0.689 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 0.923 | 0.846 |
| paraphrased | 20 | 0.250 | 0.800 | 0.900 | 0.445 |
| semantic | 76 | 0.474 | 0.921 | 0.961 | 0.654 |

### Misses (not in top-10): 6
- [semantic] q10 exp=['Section 29'] top3=['Rule 20', 'Rule 23', 'Rule 22'] « Cancellation of GST registration
- [semantic] q17 exp=['Section 7'] top3=['Hindustan Equipment Craft v. Assistant Commissioner of State Tax (High Court Of Bombay, 2026) (cont. 6)', 'Section 20', 'Section 9'] « What is the scope of supply under GST?
- [semantic] q66 exp=['Rule 89'] top3=['South Indian Oil Corporation v. Assistant Commissioner Central Tax (High Court Of Karnataka, 2025)', 'section 49', 'Rule 37'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q102 exp=['Section 17'] top3=['Goexotic Plus91 Ltd. Motors (P.) Ltd, In re (Authority For Advance Ruling, Kerala Bench, 2025) (cont. 2)', 'Section 41', 'Section 16'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q108 exp=['Section 75'] top3=['Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Instruction No. 01/2023-24-GST', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Instruction No. 02/2022-23', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C
