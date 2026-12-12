from policyengine_us.model_api import *


class sc_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for South Carolina Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.SC
    reference = "https://www.scstatehouse.gov/code/t41c027.php"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dew.unemployment_insurance.eligibility
        high_quarter = person("sc_ui_high_quarter_wages", period)
        base_period = person("sc_ui_base_period_wages", period)
        # § 41-27-310: all three requirements must be met. Positive wages
        # and the 1.5x high-quarter test imply wages in at least two quarters.
        meets_high_quarter = high_quarter >= p.min_high_quarter_wages
        meets_base_period = base_period >= p.min_base_period_wages
        meets_multiplier = base_period >= high_quarter * p.base_period_wages_multiplier
        return meets_high_quarter & meets_base_period & meets_multiplier
