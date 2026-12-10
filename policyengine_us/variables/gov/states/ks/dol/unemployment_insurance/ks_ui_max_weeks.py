from policyengine_us.model_api import *


class ks_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Kansas UI maximum weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def formula(person, period, parameters):
        # The source pack establishes the current bracket (16 weeks), but does
        # not provide the unemployment-rate observation needed to calculate it.
        return parameters(
            period
        ).gov.states.ks.dol.unemployment_insurance.duration.current_max_weeks
