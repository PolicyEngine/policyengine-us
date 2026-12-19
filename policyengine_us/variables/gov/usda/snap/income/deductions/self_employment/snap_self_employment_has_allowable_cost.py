from policyengine_us.model_api import *


class snap_self_employment_has_allowable_cost(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Has at least one allowable self-employment cost for SNAP"
    definition_period = YEAR
    default_value = True
    documentation = (
        "Whether the household establishes that its self-employment incurs at "
        "least one allowable cost of doing business. Georgia allows its 40% "
        "standard deduction only when it does. Survey data don't record this, "
        "and nearly every business has some cost, so it defaults to true."
    )
    reference = "https://pamms.dhs.ga.gov/dfcs/snap/3425/"
