from policyengine_us.model_api import *


class dc_tanf_household_member_contribution(Variable):
    value_type = float
    entity = Person
    label = "Contribution of another adult at home to this person's support, counted by DC TANF"
    unit = USD
    definition_period = MONTH
    documentation = (
        "What an adult who lives here but isn't in the assistance unit, such as a "
        "partner who isn't the child's parent, or a brother, contributes to the "
        "support of the parent and the child. Enter it on the parent, or on the "
        "child if the parent gets SSI. Leave out a stepparent and everybody in the "
        "unit: their own income counts. Blank means that nobody has reported a "
        "contribution."
    )
    defined_for = StateCode.DC
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.22"
