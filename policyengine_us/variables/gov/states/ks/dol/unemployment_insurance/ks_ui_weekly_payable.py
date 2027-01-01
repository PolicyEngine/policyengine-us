from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._benefit_year import (
    weekly_earnings,
)
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._weekly_payable import (
    weekly_payable,
)


class ks_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Kansas UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ks_ui_monetarily_eligible"
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance.partial
        return weekly_payable(
            person("ks_ui_weekly_benefit_amount", period),
            weekly_earnings(person, period, parameters),
            p.disregard_rate,
        )
