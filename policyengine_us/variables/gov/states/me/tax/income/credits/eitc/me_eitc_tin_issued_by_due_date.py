from policyengine_us.model_api import *


class me_eitc_tin_issued_by_due_date(Variable):
    value_type = bool
    entity = Person
    label = "Taxpayer identification number issued by the federal return due date for the Maine EITC"
    documentation = (
        "True if the person's ITIN or Social Security number was issued on "
        "or before the federal return due date, including extensions. Either "
        "number suffices under Maine's waiver. If the ITIN was timely but "
        "the work SSN was late, set this to true and "
        "me_eitc_ssn_issued_by_due_date to false. Assume timely issuance "
        "when the date is unknown."
    )
    definition_period = YEAR
    default_value = True
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5219-S.html",
        # IRC 32(m) and Form 1040 EIC Step 1, question 2, for a work SSN.
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec32.htm",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2024.pdf#page=38",
        # 2024 worksheet, special instructions for line 1: "using either a SSN
        # or an ITIN issued by the IRS on or before the due date of the return".
        "https://www.maine.gov/revenue/sites/maine.gov.revenue/files/inline-files/24_earned_income_cred_ff_0.pdf",
        # 2025 Form 1040ME instructions, Schedule A, line 4: "using an ITIN
        # assigned by the IRS on or before the due date for filing the return".
        "https://www.maine.gov/revenue/sites/maine.gov.revenue/files/inline-files/25_1040me_gen_instr_w_cover_pg.pdf#page=10",
    )

    def formula(person, period, parameters):
        # A deadline belongs to one return. A formula prevents a prior
        # year's input from carrying forward to a year with unknown timing.
        return np.ones(person.count, dtype=bool)
