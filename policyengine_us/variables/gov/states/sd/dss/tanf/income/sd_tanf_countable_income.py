from policyengine_us.model_api import *


class sd_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A04.html",
        "https://sdlegislature.gov/Rules/Administrative/67:10:05:02",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["sd_tanf_countable_earned_income", "sd_tanf_countable_unearned_income"],
        )

    def formula_1997_08_31(spm_unit, period, parameters):
        countable_income = sd_tanf_countable_income.formula(
            spm_unit, period, parameters
        )
        support_paid = add(spm_unit, period, ["child_support_expense"])
        return max_(countable_income - support_paid, 0)
