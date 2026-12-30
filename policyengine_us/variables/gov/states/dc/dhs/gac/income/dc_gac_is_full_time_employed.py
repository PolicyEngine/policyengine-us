from policyengine_us.model_api import *


class dc_gac_is_full_time_employed(Variable):
    # A missing answer must stay distinct from another child's explicit false.
    value_type = int
    default_value = -1
    entity = Person
    label = "DC GAC child works full-time"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(f)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19b#(b)",
    )
    documentation = (
        "Wages count only when dc_gac_is_part_time_student is also true. "
        "Enter true (1) or false (0) for the month. With no answer (-1), "
        "estimate full-time work from average monthly hours using the TANF "
        "weekly hours requirement. With no hours, keep the student disregard."
    )
    defined_for = "dc_gac_eligible_child"
    # An answer counts in its own month only, also beside a yearly one.
    calculate_output = calculate_output_add

    def formula(person, period, parameters):
        # A job status reported for one month does not apply to later months.
        return -1
