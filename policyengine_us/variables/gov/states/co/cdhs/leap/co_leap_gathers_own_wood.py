from policyengine_us.model_api import *


class co_leap_gathers_own_wood(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Gathers own wood for heat for Colorado LEAP"
    documentation = "Whether a household that heats with wood gathers or cuts its own wood rather than buying it. No vendor supplies its heating costs, so Colorado uses the Wood Gathering flat rate."
    defined_for = StateCode.CO
    reference = (
        # Section 5, Wood Gathering and Wood Permits, PDF page 107
        "https://drive.google.com/file/d/1Mi5cX6cmtm9u0hX1GkMFpg7M-bIzjg3J/view#page=107",
        # Section 5, flat rates for applicants not served by an approved vendor, PDF page 101
        "https://drive.google.com/file/d/1Mi5cX6cmtm9u0hX1GkMFpg7M-bIzjg3J/view#page=101",
    )
