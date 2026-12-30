from policyengine_us.model_api import *


class state_benefit_cost(Variable):
    value_type = float
    entity = Person
    label = "State benefit cost attributed to this person"
    documentation = (
        "Sum of the state-government share of benefit expenditures for "
        "programs with statutory federal/state cost attribution (currently "
        "the state portion of Medicaid, CHIP, the Medicare Savings Programs "
        "and SNAP). Distinct from "
        "`household_state_benefits`, which sums state-agency-paid "
        "standalone benefits like state supplements. The list of "
        "constituent variables lives at gov.household.state_benefit_cost "
        "so reforms can ablate programs."
        " The total includes the state's contribution to Medicare Part D "
        "for full-benefit dual enrollees under 42 U.S.C. 1396u-5(c)."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/42/1396u-5#c_1"
    adds = "gov.household.state_benefit_cost"
