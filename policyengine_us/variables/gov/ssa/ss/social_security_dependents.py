from policyengine_us.model_api import *
from policyengine_us.tools.social_security_benefit_levers import (
    benefit_with_levers,
)


class social_security_dependents(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security dependents benefits"
    unit = USD
    documentation = "Selected source with applicable benefit levers; an explicit public input is a final override."

    def formula(person, period, parameters):
        benefit = benefit_with_levers(person, period, "dependents")
        # 42 U.S.C. 402(k)(5): the Government Pension Offset reduces spouse's
        # benefits, but not below zero.
        return max_(benefit - person("ss_gpo_amount", period), 0)
