from policyengine_us.model_api import *


class az_ui_maximum_benefit_amount(Variable):
    """Maximum dollars payable in the benefit year."""

    value_type = float
    entity = Person
    label = "Arizona UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = "https://www.azleg.gov/ars/23/00780.htm"

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.az.des.unemployment_insurance.mba
        weekly_benefit = person("az_ui_weekly_benefit_amount", period)
        max_weeks = person("az_ui_max_weeks", period)
        base_period_wages = person("az_ui_base_period_wages", period)
        # Candidate: us-az:ui-maximum-award-rounding
        return min_(
            max_weeks * weekly_benefit, base_period_wages * p.base_period_wages_share
        )
