# Retrieval eval — `retitle_cont_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.400 | 0.667 | 0.689 | 0.733 | 0.531 | 0.566 | 0.200 |
| cross_encoder | 0.467 | 0.667 | 0.711 | 0.711 | 0.573 | 0.608 | 0.204 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.400 | 0.800 | 0.800 | 0.561 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.667 | 1.000 | 1.000 | 0.833 |
| us_citation | 8 | 0.625 | 0.875 | 1.000 | 0.750 |
| vocab_gap | 8 | 0.375 | 0.750 | 0.875 | 0.562 |

### Misses (not in top-10): 12
- [audit_paragraph] q2 exp=['Section 9'] top3=['Rule 85', 'Section 13', 'Section 91'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['[2024] 162 taxmann.com 340 (Madras)', 'section 9', 'Schedule II, and'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['[2024] 162 taxmann.com 858 (Allahabad)', 'Rule 135', 'CHAPTER XVIII DEMANDS AND RECOVERY'] « The adjudicating authority passed the order without granting
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'section 50', 'Section 51'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['[2025] 177 taxmann.com 608 (Bombay)', 'Section 69', 'Instruction No. 02/2022-23'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['[2023] 157 taxmann.com 507 (Madras)', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Instruction No. 02/2022-23'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['[2024] 162 taxmann.com 778 (Bombay)', 'section 112', 'Section 163'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['[2023] 153 taxmann.com 481 (Bombay)', 'Rule 112', 'Section 104'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['Rule 56', 'Section 36', 'section 9'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Rule 76', 'Section 36', 'Rule 56'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['[2026] 185 taxmann.com 311 (Gauhati)', 'Rule 20', 'Rule 23'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Rule 22', 'Rule 23', 'Section 29'] « Restoration of cancelled registration where the taxpayer und

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.533 | 0.800 | 0.800 | 0.667 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.667 | 1.000 | 1.000 | 0.764 |
| us_citation | 8 | 0.750 | 0.875 | 0.875 | 0.812 |
| vocab_gap | 8 | 0.375 | 0.875 | 0.875 | 0.588 |

### Misses (not in top-10): 13
- [audit_paragraph] q2 exp=['Section 9'] top3=['Section 13', 'Rule 85', 'Section 92'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['[2024] 162 taxmann.com 340 (Madras)', 'section 52', 'section 9'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['[2024] 162 taxmann.com 858 (Allahabad)', 'Rule 135', 'Section 111'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['Instruction No. 02/2021-22', 'Instruction No. 02/2025-GST', 'section 65'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'section 50', 'Section 51'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['[2025] 177 taxmann.com 608 (Bombay)', 'Section 69', 'Instruction No. 02/2022-23'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['[2023] 157 taxmann.com 507 (Madras)', 'Directions of Hon’ble Supreme Court in the matter of SLP Nos', 'Instruction No. 01/2025-GST'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['[2024] 162 taxmann.com 778 (Bombay)', 'section 112', 'section 29'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['[2023] 153 taxmann.com 481 (Bombay)', 'Rule 112', 'Section 160'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['section 9', 'Section 36', 'Section 71'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Section 36', 'Section 71', 'Section 35'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['[2026] 185 taxmann.com 311 (Gauhati)', 'Rule 23', 'Rule 20'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Rule 22', 'Rule 23', 'Section 29'] « Restoration of cancelled registration where the taxpayer und
