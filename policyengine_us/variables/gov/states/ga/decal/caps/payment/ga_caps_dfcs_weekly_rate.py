from policyengine_us.model_api import *


class ga_caps_dfcs_weekly_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Georgia CAPS authorized weekly rate for a child in DFCS custody"
    documentation = (
        "Enter the applicable published rate or DECAL-approved negotiated rate "
        "for the month it applies. Use the full-time weekly ceiling for combined "
        "care types. The model applies the rate to a representative service week. "
        "A value of -1 uses the default reimbursement rule for the provider type."
    )
    default_value = -1
    definition_period = MONTH
    defined_for = StateCode.GA
    reference = (
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=59",
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=75",
    )
