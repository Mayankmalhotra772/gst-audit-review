# Retrieval eval — `t3_5`

Golden set: 133 queries. TOP_K=10.

## Overall
| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|---|---|---|
| fused | 0.444 | 0.699 | 0.805 | 0.902 | 0.586 | 0.630 | 0.177 |
| cross_encoder | 0.549 | 0.789 | 0.827 | 0.910 | 0.674 | 0.704 | 0.180 |

## fused — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 0.800 | 1.000 | 0.392 |
| exact_citation | 15 | 0.533 | 1.000 | 1.000 | 0.733 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 0.769 | 0.923 | 0.923 | 0.821 |
| paraphrased | 20 | 0.150 | 0.600 | 0.700 | 0.298 |
| semantic | 76 | 0.434 | 0.789 | 0.921 | 0.584 |

### Misses (not in top-10): 13
- [semantic] q9 exp=['Section 25'] top3=['Instruction No. 03/2023-GST', 'Rule 12', 'Rule 19'] « Procedure for obtaining GST registration
- [semantic] q10 exp=['Section 29'] top3=['Rule 20', 'Bhagvan Singh v. Commissioner of DGST (High Court Of Delhi, 2026)', 'Rule 23'] « Cancellation of GST registration
- [semantic] q17 exp=['Section 7'] top3=['Tata Sons (P.) Ltd v. Union of India (High Court Of Bombay, 2026) (cont. 43)', 'D P Jain & Co. Infrastructure (P.) Ltd v. Union of India (High Court Of Bombay, 2026) (cont. 27)', 'Rule 35'] « What is the scope of supply under GST?
- [semantic] q54 exp=['Section 44'] top3=['section 51', 'Tvl. Madhu Agencies v. State Tax Officer (High Court Of Madras, 2026) (cont. 4)', 'Santosh Supplies v. Union of India (High Court Of Madras, 2026) (cont. 8)'] « Annual return filing requirement
- [semantic] q66 exp=['Rule 89'] top3=['AWL Agri Business Ltd v. Joint Commissioner (High Court Of Andhra Pradesh, 2026)', 'South Indian Oil Corporation v. Assistant Commissioner Central Tax (High Court Of Karnataka, 2025)', 'section 50'] « Refund of unutilised credit on account of inverted duty stru
- [semantic] q71 exp=['Rule 8'] top3=['Rule 12', 'Impact Inc v. State of Assam (High Court Of Gauhati, 2026) (cont. 4)', 'Rule 19'] « Application form and procedure for registration
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['United Constructions v. Assistant Commissioner of Central Tax (High Court Of Karnataka, 2026) (cont. 1)', 'Sri Saru Pharma v. Assistant Commissioner (ST), Coimbatore (High Court Of Madras, 2025) (cont. 2)', 'Instruction No. 0l'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q102 exp=['Section 17'] top3=['Goexotic Plus91 Ltd. Motors (P.) Ltd, In re (Authority For Advance Ruling, Kerala Bench, 2025)', 'Rane TRW Steering System Ltd v. CCE (Authority For Advance Ruling , Tamilnadu, 2026)', 'section 18'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q106 exp=['Section 122', 'Section 132'] top3=['Anil Singh v. Union of India (High Court Of Chhattisgarh, 2026) (cont. 3)', 'Pramod Kumar Nanda v. Union of India (High Court Of Orissa, 2026)', 'Instruction No. 03/2023-GST'] « Invoices were issued without any actual supply of goods to p
- [paraphrased] q107 exp=['Section 50'] top3=['Vandana Global Ltd v. Principal Commissioner Central GST Central Excise (High Court Of Chhattisgarh, 2026)', 'Administrative instructions for recovery of interest on net cash tax liability', 'Sona Enterprises v. State of A.P (High Court Of Andhra Pradesh, 2026)'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Maya Store v. Union of India (High Court Of Calcutta, 2026)', 'Hannanth Petro Chem (P.) Ltd v. State of Gujarat (High Court Of Gujarat, 2026) (cont. 3)', 'Komal Jayeshbhai Hemavat v. State Tax Officer (4) (High Court Of Gujarat, 2026) (cont. 4)'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q109 exp=['Section 65'] top3=['Reckitt Benckiser (India) (P.) Ltd v. State of Tamil Nadu (High Court Of Madras, 2026) (cont. 2)', 'section 38', 'Rule 73'] « The taxpayer seeks dropping of audit observations after payi
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Instruction No. 02/2022-23', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C

## cross_encoder — by category
| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| date_sensitive | 5 | 0.200 | 1.000 | 1.000 | 0.567 |
| exact_citation | 15 | 0.867 | 1.000 | 1.000 | 0.917 |
| judgment | 4 | 0.750 | 0.750 | 0.750 | 0.750 |
| notification | 13 | 0.769 | 0.846 | 0.923 | 0.821 |
| paraphrased | 20 | 0.250 | 0.450 | 0.700 | 0.356 |
| semantic | 76 | 0.539 | 0.882 | 0.947 | 0.688 |

### Misses (not in top-10): 12
- [semantic] q3 exp=['Section 17'] top3=['Goexotic Plus91 Ltd. Motors (P.) Ltd, In re (Authority For Advance Ruling, Kerala Bench, 2025)', 'Sri Jeyaram Educational Trust v. A.G. Syed Mohideen (Authority For Advance Ruling , Karnataka, 2026)', 'section 18'] « Can input tax credit be claimed on motor vehicles?
- [semantic] q10 exp=['Section 29'] top3=['Bhagvan Singh v. Commissioner of DGST (High Court Of Delhi, 2026)', 'Rule 20', 'Mahendra Gurung v. Union of India (High Court Of Gauhati, 2026) (cont. 3)'] « Cancellation of GST registration
- [semantic] q17 exp=['Section 7'] top3=['Hiveloop Technology (P.) Ltd v. Additional Director Directorate General of Gst Intelligence (High Court Of Karnataka, 2026) (cont. 12)', 'Karnataka Vikas Grameena Bank v. Deputy Commissioner of Commercial Taxes (Enforcement-2) (High Court Of Karnataka, 2026) (cont. 7)', 'Section 20'] « What is the scope of supply under GST?
- [semantic] q66 exp=['Rule 89'] top3=['Arawali Engineers v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'South Indian Oil Corporation v. Assistant Commissioner Central Tax (High Court Of Karnataka, 2025)', 'section 49'] « Refund of unutilised credit on account of inverted duty stru
- [paraphrased] q100 exp=['Section 59', 'Section 37'] top3=['G.S. and Company v. State of Karnataka (High Court Of Karnataka, 2026)', 'Sterling & Wilson (P.) Ltd v. Commissioner, Odisha, Commissionerate of CT GST (Goods And Service Tax Appellate Authority, New Delhi, 2026) (cont. 4)', 'Instruction No. 0l'] « There is a discrepancy between the turnover declared in GSTR
- [paraphrased] q102 exp=['Section 17'] top3=['Sri Jeyaram Educational Trust v. A.G. Syed Mohideen (Authority For Advance Ruling , Karnataka, 2026) (cont. 2)', 'Goexotic Plus91 Ltd. Motors (P.) Ltd, In re (Authority For Advance Ruling, Kerala Bench, 2025) (cont. 5)', 'section 18'] « The taxpayer availed credit on purchase of a passenger motor
- [paraphrased] q106 exp=['Section 122', 'Section 132'] top3=['Hansraj Gurjar v. Union of India (High Court Of Rajasthan, 2026) (cont. 5)', 'Santosh Wadhwani v. Directorate General of Goods and Service Tax Intelligence (High Court Of Chhattisgarh, 2026) (cont. 4)', 'Instruction No. 03/2023-GST'] « Invoices were issued without any actual supply of goods to p
- [paraphrased] q107 exp=['Section 50'] top3=['Vandana Global Ltd v. Principal Commissioner Central GST Central Excise (High Court Of Chhattisgarh, 2026)', 'Administrative instructions for recovery of interest on net cash tax liability', 'Ascensia Diabetes Care India (P.) Ltd v. Union of India (High Court Of Bombay, 2026) (cont. 18)'] « Interest was demanded on the gross tax liability instead of 
- [paraphrased] q108 exp=['Section 75'] top3=['Hannanth Petro Chem (P.) Ltd v. State of Gujarat (High Court Of Gujarat, 2026)', 'Komal Jayeshbhai Hemavat v. State Tax Officer (High Court Of Gujarat, 2026)', 'Maya Store v. Union of India (High Court Of Calcutta, 2026)'] « No opportunity of personal hearing was given before passing 
- [paraphrased] q109 exp=['Section 65'] top3=['Reckitt Benckiser (India) (P.) Ltd v. State of Tamil Nadu (High Court Of Madras, 2026) (cont. 2)', 'DGAP v. Raja Housing Ltd (Goods And Service Tax Appellate Authority, New Delhi, 2026) (cont. 2)', 'Instruction No. 01/2022-23'] « The taxpayer seeks dropping of audit observations after payi
- [judgment] q115 exp=['src:Bhushan_Chandra_Deka'] top3=['Sree Gopal Rice Mill v. Union of India (High Court Of Calcutta, 2026)', 'Jeevach Coating v. Deputy Commissioner of State Tax (High Court Of Bombay, 2026)', 'Mohammad Javed v. Union of India (High Court Of Calcutta, 2026)'] « Is a taxpayer entitled to restoration of GST registration ca
- [notification] q118 exp=['src:Instruction-02-19-20'] top3=['Instruction No. 02/2022-23', 'Umang Garg v. Union of India (High Court Of Rajasthan, 2026) (cont. 3)', 'Section 69'] « Instruction on the power to arrest under Section 69 of the C
