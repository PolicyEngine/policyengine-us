from policyengine_us.model_api import *


class ut_fep_is_assistance_unit_child(Variable):
    value_type = bool
    entity = Person
    label = "Verified Utah FEP child status at age 18"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=200"
    defined_for = StateCode.UT
    documentation = (
        "True for an unemancipated child with no high school diploma or "
        "equivalent, in qualifying full-time secondary school or equivalent "
        "training, with verified expected completion before age 19. Enter that "
        "answer in ut_fep_school_completion_verified."
    )

    def formula(person, period, parameters):
        answer = person("ut_fep_school_completion_verified", period)
        return answer == answer.possible_values.VERIFIED
