from policyengine_us.model_api import *


class dc_gac_is_part_time_student(Variable):
    value_type = bool
    entity = Person
    label = "DC GAC child is a part-time student"
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(e)"
    documentation = (
        "Enter true for a pupil enrolled part-time. Without this entry, the "
        "child's wages are disregarded as for a full-time pupil."
    )
    defined_for = "dc_gac_eligible_child"
    # An answer counts in its own month only, also beside a yearly one.
    calculate_output = calculate_output_add

    def formula(person, period, parameters):
        # A report for one month does not establish enrollment in later months.
        return False
