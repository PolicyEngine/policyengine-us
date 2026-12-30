from policyengine_us.model_api import *


class wa_wccc_practice_profit(Variable):
    value_type = float
    entity = Person
    label = "Washington WCCC countable profit from a specified service business"
    unit = USD
    documentation = "Profit from a law, health, consulting or other specified service business. A loss counts as zero."
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0060"

    def formula(person, period, parameters):
        return max_(person("sstb_self_employment_income", period), 0)
