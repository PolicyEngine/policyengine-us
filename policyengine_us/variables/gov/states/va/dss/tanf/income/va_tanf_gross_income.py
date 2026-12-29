from policyengine_us.model_api import *


class va_tanf_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF gross income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        # 22VAC40-295-50(D)
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section50/",
        # 2008 Virginia Appropriation Act, Item 340(B)
        "https://budget.lis.virginia.gov/item/2008/1/HB30/Chapter/1/340/",
        # 2025 Virginia Appropriation Act, Item 327(B)
        "https://budget.lis.virginia.gov/item/2025/1/HB1600/Chapter/1/327/",
    )

    def formula(spm_unit, period, parameters):
        earned = spm_unit("va_tanf_earned_income_before_deductions", period)
        unearned = spm_unit("va_tanf_unearned_income_before_deductions", period)
        disregard = spm_unit("va_tanf_child_support_disregard", period)
        return earned + (unearned - disregard)
