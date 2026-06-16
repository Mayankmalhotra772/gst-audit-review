# Retrieval eval — `t1_5_slotlite_holdout`

Golden set: 45 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.578 | 0.844 | 0.889 | 0.911 | 0.709 | 0.753 | 0.209 |
| cross_encoder | 0.600 | 0.756 | 0.822 | 0.911 | 0.701 | 0.721 | 0.200 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.533 | 0.800 | 0.800 | 0.639 |
| judgment | 8 | 0.625 | 1.000 | 1.000 | 0.812 |
| multi_provision | 6 | 0.500 | 1.000 | 1.000 | 0.722 |
| us_citation | 8 | 0.625 | 0.875 | 1.000 | 0.742 |
| vocab_gap | 8 | 0.625 | 0.875 | 0.875 | 0.692 |

### Misses (not in top-10): 4
- [audit_paragraph] q2 exp=['Section 9'] top3=['Rule 37', 'Section 91', 'Section 93'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 9', 'Section 10', 'Schedule II, and'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Sai Auto Mobiles v. Commissioner Central Goods Service Tax and Central Excise (High Court of Allahabad)', 'Section 111', 'Section 74'] « The adjudicating authority passed the order without granting
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Section 51', 'Instruction No. 01/2022-23'] « Liability declared in GSTR-1 was higher than tax paid throug

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| audit_paragraph | 15 | 0.400 | 0.733 | 0.800 | 0.533 |
| judgment | 8 | 0.875 | 1.000 | 1.000 | 0.917 |
| multi_provision | 6 | 0.500 | 1.000 | 1.000 | 0.708 |
| us_citation | 8 | 0.875 | 0.875 | 1.000 | 0.896 |
| vocab_gap | 8 | 0.500 | 0.625 | 0.875 | 0.599 |

### Misses (not in top-10): 4
- [audit_paragraph] q2 exp=['Section 9'] top3=['Rule 37', 'Section 50', 'Rule 50'] « The taxpayer failed to discharge tax liability under reverse
- [audit_paragraph] q3 exp=['Section 44', 'Section 73'] top3=['section 52', 'section 9', 'Rule 80'] « Scrutiny of the annual return revealed aggregate turnover of
- [audit_paragraph] q12 exp=['Section 75'] top3=['Section 113', 'section 74', 'Rule 112'] « The adjudicating authority passed the order without granting
- [vocab_gap] q29 exp=['Section 75', 'Section 79'] top3=['Instruction No. 0l', 'Rule 138', 'Section 51'] « Liability declared in GSTR-1 was higher than tax paid throug
