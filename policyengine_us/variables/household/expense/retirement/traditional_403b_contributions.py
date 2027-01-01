from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._elective_deferral_scales import (
    elective_deferral_scales,
)


class traditional_403b_contributions(Variable):
    value_type = float
    entity = Person
    label = "Traditional 403(b) contributions"
    unit = USD
    documentation = (
        "Enter the actual annual payment here to reserve it before requests. "
        "Otherwise requests share federal room proportionally within plan "
        "limits. A Roth catch-up requirement caps pretax contributions."
    )
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/402#g"

    def formula(person, period, parameters):
        allowance = person("k403b_usable_long_service_catch_up_allowance", period)
        return elective_deferral_scales(
            person, period, parameters, allowance
        ).traditional_403b
