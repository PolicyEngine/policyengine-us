from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.adjusted_earnings import (
    adjusted_earnings_before_floor,
)


def care_earnings(person, period, taxable_benefits=0):
    """Net business losses against compensation before applying the zero floor."""
    adjusted = person("adjusted_earnings", period)
    farm = person("farm_operations_income", period)
    partnership = person("partnership_self_employment_net_earnings", period)
    # Offsetting amounts still require the original, unfloored earnings.
    changed = (farm != 0) | (partnership != 0) | (taxable_benefits != 0)
    recover_losses = changed & (adjusted <= 0)
    base = adjusted
    # The self-employment tax rates start in 2013. Earlier adjusted earnings
    # are always an entry, so an entered zero stays.
    if recover_losses.any() and period.start.year >= 2013:
        base = where(
            recover_losses, adjusted_earnings_before_floor(person, period), adjusted
        )
    return where(
        changed, max_(0, base + farm + partnership + taxable_benefits), adjusted
    )


class cdcc_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Earned income for dependent care limits, without taxable care benefits"
    documentation = (
        "Limits the IRC 129 exclusion. Colorado's low-income credit, New York's "
        "credit through 2025, Oregon's credit, Idaho's deduction and Wisconsin's "
        "subtraction also take their earnings limit from it. The federal credit "
        "takes cdcc_credit_earned_income, which adds taxable care benefits."
    )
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
        return care_earnings(person, period)
