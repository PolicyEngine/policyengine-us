from policyengine_us.model_api import *


class fl_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Florida UI maximum benefit weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.FL
    reference = ("https://www.flsenate.gov/Laws/Statutes/2026/443.111",)

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.states.fl.commerce.unemployment_insurance.duration
        # § 443.111(5): 12 weeks plus one for each completed half-percentage-
        # point increment above 5%, capped at 23. Rates are prior Q3 averages
        # dated by the calendar year in which claims use them.
        return p.max_weeks.calc(p.state_unemployment_rate)
