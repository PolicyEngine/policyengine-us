from policyengine_us.model_api import *
from policyengine_us.tools.social_security_benefit_levers import (
    benefit_with_levers,
    government_pension_offsets,
)


class social_security_survivors(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    definition_period = YEAR
    label = "Social Security survivors benefits"
    unit = USD
    documentation = (
        "Selected source with applicable benefit levers, less the Government "
        "Pension Offset through 2023. A reported amount or an explicit input "
        "is the benefit before the offset, not the net amount SSA pays; with "
        "a noncovered government pension, entering the net amount (such as "
        "the SSA-1099 figure) would apply the offset twice. The offset also "
        "reaches parents' and children's survivor benefits, which 42 U.S.C. "
        "402(k)(5)(A) does not list, since this input does not separate them."
    )

    def formula(person, period, parameters):
        benefit = benefit_with_levers(person, period, "survivors")
        # 42 U.S.C. 402(k)(5)(A): survivor's benefits bear the Government
        # Pension Offset for each month of entitlement that the dependents
        # benefit did not absorb, but not below zero.
        _, offset = government_pension_offsets(person, period)
        return max_(benefit - offset, 0)
