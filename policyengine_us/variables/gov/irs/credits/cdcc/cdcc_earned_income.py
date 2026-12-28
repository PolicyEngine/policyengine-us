from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.adjusted_earnings import (
    adjusted_earnings_before_floor,
)


class cdcc_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Earned income for the dependent care credit and exclusion"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s21/#d-1",
        "https://www.ecfr.gov/current/title-26/section-1.21-2#p-1.21-2(b)(3)",
        "https://uscode.house.gov/us/usc/t26/s129/#e-2",
        "https://uscode.house.gov/us/usc/t26/s32/#c-2-A",
        "https://uscode.house.gov/us/usc/t26/s1402/#a",
    )

    def formula(person, period, parameters):
        # Only the self-employment portion of partnership income counts.
        additional = person("farm_operations_income", period) + person(
            "partnership_self_employment_net_earnings", period
        )
        # Preserve supplied adjusted earnings where no adjustment is needed.
        # Otherwise net all businesses before flooring, retaining the single
        # deduction for half the self-employment tax under IRC 164(f).
        return where(
            additional == 0,
            person("adjusted_earnings", period),
            max_(0, adjusted_earnings_before_floor(person, period) + additional),
        )
