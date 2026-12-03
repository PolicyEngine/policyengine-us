from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility.is_ga_tanf_dependent_child import (
    age_in_month,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    drop_fractional_cents,
)


def _deduct_care_expenses(spm_unit, period, cap):
    person = spm_unit.members
    dependent = person("is_tax_unit_dependent", period)
    incapacitated_adult = person("is_adult", period.this_year) & person(
        "is_incapable_of_self_care", period.this_year
    )
    child_cap = spm_unit.sum(cap * (dependent & (age_in_month(person, period) < 18)))
    childcare_expenses = spm_unit("childcare_expenses", period)
    adult_care_expenses = person("care_expenses", period)
    adult_care = spm_unit.sum(min_(adult_care_expenses, cap) * incapacitated_adult)
    return min_(childcare_expenses, child_cap) + adult_care


class ga_tanf_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF childcare deduction"
    unit = USD
    definition_period = MONTH
    reference = "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=286"
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.income.deductions
        age = age_in_month(spm_unit.members, period)
        return _deduct_care_expenses(spm_unit, period, p.childcare.calc(age))

    def formula_2022_12_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.income.deductions
        person = spm_unit.members
        age = age_in_month(person, period)
        previous_age = age_in_month(person, period.last_month)
        older_tier_age = p.childcare.thresholds[-1]
        within_birthday_month = (age >= older_tier_age) & (
            age < older_tier_age + 1 / MONTHS_IN_YEAR
        )
        just_reached_tier = previous_age < older_tier_age
        cap = where(
            within_birthday_month & just_reached_tier,
            p.childcare.amounts[0],
            p.childcare.calc(age),
        )
        deduction = _deduct_care_expenses(spm_unit, period, cap)
        round_net = parameters(period).gov.states.ga.dfcs.tanf.income.round_net_income
        return where(round_net, drop_fractional_cents(deduction), deduction)
