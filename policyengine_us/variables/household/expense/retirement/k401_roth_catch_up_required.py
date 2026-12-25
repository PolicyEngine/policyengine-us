from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement.roth_catch_up_multiemployer_plan_relief import (
    MultiemployerPlanRelief,
    multiemployer_relief_applies,
)
from policyengine_us.variables.household.expense.retirement.roth_catch_up_sponsor_wages import (
    sponsor_requires_roth_catch_up,
)


class k401_roth_catch_up_required(Variable):
    value_type = bool
    entity = Person
    label = "Roth catch-up is required for the 401(k)"
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-09-16/pdf/2025-17865.pdf#page=26"
    )

    def formula_2026(person, period, parameters):
        return sponsor_requires_roth_catch_up(
            person,
            period,
            parameters,
            person("k401_sponsor_prior_year_fica_wages", period),
            person("roth_catch_up_sponsor_wages", period),
        ) & ~multiemployer_relief_applies(
            person, period, MultiemployerPlanRelief.K401_ONLY
        )
