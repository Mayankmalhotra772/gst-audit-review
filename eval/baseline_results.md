# Retrieval eval — `baseline`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.654 | 0.827 | 0.865 | 0.910 | 0.750 | 0.775 | 0.466 |
| cross_encoder | 0.684 | 0.820 | 0.902 | 0.947 | 0.774 | 0.801 | 0.469 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 0.600 | 0.800 | 0.433 |
| exact_citation | 15 | 0.867 | 1.000 | 1.000 | 0.933 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.923 | 1.000 | 1.000 | 0.962 |
| paraphrased | 20 | 0.550 | 0.650 | 0.750 | 0.582 |
| semantic | 76 | 0.605 | 0.882 | 0.921 | 0.730 |

### Misses (not in top-10): 12
- [semantic] q12 exp=['Section 31'] top3=['Rule 53 (cont. 2)', 'Rule 46', 'Chapter VI are contained in the said document 1 [****]:'] « What must a tax invoice contain?
- [semantic] q61 exp=['Rule 138'] top3=['8. Coral, unworked (0508) and worked coral (9601)]" (cont. 2)', 'CHAPTER XVI - E-WAY RULES', '2. For every 100 km or part thereof thereafter One additional day (cont. 5)'] « E-way bill for movement of goods
- [semantic] q67 exp=['Rule 46'] top3=['Rule 47', 'Rule 47', 'Rule 48'] « Format and rules for issuing a tax invoice
- [semantic] q69 exp=['Rule 86A'] top3=['Rule 86', 'section 50 (cont. 2)', 'section 50'] « Blocking of electronic credit ledger
- [semantic] q73 exp=['Rule 89'] top3=['Section 54', 'Section 54', 'Rule 90'] « Manner of claiming refund of tax
- [semantic] q74 exp=['Rule 138'] top3=['8. Coral, unworked (0508) and worked coral (9601)]" (cont. 3)', '2. For every 100 km or part thereof thereafter One additional day (cont. 5)', '2. For every 100 km. or part thereof thereafter One additional day:'] « Validity period of an e-way bill
- [paraphrased] q92 exp=['Rule 36', 'Section 16'] top3=['Rule 138 (cont. 1)', '8. Reporting and Monitoring (cont. 3)', '8. Reporting and Monitoring (cont. 2)'] « The taxpayer claimed ITC but the supplier did not file GSTR-
- [paraphrased] q94 exp=['Rule 36', 'Section 16'] top3=['section 17 (cont. 3)', 'section 50 (cont. 2)', 'Section 3 (cont. 2)'] « Excess input tax credit was claimed in GSTR-3B compared to G
- [paraphrased] q96 exp=['Rule 138'] top3=['CHAPTER XVI - E-WAY RULES (cont. 1)', 'CHAPTER XVI E-WAY RULES (cont. 1)', '8. Coral, unworked (0508) and worked coral (9601)]" (cont. 1)'] « The value declared in the e-way bill differs from the value 
- [paraphrased] q108 exp=['Section 75'] top3=['Section 113', 'Section 101', 'Section 98'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q111 exp=['Section 79', 'Section 75'] top3=['Guidelines_for_recovery_under_section_79_for_cases_covered_under_explanation_to_section_75(12)_of_the_CGST_Act,_2017.pdf (part 3)', 'Guidelines_for_recovery_under_section_79_for_cases_covered_under_explanation_to_section_75(12)_of_the_CGST_Act,_2017.pdf (part 2)', 'Section 78'] « The department initiated recovery of self-assessed tax decla
- [date_sensitive] q130 exp=['Rule 138'] top3=['2. For every 100 km or part thereof thereafter One additional day (cont. 1)', '2. For every 100 km or part thereof thereafter One additional day (cont. 5)', '4. For every 20 km. or One additional day in case of Over Dimensional Cargo 5[or (cont. 1)'] « E-way bill requirement for movement of goods

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.400 | 0.800 | 0.800 | 0.540 |
| exact_citation | 15 | 0.867 | 1.000 | 1.000 | 0.917 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 1.000 | 1.000 | 1.000 | 1.000 |
| paraphrased | 20 | 0.300 | 0.650 | 0.850 | 0.468 |
| semantic | 76 | 0.697 | 0.934 | 0.961 | 0.792 |

### Misses (not in top-10): 7
- [semantic] q19 exp=['Section 9'] top3=['8. Reporting and Monitoring (cont. 2)', 'Section 7', 'Section 13 (cont. 1)'] « Reverse charge mechanism on notified supplies
- [semantic] q69 exp=['Rule 86A'] top3=['1. Inserted (w.e.f. 01.01.2021) vide Notification No. 94/2020 - CT dated 22.12.2020', '1. Inserted vide Notification No. 75/2019 - CT dated 26.12.2019', 'Rule 86 (cont. 4)'] « Blocking of electronic credit ledger
- [semantic] q74 exp=['Rule 138'] top3=['1. Up to 4[200 km.] One day in cases other than Over Dimensional Cargo 5[or', '3. Upto 20 km One day in case of Over Dimensional Cargo 5[or multimodal', '2. For every 100 km. or part thereof thereafter One additional day:'] « Validity period of an e-way bill
- [paraphrased] q92 exp=['Rule 36', 'Section 16'] top3=['Rule 40', '8. Reporting and Monitoring (cont. 1)', 'Rule 138 (cont. 1)'] « The taxpayer claimed ITC but the supplier did not file GSTR-
- [paraphrased] q94 exp=['Rule 36', 'Section 16'] top3=['section 31', 'section 17', 'section 42'] « Excess input tax credit was claimed in GSTR-3B compared to G
- [paraphrased] q108 exp=['Section 75'] top3=['Section 99', 'Section 113', 'Section 101'] « No opportunity of personal hearing was given before passing 
- [date_sensitive] q130 exp=['Rule 138'] top3=['4.\nthereof thereafter which at least one leg involves transport by ship]: (cont. 3)', '4. For every 20 km. or One additional day in case of Over Dimensional Cargo 5[or (cont. 1)', '4. For every 20 km. or One additional day in case of Over Dimensional Cargo 5[or (cont. 2)'] « E-way bill requirement for movement of goods
