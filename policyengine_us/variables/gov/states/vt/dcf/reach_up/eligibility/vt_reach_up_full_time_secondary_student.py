from policyengine_us.model_api import *


class vt_reach_up_full_time_secondary_student(Variable):
    value_type = bool
    entity = Person
    label = "Vermont Reach Up full-time secondary student"
    documentation = "Include equivalent training and the month of completion. Supply monthly status when it differs from annual attendance."
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=33"

    def formula(person, period, parameters):
        year = period.this_year
        return person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
