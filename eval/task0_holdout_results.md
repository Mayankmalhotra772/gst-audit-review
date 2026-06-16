# Retrieval eval — `task0_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.578 | 0.778 | 0.822 | 0.844 | 0.680 | 0.713 | 0.347 |
| cross_encoder | 0.600 | 0.756 | 0.822 | 0.889 | 0.691 | 0.717 | 0.369 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.533 | 0.733 | 0.733 | 0.622 |
| judgment | 8 | 0.625 | 1.000 | 1.000 | 0.760 |
| multi_provision | 6 | 0.833 | 0.833 | 0.833 | 0.833 |
| us_citation | 8 | 0.500 | 1.000 | 1.000 | 0.692 |
| vocab_gap | 8 | 0.500 | 0.625 | 0.750 | 0.580 |

### Misses (not in top-10): 7
- [audit_paragraph] q1 exp=['Rule 36', 'Section 16'] top3=['Section 41', 'Rule 138', 'Rule 37'] « On verification of returns for FY 2020-21, it was observed t
- [audit_paragraph] q2 exp=['Section 9'] top3=['Rule 37', 'Section 90', 'CHAPTER XI: REFUNDS 67–71'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 9', 'section 9', 'Schedule II, and'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Sai Auto Mobiles v. Commissioner Central Goods Service Tax and Central Excise (High Court of Allahabad)', 'Section 111', 'PEI Industries v. Union of India (High Court of Delhi)'] « The adjudicating authority passed the order without granting
- [vocab_gap] q27 exp=['Rule 86A'] top3=['Rule 86', 'Rule 93', 'section 50'] « The credit ledger was blocked citing fake invoice allegation
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Instruction No. 0l', 'Instruction No. 01/2022-23'] « Liability declared in GSTR-1 was higher than tax paid throug
- [multi_provision] q40 exp=['Section 16', 'Rule 37'] top3=['Rule 138', 'Rule 21', 'Rule 21'] « ITC was claimed on invoices issued by a supplier whose regis

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.400 | 0.733 | 0.800 | 0.532 |
| judgment | 8 | 0.875 | 1.000 | 1.000 | 0.906 |
| multi_provision | 6 | 0.500 | 1.000 | 1.000 | 0.681 |
| us_citation | 8 | 0.875 | 0.875 | 1.000 | 0.893 |
| vocab_gap | 8 | 0.500 | 0.625 | 0.750 | 0.578 |

### Misses (not in top-10): 5
- [audit_paragraph] q2 exp=['Section 9'] top3=['Rule 37', 'Rule 37', 'Section 50'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 52', 'section 9', 'Rule 80'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Section 113', 'section 74', 'Section 113'] « The adjudicating authority passed the order without granting
- [vocab_gap] q27 exp=['Rule 86A'] top3=['Rule 86', 'Instruction No. 01/2023-GST', 'Section 132'] « The credit ledger was blocked citing fake invoice allegation
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Instruction No. 0l', 'Rule 138'] « Liability declared in GSTR-1 was higher than tax paid throug
