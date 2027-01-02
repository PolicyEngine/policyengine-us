from policyengine_us.model_api import *


class vt_reach_up_claimed_care_expenses(Variable):
    value_type = float
    entity = Person
    label = (
        "Monthly qualifying care expenses claimed by this Vermont Reach Up participant"
    )
    documentation = (
        "Enter each claimant's own eligible payments, including allowable transport. "
        "These replace the household estimate. Leave all claims blank (-1) "
        "to use annual care expenses and the head and spouse estimate. That "
        "estimate also stays if the only claims are zero and the head or "
        "spouse is blank."
    )
    default_value = -1
    definition_period = MONTH
    unit = USD
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules-Adopted/B23-04.pdf#page=87"
    defined_for = StateCode.VT
