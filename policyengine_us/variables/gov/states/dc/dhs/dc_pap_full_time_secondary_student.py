from policyengine_us.model_api import *


class dc_pap_full_time_secondary_student(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    label = "Full-time secondary or equivalent student for DC public assistance"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-201.01#(5A)(B)"
    )
    documentation = (
        "Supply this for the month of attendance when enrollment changes during "
        "the year or when a person also attends college full time. The annual "
        "enrollment inputs are used when they identify secondary attendance "
        "and full-time student status without separate full-time college attendance."
    )

    def formula(person, period, parameters):
        year = period.this_year
        return (
            person("is_in_secondary_school", year)
            & person("is_full_time_student", year)
            & ~person("is_full_time_college_student", year)
        )
