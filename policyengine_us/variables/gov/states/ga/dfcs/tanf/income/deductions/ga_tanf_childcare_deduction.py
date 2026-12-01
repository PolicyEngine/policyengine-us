from policyengine_us.model_api import *


def _deduct_care_expenses(spm_unit, period, cap):
    person = spm_unit.members
    dependent = person("is_tax_unit_dependent", period)
    incapacitated_adult = person("is_adult", period.this_year) & person(
        "is_incapable_of_self_care", period.this_year
    )
    care_recipient = dependent | incapacitated_adult
    total_cap = spm_unit.sum(cap * care_recipient)
    childcare_expenses = spm_unit("childcare_expenses", period)
    adult_care_expenses = add(spm_unit, period, ["care_expenses"])
    return min_(childcare_expenses + adult_care_expenses, total_cap)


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
        age = spm_unit.members("monthly_age", period)
        return _deduct_care_expenses(spm_unit, period, p.childcare.calc(age))

    def formula_2022_12_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.income.deductions
        person = spm_unit.members
        age = person("monthly_age", period)
        previous_age = person("monthly_age", period.last_month)
        older_tier_age = p.childcare.thresholds[-1]
        within_birthday_month = (age >= older_tier_age) & (
            age < older_tier_age + 1 / MONTHS_IN_YEAR
        )
        # The prior month's annual-age fallback can predate the age report.
        # An age decrease at the boundary is treated as a missing prior age.
        just_reached_tier = (previous_age < older_tier_age) | (previous_age > age)
        cap = where(
            within_birthday_month & just_reached_tier,
            p.childcare.amounts[0],
            p.childcare.calc(age),
        )
        return _deduct_care_expenses(spm_unit, period, cap)
