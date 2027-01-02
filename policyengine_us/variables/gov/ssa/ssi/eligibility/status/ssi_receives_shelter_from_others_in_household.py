from policyengine_us.model_api import *


class ssi_receives_shelter_from_others_in_household(Variable):
    value_type = bool
    entity = Person
    label = "Receives shelter from others in the household for SSI purposes"
    documentation = (
        "Whether others in the household give this person shelter in the "
        "month. Leave out shelter from a parent the child lives with. "
        "For someone who already got SSI last year, enter last November and "
        "December too: January and February count them (see "
        "ssi_in_kind_support_month)."
    )
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.420",
        "https://www.ecfr.gov/current/title-20/section-416.1131",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500835200",
    )
