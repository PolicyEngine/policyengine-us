from policyengine_us.model_api import *


class medicaid_eligible_before_section_1619(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Medicaid eligibility immediately before entering section 1619"
    documentation = (
        "For a month with section 1619(b) status in a 209(b) state, whether "
        "the person qualified for Medicaid in the month before entering "
        "the current period of section 1619 protection."
    )
    reference = "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502302010"

    def formula(person, period, parameters):
        return False
