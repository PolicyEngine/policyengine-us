from policyengine_us.model_api import *


class ok_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Oklahoma UI maximum benefit duration"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        return parameters(
            period
        ).gov.states.ok.oesc.unemployment_insurance.duration.max_weeks
