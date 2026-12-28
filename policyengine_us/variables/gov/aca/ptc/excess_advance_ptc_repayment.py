from policyengine_us.model_api import *


class excess_advance_ptc_repayment(Variable):
    value_type = float
    entity = TaxUnit
    label = "Excess advance premium tax credit repayment"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "The part of the advance premium tax credit payments that the federal "
        "return takes back because they exceeded the credit allowed: Form 8962 "
        "line 29, after any repayment limitation on line 28, which Schedule 2 "
        "(Form 1040) adds to the tax (line 1a from 2024, line 2 for 2019 to "
        "2023, line 46 for 2018; Form 1040 line 46 before that). Enter the "
        "amount from the return; the model doesn't compute it, because it "
        "depends on the advance payments made during the year. The model "
        "doesn't add it to health insurance premiums. IRS Publication 502 "
        "counts repaid advance payments as premiums paid in the medical "
        "expense deduction; here they count only if the premium inputs "
        "include them."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/36B#f_2",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-4#a_1_i",
        "https://www.irs.gov/pub/irs-prior/f8962--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/f1040s2--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/p502--2025.pdf#page=12",
    )
