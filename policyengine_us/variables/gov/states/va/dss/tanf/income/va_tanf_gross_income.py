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
        return earned + add(spm_unit, period, ["tanf_gross_unearned_income"])

    def formula_2008_10(spm_unit, period, parameters):
        earned = spm_unit("va_tanf_earned_income_before_deductions", period)
        unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        child_support = add(spm_unit, period, ["child_support_received"])
        p = parameters(period).gov.states.va.dss.tanf.income.deductions
        return earned + (unearned - min_(child_support, p.child_support))
