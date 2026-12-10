from policyengine_us.model_api import *


class nh_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for New Hampshire Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.NH
    reference = (
        "https://gc.nh.gov/rsa/html/XXIII/282-A/282-A-25.htm",
        "https://www.nhes.nh.gov/individuals/unemployment-eligibility",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nh.nhes.unemployment_insurance.eligibility
        base_wages = person("nh_ui_base_period_wages", period)
        high_quarter = person("nh_ui_high_quarter_wages", period)
        second_quarter = person("nh_ui_second_high_quarter_wages", period)
        # RSA 282-A:25 I requires at least $1,400 in each of 2 calendar
        # quarters; the high and second-high quarter tests cover that.
        return (
            (base_wages >= p.minimum_base_period_wages)
            & (high_quarter >= p.minimum_quarter_wages)
            & (second_quarter >= p.minimum_quarter_wages)
        )
