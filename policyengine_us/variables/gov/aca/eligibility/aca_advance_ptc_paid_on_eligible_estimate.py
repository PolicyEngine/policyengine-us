from policyengine_us.model_api import *


class aca_advance_ptc_paid_on_eligible_estimate(Variable):
    value_type = bool
    entity = TaxUnit
    label = (
        "ACA advance premium tax credit paid on an Exchange estimate of at least "
        "100% FPL"
    )
    documentation = (
        "Whether an Exchange estimated at enrollment that the tax unit's household "
        "income would be at least 100% of the poverty line for the year (and not "
        "more than 400% outside 2021 to 2025, when 26 U.S.C. 36B(c)(1)(E) removed "
        "the 400% ceiling), and advance premium tax credit payments were "
        "authorized and paid for one or more months of the year (26 CFR "
        "1.36B-2(b)(6)(i)(B) and (C)). From 2017, the exception for taxpayers who "
        "give an Exchange incorrect information with intentional or reckless "
        "disregard for the facts (26 CFR 1.36B-2(b)(6)(ii) and (e)(2)) is applied "
        "by leaving this false. For a tax unit treated as an applicable taxpayer "
        "under 26 CFR 1.36B-2(b)(6), the model sets the cost-sharing reduction "
        "category from actual household income, not the Exchange's estimate "
        "(45 CFR 155.305(g) uses expected income), because it has no input for "
        "the estimate."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(b)(6)"
