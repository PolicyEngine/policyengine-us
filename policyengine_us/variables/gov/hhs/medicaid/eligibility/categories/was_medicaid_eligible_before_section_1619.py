from policyengine_us.model_api import *


class was_medicaid_eligible_before_section_1619(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    documentation = (
        "A monthly report carries forward until updated. Report false when "
        "the status ends. In multi-person simulations, enter every month for "
        "everyone. If one person reports a month, a missing entry for another "
        "person in that month is treated as false."
    )
    label = "Medicaid eligibility immediately before entering section 1619"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382h#b_3",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502302010#d",
    )
