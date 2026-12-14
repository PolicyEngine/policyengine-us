from policyengine_us.model_api import *


class mn_claim_of_right_prior_year_tax_decrease(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Minnesota prior-year tax decrease from excluding repaid claim of right income"
    )
    unit = USD
    documentation = (
        "Decrease in the filers' Minnesota income tax for the earlier year or "
        "years that would result solely from excluding all the income they "
        "repaid this year (claim_of_right_repayment) from gross income for "
        "that year: the tax previously determined less that tax recomputed "
        "without that income (Minn. R. 8007.0300, subpart 4)."
    )
    definition_period = YEAR
    reference = (
        # Minn. Stat. 290.07, subdivision 4
        "https://www.revisor.mn.gov/statutes/cite/290.07",
        # Minn. R. 8007.0300
        "https://www.revisor.mn.gov/rules/8007.0300/",
        # 2025 Schedule M1REF, line 11
        "https://www.revenue.state.mn.us/sites/default/files/2025-12/m1ref-25.pdf#page=3",
    )
    defined_for = StateCode.MN
