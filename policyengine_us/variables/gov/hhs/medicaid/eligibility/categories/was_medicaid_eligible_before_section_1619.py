from policyengine_us.model_api import *


class was_medicaid_eligible_before_section_1619(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Medicaid eligibility immediately before entering section 1619"
    documentation = (
        "For each month in the current period of section 1619(a) or (b) "
        "status, report whether the person was eligible for Medicaid under "
        "the state plan in the month immediately before that period began. "
        "After a break, use the month before the new period. An omitted "
        "month defaults to false."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382h#b_3",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502302010#d",
    )

    def formula(person, period, parameters):
        return False
