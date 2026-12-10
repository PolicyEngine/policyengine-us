from policyengine_us.model_api import *


class al_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Alabama UI maximum full-benefit weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.AL
    reference = "https://alaleg.gov/code-of-alabama?section=25-4-74"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance.duration
        return p.weeks_by_unemployment_rate.calc(p.unemployment_rate)
