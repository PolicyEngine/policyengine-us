from policyengine_us.model_api import *


class ut_fep_child_in_full_time_education(Variable):
    value_type = bool
    entity = Person
    label = "In full-time school or training for Utah FEP"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125"
    defined_for = StateCode.UT
    documentation = (
        "Report full-time school or training for the payment month. The general "
        "student variable can infer attendance from age alone."
    )

    def formula(person, period, parameters):
        return person.filled_array(False)
