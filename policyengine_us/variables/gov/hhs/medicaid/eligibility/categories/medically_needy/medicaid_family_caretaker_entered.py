from policyengine_us.model_api import *


class medicaid_family_caretaker_entered(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Medicaid caretaker determination explicitly reported"
    documentation = (
        "Distinguishes a negative caretaker report from an unanswered field."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.4"

    def formula(person, period, parameters):
        return person.filled_array(False)
