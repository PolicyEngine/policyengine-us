from policyengine_us.model_api import *


class ut_fep_school_completion_verified(Variable):
    value_type = bool
    entity = Person
    label = "School verified expected completion before age 19 for Utah FEP"
    documentation = (
        "Whether the school verified expected completion before age 19 for "
        "an unemancipated student without a high school diploma or equivalent."
    )
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=200"

    def formula(person, period, parameters):
        return person.filled_array(False)
