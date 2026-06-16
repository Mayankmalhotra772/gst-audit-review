# Retrieval eval — `t8_5_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.200 | 0.578 | 0.667 | 0.733 | 0.411 | 0.471 | 0.173 |
| cross_encoder | 0.178 | 0.667 | 0.689 | 0.689 | 0.409 | 0.481 | 0.182 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.267 | 0.733 | 0.800 | 0.484 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.500 | 1.000 | 1.000 | 0.708 |
| us_citation | 8 | 0.000 | 0.875 | 1.000 | 0.388 |
| vocab_gap | 8 | 0.250 | 0.750 | 0.875 | 0.484 |

### Misses (not in top-10): 12
- [audit_paragraph] q2 exp=['Section 9'] top3=['Terex India (P.) Ltd v. Commissioner of GST & Central Excise (Cestat), 2021) (cont. 1)', 'Section 92', 'Section 13'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['Renaatus Projects (P.) Ltd v. State Tax Officer (High Court Of Madras, 2024) (cont. 2)', 'section 52', 'section 9'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Avshesh Kumar v. Union of India (High Court Of Allahabad, 2024) (cont. 2)', 'Section 101', 'Section 160'] « The adjudicating authority passed the order without granting
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'section 10'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['Section 69', 'Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Senior Intelligence Officer DGGI v. Narendra Rathi (High Court Of Madras, 2023)', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Instruction No. 02/2022-23'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Reliance Integrated Services (P.) Ltd v. Commissioner of CGST & Central Excise (High Court Of Bombay, 2024) (cont. 2)', 'section 112', 'Section 104'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Ashok Kumar Vishwakarma v. Union of India (High Court Of Bombay, 2023) (cont. 5)', 'Rule 112', 'Section 104'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['Rule 56', 'Section 36', 'section 9'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Section 36', 'Rule 56', 'Rule 76'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 20', 'Rule 23'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Prabhat Das v. Union of India (High Court Of Gauhati, 2025)', 'Rule 23', 'Section 45'] « Restoration of cancelled registration where the taxpayer und

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.267 | 0.800 | 0.800 | 0.506 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.333 | 1.000 | 1.000 | 0.667 |
| us_citation | 8 | 0.000 | 0.875 | 0.875 | 0.375 |
| vocab_gap | 8 | 0.250 | 0.750 | 0.750 | 0.479 |

### Misses (not in top-10): 14
- [audit_paragraph] q2 exp=['Section 9'] top3=['Terex India (P.) Ltd v. Commissioner of GST & Central Excise (Cestat), 2021) (cont. 1)', 'Rule 77', 'Section 92'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['Renaatus Projects (P.) Ltd v. State Tax Officer (High Court Of Madras, 2024) (cont. 2)', 'section 52', 'section 9'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Avshesh Kumar v. Union of India (High Court Of Allahabad, 2024) (cont. 2)', 'Section 101', 'Section 113'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['GU Shipping India (P.) Ltd v. Assistant Commissioner of CGST and Central Excise (High Court Of Madras, 2026) (cont. 2)', 'section 65', 'section 47'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q25 exp=['Section 73'] top3=['J Ramesh Chand v. Union of India (High Court Of Karnataka, 2025) (cont. 29)', 'Instruction No. 01/2022-23', 'section 52'] « Voluntary payment was made through DRC-03 before issuance of
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'Rule 138'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['Section 69', 'Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Senior Intelligence Officer DGGI v. Narendra Rathi (High Court Of Madras, 2023)', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Directions of Hon’ble Supreme Court in the matter of SLP Nos'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Reliance Integrated Services (P.) Ltd v. Commissioner of CGST & Central Excise (High Court Of Bombay, 2024) (cont. 2)', 'Section 101', 'section 112'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Ashok Kumar Vishwakarma v. Union of India (High Court Of Bombay, 2023) (cont. 5)', 'Section 160', 'Rule 112'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['section 36', 'section 9', 'Rule 56'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Rule 57', 'Rule 56', 'section 36'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 20', 'Rule 23'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Prabhat Das v. Union of India (High Court Of Gauhati, 2025)', 'Rule 23', 'Section 45'] « Restoration of cancelled registration where the taxpayer und
