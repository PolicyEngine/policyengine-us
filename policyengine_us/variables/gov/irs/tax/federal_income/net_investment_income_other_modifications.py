from policyengine_us.model_api import *


class net_investment_income_other_modifications(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Other modifications to investment income (Form 8960, line 7)"
    documentation = (
        "Enter increases as positive amounts and decreases as negative amounts. "
        "Exclude adjustments already counted elsewhere, such as Schedule K-1 "
        "(Form 1041) box 14 code H. Under Treasury Regulation 1.1411-4(g)(2), "
        "include a state income tax refund to the extent the deduction reduced "
        "net investment income in an earlier year. If taxable, also report the "
        "refund on Form 1040."
    )
    reference = (
        "https://www.irs.gov/pub/irs-prior/i8960--2024.pdf#page=11",
        "https://www.ecfr.gov/current/title-26/section-1.1411-4#p-1.1411-4(g)(2)",
    )
