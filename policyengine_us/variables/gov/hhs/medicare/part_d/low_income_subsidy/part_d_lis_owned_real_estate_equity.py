from policyengine_us.model_api import *


class part_d_lis_owned_real_estate_equity(Variable):
    value_type = float
    entity = Person
    label = "Owned real estate equity outside the primary home for Extra Help"
    definition_period = YEAR
    unit = USD
    default_value = -1
    documentation = (
        "The person's share of resource-countable equity, including rental equity "
        "before the income-producing property exclusion. Report each property at "
        "no less than zero. Supplying a nonnegative amount for any member replaces "
        "both household real-estate inputs for that household. Report an amount "
        "for each owner and zero if all property is exempt."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3405"
