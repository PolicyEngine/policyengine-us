from policyengine_us.model_api import *


class ut_fep_child_in_full_time_education(Variable):
    value_type = bool
    entity = Person
    label = "In full-time school or training for Utah FEP"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125"
    defined_for = StateCode.UT

    def formula(person, period, parameters):
        return person("is_full_time_student", period.this_year)
