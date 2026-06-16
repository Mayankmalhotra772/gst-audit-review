# Retrieval eval — `t4_ceexp`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.459 | 0.789 | 0.872 | 0.962 | 0.630 | 0.681 | 0.191 |
| cross_encoder | 0.496 | 0.767 | 0.872 | 0.947 | 0.654 | 0.701 | 0.191 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.440 |
| exact_citation | 15 | 0.467 | 1.000 | 1.000 | 0.702 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 0.923 | 0.846 |
| paraphrased | 20 | 0.200 | 0.700 | 0.850 | 0.392 |
| semantic | 76 | 0.461 | 0.868 | 0.987 | 0.634 |

### Misses (not in top-10): 5
- [semantic] q71 exp=['Rule 8'] top3=['Rule 12', 'Rule 14', 'Rule 20'] « Application form and procedure for registration
- [paraphrased] q107 exp=['Section 50'] top3=['Vandana Global Ltd v. Principal Commissioner Central GST Central Excise (High Court Of Chhattisgarh, 2026)', 'Administrative instructions for recovery of interest on net cash tax liability', 'section 67'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Instruction No. 01/2023-24-GST', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Section 63', 'Section 73'] « The department initiated recovery of self-assessed tax decla
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Instruction No. 02/2022-23', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.517 |
| exact_citation | 15 | 0.733 | 1.000 | 1.000 | 0.850 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 0.923 | 0.833 |
| paraphrased | 20 | 0.250 | 0.600 | 0.750 | 0.383 |
| semantic | 76 | 0.461 | 0.895 | 0.987 | 0.647 |

### Misses (not in top-10): 7
- [semantic] q66 exp=['Rule 89'] top3=['AWL Agri Business Ltd v. Joint Commissioner (High Court Of Andhra Pradesh, 2026)', 'section 27', 'Section 54'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q97 exp=['Rule 89'] top3=['AWL Agri Business Ltd v. Joint Commissioner (High Court Of Andhra Pradesh, 2026)', 'Rule 79', 'Rule 82'] « The taxpayer submitted a recomputed statement for refund on 
- [paraphrased] q102 exp=['Section 17'] top3=['Goexotic Plus91 Ltd. Motors (P.) Ltd, In re (Authority For Advance Ruling, Kerala Bench, 2025)', 'section 18', 'section 31'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q105 exp=['Section 73'] top3=['Instruction No. 01/2022-23', 'section 50', 'section 74A'] « Tax short paid due to clerical error was voluntarily deposit
- [paraphrased] q108 exp=['Section 75'] top3=['Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Section 113', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Section 78', 'Instruction No. 01/2022-23'] « The department initiated recovery of self-assessed tax decla
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg'] « Instruction on the power to arrest under Section 69 of the C
