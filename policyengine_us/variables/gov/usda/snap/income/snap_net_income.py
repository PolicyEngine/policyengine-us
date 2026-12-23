from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    DROP_CENTS,
    ROUND_HALF_UP,
    round_snap_amount,
    snap_rounding,
)


class snap_net_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    documentation = "Final net income, after all deductions"
    label = "SNAP net income"
    unit = USD
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/",
        # 7 CFR 273.10(e)(1)(ii).
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )

    def formula(spm_unit, period, parameters):
        gross_income = spm_unit("snap_gross_income", period)
        deductions = spm_unit("snap_deductions", period)
        net_income = max_(0, gross_income - deductions)
        # A state that keeps cents rounds net income to the nearest dollar, 50
        # cents up. In the other states, income and deductions are whole dollars
        # already, unless entered with cents.
        method = snap_rounding(spm_unit, period, parameters).amount
        return round_snap_amount(
            net_income, where(method == DROP_CENTS, DROP_CENTS, ROUND_HALF_UP)
        )
