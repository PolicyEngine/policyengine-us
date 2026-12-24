from policyengine_us.model_api import *


class nh_fanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire FANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
        "https://www.dhhs.nh.gov/sr_htm/html/sr_97-03_dated_02_97.htm",
        "https://www.dhhs.nh.gov/fam_htm/newfam.htm",
    )
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        # Current He-W 654.02(a), (b)(5)-(6) and 654.20(b). Earlier years were not checked.
        # Both expenses represent court-ordered support actually paid.
        income = add(
            spm_unit,
            period,
            ["nh_fanf_countable_earned_income", "nh_fanf_gross_unearned_income"],
        )
        support_paid = add(
            spm_unit, period, ["child_support_expense", "alimony_expense"]
        )
        return max_(income - support_paid, 0)
