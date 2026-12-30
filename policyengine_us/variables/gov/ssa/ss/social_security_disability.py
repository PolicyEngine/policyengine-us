from policyengine_us.model_api import *
from policyengine_us.tools.social_security_benefit_levers import (
    benefit_with_levers,
)


class social_security_disability(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    definition_period = YEAR
    label = "Social Security disability benefits (SSDI)"
    unit = USD
    documentation = "Selected source with applicable benefit levers; an explicit public input is a final override."

    def formula(person, period, parameters):
        return benefit_with_levers(person, period, "disability")
