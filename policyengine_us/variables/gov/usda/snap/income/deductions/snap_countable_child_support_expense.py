from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    round_to_snap_dollar,
)


class snap_countable_child_support_expense(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP countable child support expense"
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#e-4",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)(A)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        expense = person("child_support_expense", period)
        share = person("snap_income_counted_share", period)
        return spm_unit.sum(round_to_snap_dollar(expense * share))
