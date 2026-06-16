# Retrieval eval — `t8_full_vec_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.178 | 0.622 | 0.644 | 0.689 | 0.408 | 0.465 | 0.169 |
| cross_encoder | 0.133 | 0.644 | 0.644 | 0.667 | 0.381 | 0.447 | 0.169 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.267 | 0.733 | 0.733 | 0.489 |
| judgment | 8 | 0.000 | 0.000 | 0.125 | 0.021 |
| multi_provision | 6 | 0.500 | 1.000 | 1.000 | 0.750 |
| us_citation | 8 | 0.000 | 0.875 | 0.875 | 0.406 |
| vocab_gap | 8 | 0.125 | 0.625 | 0.750 | 0.391 |

### Misses (not in top-10): 14
- [audit_paragraph] q1 exp=['Rule 36', 'Section 16'] top3=['Rule 138', 'section 67'] « On verification of returns for FY 2020-21, it was observed t
- [audit_paragraph] q2 exp=['Section 9'] top3=['Terex India (P.) Ltd v. Commissioner of GST & Central Excise (Cestat), 2021) (cont. 1)', 'Section 13', 'Section 91'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['Renaatus Projects (P.) Ltd v. State Tax Officer (High Court Of Madras, 2024) (cont. 2)', 'section 9', 'Section 10'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Avshesh Kumar v. Union of India (High Court Of Allahabad, 2024) (cont. 2)', 'Hindustan Enterprises v. State of U.P (High Court Of Allahabad, 2024) (cont. 2)', 'TVL.PVK Constructions v. Union of India (High Court Of Madras, 2025) (cont. 2)'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['GU Shipping India (P.) Ltd v. Assistant Commissioner of CGST and Central Excise (High Court Of Madras, 2026) (cont. 2)', 'section 65', 'section 75'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q28 exp=['Rule 138', 'Section 129'] top3=['Sun Flag Iron and Steel Co. Ltd v. State of U.P (High Court Of Allahabad, 2023)', 'CHAPTER XVI - E-WAY RULES', 'Amit Mines (P.) Ltd v. Assistant Commissioner of State Tax (High Court Of Calcutta, 2025)'] « The e-way bill expired before delivery due to vehicle breakd
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'section 67'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Senior Intelligence Officer DGGI v. Narendra Rathi (High Court Of Madras, 2023)', 'Instruction No. 02/2022-23', 'Makhijani Pushpak Harish v. State of Gujarat (High Court Of Gujarat, 2023) (cont. 1)'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Reliance Integrated Services (P.) Ltd v. Commissioner of CGST & Central Excise (High Court Of Bombay, 2024) (cont. 2)', 'Stores Cement v. State of West Bengal (High Court Of Calcutta, 2025) (cont. 3)', 'Calyx Coronation v. State Tax Officer (High Court Of Madras, 2025) (cont. 1)'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Ashok Kumar Vishwakarma v. Union of India (High Court Of Bombay, 2023) (cont. 5)', 'Bhardwaj Unibuild (P.) Ltd v. State of U.P (High Court Of Allahabad, 2021) (cont. 2)', 'Eeya Metals and Alloys (P) Ltd v. Assistant Commissioner ST (High Court Of Andhra Pradesh, 2025)'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['Rule 56', 'section 9', 'Rule 101'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['A. Ansari Abu Agencies v. Superintendent of GST and Central Excise (High Court Of Madras, 2024) (cont. 1)', 'Section 36', 'Rule 48'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 20', 'Rule 23'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Prabhat Das v. Union of India (High Court Of Gauhati, 2025)', 'Rule 23', 'Section 45'] « Restoration of cancelled registration where the taxpayer und

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.200 | 0.733 | 0.733 | 0.444 |
| judgment | 8 | 0.000 | 0.000 | 0.125 | 0.021 |
| multi_provision | 6 | 0.333 | 1.000 | 1.000 | 0.667 |
| us_citation | 8 | 0.000 | 0.875 | 0.875 | 0.417 |
| vocab_gap | 8 | 0.125 | 0.625 | 0.625 | 0.375 |

### Misses (not in top-10): 15
- [audit_paragraph] q1 exp=['Rule 36', 'Section 16'] top3=['Rule 138', 'section 67'] « On verification of returns for FY 2020-21, it was observed t
- [audit_paragraph] q2 exp=['Section 9'] top3=['Terex India (P.) Ltd v. Commissioner of GST & Central Excise (Cestat), 2021) (cont. 1)', 'Section 13', 'Section 91'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['Renaatus Projects (P.) Ltd v. State Tax Officer (High Court Of Madras, 2024) (cont. 2)', 'section 9', 'section 52'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Avshesh Kumar v. Union of India (High Court Of Allahabad, 2024) (cont. 2)', 'Hindustan Enterprises v. State of U.P (High Court Of Allahabad, 2024) (cont. 2)', 'TVL.PVK Constructions v. Union of India (High Court Of Madras, 2025) (cont. 2)'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['GU Shipping India (P.) Ltd v. Assistant Commissioner of CGST and Central Excise (High Court Of Madras, 2026) (cont. 2)', 'section 65', 'section 75'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q25 exp=['Section 73'] top3=['J Ramesh Chand v. Union of India (High Court Of Karnataka, 2025) (cont. 29)', 'Instruction No. 01/2022-23', 'section 52'] « Voluntary payment was made through DRC-03 before issuance of
- [vocab_gap] q28 exp=['Rule 138', 'Section 129'] top3=['Sun Flag Iron and Steel Co. Ltd v. State of U.P (High Court Of Allahabad, 2023)', 'CHAPTER XVI - E-WAY RULES', 'Amit Mines (P.) Ltd v. Assistant Commissioner of State Tax (High Court Of Calcutta, 2025)'] « The e-way bill expired before delivery due to vehicle breakd
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'section 50'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Senior Intelligence Officer DGGI v. Narendra Rathi (High Court Of Madras, 2023)', 'Instruction No. 02/2022-23', 'Makhijani Pushpak Harish v. State of Gujarat (High Court Of Gujarat, 2023) (cont. 1)'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Reliance Integrated Services (P.) Ltd v. Commissioner of CGST & Central Excise (High Court Of Bombay, 2024) (cont. 2)', 'Stores Cement v. State of West Bengal (High Court Of Calcutta, 2025) (cont. 3)', 'Calyx Coronation v. State Tax Officer (High Court Of Madras, 2025) (cont. 1)'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Ashok Kumar Vishwakarma v. Union of India (High Court Of Bombay, 2023) (cont. 5)', 'Bhardwaj Unibuild (P.) Ltd v. State of U.P (High Court Of Allahabad, 2021) (cont. 2)', 'Eeya Metals and Alloys (P) Ltd v. Assistant Commissioner ST (High Court Of Andhra Pradesh, 2025)'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['section 9', 'Rule 56', 'Section 71'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['A. Ansari Abu Agencies v. Superintendent of GST and Central Excise (High Court Of Madras, 2024) (cont. 1)', 'Rule 48', 'Section 36'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 20', 'Rule 23'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Prabhat Das v. Union of India (High Court Of Gauhati, 2025)', 'Rule 23', 'Section 45'] « Restoration of cancelled registration where the taxpayer und
