from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._elective_deferral_scales import (
    elective_deferral_scales,
)


class roth_403b_contributions(Variable):
    value_type = float
    entity = Person
    label = "Roth 403(b) contributions"
    unit = USD
    documentation = (
        "Enter the actual annual payment here to reserve it before requests. "
        "Otherwise requests share federal room proportionally within plan "
        "limits. A pretax cut restores only requested Roth contributions."
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/PLAW-107publ16/pdf/PLAW-107publ16.pdf#page=70"

    def formula_2006(person, period, parameters):
        allowance = person("k403b_usable_long_service_catch_up_allowance", period)
        return elective_deferral_scales(person, period, parameters, allowance).roth_403b
