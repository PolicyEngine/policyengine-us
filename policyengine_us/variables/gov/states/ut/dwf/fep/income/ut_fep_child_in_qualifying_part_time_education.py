from policyengine_us.model_api import *


class ut_fep_child_in_qualifying_part_time_education(Variable):
    value_type = bool
    entity = Person
    label = "In qualifying part-time education or training for Utah FEP"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125"
    defined_for = StateCode.UT
    documentation = (
        "Enrollment meets at least half the institution's normal schedule. "
        "If the school sets no schedule, use the lesser of two class periods "
        "or two hours per day on average. Report enrollment for the applicable month."
    )

    def formula(person, period, parameters):
        return person.filled_array(False)
