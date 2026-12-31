from policyengine_us.model_api import *


class snap_child_support_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP child support payment deduction"
    unit = USD
    documentation = (
        "Deduction from SNAP net income for legally obligated child support "
        "payments in states that do not exclude them from gross income"
    )
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#e-4",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(5)",
    )

    # Payments already excluded from gross income are not deducted again.
    def formula(spm_unit, period, parameters):
        child_support = spm_unit("snap_countable_child_support_expense", period)
        gross_income_deduction = spm_unit(
            "snap_child_support_gross_income_deduction", period
        )
        return max_(child_support - gross_income_deduction, 0)
