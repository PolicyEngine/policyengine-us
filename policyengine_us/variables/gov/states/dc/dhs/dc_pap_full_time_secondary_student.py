from policyengine_us.model_api import *


class dc_pap_full_time_secondary_student(Variable):
    value_type = int
    default_value = -1
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    label = "Full-time secondary or equivalent student for DC public assistance"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-201.01#(5A)(B)"
    )
    documentation = (
        "Enter 1 for full time or 0 for part time or no attendance. "
        "Leave unset (-1) to use annual inputs. Supply this for the month of attendance when enrollment changes during "
        "the year or when a person also attends college full time. The annual "
        "enrollment inputs are used when they identify secondary attendance "
        "without separate full-time college attendance. A secondary student "
        "counts as full time unless `is_full_time_student` is entered as false. "
        "Also enter 1 for a student who attends part time because the diploma "
        "needs no more, or because work study fills the rest of the day."
    )
