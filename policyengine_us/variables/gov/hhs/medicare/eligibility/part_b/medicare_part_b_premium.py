from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.eligibility.has_aged_or_disabled_medicaid_besides_msp import (
    state_pays_resident_premium,
)


class medicare_part_b_premium(Variable):
    value_type = float
    entity = Person
    label = "Medicare Part B premium"
    unit = USD
    definition_period = YEAR
    defined_for = "medicare_part_b_enrolled"
    reference = "https://www.medicare.gov/basics/costs/medicare-costs#partB"
    documentation = (
        "Annual Medicare Part B premium paid out of pocket by a Part B "
        "enrollee, net of the standard premium a state pays through a "
        "Medicare Savings Program or a Medicaid buy-in. "
        "Never below zero or above the gross premium."
    )

    def formula(person, period, parameters):
        gross_premium = person("gross_medicare_part_b_premium", period)
        msp = person("msp_part_b_premium_coverage", period)
        # If Medicaid pays for care in part of the year, those months add to
        # the months in which only a savings program pays.
        monthly_premium = person("base_part_b_premium", period) / MONTHS_IN_YEAR
        for month in period.get_subperiods(MONTH):
            paid = state_pays_resident_premium(person, month, parameters)
            if paid.any():
                in_savings_program = person("msp_income_eligible", month) & person(
                    "msp_asset_eligible", month
                )
                msp = msp + where(paid & ~in_savings_program, monthly_premium, 0)
        # Both pathways pay the same standard premium, so a person covered
        # by both is covered once.
        state_paid = max_(
            msp, person("medicaid_part_b_buy_in_premium_coverage", period)
        )
        return max_(gross_premium - state_paid, 0)
