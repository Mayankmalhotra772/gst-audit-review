# Retrieval eval — `t4b_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.378 | 0.600 | 0.689 | 0.711 | 0.506 | 0.549 | 0.178 |
| cross_encoder | 0.267 | 0.667 | 0.667 | 0.711 | 0.456 | 0.504 | 0.169 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.400 | 0.800 | 0.800 | 0.552 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.833 | 1.000 | 1.000 | 0.889 |
| us_citation | 8 | 0.375 | 0.875 | 0.875 | 0.594 |
| vocab_gap | 8 | 0.375 | 0.750 | 0.875 | 0.549 |

### Misses (not in top-10): 13
- [audit_paragraph] q2 exp=['Section 9'] top3=['Section 91', 'CHAPTER XV: DEMANDS AND RECOVERY 81–91', 'Section 92'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 9', 'Section 10', 'Schedule II, and'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Pharma Trading Corporation v. State of West Bengal (High Court Of Calcutta, 2026) (cont. 3)', 'Section 113', 'Section 101'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['GU Shipping India (P.) Ltd v. Assistant Commissioner of CGST and Central Excise (High Court Of Madras, 2026) (cont. 2)', 'section 65', 'section 47'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'section 10'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['Sameer Malik v. Union of India (High Court Of Gauhati, 2025)', 'Section 69', 'Instruction No. 02/2022-23'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Hansraj Gurjar v. Union of India (High Court Of Rajasthan, 2026)', 'Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Kalinga Trader v. Joint Commissioner, GST & Central Excise, Bhubaneswar (High Court Of Orissa, 2026)', 'Rule 48', 'Bibhuti Bhushan Singh v. Union of India (High Court Of Jharkhand, 2026)'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Opes Chem Corp (P.) ltd v. State of Punjab (High Court Of Punjab & Haryana, 2026) (cont. 3)', 'Section 104', 'Rule 112'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['Rule 56', 'Section 35', 'section 36'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Ganges International P. Ltd v. Assistant Commissioner of Tax (High Court Of Karnataka, 2026)', 'Rule 56', 'Section 35'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 23', 'Rule 20'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 23', 'Section 29'] « Restoration of cancelled registration where the taxpayer und

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.200 | 0.733 | 0.867 | 0.467 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.500 | 1.000 | 1.000 | 0.694 |
| us_citation | 8 | 0.375 | 0.875 | 0.875 | 0.625 |
| vocab_gap | 8 | 0.375 | 0.750 | 0.750 | 0.542 |

### Misses (not in top-10): 13
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 52', 'Rule 80', 'section 9'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Pharma Trading Corporation v. State of West Bengal (High Court Of Calcutta, 2026) (cont. 3)', 'Section 113', 'Section 107'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['GU Shipping India (P.) Ltd v. Assistant Commissioner of CGST and Central Excise (High Court Of Madras, 2026) (cont. 2)', 'Instruction No. 02/2021-22', 'rule 99'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q25 exp=['Section 73'] top3=['section 74A', 'Instruction No. 01/2022-23', 'section 52'] « Voluntary payment was made through DRC-03 before issuance of
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Rule 138', 'Rule 73'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['Sameer Malik v. Union of India (High Court Of Gauhati, 2025)', 'Instruction No. 01/2025-GST', 'Instruction No. 02/2022-23'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Hansraj Gurjar v. Union of India (High Court Of Rajasthan, 2026)', 'Rule 156', 'Directions of Hon’ble Supreme Court in the matter of SLP Nos'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Kalinga Trader v. Joint Commissioner, GST & Central Excise, Bhubaneswar (High Court Of Orissa, 2026)', 'Rule 48', 'Bibhuti Bhushan Singh v. Union of India (High Court Of Jharkhand, 2026)'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Opes Chem Corp (P.) ltd v. State of Punjab (High Court Of Punjab & Haryana, 2026) (cont. 3)', 'Section 160', 'section 137'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['section 36', 'Section 71', 'Rule 101'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Ganges International P. Ltd v. Assistant Commissioner of Tax (High Court Of Karnataka, 2026)', 'Rule 57', 'section 36'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 23', 'Rule 20'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'section 29', 'Rule 23'] « Restoration of cancelled registration where the taxpayer und
