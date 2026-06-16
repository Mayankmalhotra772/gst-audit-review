# Retrieval eval — `t8_6_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.400 | 0.622 | 0.667 | 0.733 | 0.523 | 0.554 | 0.173 |
| cross_encoder | 0.333 | 0.622 | 0.689 | 0.711 | 0.482 | 0.533 | 0.191 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.533 | 0.733 | 0.800 | 0.640 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.667 | 1.000 | 1.000 | 0.806 |
| us_citation | 8 | 0.375 | 0.875 | 1.000 | 0.587 |
| vocab_gap | 8 | 0.375 | 0.750 | 0.875 | 0.549 |

### Misses (not in top-10): 12
- [audit_paragraph] q2 exp=['Section 9'] top3=['Section 92', 'Section 13', 'Section 91'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 52', 'section 9', 'Schedule II, and'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['TVL.PVK Constructions v. Union of India (High Court Of Madras, 2025) (cont. 2)', 'Section 101', 'Section 160'] « The adjudicating authority passed the order without granting
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'section 10'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['Section 69', 'Instruction No. 02/2022-23', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Neeraj Ramkumar \xa0Tiwari v. State of Gujarat (High Court Of Gujarat, 2021) (cont. 2)', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Instruction No. 02/2022-23'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Tvl.Anand Transports v. Assistant Commissioner (ST) (High Court Of Madras, 2025) (cont. 4)', 'section 112', 'Section 104'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['J M Jain v. Union of India (High Court Of Delhi, 2025) (cont. 25)', 'Rule 112', 'Section 104'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['Rule 56', 'Section 36', 'section 9'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Section 36', 'Rule 56', 'Rule 76'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 20', 'Rule 23'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['V Ubahara Kebin v. Commercial Tax Officer (High Court Of Madras, 2026)', 'Rule 23', 'Section 45'] « Restoration of cancelled registration where the taxpayer und

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.400 | 0.800 | 0.800 | 0.561 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.500 | 1.000 | 1.000 | 0.708 |
| us_citation | 8 | 0.375 | 0.875 | 0.875 | 0.583 |
| vocab_gap | 8 | 0.375 | 0.750 | 0.875 | 0.545 |

### Misses (not in top-10): 13
- [audit_paragraph] q2 exp=['Section 9'] top3=['Rule 77', 'Section 92', 'Section 91'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 52', 'section 9', 'Section 10'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['TVL.PVK Constructions v. Union of India (High Court Of Madras, 2025) (cont. 2)', 'Section 101', 'Section 113'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['section 65', 'section 47', 'Instruction No. 02/2021-22'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Rule 138', 'Section 51'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['Instruction No. 02/2022-23', 'Section 69', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Neeraj Ramkumar \xa0Tiwari v. State of Gujarat (High Court Of Gujarat, 2021) (cont. 2)', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Directions of Hon’ble Supreme Court in the matter of SLP Nos'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Tvl.Anand Transports v. Assistant Commissioner (ST) (High Court Of Madras, 2025) (cont. 4)', 'Section 101', 'section 112'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['J M Jain v. Union of India (High Court Of Delhi, 2025) (cont. 25)', 'Section 160', 'Rule 112'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['section 36', 'section 9', 'Rule 56'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Rule 57', 'section 36', 'Rule 56'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 20', 'Rule 23'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['V Ubahara Kebin v. Commercial Tax Officer (High Court Of Madras, 2026)', 'Rule 23', 'Section 45'] « Restoration of cancelled registration where the taxpayer und
