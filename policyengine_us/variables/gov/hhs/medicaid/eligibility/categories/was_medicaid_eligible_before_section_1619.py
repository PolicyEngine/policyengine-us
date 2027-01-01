from policyengine_us.model_api import *


class was_medicaid_eligible_before_section_1619(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Medicaid eligibility immediately before entering section 1619"
    documentation = (
        "Whether the person was eligible for Medicaid in the month before the "
        "first month of the current period of section 1619 status. An answer "
        "carries forward to later months, so each new period of section 1619 "
        "status needs a new answer, true or false, in its first month."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382h#b_3",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502302010#d",
    )
