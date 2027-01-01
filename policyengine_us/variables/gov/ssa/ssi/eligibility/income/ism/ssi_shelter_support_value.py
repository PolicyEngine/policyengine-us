from policyengine_us.model_api import *


class ssi_shelter_support_value(Variable):
    value_type = float
    entity = Person
    label = "Actual monthly value of shelter support received for SSI ISM purposes"
    documentation = (
        "The actual monthly value of shelter that others pay for, entered to "
        "show that it is below SSI's presumed maximum value. An eligible "
        "couple has one value (20 CFR 416.1147(c)): enter the couple's whole "
        "amount for either spouse or for both. If the presumed value rule "
        "covers both spouses and the two entries differ, the larger one "
        "counts for the couple. An entry for a spouse under the one-third "
        "reduction or in a medical facility doesn't count for the other."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1140",
        "https://secure.ssa.gov/poms.nsf/lnx/0500835300",
    )
