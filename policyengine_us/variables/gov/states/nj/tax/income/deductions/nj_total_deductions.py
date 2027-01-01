from policyengine_us.model_api import *


class nj_total_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey total deductions to income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        # NJ-1040 deductions, Form NJ-1040 lines 30-37c: medical expenses
        # (line 31), alimony paid (line 32), the alternative business
        # calculation adjustment (line 35) and the New Jersey College
        # Affordability Act deductions (line 37a).
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=26",
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-3-12/",
        # N.J.S.A. 54A:3-2 (alimony)
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-3-2/",
        # N.J.S.A. 54A:3-9 (alternative business calculation)
        "https://pub.njleg.state.nj.us/Bills/2026/PL26/22_.HTM",
    )

    # nj_529_deduction (NJBEST contribution deduction, N.J.S.A. 54A:3-12, Form
    # NJ-1040 line 37a) reduces taxable income after the gross-income filing
    # threshold, alongside its 54A:3 sibling nj_medical_expense_deduction. See
    # issue #8849.
    adds = [
        "nj_medical_expense_deduction",
        "nj_alimony_deduction",
        "nj_alternative_business_calculation_adjustment",
        "nj_529_deduction",
    ]
