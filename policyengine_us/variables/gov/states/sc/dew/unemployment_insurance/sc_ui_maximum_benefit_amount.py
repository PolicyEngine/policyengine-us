from policyengine_us.model_api import *


class sc_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "South Carolina UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SC
    reference = "https://www.scstatehouse.gov/code/t41c035.php"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dew.unemployment_insurance.mba
        wba = person("sc_ui_weekly_benefit_amount", period)
        base_period = max_(person("sc_ui_base_period_wages", period), 0)
        # § 41-35-50: the lesser of 20 times WBA or one-third of base
        # period insured wages, rounded down to whole dollars.
        return np.floor(
            min_(wba * p.max_weeks, base_period / p.base_period_wages_divisor)
        )
