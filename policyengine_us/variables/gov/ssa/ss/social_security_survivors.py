from policyengine_us.model_api import *
from policyengine_us.tools.social_security_benefit_levers import (
    benefit_with_levers,
)


class social_security_survivors(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security survivors benefits"
    unit = USD
    documentation = "Selected source with applicable benefit levers; an explicit public input is a final override."

    def formula(person, period, parameters):
        benefit = benefit_with_levers(person, period, "survivors")
        # 42 U.S.C. 402(k)(5): survivor's benefits bear any Government Pension
        # Offset that the dependents benefit did not absorb, but not below zero.
        dependents = benefit_with_levers(person, period, "dependents")
        remaining_offset = max_(person("ss_gpo_amount", period) - dependents, 0)
        return max_(benefit - remaining_offset, 0)
