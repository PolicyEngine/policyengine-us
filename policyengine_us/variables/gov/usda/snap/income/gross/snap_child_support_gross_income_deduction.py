from policyengine_us.model_api import *


class snap_child_support_gross_income_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP child support payment deduction from gross income"
    unit = USD
    documentation = (
        "Legally obligated child support payments excluded from SNAP gross "
        "income in states that take the child support exclusion option"
    )
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#e-4",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(17)",
    )

    def formula(spm_unit, period, parameters):
        child_support = spm_unit("snap_countable_child_support_expense", period)
        state = spm_unit.household("state_code_str", period)
        is_deductible = parameters(
            period
        ).gov.usda.snap.income.deductions.child_support[state]
        return is_deductible * child_support
