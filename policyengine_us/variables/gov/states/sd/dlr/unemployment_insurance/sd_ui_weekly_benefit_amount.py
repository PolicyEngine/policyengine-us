from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    read_at_benefit_year_start,
)


class sd_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "South Dakota UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Statutes/Statute/61-6-2"

    def formula(person, period, parameters):
        high_quarter_wages = person("sd_ui_high_quarter_wages", period)

        def amount(tree):
            p = tree.gov.states.sd.dlr.unemployment_insurance.wba
            return clip(
                np.floor(high_quarter_wages / p.divisor), p.min_amount, p.max_amount
            )

        return read_at_benefit_year_start(person, period, parameters, amount)
