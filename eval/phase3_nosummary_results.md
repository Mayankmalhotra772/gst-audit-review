# Retrieval eval — `phase3_nosummary`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.504 | 0.744 | 0.835 | 0.917 | 0.642 | 0.681 | 0.370 |
| cross_encoder | 0.647 | 0.759 | 0.797 | 0.842 | 0.710 | 0.726 | 0.382 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.000 | 0.800 | 1.000 | 0.350 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.967 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.692 | 0.846 | 0.846 | 0.746 |
| paraphrased | 20 | 0.250 | 0.600 | 0.850 | 0.414 |
| semantic | 76 | 0.461 | 0.855 | 0.921 | 0.620 |

### Misses (not in top-10): 11
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 40', 'Rule 40'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q6 exp=['Section 22'] top3=['Instruction No. 03/2025-GST', 'Instruction No. 03/2023-GST', 'Schedule II, and'] « Threshold turnover limit for GST registration
- [semantic] q9 exp=['Section 25'] top3=['Instruction No. 03/2023-GST', 'Instruction No. 03/2025-GST', 'Instruction No. 01/2023-GST'] « Procedure for obtaining GST registration
- [semantic] q10 exp=['Section 29'] top3=['Rule 20', 'Rule 23', 'Rule 23'] « Cancellation of GST registration
- [semantic] q66 exp=['Rule 89'] top3=['section 27', 'Rule 93', 'Section 54'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q73 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'section 55'] « Manner of claiming refund of tax
- [paraphrased] q92 exp=['Rule 36', 'Section 16'] top3=['Rule 138', 'section 39', 'section 39'] « The taxpayer claimed ITC but the supplier did not file GSTR-
- [paraphrased] q108 exp=['Section 75'] top3=['Section 113', 'Section 113', 'Section 98'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Instruction No. 0l', 'Section 78', 'Section 78'] « The department initiated recovery of self-assessed tax decla
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Section 69', 'Section 69', 'CHAPTER XIV: INSPECTION, SEARCH, SEIZURE AND ARREST 77–80'] « Instruction on the power to arrest under Section 69 of the C
- [notification] q120 exp=['src:Instruction-04-19-20'] top3=['Rule 140', 'Rule 140', 'section 67'] « Release of seized goods under Section 67 and Rule 140

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.400 | 0.800 | 0.800 | 0.490 |
| exact_citation | 15 | 0.933 | 1.000 | 1.000 | 0.967 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.538 | 0.692 | 0.692 | 0.590 |
| paraphrased | 20 | 0.400 | 0.550 | 0.650 | 0.463 |
| semantic | 76 | 0.671 | 0.829 | 0.882 | 0.743 |

### Misses (not in top-10): 21
- [semantic] q3 exp=['Section 17'] top3=['section 18', 'Rule 40', 'Rule 40'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q9 exp=['Section 25'] top3=['Rule 19', 'Rule 10', 'Instruction No. 03/2023-GST'] « Procedure for obtaining GST registration
- [semantic] q10 exp=['Section 29'] top3=['Rule 22', 'Rule 22', 'Rule 23'] « Cancellation of GST registration
- [semantic] q19 exp=['Section 9'] top3=['Rule 37', 'section 51', 'Rule 37'] « Reverse charge mechanism on notified supplies
- [semantic] q22 exp=['Section 49'] top3=['section 50', 'section 9', 'Section 9'] « Manner of utilisation of input tax credit in the ledger
- [semantic] q46 exp=['Section 54'] top3=['Rule 96A', 'section 27', 'section 49'] « Refund of tax and unutilised credit
- [semantic] q66 exp=['Rule 89'] top3=['section 49', 'section 27', 'Rule 96A'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q69 exp=['Rule 86A'] top3=['rule 864', 'Rule 86', 'Rule 86'] « Blocking of electronic credit ledger
- [semantic] q73 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'Rule 40'] « Manner of claiming refund of tax
- [paraphrased] q92 exp=['Rule 36', 'Section 16'] top3=['section 37', 'section 42', 'Rule 71'] « The taxpayer claimed ITC but the supplier did not file GSTR-
- [paraphrased] q94 exp=['Rule 36', 'Section 16'] top3=['Rule 71', 'section 42', 'section 37'] « Excess input tax credit was claimed in GSTR-3B compared to G
- [paraphrased] q95 exp=['Section 9'] top3=['Rule 37', 'Rule 37', 'Rule 56'] « Reverse charge was not discharged on goods transport agency 
- [paraphrased] q97 exp=['Rule 89'] top3=['Section 142', 'Section 142', 'Rule 95'] « The taxpayer submitted a recomputed statement for refund on 
- [paraphrased] q102 exp=['Section 17'] top3=['section 18', 'Section 41', 'Section 43A'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q107 exp=['Section 50'] top3=['Section 43A', 'Section 93', 'Administrative instructions for recovery of interest on net cash tax liability'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Section 101', 'PEI Industries v. Union of India (High Court of Delhi)', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Section 69', 'Section 69', 'Instruction No. 01/2025-GST'] « Instruction on the power to arrest under Section 69 of the C
- [notification] q119 exp=['src:Instructuon-No-02-2022-23-INV'] top3=['Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Instruction No. 01/2025-GST', 'Ashish Tyagi v. Director General of GST Intelligence (High Court of Allahabad)'] « Conditions precedent and procedure for arrest under GST
- [notification] q120 exp=['src:Instruction-04-19-20'] top3=['Rule 140', 'Rule 140', 'section 67'] « Release of seized goods under Section 67 and Rule 140
- [notification] q122 exp=['src:Interest_sec_50'] top3=['Section 50', 'Section 43A', 'Section 50'] « Interest charged on net cash tax liability and amendment to 
- [date_sensitive] q133 exp=['Section 54'] top3=['Rule 96A', 'section 27', 'section 49'] « Refund of unutilised input tax credit
