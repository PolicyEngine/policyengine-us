from policyengine_us.model_api import *


class charitable_cash_donations_50_pct_after_state_credits(Variable):
    value_type = float
    entity = Person
    label = "Cash gifts to 50% limit organizations after state-credit reductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.170A-1#p-1.170A-1(h)(3)"
    )

    def formula(person, period, parameters):
        cash = person("resolved_charitable_cash_donations_50_pct", period)
        reduction = person(
            "federal_scholarship_state_credit_deduction_reduction", period
        )
        return max_(cash - max_(reduction, 0), 0)
