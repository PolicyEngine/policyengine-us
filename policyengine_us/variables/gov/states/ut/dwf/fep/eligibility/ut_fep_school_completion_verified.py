from policyengine_us.model_api import *


class UTFEPSchoolCompletion(Enum):
    NOT_STATED = "Not stated"
    VERIFIED = (
        "The pupil attends full-time and the school expects completion before age 19"
    )
    NOT_VERIFIED = "Part-time, or the school doesn't expect completion before age 19"


class ut_fep_school_completion_verified(Variable):
    value_type = Enum
    possible_values = UTFEPSchoolCompletion
    default_value = UTFEPSchoolCompletion.NOT_STATED
    entity = Person
    label = "School verified expected completion before age 19 for Utah FEP"
    documentation = (
        "Whether the school verified full-time attendance and expected completion before age 19 for "
        "an unemancipated student without a high school diploma or equivalent. "
        "Without an answer, a student of 18 whom is_in_secondary_school names "
        "counts as a child."
    )
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=200"

    def formula(person, period, parameters):
        return person.filled_array(UTFEPSchoolCompletion.NOT_STATED)
