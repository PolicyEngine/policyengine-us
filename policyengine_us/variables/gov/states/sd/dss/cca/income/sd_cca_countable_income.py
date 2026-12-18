from policyengine_us.model_api import *


def income_before_earned_income_disregard(spm_unit, period, p):
    gross_income = spm_unit("sd_cca_gross_income", period)
    person = spm_unit.members
    # Self-employment losses cannot offset other income.
    person_earned = add(
        person,
        period,
        ["employment_income", "sd_cca_self_employment_income"],
    )
    age = person("age", period.this_year)
    is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
    # The tax-unit head and spouse stand in for the primary applicant and partner.
    is_excluded_minor = (age < p.child_earned_income_exclusion_age) & ~is_head_or_spouse
    excluded_minor_earned_income = spm_unit.sum(is_excluded_minor * person_earned)
    counted_earned_income = spm_unit.sum(~is_excluded_minor * person_earned)
    child_support_expense = add(spm_unit, period, ["child_support_expense"])
    income = gross_income - excluded_minor_earned_income - child_support_expense
    return income, counted_earned_income


class sd_cca_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "South Dakota CCA countable income"
    definition_period = MONTH
    defined_for = StateCode.SD

    reference = (
        "https://sdlegislature.gov/api/Rules/Rule/67:47:01:05.01.html?all=true",
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=37",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.income
        income, counted_earned_income = income_before_earned_income_disregard(
            spm_unit, period, p
        )
        earned_disregard = max_(counted_earned_income, 0) * p.earned_income_disregard
        return max_(income - earned_disregard, 0)
