from policyengine_us.model_api import *


class dc_gac_is_assistance_unit_head(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Heads the DC GAC assistance unit"
    documentation = (
        "Enter true for the statutory head of the GAC assistance unit, such as "
        "a minor parent who belongs to the same assistance unit as their child "
        "when the unit has no adult members."
    )
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-201.01#(4A)"
