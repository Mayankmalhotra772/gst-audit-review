# Retrieval eval — `t8_full_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.311 | 0.622 | 0.689 | 0.756 | 0.482 | 0.529 | 0.178 |
| cross_encoder | 0.222 | 0.644 | 0.689 | 0.733 | 0.431 | 0.492 | 0.187 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.400 | 0.733 | 0.800 | 0.562 |
| judgment | 8 | 0.000 | 0.125 | 0.125 | 0.025 |
| multi_provision | 6 | 0.833 | 1.000 | 1.000 | 0.917 |
| us_citation | 8 | 0.000 | 0.875 | 1.000 | 0.398 |
| vocab_gap | 8 | 0.375 | 0.750 | 0.875 | 0.549 |

### Misses (not in top-10): 11
- [audit_paragraph] q2 exp=['Section 9'] top3=['Indian Institute of Management, In re (Authority For Advance Rulings, Tamilnadu, 2021) (cont. 1)', 'Section 13', 'Section 91'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 9', 'Section 10', 'Schedule II, and'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Pharma Trading Corporation v. State of West Bengal (High Court Of Calcutta, 2026) (cont. 3)', 'Section 101', 'Section 160'] « The adjudicating authority passed the order without granting
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'Rule 138'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Shakib Qureshi v. Anti Evasion CGST (High Court Of Allahabad, 2026) (cont. 9)', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Instruction No. 02/2022-23'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Kalinga Trader v. Joint Commissioner, GST & Central Excise, Bhubaneswar (High Court Of Orissa, 2026)', 'Bibhuti Bhushan Singh v. Union of India (High Court Of Jharkhand, 2026)', 'Tvl.Anand Transports v. Assistant Commissioner (ST) (High Court Of Madras, 2025) (cont. 4)'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Additional Commissioner of Central Tax v. Vigneshwara Transport Company (High Court Of Karnataka, 2026)', 'Rule 112', 'Section 104'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['Rule 56', 'Section 35', 'Section 36'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Ganges International P. Ltd v. Assistant Commissioner of Tax (High Court Of Karnataka, 2026)', 'Rule 56', 'Section 36'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 20', 'Rule 23'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Sama Yangfo v. Union of India (High Court Of Gauhati, 2026)', 'Rule 23', 'Section 45'] « Restoration of cancelled registration where the taxpayer und

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.267 | 0.733 | 0.800 | 0.489 |
| judgment | 8 | 0.000 | 0.125 | 0.125 | 0.025 |
| multi_provision | 6 | 0.500 | 1.000 | 1.000 | 0.722 |
| us_citation | 8 | 0.000 | 0.875 | 0.875 | 0.396 |
| vocab_gap | 8 | 0.375 | 0.750 | 0.875 | 0.545 |

### Misses (not in top-10): 12
- [audit_paragraph] q2 exp=['Section 9'] top3=['Indian Institute of Management, In re (Authority For Advance Rulings, Tamilnadu, 2021) (cont. 1)', 'Section 13', 'Rule 77'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 9', 'Section 10', 'Schedule II, and'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Pharma Trading Corporation v. State of West Bengal (High Court Of Calcutta, 2026) (cont. 3)', 'Section 101', 'Section 160'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['GU Shipping India (P.) Ltd v. Assistant Commissioner of CGST and Central Excise (High Court Of Madras, 2026) (cont. 2)', 'section 65', 'section 47'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'Rule 138'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Shakib Qureshi v. Anti Evasion CGST (High Court Of Allahabad, 2026) (cont. 9)', 'Arrest under GST - Filing of Caveat in Hon’ble Supreme Court-reg', 'Instruction No. 02/2022-23'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Kalinga Trader v. Joint Commissioner, GST & Central Excise, Bhubaneswar (High Court Of Orissa, 2026)', 'Bibhuti Bhushan Singh v. Union of India (High Court Of Jharkhand, 2026)', 'Tvl.Anand Transports v. Assistant Commissioner (ST) (High Court Of Madras, 2025) (cont. 4)'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Additional Commissioner of Central Tax v. Vigneshwara Transport Company (High Court Of Karnataka, 2026)', 'Rule 112', 'Section 104'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['section 36', 'section 9', 'Rule 56'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Ganges International P. Ltd v. Assistant Commissioner of Tax (High Court Of Karnataka, 2026)', 'Rule 56', 'Rule 48'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Rule 20', 'Rule 23'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Sama Yangfo v. Union of India (High Court Of Gauhati, 2026)', 'Rule 23', 'Section 45'] « Restoration of cancelled registration where the taxpayer und
