from policyengine_us.model_api import *


class has_applied_for_unemployment_compensation(Variable):
    value_type = bool
    entity = Person
    label = "Has applied for unemployment compensation"
    documentation = (
        "Whether this person has applied for unemployment compensation "
        "but has not yet begun receiving it. "
        "This is an input variable that the data layer may not yet "
        "populate; see PolicyEngine/microcosm#248."
    )
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(v)"
