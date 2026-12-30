from policyengine_us.model_api import *


class federal_benefit_cost(Variable):
    value_type = float
    entity = Person
    label = "Federal benefit cost attributed to this person"
    documentation = (
        "Sum of the federal-government share of benefit expenditures for "
        "programs with statutory federal/state cost attribution (currently "
        "Medicaid per 42 U.S.C. 1396d(b)/(y), CHIP per 42 U.S.C. 1397ee(b), "
        "the Medicare Savings Programs, and SNAP per 7 U.S.C. 2013(a)(2)). "
        "The list of constituent variables lives at "
        "gov.household.federal_benefit_cost so reforms can ablate programs."
        " Subtract the payment states make into the Medicare Prescription "
        "Drug Account for full-benefit dual enrollees under 42 U.S.C. "
        "1396u-5(c)."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/42/1396u-5#c_1"
    adds = "gov.household.federal_benefit_cost"
    subtracts = ["medicare_part_d_state_contribution"]
