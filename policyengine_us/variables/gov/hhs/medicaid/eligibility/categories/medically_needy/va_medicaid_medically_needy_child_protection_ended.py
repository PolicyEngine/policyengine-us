from policyengine_us.model_api import *


class va_medicaid_medically_needy_child_protection_ended(Variable):
    entity = Person
    value_type = bool
    definition_period = MONTH
    defined_for = StateCode.VA
    label = "Virginia medically needy child lost continuous eligibility this month"
    documentation = (
        "Report the first unprotected month after loss of residence, a closure "
        "request, an agency finding of erroneous approval or fraud, or death. "
        "A change in household income alone does not end coverage."
    )
    reference = "https://www.dmas.virginia.gov/media/ggujh54e/chapter-m15-entitlement-policy-procedures.pdf#page=17"

    def formula(person, period, parameters):
        return False
