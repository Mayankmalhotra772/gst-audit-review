# Retrieval eval — `t9_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.444 | 0.556 | 0.578 | 0.756 | 0.519 | 0.515 | 0.147 |
| cross_encoder | 0.422 | 0.556 | 0.578 | 0.711 | 0.515 | 0.516 | 0.156 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.533 | 0.600 | 0.800 | 0.594 |
| judgment | 8 | 0.000 | 0.125 | 0.125 | 0.031 |
| multi_provision | 6 | 0.667 | 1.000 | 1.000 | 0.806 |
| us_citation | 8 | 0.625 | 0.875 | 1.000 | 0.722 |
| vocab_gap | 8 | 0.375 | 0.375 | 0.875 | 0.450 |

### Misses (not in top-10): 11
- [audit_paragraph] q2 exp=['Section 9'] top3=['Section 92', 'Section 13', 'Section 91'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 52', 'section 9', 'Schedule II, and'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Avshesh Kumar v. Union of India (High Court Of Allahabad, 2024) (cont. 2)', 'Hindustan Enterprises v. State of U.P (High Court Of Allahabad, 2024) (cont. 2)', 'Swastik Cement Products (P.) Ltd v. State of U.P (High Court Of Allahabad, 2024) (cont. 2)'] « The adjudicating authority passed the order without granting
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'section 10'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Senior Intelligence Officer DGGI v. Narendra Rathi (High Court Of Madras, 2023)', 'Makhijani Pushpak Harish v. State of Gujarat (High Court Of Gujarat, 2023) (cont. 1)', 'Union of India v. Arun Jindal (High Court Of Rajasthan, 2026)'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Reliance Integrated Services (P.) Ltd v. Commissioner of CGST & Central Excise (High Court Of Bombay, 2024) (cont. 2)', 'Stores Cement v. State of West Bengal (High Court Of Calcutta, 2025) (cont. 3)', 'Calyx Coronation v. State Tax Officer (High Court Of Madras, 2025) (cont. 1)'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Ashok Kumar Vishwakarma v. Union of India (High Court Of Bombay, 2023) (cont. 5)', 'Eeya Metals and Alloys (P) Ltd v. Assistant Commissioner ST (High Court Of Andhra Pradesh, 2025)', 'Mi Industries India (P.) Ltd v. Union of India (High Court Of Allahabad, 2025) (cont. 2)'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['Rule 56', 'Section 36', 'section 9'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Section 36', 'Rule 56', 'Rule 76'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Prashujya Mech v. Union of India (High Court Of Gauhati, 2025)', 'Mahendra Gurung v. Union of India (High Court Of Gauhati, 2026)'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Rule 23', 'Section 45', 'section 39'] « Restoration of cancelled registration where the taxpayer und

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.533 | 0.667 | 0.800 | 0.606 |
| judgment | 8 | 0.000 | 0.000 | 0.000 | 0.000 |
| multi_provision | 6 | 0.667 | 1.000 | 1.000 | 0.833 |
| us_citation | 8 | 0.500 | 0.875 | 0.875 | 0.688 |
| vocab_gap | 8 | 0.375 | 0.375 | 0.875 | 0.447 |

### Misses (not in top-10): 13
- [audit_paragraph] q2 exp=['Section 9'] top3=['Rule 77', 'Section 92', 'Section 91'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 52', 'section 9', 'Section 10'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Avshesh Kumar v. Union of India (High Court Of Allahabad, 2024) (cont. 2)', 'Nemi Pharma Chem v. Additional Commissioner of CGST & CX (High Court Of Bombay, 2023) (cont. 3)', 'Acme India v. Union of India, Department of Revenue (High Court Of Delhi, 2025)'] « The adjudicating authority passed the order without granting
- [us_citation] q16 exp=['Section 73'] top3=['section 65', 'section 47', 'Instruction No. 02/2021-22'] « Demand u/s 73(9) of the CGST Act for FY 2019-20
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'Rule 138'] « Liability declared in GSTR-1 was higher than tax paid throug
- [judgment] q32 exp=['Ashish Tyagi'] top3=['Ashrafbhai Ibrahimbhai Kalavdiya v. Union of India (High Court Of Bombay, 2025)', 'Kshitij Ghildiyal v. Director General of GST Intelligence, Delhi (High Court Of Delhi, 2024)', 'Aniket Verma v. Senior Intelligence Officer, Directorate General of GST Intelligence (High Court Of Punjab And Haryana, 2025)'] « Taxpayer arrested by GST Intelligence officers sought bail c
- [judgment] q33 exp=['Ashish Tyagi'] top3=['Senior Intelligence Officer DGGI v. Narendra Rathi (High Court Of Madras, 2023)', 'Neeraj Ramkumar \xa0Tiwari v. State of Gujarat (High Court Of Gujarat, 2021) (cont. 3)', 'Subhash Kumar Singh v. State of Assam (High Court Of Gauhati, 2021) (cont. 9)'] « Bail application in a GST evasion case pending before the Ch
- [judgment] q34 exp=['PEI Industries'] top3=['Reliance Integrated Services (P.) Ltd v. Commissioner of CGST & Central Excise (High Court Of Bombay, 2024) (cont. 2)', 'Tvl.Anand Transports v. Assistant Commissioner (ST) (High Court Of Madras, 2025) (cont. 1)', 'Bibhuti Bhushan Singh v. Union of India (High Court Of Jharkhand, 2026) (cont. 1)'] « Order-in-Original passed without issuing notice to the petit
- [judgment] q35 exp=['PEI Industries'] top3=['Ashok Kumar Vishwakarma v. Union of India (High Court Of Bombay, 2023) (cont. 5)', 'Lakshmi Sowjanya Enterprises v. Assistant Commissioner (High Court Of Andhra Pradesh, 2022) (cont. 6)', '[2022] 145 taxmann.com 127 (High Court Of Andhra Pradesh, 2022)'] « Writ against an adjudication order where the department reli
- [judgment] q36 exp=['Sai Auto'] top3=['section 36', 'section 9', 'Rule 56'] « Demand confirmed on the basis of double entries in the books
- [judgment] q37 exp=['Sai Auto'] top3=['Rule 57', 'Rule 56', 'section 36'] « Registered person challenged a demand arising from duplicate
- [judgment] q38 exp=['Bhushan Chandra Deka'] top3=['NIT Traders v. Union of India (High Court Of Gauhati, 2026)', 'Saurabh Semwal v. Assistant Commissioner (High Court Of Uttarakhand, 2024)', 'Oasis Inn International (P.) Ltd v. Assistant Commissioner(st), Kanniyakumari (High Court Of Madras, 2026)'] « Writ petition against cancellation of GST registration for n
- [judgment] q39 exp=['Bhushan Chandra Deka'] top3=['Rule 23', 'Section 45', 'section 39'] « Restoration of cancelled registration where the taxpayer und
