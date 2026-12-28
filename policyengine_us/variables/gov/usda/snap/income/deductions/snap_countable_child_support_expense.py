from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    counted_part,
    round_snap_amount,
    snap_rounding,
)


def counted_child_support_expense(spm_unit, period, share, rounding):
    """Monthly child support paid, at each member's counted `share`."""
    expense = spm_unit.members("child_support_expense", period)
    counted = counted_part(expense, share, spm_unit.project(rounding.amount))
    return round_snap_amount(spm_unit.sum(counted), rounding.amount)


class snap_countable_child_support_expense(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP countable child support expense"
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#e-4",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        share = spm_unit.members("snap_income_counted_share", period)
        rounding = snap_rounding(spm_unit, period, parameters)
        return counted_child_support_expense(spm_unit, period, share, rounding)
