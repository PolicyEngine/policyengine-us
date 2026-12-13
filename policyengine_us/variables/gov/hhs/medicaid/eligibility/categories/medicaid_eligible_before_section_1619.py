from policyengine_us.model_api import *


class medicaid_eligible_before_section_1619(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Medicaid eligibility immediately before entering section 1619"
    documentation = (
        "For a month with section 1619(a) or 1619(b) status in a 209(b) "
        "state, whether the person was eligible for Medicaid in the month "
        "immediately before first qualifying under section 1619."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382h#b_3",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502302010#d",
    )

    def formula(person, period, parameters):
        # A month-scoped report: it does not carry into unreported months.
        return False
