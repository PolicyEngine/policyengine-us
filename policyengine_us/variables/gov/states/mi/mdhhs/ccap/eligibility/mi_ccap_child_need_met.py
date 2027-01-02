from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.eligibility._need_reasons import (
    has_need_reason,
    own_parents_have_need_reason,
)


class mi_ccap_child_need_met(Variable):
    value_type = bool
    entity = Person
    label = "Child whose own parents have a need reason for Michigan CDC"
    documentation = (
        "True for a child in care with two distinct parent IDs when at least "
        "one parent lives at home, all resident parents are adults in the "
        "child's SPM unit, and each resident parent and stepparent has a "
        "valid need reason."
    )
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=4"
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.ccap.eligibility
        if not p.need_reasons_by_child:
            return person.filled_array(False)
        reason = has_need_reason(person, period, parameters)
        return own_parents_have_need_reason(person, period, reason)
