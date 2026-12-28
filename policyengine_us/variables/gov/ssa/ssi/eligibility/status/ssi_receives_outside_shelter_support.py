from policyengine_us.model_api import *


class ssi_receives_outside_shelter_support(Variable):
    value_type = bool
    entity = Person
    label = "Receives shelter support from others for SSI ISM purposes"
    documentation = (
        "Whether others outside the household pay for this person's shelter "
        "in the month. "
        "For someone who already got SSI last year, enter last November and "
        "December too: January and February count them (see "
        "ssi_in_kind_support_month)."
    )
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.420",
        "https://www.ecfr.gov/current/title-20/section-416.1140",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500835300",
    )
