"""Generate a complex 3-page GST audit response PDF for testing."""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER
from reportlab.lib import colors

OUT = Path(__file__).parent.parent / "data/samples/complex_audit_response.pdf"

doc = SimpleDocTemplate(
    str(OUT), pagesize=A4,
    rightMargin=2.5*cm, leftMargin=2.5*cm,
    topMargin=2.5*cm, bottomMargin=2.5*cm,
)

styles = getSampleStyleSheet()
T = ParagraphStyle("T", parent=styles["Heading1"], fontSize=13, alignment=TA_CENTER, spaceAfter=6)
H = ParagraphStyle("H", parent=styles["Heading2"], fontSize=11, spaceAfter=4)
B = ParagraphStyle("B", parent=styles["Normal"], fontSize=10, leading=14, alignment=TA_JUSTIFY, spaceAfter=8)
BLD = ParagraphStyle("BLD", parent=styles["Normal"], fontSize=10, leading=14, fontName="Helvetica-Bold", spaceAfter=4)

story = []

story.append(Paragraph("REPLY TO SHOW CAUSE NOTICE / GST AUDIT OBSERVATIONS", T))
story.append(Paragraph("M/s Primus Infrastructure Pvt. Ltd. | GSTIN: 27AADCP4321M1ZV", H))
story.append(Paragraph("Financial Year: 2021-22 &amp; 2022-23 | Reference: GST-AUDIT/MH/2024/1187", H))
story.append(HRFlowable(width="100%", thickness=1, color=colors.black, spaceAfter=10))

# --- Observation 1 ---
story.append(Paragraph(
    "Observation 1: Alleged Non-Reversal of Input Tax Credit on Exempt Supplies "
    "(Rule 42 &amp; 43 of CGST Rules, 2017 r/w Section 17(2))", BLD))
story.append(Paragraph(
    "The Audit Team has observed that the Company failed to effect proportionate reversal of Input Tax "
    "Credit attributable to exempt supplies under Rule 42 read with Section 17(2) of the CGST Act, 2017, "
    "for an aggregate quantum of Rs. 12,84,370/- across the two financial years under review. The "
    "department contends that the company undertook composite transactions involving both taxable and "
    "exempt supplies, specifically sub-contracting services rendered to municipal bodies which qualify as "
    "pure services exempt under Sl. No. 3 of Notification No. 12/2017-Central Tax (Rate), without "
    "applying the prescribed formula under Rule 42(1)(h) to apportion and reverse common credit. "
    "We respectfully submit that the transactions involve works contract services rendered to state "
    "government entities under the PMGSY scheme. The Company submits that it correctly identified the "
    "taxable portion of its supplies and duly availed ITC only on inputs and input services directly "
    "attributable to such taxable supplies, in strict compliance with Section 16(1) and Section 17(1) "
    "of the CGST Act. The alleged exempt portion involves transactions where no GST was collected not "
    "due to exemption under Section 11, but because the recipient was a Government entity availing the "
    "benefit under Notification 12/2017-CT(R). Common inputs such as cement, steel, and construction "
    "machinery rentals were exclusively consumed in the taxable works contract portion, and no credit "
    "was availed against the exempt sub-contracting component. Ledger-wise breakup and project-wise "
    "ITC utilisation statements are enclosed as Annexure-A.", B))

# --- Observation 2 ---
story.append(Paragraph(
    "Observation 2: Non-Payment of GST Under Reverse Charge Mechanism on Import of Services "
    "(Section 9(3) CGST Act &amp; Section 5(3) IGST Act, 2017)", BLD))
story.append(Paragraph(
    "The Audit Officer has raised a demand of Rs. 6,42,000/- alleging that the company received "
    "managerial and technical consultancy services from M/s Bauer Engineering GmbH, Germany, constituting "
    "import of services under Section 2(11) of the IGST Act, and that GST under the Reverse Charge "
    "Mechanism was not discharged in Form GSTR-3B for the period April 2021 to September 2021. We submit "
    "that the payments to the foreign entity were made pursuant to a Technology Licence Agreement (TLA) "
    "dated 14.03.2019, wherein M/s Bauer Engineering provided proprietary micro-piling technology under "
    "a lump-sum royalty arrangement. The Company's position is that since the foreign licensor has no "
    "Permanent Establishment in India as defined under Article 5 of the India-Germany DTAA, and the "
    "payment constitutes royalty under the Income Tax Act, 1961, the same does not qualify as a supply "
    "of service in terms of Schedule I read with Section 7(1)(c) of the CGST Act, 2017. The remittances "
    "were subjected to withholding tax under Section 195 of the Income Tax Act at 10% plus applicable "
    "surcharge and cess, and Form 15CA/15CB were duly filed. Without prejudice to the above, the Company "
    "has remitted the differential GST of Rs. 3,21,000/- pertaining to FY 2022-23 under protest via "
    "DRC-03 dated 09.11.2023, challan enclosed as Annexure-B.", B))

story.append(Spacer(1, 0.3*cm))
story.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey, spaceAfter=8))

# --- Observation 3 ---
story.append(Paragraph(
    "Observation 3: Alleged Non-Generation of E-Way Bills for Inter-State Movement of Construction "
    "Machinery (Rule 138 CGST Rules, 2017)", BLD))
story.append(Paragraph(
    "The Audit Team has flagged movement of construction equipment including two hydraulic piling rigs, "
    "four transit mixers, and one batching plant from the company's Pune depot to the project site in "
    "Nagpur between March and June 2022, valued at Rs. 2,18,00,000/- in aggregate, without generation "
    "of E-Way Bills as mandated under Rule 138(1) of the CGST Rules, 2017. The Company respectfully "
    "submits that the movement of machinery from one project site to another within the same legal "
    "entity does not constitute a supply under Section 7 of the CGST Act and hence the threshold for "
    "mandatory E-Way Bill generation under Rule 138(1) does not apply. The movement was purely an "
    "internal operational transfer for deployment of capital assets. Heavy construction equipment "
    "classified under HSN 8425 to 8430 is expressly excluded from E-Way Bill requirements under Clause "
    "(d) of the proviso to Rule 138(1) as amended by Notification No. 12/2018-CT dated 07.03.2018. "
    "The Company maintained detailed delivery challans in Form DC-01 under Rule 55 of the CGST Rules "
    "for each movement, supported by insurance transit documents and vehicle RC copies enclosed as "
    "Annexure-C. No tax demand can survive as there is no underlying supply.", B))

# --- Observation 4 ---
story.append(Paragraph(
    "Observation 4: Discrepancy Between GSTR-1 and GSTR-3B Outward Supply Declarations FY 2021-22 "
    "(Section 37 &amp; 39 CGST Act, 2017)", BLD))
story.append(Paragraph(
    "A discrepancy of Rs. 31,16,400/- has been identified between outward taxable supplies declared in "
    "GSTR-1 and the tax paid in GSTR-3B for FY 2021-22, which the Audit Officer has construed as "
    "potential suppression of turnover inviting proceedings under Section 74 of the CGST Act, 2017. "
    "We categorically deny any fraudulent intent. The discrepancy arises purely on account of the "
    "treatment of Retention Money withheld by clients amounting to Rs. 28,40,000/- pertaining to "
    "milestone-linked contracts where the right to receive payment is contingent upon issuance of "
    "Completion Certificates by third-party project consultants. Under Section 12(2)(b) of the CGST "
    "Act, time of supply for services is the date of receipt of payment or date of invoice, whichever "
    "is earlier. Since retention money is not received and no invoice was raised, GST liability had "
    "not crystallised. The residual difference of Rs. 2,76,400/- represents credit notes issued under "
    "Section 34 for price revision pursuant to arbitration awards. Revised workings with month-wise "
    "reconciliation and supporting arbitration award copies are provided at Annexure-D.", B))

story.append(Spacer(1, 0.4*cm))
story.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey, spaceAfter=8))

# --- Observation 5 ---
story.append(Paragraph(
    "Observation 5: Invocation of Extended Limitation and Penalty Under Section 74 CGST Act "
    "for Alleged Fraudulent Suppression", BLD))
story.append(Paragraph(
    "The Show Cause Notice invokes the extended period of limitation under Section 74 of the CGST Act "
    "alleging that the taxpayer suppressed taxable value with intent to evade payment of tax, thereby "
    "justifying imposition of penalty equivalent to the tax amount in addition to demand and interest "
    "under Section 50. We vehemently contest this characterisation. The entire audit trail including "
    "GST returns, audited financial statements, and books of accounts was voluntarily produced before "
    "the Audit Team on 18.05.2024 and 22.05.2024 without compulsion. No statement recorded during "
    "proceedings contains any admission of fraudulent intent. The Hon'ble Supreme Court in Union of "
    "India v. Dharmendra Textile Processors (2008) 13 SCC 369 has held that invocation of extended "
    "period requires positive proof of deliberate concealment and mere non-payment or short-payment "
    "does not per se attract Section 74. The differences highlighted are bona fide interpretational "
    "disputes on the law relating to time of supply and exemption scope. Penalty proceedings under "
    "Section 74(1) are therefore liable to be dropped in limine. The Company reiterates its "
    "willingness to pre-deposit the admitted tax amount under Section 74(5) without prejudice.", B))

# --- Observation 6 ---
story.append(Paragraph(
    "Observation 6: Wrong Determination of Place of Supply for B2B IT Services "
    "Causing CGST vs IGST Classification Error (Section 12(2) IGST Act, 2017)", BLD))
story.append(Paragraph(
    "The Audit Report flags a classification error wherein IT-enabled project management software "
    "subscription services procured from M/s TechSoft Solutions Pvt. Ltd. (Maharashtra-registered) "
    "were treated as intra-state attracting CGST+SGST, whereas the Audit Officer contends the "
    "transaction should have attracted IGST since the project engineers actually used the service "
    "from Hyderabad, Telangana. We submit that in the case of services supplied to a registered "
    "person, the Place of Supply is determined under Section 12(2)(a) of the IGST Act as the "
    "location of the recipient, which is Maharashtra, being the state of GST registration of the "
    "Company. The physical location of end-users within the organisation is irrelevant for Place "
    "of Supply determination when the recipient is a registered taxable person. The AAR ruling in "
    "M/s Galore Networks Pvt. Ltd. [2019 (20) GSTL 73 (AAR-Mah)] and CBIC Circular No. "
    "78/52/2018-GST dated 31.12.2018 expressly clarify that for B2B supplies the registered "
    "address of the recipient governs place of supply determination irrespective of where services "
    "are consumed. The CGST+SGST treatment by the supplier was correct and the Company correctly "
    "availed the input tax credit. No demand for IGST differential is maintainable.", B))

story.append(Spacer(1, 0.3*cm))
story.append(HRFlowable(width="100%", thickness=1, color=colors.black, spaceAfter=8))

story.append(Paragraph("Prayer and Conclusion", BLD))
story.append(Paragraph(
    "In light of the above submissions, supporting documents, judicial precedents, and statutory "
    "provisions cited herein, we respectfully pray that the Honourable GST Audit Authority may be "
    "pleased to: (i) drop all observations against the Company; (ii) hold that no tax demand, "
    "interest, or penalty is warranted; (iii) treat the amounts already paid under DRC-03 as full "
    "and final settlement of FY 2022-23 liability under Observation 2; and (iv) issue a clean audit "
    "closure report. The Company reserves its right to file additional submissions and produce "
    "further documentary evidence if called upon to do so.", B))
story.append(Spacer(1, 0.3*cm))
story.append(Paragraph("For M/s Primus Infrastructure Pvt. Ltd.", B))
story.append(Paragraph("Authorised Signatory | Date: 15.11.2024 | Place: Mumbai", B))

doc.build(story)
print(f"PDF created: {OUT} ({OUT.stat().st_size // 1024} KB)")
