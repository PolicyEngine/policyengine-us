from policyengine_us.model_api import *


class ga_caps(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Georgia CAPS benefit amount"
    definition_period = MONTH
    defined_for = "ga_caps_eligible"
    reference = (
        # PDF pages 27, 55, 57, 59
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=27",
        "https://caps.decal.ga.gov/assets/downloads/CAPS/07-CAPS_Policy-Priority%20Groups.pdf#page=2",
    )
    # The Quality Rated add-on is paid to the provider and does not lower the
    # family's child care bill, so it is not part of this benefit. See
    # ga_caps_quality_rated_add_on.
    adds = ["ga_caps_child_payment"]
