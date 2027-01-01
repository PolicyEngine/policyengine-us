from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._elective_deferral_scales import (
    elective_deferral_scales,
)


class roth_elective_deferral_contribution_scale(Variable):
    value_type = float
    entity = Person
    label = "Roth 401(k) and 403(b) elective deferral contribution scale"
    unit = "/1"
    definition_period = YEAR
    documentation = (
        "Common share of Roth requests after fixed payments. A pretax cut "
        "can restore requested Roth amounts within each plan's own limit "
        "and the remaining shared federal room."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-09-16/pdf/2025-17865.pdf#page=23"
    )

    def formula(person, period, parameters):
        return person("elective_deferral_contribution_scale", period)

    def formula_2026(person, period, parameters):
        allowance = person("k403b_usable_long_service_catch_up_allowance", period)
        return elective_deferral_scales(person, period, parameters, allowance)[2]
