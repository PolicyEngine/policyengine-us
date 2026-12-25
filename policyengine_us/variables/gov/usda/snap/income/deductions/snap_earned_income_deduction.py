from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    KEEP_CENTS,
    round_snap_amount,
    snap_rounding,
)


def earned_income_deduction(earned_income, period, parameters, rounding):
    """Twenty percent of earned income, rounded as the state rounds it."""
    rate = parameters(period).gov.usda.snap.income.deductions.earned_income
    deduction = round_snap_amount(earned_income * rate, rounding.amount)
    # A state can round what is left of earned income instead.
    remaining = round_snap_amount(
        earned_income * (1 - rate), rounding.remaining_earnings
    )
    return where(
        rounding.remaining_earnings == KEEP_CENTS, deduction, earned_income - remaining
    )


class snap_earned_income_deduction(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    documentation = "Earned income deduction for calculating SNAP benefit amount"
    label = "SNAP earned income deduction"
    unit = USD
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#e-2",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )

    def formula(spm_unit, period, parameters):
        earned_income = spm_unit("snap_earned_income", period)
        rounding = snap_rounding(spm_unit, period, parameters)
        return earned_income_deduction(earned_income, period, parameters, rounding)
