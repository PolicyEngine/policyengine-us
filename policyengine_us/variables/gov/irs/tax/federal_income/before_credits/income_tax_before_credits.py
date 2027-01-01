from policyengine_us.model_api import *


class income_tax_before_credits(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "income tax before credits"
    unit = USD
    documentation = (
        "Income tax liability before credits, Form 1040 line 18: the regular "
        "tax and AMT (income_tax_before_surtax) and the repayment of excess "
        "advance premium tax credit. The section 26(a) limits on "
        "nonrefundable credits start from it. Contributed surtax reforms add "
        "to it."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/26",
        "https://www.law.cornell.edu/uscode/text/26/36B#f_2",
        "https://www.irs.gov/pub/irs-prior/f1040--2025.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/f1040s2--2025.pdf#page=1",
    )

    adds = ["income_tax_before_surtax", "excess_advance_ptc_repayment"]
