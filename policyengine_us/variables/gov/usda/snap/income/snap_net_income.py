from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    round_net_income,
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
        return round_net_income(net_income, snap_rounding(spm_unit, period, parameters))
