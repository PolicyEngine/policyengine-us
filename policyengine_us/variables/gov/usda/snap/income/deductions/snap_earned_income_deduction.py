from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    round_to_snap_dollar,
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
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)(A)",
    )

    def formula(spm_unit, period, parameters):
        deduction_rate = parameters(
            period
        ).gov.usda.snap.income.deductions.earned_income
        return round_to_snap_dollar(
            spm_unit("snap_earned_income", period) * deduction_rate
        )
