from policyengine_us.model_api import *


class ri_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Rhode Island UI monetary eligibility"
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-11.htm"
    )
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.dlt.unemployment_insurance.eligibility
        high_quarter = person("ri_ui_high_quarter_wages", period)
        base_period = person("ri_ui_base_period_wages", period)
        regular_test = (
            (high_quarter >= p.high_quarter_multiplier * p.minimum_wage)
            & (base_period >= p.base_period_high_quarter_multiplier * high_quarter)
            & (base_period >= p.base_period_minimum_multiplier * p.minimum_wage)
        )
        alternate_test = (
            base_period >= p.alternate_base_period_multiplier * p.minimum_wage
        )
        return regular_test | alternate_test
