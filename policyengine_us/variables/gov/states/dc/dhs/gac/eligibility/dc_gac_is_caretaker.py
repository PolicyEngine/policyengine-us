from policyengine_us.model_api import *


class dc_gac_is_caretaker(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Is the excluded caretaker of a DC GAC child"
    documentation = (
        "Enter true for a GAC child's caretaker, including a caretaker who is "
        "a minor and is listed as someone's tax dependent."
    )
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(a)"
