from policyengine_us.model_api import *


class dependent_passive_loss_allowance(Variable):
    value_type = float
    entity = Person
    label = "Dependent's passive loss allowed against nonpassive income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Enter the amount of a dependent's passive losses allowed against "
        "nonpassive income after the at-risk and passive activity rules, "
        "such as the special allowance for active participation in rental "
        "real estate. Passive income offsets passive losses separately."
    )
    reference = "https://www.irs.gov/pub/irs-prior/p925--2025.pdf#page=5"
