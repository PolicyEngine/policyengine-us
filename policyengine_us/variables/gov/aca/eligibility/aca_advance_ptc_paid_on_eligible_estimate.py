from policyengine_us.model_api import *


class aca_advance_ptc_paid_on_eligible_estimate(Variable):
    value_type = bool
    entity = TaxUnit
    label = (
        "ACA advance premium tax credit paid on an Exchange estimate of 100% to "
        "400% FPL"
    )
    documentation = (
        "Whether an Exchange estimated at enrollment that the tax unit's household "
        "income would be at least 100% but not more than 400% of the poverty line "
        "for the year, and advance premium tax credit payments were authorized and "
        "paid for one or more months of the year (26 CFR 1.36B-2(b)(6)(i)(B) and "
        "(C)). The exception for taxpayers who give an Exchange incorrect "
        "information with intentional or reckless disregard for the facts "
        "(26 CFR 1.36B-2(b)(6)(ii)) is applied by leaving this false."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(b)(6)"
