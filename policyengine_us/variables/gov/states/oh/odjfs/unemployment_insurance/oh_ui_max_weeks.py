from policyengine_us.model_api import *


class oh_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Ohio UI maximum full-benefit weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = "oh_ui_monetarily_eligible"
    reference = "https://codes.ohio.gov/ohio-revised-code/section-4141.30"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.unemployment_insurance
        qualifying_weeks = person("oh_ui_qualifying_weeks", period)
        # ORC 4141.30(D): 20 times WBA for the first 20 qualifying weeks,
        # plus one times WBA for each additional week, up to 26 times WBA.
        return min_(qualifying_weeks, p.mba.max_weeks)
