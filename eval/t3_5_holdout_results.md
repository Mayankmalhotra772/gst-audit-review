# Retrieval eval — `t3_5_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.311 | 0.533 | 0.667 | 0.733 | 0.448 | 0.495 | 0.160 |
| cross_encoder | 0.267 | 0.556 | 0.667 | 0.689 | 0.403 | 0.466 | 0.156 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.267 | 0.733 | 0.733 | 0.438 |
| judgment | 8 | 0.000 | 0.250 | 0.500 | 0.160 |
| multi_provision | 6 | 0.667 | 0.833 | 1.000 | 0.732 |
| us_citation | 8 | 0.375 | 0.875 | 0.875 | 0.531 |
| vocab_gap | 8 | 0.375 | 0.625 | 0.625 | 0.458 |

### Misses (not in top-10): 12
- [audit_paragraph] q1 exp=['Rule 36', 'Section 16'] top3=['Rule 138', 'section 67', 'Rule 42'] « On verification of returns for FY 2020-21, it was observed t
- [audit_paragraph] q2 exp=['Section 9'] top3=['Section 13', 'Section 91', 'CHAPTER XV: DEMANDS AND RECOVERY 81–91'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 9', 'DGAP v. Pivotal Infrastructure (P.) Ltd (Goods And Service Tax Appellate Authority, New Delhi, 2026)', 'Section 10'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Pharma Trading Corporation v. State of West Bengal (High Court Of Calcutta, 2026) (cont. 3)', 'Komal Jayeshbhai Hemavat v. State Tax Officer (4) (High Court Of Gujarat, 2026)', 'K D Engineers v. Deputy/Assistant Commissioner (High Court Of Gujarat, 2026)'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['GU Shipping India (P.) Ltd v. Assistant Commissioner of CGST and Central Excise (High Court Of Madras, 2026) (cont. 2)', 'section 65', 'section 47'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q25 exp=['Section 73'] top3=['Instruction No. 01/2022-23', 'section 52', 'section 125'] « Voluntary payment was made through DRC-03 before issuance of
- [vocab_gap] q28 exp=['Rule 138', 'Section 129'] top3=['Balkrishna Industries Ltd v. Union of India (High Court Of Gujarat, 2026)', 'Macmet Engineering Ltd v. State Tax Officer-III, (Intelligence) (High Court Of Madras, 2026)', 'CHAPTER XVI - E-WAY RULES'] « The e-way bill expired before delivery due to vehicle breakd
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Sterling & Wilson (P.) Ltd v. Commissioner, Odisha, Commissionerate of CT GST (Goods And Service Tax Appellate Authority, New Delhi, 2026) (cont. 4)', 'Tvl. Narumanam Spices v. Superintendent of CGST & Central Excise (High Court Of Madras, 2026)'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Hansraj Gurjar v. Union of India (High Court Of Rajasthan, 2026)', 'Union of India v. Arun Jindal (High Court Of Rajasthan, 2026)', 'Instruction No. 02/2022-23'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Kalinga Trader v. Joint Commissioner, GST & Central Excise, Bhubaneswar (High Court Of Orissa, 2026)', 'Bibhuti Bhushan Singh v. Union of India (High Court Of Jharkhand, 2026)', 'Mediaedge CIA India (P.) ltd v. Union of India (High Court Of Bombay, 2026) (cont. 2)'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Opes Chem Corp (P.) ltd v. State of Punjab (High Court Of Punjab & Haryana, 2026) (cont. 3)', 'Sri Sarang Steel v. State of Jharkhand (High Court Of Jharkhand, 2026)', 'Ramnayan Yadav Contractor v. Union of India (High Court Of Allahabad, 2026) (cont. 4)'] « Writ against an adjudication order where the department reli
- [judgment] q37 exp=['Sai Auto'] top3=['S and S Power Switchgear Equipment Ltd v. State Tax Commissioner (High Court Of Madras, 2026)', 'Ganges International P. Ltd v. Assistant Commissioner of Tax (High Court Of Karnataka, 2026)', 'Rule 48'] « Registered person challenged a demand arising from duplicate

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.200 | 0.667 | 0.733 | 0.372 |
| judgment | 8 | 0.125 | 0.250 | 0.250 | 0.150 |
| multi_provision | 6 | 0.333 | 1.000 | 1.000 | 0.547 |
| us_citation | 8 | 0.375 | 0.875 | 0.875 | 0.562 |
| vocab_gap | 8 | 0.375 | 0.625 | 0.625 | 0.448 |

### Misses (not in top-10): 14
- [audit_paragraph] q1 exp=['Rule 36', 'Section 16'] top3=['Rule 138', 'Rule 42', 'section 67'] « On verification of returns for FY 2020-21, it was observed t
- [audit_paragraph] q2 exp=['Section 9'] top3=['Rule 37', 'Section 50', 'Rule 77'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['Celebration Blenders & Distilleres (P.) Ltd v. Assistant Commissioner of CGST & CX (High Court Of Calcutta, 2026)', 'section 52', 'SVR Developers v. Assistant Commissioner (FAC), Chennai (High Court Of Madras, 2026) (cont. 1)'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Shyam Electric v. Union of India (High Court Of Patna, 2026)', 'CBF Component (P.) Ltd v. Union of India (High Court Of Calcutta, 2026)', 'Pharma Trading Corporation v. State of West Bengal (High Court Of Calcutta, 2026) (cont. 3)'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['GU Shipping India (P.) Ltd v. Assistant Commissioner of CGST and Central Excise (High Court Of Madras, 2026) (cont. 2)', 'S.G.K.Blue Metals v. Assistant Commissioner of GST and Central Excise (High Court Of Madras, 2026) (cont. 2)', 'Instruction No. 02/2021-22'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q25 exp=['Section 73'] top3=['Goldstone Infra v. Additional Commissioner, Customs & Central Tax (High Court Of Telangana, 2026) (cont. 14)', 'section 74A', 'Instruction No. 01/2022-23'] « Voluntary payment was made through DRC-03 before issuance of
- [vocab_gap] q28 exp=['Rule 138', 'Section 129'] top3=['Balkrishna Industries Ltd v. Union of India (High Court Of Gujarat, 2026)', 'Macmet Engineering Ltd v. State Tax Officer-III, (Intelligence) (High Court Of Madras, 2026)', 'CHAPTER XVI E-WAY RULES'] « The e-way bill expired before delivery due to vehicle breakd
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Sterling & Wilson (P.) Ltd v. Commissioner, Odisha, Commissionerate of CT GST (Goods And Service Tax Appellate Authority, New Delhi, 2026)', 'ITD ITD CEM JV v. Superintendent, Central Tax (Delhi West) (High Court Of Delhi, 2026) (cont. 2)'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Shakib Qureshi v. Anti Evasion CGST (High Court Of Allahabad, 2026) (cont. 9)', 'Rattan Kumar Garg v. Directorate General of GST Intelligence (High Court Of Punjab And Haryana, 2026)', 'Instruction No. 02/2022-23'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Mediaedge CIA India (P.) ltd v. Union of India (High Court Of Bombay, 2026) (cont. 2)', 'Excal Enterprise v. Additional Commissioner of Central Tax (High Court Of Telangana, 2026)', 'Bibhuti Bhushan Singh v. Union of India (High Court Of Jharkhand, 2026) (cont. 1)'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Sri Sarang Steel v. State of Jharkhand (High Court Of Jharkhand, 2026)', 'Abbott Healthcare (P.) Ltd v. Union of India (High Court Of Himachal Pradesh, 2026)', 'Ishan Industries v. Director Directorate, General of GST Intelligence (High Court Of Allahabad, 2026)'] « Writ against an adjudication order where the department reli
- [judgment] q37 exp=['Sai Auto'] top3=['Ganges International P. Ltd v. Assistant Commissioner of Tax (High Court Of Karnataka, 2026)', 'MNS Enterprises v. Additional Commissioner of GST and Central Excise (High Court Of Madras, 2026)', 'Rule 57'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Oasis Inn International (P.) Ltd v. Assistant Commissioner(st), Kanniyakumari (High Court Of Madras, 2026)', 'Rule 20'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Ponthangam Constructions v. Superintendent of CGST and Central Excise (High Court Of Madras, 2026)', 'V Ubahara Kebin v. Commercial Tax Officer (High Court Of Madras, 2026)', 'Rule 23'] « Restoration of cancelled registration where the taxpayer und
