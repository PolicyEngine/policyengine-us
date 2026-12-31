from policyengine_us.model_api import *


class is_in_substance_use_treatment_program(Variable):
    value_type = bool
    entity = Person
    label = "Regular participant in a drug or alcohol treatment program"
    documentation = (
        "Whether this person is a regular participant in a drug addiction "
        "or alcoholic treatment and rehabilitation program. "
        "This is an input variable that the data layer may not yet "
        "populate; see PolicyEngine/microcosm#248."
    )
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(vi)"
