from policyengine_us.model_api import *


class is_eitc_specified_student(Variable):
    value_type = bool
    entity = Person
    label = "Is a specified student for the EITC"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/32#n_1_C",
        "https://www.law.cornell.edu/uscode/text/26/25A#b_3",
        "https://www.law.cornell.edu/uscode/text/20/1091#a_1",
    )

    def formula(person, period, parameters):
        # For the 2021 age test, assume college enrollment covers at least
        # five qualifying months. Both college flags require at least half
        # time. Earlier secondary school attendance does not cancel later
        # college months. Override this flag for shorter or concurrent study.
        return person("is_full_time_college_student", period) | person(
            "is_part_time_college_student", period
        )
