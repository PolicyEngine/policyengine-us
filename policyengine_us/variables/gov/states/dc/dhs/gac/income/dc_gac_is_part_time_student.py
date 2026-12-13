from policyengine_us.model_api import *


class dc_gac_is_part_time_student(Variable):
    value_type = bool
    entity = Person
    label = "DC GAC child is a part-time student"
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(e)"
    documentation = (
        "Defaults to secondary school enrollment without full-time student status."
    )
    defined_for = "dc_gac_eligible_child"

    def formula(person, period, parameters):
        return person("is_in_secondary_school", period) & ~person(
            "is_full_time_student", period
        )
