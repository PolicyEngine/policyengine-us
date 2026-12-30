from policyengine_us.model_api import *


class va_medicaid_medically_needy_child_continuation(Variable):
    entity = Person
    value_type = bool
    definition_period = MONTH
    defined_for = StateCode.VA
    label = "Virginia medically needy child covered by a prior-year determination"
    documentation = (
        "Report each month still covered by the child's prior-year continuous "
        "eligibility period. Omit months following an early termination."
    )
    reference = "https://www.dmas.virginia.gov/media/ggujh54e/chapter-m15-entitlement-policy-procedures.pdf#page=17"

    def formula(person, period, parameters):
        return False
