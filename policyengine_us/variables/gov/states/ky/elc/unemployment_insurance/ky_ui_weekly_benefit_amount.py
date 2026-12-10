from policyengine_us.model_api import *


class ky_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/LAW/STATUTES/statute.aspx?id=53243"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ky.elc.unemployment_insurance.wba
        wages = person("ky_ui_base_period_wages", period)
        # The statute does not specify WBA rounding. USDOL reports nearest-dollar
        # rounding, implemented as conventional half-up rounding.
        calculated = np.floor(wages * p.base_period_wages_rate + 0.5)
        return clip(calculated, p.min_amount, p.max_amount)
