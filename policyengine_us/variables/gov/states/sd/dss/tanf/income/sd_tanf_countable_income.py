from policyengine_us.model_api import *


def countable_earned_and_unearned_income(spm_unit, period):
    return add(
        spm_unit,
        period,
        ["sd_tanf_countable_earned_income", "sd_tanf_countable_unearned_income"],
    )


def income_after_support_paid(spm_unit, period, countable_income):
    is_member = spm_unit.members("sd_tanf_is_assistance_unit_member", period)
    receives_ssi = spm_unit.members("receives_ssi", period) | (
        spm_unit.members("ssi", period) > 0
    )
    support_paid = spm_unit.members("sd_tanf_child_support_paid", period)
    deductible_support = spm_unit.sum(
        where(is_member & ~receives_ssi, max_(support_paid, 0), 0)
    )
    return max_(countable_income - deductible_support, 0)


class sd_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A04.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A02.html",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        return countable_earned_and_unearned_income(spm_unit, period)

    def formula_1997_08_31(spm_unit, period, parameters):
        countable_income = countable_earned_and_unearned_income(spm_unit, period)
        return income_after_support_paid(spm_unit, period, countable_income)
