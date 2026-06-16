# Retrieval eval — `bge_noblend_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.489 | 0.689 | 0.711 | 0.733 | 0.590 | 0.619 | 0.187 |
| cross_encoder | 0.378 | 0.622 | 0.644 | 0.711 | 0.508 | 0.536 | 0.164 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.467 | 0.800 | 0.800 | 0.622 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.667 | 1.000 | 1.000 | 0.806 |
| us_citation | 8 | 1.000 | 1.000 | 1.000 | 1.000 |
| vocab_gap | 8 | 0.375 | 0.750 | 0.875 | 0.549 |

### Misses (not in top-10): 12
- [audit_paragraph] q2 exp=['Section 9'] top3=['Section 13', 'Section 91', 'CHAPTER XV: DEMANDS AND RECOVERY 81–91'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 9', 'section 52', 'Schedule II, and'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['[2024] 162 taxmann.com 858 (Allahabad)', 'Section 101', 'Section 160'] « The adjudicating authority passed the order without granting
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'section 50'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['[2025] 177 taxmann.com 608 (Bombay)', 'Section 69', 'Instruction No. 02/2022-23'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['[2023] 157 taxmann.com 507 (Madras)', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Instruction No. 02/2022-23'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['[2024] 162 taxmann.com 778 (Bombay)', 'section 112', 'Section 104'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['[2023] 153 taxmann.com 481 (Bombay)', 'Rule 112', 'Section 104'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['Rule 56', 'Section 36', 'section 9'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Section 36', 'Rule 56', 'Rule 76'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['[2026] 185 taxmann.com 311 (Gauhati)', 'Rule 20', 'Rule 23'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Rule 23', 'Section 45', 'section 39'] « Restoration of cancelled registration where the taxpayer und

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.333 | 0.733 | 0.800 | 0.532 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.500 | 0.833 | 1.000 | 0.653 |
| us_citation | 8 | 0.875 | 0.875 | 0.875 | 0.875 |
| vocab_gap | 8 | 0.250 | 0.750 | 0.875 | 0.497 |

### Misses (not in top-10): 13
- [audit_paragraph] q2 exp=['Section 9'] top3=['Administrative instructions for recovery of interest on net cash tax liability', 'Section 13', 'Rule 37'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['Rule 99', 'section 52', 'Section 61'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['[2024] 162 taxmann.com 858 (Allahabad)', 'Section 161', 'section 74'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['Instruction No. 02/2025-GST', 'rule 99', 'Instruction No. 02/2021-22'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'section 50', 'section 10'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['[2025] 177 taxmann.com 608 (Bombay)', 'Instruction No. 02/2022-23', 'Section 69'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['[2023] 157 taxmann.com 507 (Madras)', 'Instruction No. 05/2023-GST', 'Directions of Hon’ble Supreme Court in the matter of SLP Nos'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['[2024] 162 taxmann.com 778 (Bombay)', 'section 108', 'Section 113'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['[2023] 153 taxmann.com 481 (Bombay)', 'Section 160', 'Section 113'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['Rule 101', 'section 9', 'Section 71'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Section 36', 'Section 71', 'Section 35'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['[2026] 185 taxmann.com 311 (Gauhati)', 'Rule 23', 'Rule 21'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Rule 22', 'Rule 23', 'section 29'] « Restoration of cancelled registration where the taxpayer und
