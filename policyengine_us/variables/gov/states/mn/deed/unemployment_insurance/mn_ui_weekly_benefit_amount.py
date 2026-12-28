from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.deed.unemployment_insurance.mn_ui_benefit_account_effective_date import (
    benefit_account_amounts,
)


class mn_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Minnesota UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "mn_ui_monetarily_eligible"
    reference = (
        "https://www.revisor.mn.gov/statutes/2026/cite/268.07#stat.268.07.2a",
        "https://www.revisor.mn.gov/statutes/2026/cite/268.034",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.deed.unemployment_insurance.wba
        base_period_cap, high_quarter_cap = benefit_account_amounts(
            person,
            period,
            parameters,
            "wba",
            "max_base_period_amount",
            "max_high_quarter_amount",
        )
        base_period_wages = person("mn_ui_base_period_wages", period).astype(float)
        high_quarter_wages = person("mn_ui_high_quarter_wages", period).astype(float)
        base_period_amount = min_(
            p.replacement_rate * base_period_wages / p.base_period_divisor,
            base_period_cap,
        )
        high_quarter_amount = min_(
            p.replacement_rate * high_quarter_wages / p.high_quarter_divisor,
            high_quarter_cap,
        )
        return np.floor(max_(max_(base_period_amount, high_quarter_amount), 0))
